"""Data-free automated tests for Advanced Edition Phase 3 (inference, API, drift, aggregates)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
SRC = str(ROOT / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from api.main import MAX_REQUEST_BYTES, app, set_engine
from app_core.analytics import build_model_comparison_table, load_ml_summary, load_portfolio_kpis
from app_core.drift import (
    calculate_categorical_psi,
    calculate_numeric_psi,
    group_error_summary,
)
from app_core.inference import InferenceEngine, historical_available
from app_core.schema import FICTIONAL_PROFILES, LoanFeatures
from app_core.synthetic import build_synthetic_bundle, generate_synthetic_dataset


@pytest.fixture(scope="module")
def syn_engine() -> InferenceEngine:
    return InferenceEngine(mode="synthetic")


@pytest.fixture()
def api_client(syn_engine: InferenceEngine) -> TestClient:
    set_engine(syn_engine)
    return TestClient(app)


def test_synthetic_dataset_and_model_reproducibility() -> None:
    df1, y1, s1 = generate_synthetic_dataset(n_samples=600, seed=202604)
    df2, y2, s2 = generate_synthetic_dataset(n_samples=600, seed=202604)
    pd.testing.assert_frame_equal(df1, df2)
    assert np.array_equal(y1, y2)
    assert s1.equals(s2)

    b1 = build_synthetic_bundle(seed=202604)
    b2 = build_synthetic_bundle(seed=202604)
    sample = pd.DataFrame([next(iter(FICTIONAL_PROFILES.values()))])
    _, p1 = b1.predict_proba_pair(sample)
    _, p2 = b2.predict_proba_pair(sample)
    assert np.allclose(p1, p2, atol=1e-12)


def test_schema_validation_missing_unknown_and_extra_fields() -> None:
    valid = dict(next(iter(FICTIONAL_PROFILES.values())))
    obj = LoanFeatures.model_validate(valid)
    assert obj.grade == "A"

    # Optional fields may be None.
    minimal = {"loan_amnt": 10000.0}
    obj_min = LoanFeatures.model_validate(minimal)
    assert obj_min.dti is None and obj_min.grade is None

    # Out-of-range numeric rejected.
    bad_num = dict(valid, dti=150.0)
    with pytest.raises(ValidationError):
        LoanFeatures.model_validate(bad_num)

    # Unknown category rejected.
    bad_cat = dict(valid, grade="Z")
    with pytest.raises(ValidationError):
        LoanFeatures.model_validate(bad_cat)

    # Unexpected extra field rejected.
    bad_extra = dict(valid, secret_column="oops")
    with pytest.raises(ValidationError):
        LoanFeatures.model_validate(bad_extra)


def test_prediction_bounds_threshold_and_explanation_consistency(syn_engine: InferenceEngine) -> None:
    low = FICTIONAL_PROFILES["Fictional Profile 1 — Lower Risk (Grade A)"]
    high = FICTIONAL_PROFILES["Fictional Profile 3 — Elevated Risk (Grade E)"]

    p_low = syn_engine.predict(low)
    p_high = syn_engine.predict(high)
    assert 0.0 <= p_low.probability <= 1.0
    assert 0.0 <= p_high.probability <= 1.0
    assert p_high.probability > p_low.probability
    assert p_low.flagged == (p_low.probability >= p_low.threshold)
    assert p_high.flagged == (p_high.probability >= p_high.threshold)
    assert p_low.inference_mode == "synthetic_demo"

    exp = syn_engine.explain(high)
    assert exp.probability == p_high.probability
    assert len(exp.contributions) == 16
    reconstructed = exp.base_log_odds + sum(c.contribution_log_odds for c in exp.contributions)
    assert abs(reconstructed - exp.total_log_odds) < 1e-4


def test_what_if_calculations(syn_engine: InferenceEngine) -> None:
    base = dict(FICTIONAL_PROFILES["Fictional Profile 2 — Moderate Risk (Grade C)"])
    same = syn_engine.what_if(base, base)
    assert same["percentage_point_diff"] == 0.0
    assert same["contribution_deltas"] == []

    improved = dict(base, grade="A", annual_inc=120000.0, dti=10.0)
    res = syn_engine.what_if(base, improved)
    assert res["modified_probability"] < res["base_probability"]
    assert res["percentage_point_diff"] < 0.0
    assert res["relative_percent_diff"] is not None
    assert len(res["contribution_deltas"]) > 0


def test_api_endpoints_and_shared_inference_consistency(
    api_client: TestClient, syn_engine: InferenceEngine
) -> None:
    r_health = api_client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"
    assert r_health.json()["requires_database"] is False
    assert r_health.json()["inference_mode"] == "synthetic_demo"

    r_info = api_client.get("/model-info")
    assert r_info.status_code == 200
    assert r_info.json()["threshold"] == 0.2

    r_metrics = api_client.get("/metrics")
    assert r_metrics.status_code == 200
    assert r_metrics.json()["source_mode"] == "synthetic_demo"

    payload = dict(FICTIONAL_PROFILES["Fictional Profile 2 — Moderate Risk (Grade C)"])
    r_pred = api_client.post("/predict", json=payload)
    assert r_pred.status_code == 200
    assert r_pred.json() == syn_engine.predict(payload).model_dump()

    r_exp = api_client.post("/explain", json=payload)
    assert r_exp.status_code == 200
    assert r_exp.json() == syn_engine.explain(payload).model_dump()

    # OpenAPI schema accessible.
    assert api_client.get("/openapi.json").status_code == 200


def test_api_error_handling_and_request_size_limit(api_client: TestClient) -> None:
    payload = dict(FICTIONAL_PROFILES["Fictional Profile 1 — Lower Risk (Grade A)"])
    payload["unexpected_key"] = 123
    r_extra = api_client.post("/predict", json=payload)
    assert r_extra.status_code == 422

    r_bad = api_client.post("/predict", json={"loan_amnt": -500})
    assert r_bad.status_code == 422

    # Oversized body rejected cleanly.
    big_content = '{"pad": "' + ("x" * (MAX_REQUEST_BYTES + 100)) + '"}'
    r_big = api_client.post(
        "/predict",
        content=big_content,
        headers={"Content-Type": "application/json"},
    )
    assert r_big.status_code == 413


def test_missing_historical_model_fails_safely(tmp_path: Path) -> None:
    assert not historical_available(tmp_path)
    with pytest.raises(FileNotFoundError):
        InferenceEngine(mode="historical", historical_run_dir=tmp_path)


def test_psi_numeric_categorical_and_zero_bins() -> None:
    rng = np.random.default_rng(42)
    ref = pd.Series(rng.normal(0, 1, 500))
    same = pd.Series(rng.normal(0, 1, 500))
    shifted = pd.Series(rng.normal(1.2, 1, 500))

    r_same = calculate_numeric_psi(ref, same)
    r_shift = calculate_numeric_psi(ref, shifted)
    assert r_same["psi"] >= 0.0
    assert r_shift["psi"] > r_same["psi"]
    assert r_shift["psi"] >= 0.25

    # Missing value bucket handled cleanly.
    ref_na = ref.copy()
    ref_na.iloc[:20] = np.nan
    r_na = calculate_numeric_psi(ref_na, same)
    assert any(b["bin"] == "Missing" for b in r_na["bins"])

    # Categorical with unseen category and zero counts.
    cat_ref = pd.Series(["A"] * 100 + ["B"] * 100)
    cat_cmp = pd.Series(["A"] * 100 + ["C"] * 100)
    r_cat = calculate_categorical_psi(cat_ref, cat_cmp)
    assert r_cat["psi"] > 0.25
    assert np.isfinite(r_cat["psi"])


def test_small_group_suppression() -> None:
    df = pd.DataFrame({"grade": ["A"] * 300 + ["G"] * 40})
    rng = np.random.default_rng(7)
    y = rng.integers(0, 2, size=340)
    p = rng.uniform(0.05, 0.5, size=340)
    res = group_error_summary(df, "grade", y, p, threshold=0.2, min_size=250, min_class=20)
    row_a = res[res["grade"] == "A"].iloc[0]
    row_g = res[res["grade"] == "G"].iloc[0]
    assert row_a["status"] == "reported"
    assert row_g["status"] == "suppressed_small_group"
    assert pd.isna(row_g["roc_auc"])


def test_canonical_aggregate_reconciliation() -> None:
    kpis = load_portfolio_kpis()
    assert int(kpis["total_loans"]) == 2_260_668
    assert float(kpis["funded_principal_usd"]) == pytest.approx(34_004_208_600.00, abs=0.01)

    summary = load_ml_summary()
    tbl = build_model_comparison_table(summary).set_index("key")
    assert tbl.loc["prevalence", "ROC-AUC"] == pytest.approx(0.5000, abs=1e-4)
    assert tbl.loc["prevalence", "Average Precision"] == pytest.approx(0.1489, abs=1e-4)
    assert tbl.loc["prevalence", "Brier Score"] == pytest.approx(0.12726, abs=1e-5)
    assert tbl.loc["grade", "ROC-AUC"] == pytest.approx(0.6675, abs=1e-4)
    assert tbl.loc["grade", "Average Precision"] == pytest.approx(0.2306, abs=1e-4)
    assert tbl.loc["grade", "Brier Score"] == pytest.approx(0.12191, abs=1e-5)
    assert tbl.loc["logistic", "ROC-AUC"] == pytest.approx(0.6787, abs=1e-4)
    assert tbl.loc["logistic", "Average Precision"] == pytest.approx(0.2545, abs=1e-4)
    assert tbl.loc["logistic", "Brier Score"] == pytest.approx(0.12075, abs=1e-5)
    assert tbl.loc["lightgbm", "ROC-AUC"] == pytest.approx(0.6822, abs=1e-4)
    assert tbl.loc["lightgbm", "Average Precision"] == pytest.approx(0.2582, abs=1e-4)
    assert tbl.loc["lightgbm", "Brier Score"] == pytest.approx(0.12037, abs=1e-5)
    assert summary["preferred"] == "logistic"


def test_historical_frozen_model_when_available() -> None:
    if not historical_available():
        pytest.skip("Local frozen Phase 2 artifact not present in data-free CI")
    engine = InferenceEngine(mode="historical")
    info = engine.model_info()
    assert info.inference_mode == "historical_research"
    assert info.threshold == 0.2
    assert info.protocol_freeze_sha256 == "2e46b23539fe88dec3267bef7f5a8b39b93ad947b2fef4804df8e454774936f6"
    sample = dict(FICTIONAL_PROFILES["Fictional Profile 2 — Moderate Risk (Grade C)"])
    pred = engine.predict(sample)
    exp = engine.explain(sample)
    assert 0.0 <= pred.probability <= 1.0
    assert pred.probability == exp.probability
    assert len(exp.contributions) == 16


def test_docker_and_streamlit_config_files_exist() -> None:
    for rel in (
        "requirements-app.txt",
        "Dockerfile.fastapi",
        "Dockerfile.streamlit",
        "docker-compose.yml",
        ".dockerignore",
        ".env.app.example",
        ".streamlit/config.toml",
        "src/app/streamlit_app.py",
    ):
        assert (ROOT / rel).exists(), f"Missing expected Phase 3 file: {rel}"
