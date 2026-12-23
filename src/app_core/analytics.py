"""Load approved aggregate portfolio and Phase 2 model evaluation outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SQL_RESULTS = ROOT / "docs/sql_results"
ML_SUMMARY_PATH = ROOT / "docs/ml_results/summary.json"
PHASE5_RESULTS = ROOT / "docs/phase5_results"
PHASE6_RESULTS = ROOT / "docs/phase6_results"

CANONICAL_SELECTION_RATIONALE = (
    "Logistic Regression was selected on the Oct–Dec 2014 validation slice under the predeclared "
    "complexity hurdle. LightGBM improved validation AP by 0.00109 (0.24850 vs. 0.24740), below "
    "the frozen 0.005 minimum AP uplift required to justify a more complex model."
)


def load_portfolio_kpis() -> dict[str, Any]:
    df = pd.read_csv(SQL_RESULTS / "q01_portfolio_kpis.csv")
    return df.iloc[0].to_dict()


def load_status_breakdown() -> pd.DataFrame:
    return pd.read_csv(SQL_RESULTS / "q01_status_breakdown.csv")


def load_grade_loss_pareto() -> pd.DataFrame:
    return pd.read_csv(SQL_RESULTS / "q14_loss_concentration_pareto.csv")


def load_risk_vs_rate() -> pd.DataFrame:
    return pd.read_csv(SQL_RESULTS / "q16_risk_vs_interest_rate.csv")


def load_income_risk() -> pd.DataFrame:
    return pd.read_csv(SQL_RESULTS / "q03_risk_by_income_band.csv")


def load_dti_risk() -> pd.DataFrame:
    return pd.read_csv(SQL_RESULTS / "q04_risk_by_dti_band.csv")


def load_yoy_growth() -> pd.DataFrame:
    return pd.read_csv(SQL_RESULTS / "q12_yoy_origination_growth.csv")


def load_vintage_performance() -> pd.DataFrame:
    return pd.read_csv(SQL_RESULTS / "q13_comparable_vintage_performance.csv")


def load_ml_summary() -> dict[str, Any]:
    return json.loads(ML_SUMMARY_PATH.read_text(encoding="utf-8"))


def build_model_comparison_table(summary: dict[str, Any] | None = None) -> pd.DataFrame:
    """Reconcile headline 2015 retrospective metrics directly from docs/ml_results/summary.json."""
    data = summary if summary is not None else load_ml_summary()
    label_map = {
        "prevalence": "Training prevalence",
        "grade": "Grade only",
        "logistic": "Logistic Regression",
        "lightgbm": "LightGBM",
    }
    rows = []
    for key in ("prevalence", "grade", "logistic", "lightgbm"):
        m = data["models"][key]["metrics"]
        sel = data["models"][key]["selected_threshold"]
        rows.append(
            {
                "key": key,
                "Model": label_map[key],
                "ROC-AUC": round(float(m["roc_auc"]), 4),
                "Average Precision": round(float(m["ap"]), 4),
                "Brier Score": round(float(m["brier"]), 5),
                "Log Loss": round(float(m["log_loss"]), 4),
                "KS": round(float(m["ks"]), 4),
                "Mean Predicted": round(float(m["mean_prediction"]), 4),
                "Observed Rate": round(float(m["prevalence"]), 4),
                "Threshold": float(sel["threshold"]),
                "Precision": round(float(sel["precision"]), 4),
                "Recall": round(float(sel["recall"]), 4),
                "Specificity": round(float(sel["specificity"]), 4),
                "F1": round(float(sel["f1"]), 4),
                "Loan Retention": round(float(sel["loan_retention"]), 4),
                "Funded Retention": round(float(sel["funded_retention"]), 4),
                "TP": int(sel["tp"]),
                "FP": int(sel["fp"]),
                "FN": int(sel["fn"]),
                "TN": int(sel["tn"]),
            }
        )
    return pd.DataFrame(rows)


def load_policy_comparison() -> pd.DataFrame:
    return pd.read_csv(PHASE6_RESULTS / "q20_development_holdout_comparison.csv")


def load_development_associations() -> pd.DataFrame:
    return pd.read_csv(PHASE5_RESULTS / "development_associations.csv")
