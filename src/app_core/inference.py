"""Shared inference engine supporting Historical Research and Public Synthetic modes."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd

from .schema import (
    ALL_FEATURES,
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    RESEARCH_DISCLAIMER,
    SYNTHETIC_DISCLAIMER,
    ExplanationResponse,
    FeatureContribution,
    LoanFeatures,
    ModelInfoResponse,
    PredictionResponse,
)
from .synthetic import SyntheticDemoBundle, build_synthetic_bundle

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_HISTORICAL_RUN = ROOT / "data/ml/phase2-final"

InferenceMode = Literal["historical", "synthetic"]


def _risk_band_label(probability: float, edges: list[float]) -> str:
    if not edges:
        return "Band 1 / 1"
    idx = int(np.searchsorted(edges, probability, side="left")) + 1
    total = len(edges) + 1
    idx = min(max(idx, 1), total)
    if idx <= max(1, total // 3):
        tier = "Lower"
    elif idx <= (2 * total) // 3:
        tier = "Moderate"
    else:
        tier = "Elevated"
    return f"Band {idx}/{total} ({tier})"


def _match_encoded_feature(encoded_name: str) -> str:
    if encoded_name.startswith("numeric__"):
        return encoded_name.removeprefix("numeric__")
    if encoded_name.startswith("categorical__"):
        rest = encoded_name.removeprefix("categorical__")
        for feat in sorted(CATEGORICAL_FEATURES, key=len, reverse=True):
            if rest.startswith(f"{feat}_"):
                return feat
    return encoded_name


def _ensure_src_on_path() -> None:
    src_dir = str(ROOT / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)


def _format_contributions(grouped: dict[str, float]) -> list[FeatureContribution]:
    items = sorted(grouped.items(), key=lambda kv: abs(kv[1]), reverse=True)
    result: list[FeatureContribution] = []
    for feature, value in items:
        if value > 1e-6:
            direction: Literal["increases_risk", "decreases_risk", "neutral"] = "increases_risk"
        elif value < -1e-6:
            direction = "decreases_risk"
        else:
            direction = "neutral"
        result.append(
            FeatureContribution(
                feature=feature,
                contribution_log_odds=round(float(value), 6),
                direction=direction,
            )
        )
    return result


class InferenceEngine:
    """Unified inference & explanation facade for Streamlit and FastAPI."""

    def __init__(
        self,
        mode: InferenceMode = "synthetic",
        historical_run_dir: Path | None = None,
    ) -> None:
        self.requested_mode = mode
        self.historical_run_dir = historical_run_dir or DEFAULT_HISTORICAL_RUN
        self._hist_bundle: Any = None
        self._hist_frozen: dict[str, Any] | None = None
        self._hist_sha: str | None = None
        self._syn_bundle: SyntheticDemoBundle | None = None

        if mode == "historical":
            self._load_historical()
        elif mode == "synthetic":
            self._syn_bundle = build_synthetic_bundle()
        else:
            raise ValueError(f"Unsupported inference mode: {mode}")

    @classmethod
    def from_environment(cls) -> "InferenceEngine":
        env_mode = os.getenv("CREDIT_RISK_MODE", "auto").strip().lower()
        run_override = os.getenv("CREDIT_RISK_MODEL_DIR", "").strip()
        run_dir = Path(run_override) if run_override else DEFAULT_HISTORICAL_RUN
        if env_mode == "historical":
            return cls(mode="historical", historical_run_dir=run_dir)
        if env_mode == "synthetic":
            return cls(mode="synthetic", historical_run_dir=run_dir)
        if env_mode == "auto":
            if (run_dir / "freeze.json").exists() and (run_dir / "models.joblib").exists():
                return cls(mode="historical", historical_run_dir=run_dir)
            return cls(mode="synthetic", historical_run_dir=run_dir)
        raise ValueError(
            f"Invalid CREDIT_RISK_MODE={env_mode!r}. Expected 'auto', 'historical', or 'synthetic'."
        )

    def _load_historical(self) -> None:
        if not (self.historical_run_dir / "freeze.json").exists():
            raise FileNotFoundError(
                f"Frozen historical model not found at {self.historical_run_dir}. "
                "Use synthetic mode for public/data-free runs."
            )
        _ensure_src_on_path()
        from ml.artifacts import load_frozen  # noqa: WPS433

        bundle, frozen, sha = load_frozen(self.historical_run_dir)
        self._hist_bundle = bundle
        self._hist_frozen = frozen
        self._hist_sha = sha

    @property
    def is_historical(self) -> bool:
        return self.requested_mode == "historical"

    @property
    def inference_mode_label(self) -> Literal["historical_research", "synthetic_demo"]:
        return "historical_research" if self.is_historical else "synthetic_demo"

    @property
    def disclaimer(self) -> str:
        return RESEARCH_DISCLAIMER if self.is_historical else SYNTHETIC_DISCLAIMER

    @property
    def threshold(self) -> float:
        if self.is_historical and self._hist_frozen is not None:
            model = self._hist_frozen["decision"]["preferred"]
            return float(self._hist_frozen["decision"]["models"][model]["threshold"])
        assert self._syn_bundle is not None
        return float(self._syn_bundle.threshold)

    @property
    def synthetic_bundle(self) -> SyntheticDemoBundle | None:
        return self._syn_bundle

    def model_info(self) -> ModelInfoResponse:
        if self.is_historical and self._hist_frozen is not None:
            preferred = self._hist_frozen["decision"]["preferred"]
            info = self._hist_frozen["decision"]["models"][preferred]
            return ModelInfoResponse(
                inference_mode="historical_research",
                model_name=f"Approved Frozen {preferred.title()} Regression",
                model_version="phase2-final",
                calibration=str(info["calibration"]),
                threshold=float(info["threshold"]),
                features_numeric=list(NUMERIC_FEATURES),
                features_categorical=list(CATEGORICAL_FEATURES),
                protocol_freeze_sha256=self._hist_sha,
                disclaimer=RESEARCH_DISCLAIMER,
            )
        assert self._syn_bundle is not None
        return ModelInfoResponse(
            inference_mode="synthetic_demo",
            model_name="Synthetic Demo Logistic Regression",
            model_version=self._syn_bundle.version,
            calibration="sigmoid",
            threshold=float(self._syn_bundle.threshold),
            features_numeric=list(NUMERIC_FEATURES),
            features_categorical=list(CATEGORICAL_FEATURES),
            protocol_freeze_sha256=None,
            disclaimer=SYNTHETIC_DISCLAIMER,
        )

    def _to_frame(self, payload: LoanFeatures | dict[str, Any]) -> pd.DataFrame:
        validated = payload if isinstance(payload, LoanFeatures) else LoanFeatures.model_validate(payload)
        row = validated.to_feature_dict()
        # Use object dtype for categoricals so None becomes np.nan cleanly.
        frame = pd.DataFrame([{k: (np.nan if v is None else v) for k, v in row.items()}])
        return frame[list(ALL_FEATURES)]

    def predict(self, payload: LoanFeatures | dict[str, Any]) -> PredictionResponse:
        frame = self._to_frame(payload)
        if self.is_historical and self._hist_bundle is not None and self._hist_frozen is not None:
            _ensure_src_on_path()
            from ml.data import model_frame  # noqa: WPS433
            from ml.models import calibrated  # noqa: WPS433

            decision = self._hist_frozen["decision"]
            preferred = decision["preferred"]
            x = model_frame(frame, self._hist_bundle.config)
            raw_prob = float(self._hist_bundle.raw_probabilities(x)[preferred][0])
            cal_prob = float(calibrated(np.array([raw_prob]), *self._hist_bundle.calibrators[preferred])[0])
            threshold = float(decision["models"][preferred]["threshold"])
            edges = list(decision["models"][preferred]["band_edges"])
            flagged = cal_prob >= threshold
            label = "Above 20% research flag threshold" if flagged else "Below 20% research flag threshold"
            return PredictionResponse(
                inference_mode="historical_research",
                model_name=f"Approved Frozen {preferred.title()} Regression",
                model_version="phase2-final",
                probability=round(cal_prob, 6),
                raw_probability=round(raw_prob, 6),
                threshold=threshold,
                flagged=flagged,
                classification_label=label,
                risk_band=_risk_band_label(cal_prob, edges),
                disclaimer=RESEARCH_DISCLAIMER,
            )

        assert self._syn_bundle is not None
        raw_arr, cal_arr = self._syn_bundle.predict_proba_pair(frame)
        raw_prob = float(raw_arr[0])
        cal_prob = float(cal_arr[0])
        threshold = float(self._syn_bundle.threshold)
        flagged = cal_prob >= threshold
        label = "Above 20% demo flag threshold" if flagged else "Below 20% demo flag threshold"
        return PredictionResponse(
            inference_mode="synthetic_demo",
            model_name="Synthetic Demo Logistic Regression",
            model_version=self._syn_bundle.version,
            probability=round(cal_prob, 6),
            raw_probability=round(raw_prob, 6),
            threshold=threshold,
            flagged=flagged,
            classification_label=label,
            risk_band=_risk_band_label(cal_prob, self._syn_bundle.band_edges),
            disclaimer=SYNTHETIC_DISCLAIMER,
        )

    def explain(self, payload: LoanFeatures | dict[str, Any]) -> ExplanationResponse:
        frame = self._to_frame(payload)
        pred = self.predict(payload)
        if self.is_historical and self._hist_bundle is not None and self._hist_frozen is not None:
            _ensure_src_on_path()
            from ml.data import model_frame  # noqa: WPS433

            x = model_frame(frame, self._hist_bundle.config)
            matrix = self._hist_bundle.preprocess.transform(x)
            dense = matrix.toarray()[0] if hasattr(matrix, "toarray") else np.asarray(matrix)[0]
            clf = self._hist_bundle.classifiers["logistic"]
            coef = clf.coef_[0]
            intercept = float(clf.intercept_[0])
            names = list(self._hist_bundle.preprocess.get_feature_names_out())
            grouped: dict[str, float] = {feat: 0.0 for feat in ALL_FEATURES}
            for idx, encoded_name in enumerate(names):
                grouped[_match_encoded_feature(encoded_name)] += float(dense[idx] * coef[idx])
            total = intercept + sum(grouped.values())
            return ExplanationResponse(
                inference_mode="historical_research",
                model_name=pred.model_name,
                model_version=pred.model_version,
                probability=pred.probability,
                threshold=pred.threshold,
                flagged=pred.flagged,
                base_log_odds=round(intercept, 6),
                total_log_odds=round(total, 6),
                method="Exact linear log-odds contributions (aggregated to source feature)",
                contributions=_format_contributions(grouped),
                disclaimer=RESEARCH_DISCLAIMER,
            )

        assert self._syn_bundle is not None
        intercept, total, grouped = self._syn_bundle.explain_one(frame)
        return ExplanationResponse(
            inference_mode="synthetic_demo",
            model_name=pred.model_name,
            model_version=pred.model_version,
            probability=pred.probability,
            threshold=pred.threshold,
            flagged=pred.flagged,
            base_log_odds=round(intercept, 6),
            total_log_odds=round(total, 6),
            method="Exact linear log-odds contributions on synthetic model (aggregated to source feature)",
            contributions=_format_contributions(grouped),
            disclaimer=SYNTHETIC_DISCLAIMER,
        )

    def what_if(
        self,
        base_payload: LoanFeatures | dict[str, Any],
        modified_payload: LoanFeatures | dict[str, Any],
    ) -> dict[str, Any]:
        """Compute prediction and feature-contribution deltas between two valid profiles."""
        base_exp = self.explain(base_payload)
        mod_exp = self.explain(modified_payload)
        pp_diff = (mod_exp.probability - base_exp.probability) * 100.0
        rel_diff = (
            ((mod_exp.probability - base_exp.probability) / base_exp.probability) * 100.0
            if base_exp.probability > 1e-9
            else None
        )
        base_map = {c.feature: c.contribution_log_odds for c in base_exp.contributions}
        mod_map = {c.feature: c.contribution_log_odds for c in mod_exp.contributions}
        deltas = []
        for feat in ALL_FEATURES:
            d = round(mod_map.get(feat, 0.0) - base_map.get(feat, 0.0), 6)
            if abs(d) > 1e-6:
                deltas.append(
                    {
                        "feature": feat,
                        "base_log_odds": base_map.get(feat, 0.0),
                        "modified_log_odds": mod_map.get(feat, 0.0),
                        "delta_log_odds": d,
                    }
                )
        deltas.sort(key=lambda item: abs(item["delta_log_odds"]), reverse=True)
        return {
            "inference_mode": base_exp.inference_mode,
            "base_probability": base_exp.probability,
            "modified_probability": mod_exp.probability,
            "percentage_point_diff": round(pp_diff, 4),
            "relative_percent_diff": round(rel_diff, 2) if rel_diff is not None else None,
            "base_flagged": base_exp.flagged,
            "modified_flagged": mod_exp.flagged,
            "threshold": base_exp.threshold,
            "contribution_deltas": deltas,
        }


def historical_available(run_dir: Path | None = None) -> bool:
    target = run_dir or DEFAULT_HISTORICAL_RUN
    return (target / "freeze.json").exists() and (target / "models.joblib").exists()
