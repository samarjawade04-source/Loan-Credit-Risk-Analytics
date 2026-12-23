"""FastAPI backend for Credit Risk Analytics (shared inference with Streamlit).

Supports both local historical research mode and public synthetic demo mode
without requiring PostgreSQL or exposing borrower-level records.
"""

from __future__ import annotations

import logging
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ai_assistant.providers import AIProvider, get_default_provider
from ai_assistant.security import MAX_QUESTION_CHARS
from ai_assistant.service import (
    ask_question,
    explain_prediction_plain_language,
    generate_portfolio_summary,
    get_capabilities,
)

from app_core.analytics import (
    CANONICAL_SELECTION_RATIONALE,
    build_model_comparison_table,
    load_ml_summary,
)
from app_core.inference import InferenceEngine
from app_core.schema import (
    RESEARCH_DISCLAIMER,
    SYNTHETIC_DISCLAIMER,
    ExplanationResponse,
    HealthResponse,
    LoanFeatures,
    MetricsResponse,
    ModelInfoResponse,
    PredictionResponse,
)

logger = logging.getLogger("credit_risk_api")
MAX_REQUEST_BYTES = 65_536
ANALYTICS_RATE_LIMIT_PER_MIN = 60

_ENGINE: InferenceEngine | None = None
_AI_PROVIDER: AIProvider | None = None
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def set_ai_provider(provider: AIProvider | None) -> None:
    """Allow automated tests to inject a mock/offline AI provider."""
    global _AI_PROVIDER
    _AI_PROVIDER = provider


def _get_ai_provider() -> AIProvider:
    return _AI_PROVIDER if _AI_PROVIDER is not None else get_default_provider()


def _check_rate_limit(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    now = time.monotonic()
    bucket = _RATE_BUCKETS[client]
    while bucket and (now - bucket[0]) > 60.0:
        bucket.popleft()
    if len(bucket) >= ANALYTICS_RATE_LIMIT_PER_MIN:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded for analytics endpoints. Please wait and retry.",
        )
    bucket.append(now)


class AnalyticsAskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(..., min_length=1, max_length=MAX_QUESTION_CHARS)


class AnalyticsSummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    include_limitations: bool = True


def get_engine() -> InferenceEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = InferenceEngine.from_environment()
    return _ENGINE


def set_engine(engine: InferenceEngine | None) -> None:
    """Allow tests or launchers to inject a specific InferenceEngine instance."""
    global _ENGINE
    _ENGINE = engine


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        get_engine()
        logger.info("Inference engine initialized (mode=%s)", get_engine().inference_mode_label)
    except Exception:
        logger.warning("Inference engine failed to initialize during startup")
    yield


app = FastAPI(
    title="Loan & Credit Risk Analytics API",
    version="1.0.0",
    description=(
        "Shared inference API for historical research mode (approved frozen Logistic Regression) "
        "and public synthetic demonstration mode (independently generated fictional model). "
        "Does not accept or expose borrower-level historical datasets or credentials."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)


@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            if int(content_length) > MAX_REQUEST_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={"detail": f"Request body exceeds {MAX_REQUEST_BYTES} byte limit."},
                )
        except ValueError:
            return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header."})
    if request.method in ("POST", "PUT", "PATCH"):
        body = await request.body()
        if len(body) > MAX_REQUEST_BYTES:
            return JSONResponse(
                status_code=413,
                content={"detail": f"Request body exceeds {MAX_REQUEST_BYTES} byte limit."},
            )
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    # Do not echo raw user input values into logs.
    safe_errors = []
    for err in exc.errors():
        safe_errors.append(
            {
                "loc": list(err.get("loc", ())),
                "msg": str(err.get("msg", "Invalid value")),
                "type": str(err.get("type", "validation_error")),
            }
        )
    return JSONResponse(
        status_code=422,
        content={"detail": "Input validation failed.", "errors": safe_errors},
    )


def _require_engine() -> InferenceEngine:
    try:
        return get_engine()
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=f"Model unavailable: {exc}") from exc


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health() -> HealthResponse:
    engine = _require_engine()
    info = engine.model_info()
    return HealthResponse(
        status="ok",
        inference_mode=info.inference_mode,
        model_name=info.model_name,
        model_loaded=True,
        requires_database=False,
    )


@app.get("/model-info", response_model=ModelInfoResponse, tags=["Model"])
def model_info() -> ModelInfoResponse:
    engine = _require_engine()
    return engine.model_info()


@app.get("/metrics", response_model=MetricsResponse, tags=["Model"])
def metrics() -> MetricsResponse:
    engine = _require_engine()
    if engine.is_historical:
        summary = load_ml_summary()
        table = build_model_comparison_table(summary)
        models_out: dict[str, dict[str, Any]] = {}
        for _, row in table.iterrows():
            key = str(row["key"])
            models_out[key] = {
                "display_name": str(row["Model"]),
                "roc_auc": float(row["ROC-AUC"]),
                "average_precision": float(row["Average Precision"]),
                "brier_score": float(row["Brier Score"]),
                "log_loss": float(row["Log Loss"]),
                "ks": float(row["KS"]),
                "mean_prediction": float(row["Mean Predicted"]),
                "observed_rate": float(row["Observed Rate"]),
                "threshold": float(row["Threshold"]),
                "precision": float(row["Precision"]),
                "recall": float(row["Recall"]),
                "specificity": float(row["Specificity"]),
                "f1": float(row["F1"]),
                "loan_retention": float(row["Loan Retention"]),
                "funded_retention": float(row["Funded Retention"]),
                "confusion_matrix": {
                    "tp": int(row["TP"]),
                    "fp": int(row["FP"]),
                    "fn": int(row["FN"]),
                    "tn": int(row["TN"]),
                },
            }
        return MetricsResponse(
            source_mode="historical_research",
            evaluation_label="2015 retrospective evaluation (283,026 eligible 36-month loans)",
            preferred_model=str(summary["preferred"]),
            selection_rationale=CANONICAL_SELECTION_RATIONALE,
            models=models_out,
            disclaimer=RESEARCH_DISCLAIMER,
        )

    assert engine.synthetic_bundle is not None
    syn_metrics = engine.synthetic_bundle.eval_metrics
    return MetricsResponse(
        source_mode="synthetic_demo",
        evaluation_label=f"Synthetic holdout ({syn_metrics['n']:,} independently generated fictional loans)",
        preferred_model="synthetic_logistic",
        selection_rationale=(
            "Public synthetic demonstration mode reports metrics strictly from the independent "
            "fictional dataset. Never interpret these values as historical LendingClub results."
        ),
        models={"synthetic_logistic": syn_metrics},
        disclaimer=SYNTHETIC_DISCLAIMER,
    )


@app.post("/predict", response_model=PredictionResponse, tags=["Inference"])
def predict(features: LoanFeatures) -> PredictionResponse:
    engine = _require_engine()
    try:
        return engine.predict(features)
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/explain", response_model=ExplanationResponse, tags=["Inference"])
def explain(features: LoanFeatures) -> ExplanationResponse:
    engine = _require_engine()
    try:
        return engine.explain(features)
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/analytics/capabilities", tags=["AI Analytics"])
def analytics_capabilities() -> dict[str, Any]:
    backend = os.getenv("AI_SQL_BACKEND", "aggregate_local").strip().lower()
    if backend not in ("aggregate_local", "postgres_readonly"):
        backend = "aggregate_local"
    return get_capabilities(sql_backend=backend)


@app.post("/analytics/ask", tags=["AI Analytics"])
def analytics_ask(payload: AnalyticsAskRequest, request: Request) -> dict[str, Any]:
    _check_rate_limit(request)
    backend = os.getenv("AI_SQL_BACKEND", "aggregate_local").strip().lower()
    if backend not in ("aggregate_local", "postgres_readonly"):
        backend = "aggregate_local"
    res = ask_question(payload.question, provider=_get_ai_provider(), sql_backend=backend)
    return res.to_dict()


@app.post("/analytics/summary", tags=["AI Analytics"])
def analytics_summary(_payload: AnalyticsSummaryRequest, request: Request) -> dict[str, Any]:
    _check_rate_limit(request)
    backend = os.getenv("AI_SQL_BACKEND", "aggregate_local").strip().lower()
    if backend not in ("aggregate_local", "postgres_readonly"):
        backend = "aggregate_local"
    return generate_portfolio_summary(provider=_get_ai_provider(), sql_backend=backend)


@app.post("/analytics/explain", tags=["AI Analytics"])
def analytics_explain(features: LoanFeatures, request: Request) -> dict[str, Any]:
    _check_rate_limit(request)
    engine = _require_engine()
    try:
        return explain_prediction_plain_language(features, engine, provider=_get_ai_provider())
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
