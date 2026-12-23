"""Population Stability Index (PSI), drift diagnostics, and safe group metrics."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

EPS = 1e-6
MIN_GROUP_SIZE = 250
MIN_CLASS_COUNT = 20


def psi_band(value: float) -> str:
    if value < 0.10:
        return "Stable (< 0.10)"
    if value < 0.25:
        return "Moderate shift (0.10–0.25)"
    return "Significant shift (>= 0.25)"


def calculate_numeric_psi(
    reference: pd.Series | np.ndarray,
    comparison: pd.Series | np.ndarray,
    n_bins: int = 10,
    eps: float = EPS,
) -> dict[str, Any]:
    """Compute PSI for a numeric variable with missing-value bucket and zero-bin safety."""
    ref = pd.to_numeric(pd.Series(reference), errors="coerce")
    cmp_ = pd.to_numeric(pd.Series(comparison), errors="coerce")

    ref_valid = ref.dropna().to_numpy(dtype=float)
    cmp_valid = cmp_.dropna().to_numpy(dtype=float)
    n_ref = len(ref)
    n_cmp = len(cmp_)
    if n_ref == 0 or n_cmp == 0:
        raise ValueError("Reference and comparison series must be non-empty")

    rows: list[dict[str, Any]] = []
    if len(ref_valid) > 0:
        quantiles = np.linspace(0.0, 1.0, n_bins + 1)
        edges = np.unique(np.quantile(ref_valid, quantiles))
        if len(edges) >= 2:
            edges[0] = -np.inf
            edges[-1] = np.inf
            ref_counts, _ = np.histogram(ref_valid, bins=edges)
            cmp_counts, _ = np.histogram(cmp_valid, bins=edges)
            for i in range(len(edges) - 1):
                lo = "-inf" if np.isneginf(edges[i]) else f"{edges[i]:.4g}"
                hi = "inf" if np.isposinf(edges[i + 1]) else f"{edges[i + 1]:.4g}"
                rows.append(
                    {
                        "bin": f"({lo}, {hi}]",
                        "ref_count": int(ref_counts[i]),
                        "cmp_count": int(cmp_counts[i]),
                    }
                )
        else:
            rows.append(
                {
                    "bin": f"constant ({edges[0]:.4g})",
                    "ref_count": int(len(ref_valid)),
                    "cmp_count": int(len(cmp_valid)),
                }
            )

    ref_miss = int(ref.isna().sum())
    cmp_miss = int(cmp_.isna().sum())
    if ref_miss > 0 or cmp_miss > 0:
        rows.append({"bin": "Missing", "ref_count": ref_miss, "cmp_count": cmp_miss})

    total_psi = 0.0
    for row in rows:
        p_ref = row["ref_count"] / n_ref
        p_cmp = row["cmp_count"] / n_cmp
        p_ref_s = max(p_ref, eps)
        p_cmp_s = max(p_cmp, eps)
        contrib = (p_cmp_s - p_ref_s) * float(np.log(p_cmp_s / p_ref_s))
        row["ref_pct"] = round(p_ref * 100.0, 4)
        row["cmp_pct"] = round(p_cmp * 100.0, 4)
        row["psi_contribution"] = round(contrib, 6)
        total_psi += contrib

    return {
        "psi": round(float(total_psi), 6),
        "band": psi_band(float(total_psi)),
        "n_reference": n_ref,
        "n_comparison": n_cmp,
        "bins": rows,
    }


def calculate_categorical_psi(
    reference: pd.Series | np.ndarray,
    comparison: pd.Series | np.ndarray,
    eps: float = EPS,
) -> dict[str, Any]:
    """Compute PSI for a categorical variable including Missing and unseen categories."""
    ref = pd.Series(reference).astype("object").fillna("__MISSING__").astype(str)
    cmp_ = pd.Series(comparison).astype("object").fillna("__MISSING__").astype(str)
    n_ref = len(ref)
    n_cmp = len(cmp_)
    if n_ref == 0 or n_cmp == 0:
        raise ValueError("Reference and comparison series must be non-empty")

    ref_vc = ref.value_counts()
    cmp_vc = cmp_.value_counts()
    categories = sorted(set(ref_vc.index) | set(cmp_vc.index))

    rows: list[dict[str, Any]] = []
    total_psi = 0.0
    for cat in categories:
        rc = int(ref_vc.get(cat, 0))
        cc = int(cmp_vc.get(cat, 0))
        p_ref = rc / n_ref
        p_cmp = cc / n_cmp
        p_ref_s = max(p_ref, eps)
        p_cmp_s = max(p_cmp, eps)
        contrib = (p_cmp_s - p_ref_s) * float(np.log(p_cmp_s / p_ref_s))
        rows.append(
            {
                "bin": "Missing" if cat == "__MISSING__" else cat,
                "ref_count": rc,
                "cmp_count": cc,
                "ref_pct": round(p_ref * 100.0, 4),
                "cmp_pct": round(p_cmp * 100.0, 4),
                "psi_contribution": round(contrib, 6),
            }
        )
        total_psi += contrib

    return {
        "psi": round(float(total_psi), 6),
        "band": psi_band(float(total_psi)),
        "n_reference": n_ref,
        "n_comparison": n_cmp,
        "bins": rows,
    }


def group_error_summary(
    df: pd.DataFrame,
    group_col: str,
    y_true: np.ndarray | pd.Series,
    y_prob: np.ndarray | pd.Series,
    threshold: float = 0.20,
    min_size: int = MIN_GROUP_SIZE,
    min_class: int = MIN_CLASS_COUNT,
) -> pd.DataFrame:
    """Compute aggregate group metrics with strict small-group suppression."""
    work = pd.DataFrame(
        {
            "group": df[group_col].astype("object").fillna("Missing").astype(str).to_numpy(),
            "y": np.asarray(y_true, dtype=int),
            "p": np.asarray(y_prob, dtype=float),
        }
    )
    rows: list[dict[str, Any]] = []
    for grp, gdf in work.groupby("group", sort=True):
        n = len(gdf)
        pos = int(gdf["y"].sum())
        neg = n - pos
        if n < min_size or pos < min_class or neg < min_class:
            rows.append(
                {
                    group_col: grp,
                    "n": n,
                    "status": "suppressed_small_group",
                    "observed_rate": None,
                    "mean_predicted": None,
                    "roc_auc": None,
                    "ap": None,
                    "brier": None,
                    "fp": None,
                    "fn": None,
                    "fp_rate": None,
                    "fn_rate": None,
                }
            )
            continue
        preds = gdf["p"].to_numpy() >= threshold
        yv = gdf["y"].to_numpy()
        fp = int(np.sum(preds & (yv == 0)))
        fn = int(np.sum(~preds & (yv == 1)))
        rows.append(
            {
                group_col: grp,
                "n": n,
                "status": "reported",
                "observed_rate": round(float(yv.mean()), 4),
                "mean_predicted": round(float(gdf["p"].mean()), 4),
                "roc_auc": round(float(roc_auc_score(yv, gdf["p"])), 4),
                "ap": round(float(average_precision_score(yv, gdf["p"])), 4),
                "brier": round(float(brier_score_loss(yv, gdf["p"])), 5),
                "fp": fp,
                "fn": fn,
                "fp_rate": round(fp / neg, 4),
                "fn_rate": round(fn / pos, 4),
            }
        )
    return pd.DataFrame(rows)
