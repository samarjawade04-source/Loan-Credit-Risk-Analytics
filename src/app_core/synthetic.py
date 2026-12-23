"""Independently generated synthetic dataset and reproducible demo model.

Never reads historical LendingClub records or borrower-level files.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .schema import (
    ALL_FEATURES,
    ALLOWED_EMP_LENGTH,
    ALLOWED_GRADES,
    ALLOWED_HOME_OWNERSHIP,
    ALLOWED_PURPOSES,
    ALLOWED_VERIFICATION,
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
)

SYNTHETIC_SEED = 202604
SYNTHETIC_VERSION = "synthetic-demo-1.0.0"
SYNTHETIC_THRESHOLD = 0.20


def generate_synthetic_dataset(
    n_samples: int = 4500, seed: int = SYNTHETIC_SEED
) -> tuple[pd.DataFrame, np.ndarray, pd.Series]:
    """Generate an independent fictional loan dataset with synthetic outcomes.

    Returns (features_df, target_array, split_series) where split is 'dev' or 'eval'.
    """
    rng = np.random.default_rng(seed)

    grades = rng.choice(
        list(ALLOWED_GRADES),
        size=n_samples,
        p=[0.18, 0.28, 0.26, 0.15, 0.08, 0.04, 0.01],
    )
    emp_lengths = rng.choice(
        list(ALLOWED_EMP_LENGTH),
        size=n_samples,
        p=[0.07, 0.06, 0.08, 0.08, 0.07, 0.07, 0.06, 0.06, 0.05, 0.04, 0.31, 0.05],
    )
    home_ownership = rng.choice(
        list(ALLOWED_HOME_OWNERSHIP[:4]),
        size=n_samples,
        p=[0.48, 0.40, 0.11, 0.01],
    )
    verification = rng.choice(
        list(ALLOWED_VERIFICATION),
        size=n_samples,
        p=[0.32, 0.36, 0.32],
    )
    purposes = rng.choice(
        list(ALLOWED_PURPOSES[:10]),
        size=n_samples,
        p=[0.52, 0.22, 0.07, 0.06, 0.03, 0.03, 0.02, 0.02, 0.02, 0.01],
    )

    grade_idx = np.array([ALLOWED_GRADES.index(g) for g in grades], dtype=float)
    annual_inc = np.round(np.clip(rng.lognormal(mean=11.05, sigma=0.52, size=n_samples), 18000, 350000), 0)
    loan_amnt = np.round(np.clip(rng.normal(13500 + 1800 * grade_idx, 6200, size=n_samples), 1000, 35000), -2)
    dti = np.round(np.clip(rng.normal(16.0 + 1.8 * grade_idx, 7.2, size=n_samples), 0.5, 42.0), 2)
    fico = np.round(np.clip(rng.normal(725 - 14 * grade_idx, 28, size=n_samples), 610, 825), 0)
    delinq = rng.poisson(0.20 + 0.08 * grade_idx, size=n_samples).clip(0, 8).astype(float)
    inq = rng.poisson(0.65 + 0.22 * grade_idx, size=n_samples).clip(0, 6).astype(float)
    open_acc = np.round(np.clip(rng.normal(11.0, 4.2, size=n_samples), 2, 35), 0)
    total_acc = np.round(np.clip(open_acc + rng.integers(2, 24, size=n_samples), open_acc, 75), 0)
    pub_rec = rng.binomial(2, np.clip(0.06 + 0.03 * grade_idx, 0, 0.4), size=n_samples).astype(float)
    revol_bal = np.round(np.clip(rng.lognormal(mean=9.3, sigma=0.85, size=n_samples), 0, 120000), 0)
    revol_util = np.round(np.clip(rng.normal(46.0 + 5.5 * grade_idx, 22.0, size=n_samples), 0.0, 100.0), 1)

    # Inject a small fraction of missing values to exercise imputation paths.
    for arr, frac in ((dti, 0.015), (revol_util, 0.02), (annual_inc, 0.005)):
        miss = rng.random(n_samples) < frac
        arr[miss] = np.nan

    # Synthetic structural log-odds (purely fictional data-generating process).
    dti_clean = np.nan_to_num(dti, nan=18.0)
    inc_clean = np.nan_to_num(annual_inc, nan=65000.0)
    util_clean = np.nan_to_num(revol_util, nan=50.0)
    purpose_shift = np.where(purposes == "small_business", 0.55, np.where(purposes == "credit_card", -0.18, 0.0))
    home_shift = np.where(home_ownership == "RENT", 0.16, 0.0)

    # Mild covariate shift in eval split so PSI demonstrations show realistic contrast.
    split = np.where(np.arange(n_samples) < int(n_samples * 0.65), "dev", "eval")
    is_eval = split == "eval"
    dti_eval = np.where(is_eval & ~np.isnan(dti), np.clip(dti + 2.2, 0.5, 45.0), dti)
    loan_eval = np.where(is_eval, np.clip(loan_amnt + 1200.0, 1000.0, 38000.0), loan_amnt)

    eta = (
        -2.35
        + 0.34 * grade_idx
        + 0.035 * (dti_clean - 16.0)
        - 0.38 * np.log(inc_clean / 65000.0)
        - 0.007 * (fico - 695.0)
        + 0.12 * inq
        + 0.08 * delinq
        + 0.004 * (util_clean - 50.0)
        + 0.000018 * (loan_eval - 14000.0)
        + purpose_shift
        + home_shift
        + np.where(is_eval, 0.12, 0.0)
    )
    prob = expit(eta)
    target = (rng.random(n_samples) < prob).astype(np.int8)

    df = pd.DataFrame(
        {
            "loan_amnt": loan_eval,
            "annual_inc": annual_inc,
            "dti": dti_eval,
            "delinq_2yrs": delinq,
            "fico_range_low": fico,
            "inq_last_6mths": inq,
            "open_acc": open_acc,
            "pub_rec": pub_rec,
            "revol_bal": revol_bal,
            "revol_util": revol_util,
            "total_acc": total_acc,
            "grade": grades,
            "emp_length_clean": emp_lengths,
            "home_ownership": home_ownership,
            "verification_status": verification,
            "purpose": purposes,
        }
    )[list(ALL_FEATURES)]

    return df, target, pd.Series(split, name="split")


@dataclass
class SyntheticDemoBundle:
    """In-memory synthetic model bundle with exact additive log-odds explanations."""

    preprocess: ColumnTransformer
    classifier: LogisticRegression
    calibrator: LogisticRegression
    threshold: float
    version: str
    eval_metrics: dict[str, Any]
    reference_df: pd.DataFrame
    eval_df: pd.DataFrame
    eval_target: np.ndarray
    reference_scores: np.ndarray
    eval_scores: np.ndarray
    band_edges: list[float]

    def _transform_and_raw(self, frame: pd.DataFrame) -> tuple[Any, np.ndarray]:
        matrix = self.preprocess.transform(frame[list(ALL_FEATURES)])
        raw_prob = self.classifier.predict_proba(matrix)[:, 1]
        return matrix, raw_prob

    def predict_proba_pair(self, frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        _, raw_prob = self._transform_and_raw(frame)
        log_odds = logit(np.clip(raw_prob, 1e-6, 1 - 1e-6)).reshape(-1, 1)
        cal_prob = self.calibrator.predict_proba(log_odds)[:, 1]
        return raw_prob, cal_prob

    def explain_one(self, frame: pd.DataFrame) -> tuple[float, float, dict[str, float]]:
        matrix, _ = self._transform_and_raw(frame)
        dense = matrix.toarray()[0] if hasattr(matrix, "toarray") else np.asarray(matrix)[0]
        coef = self.classifier.coef_[0]
        intercept = float(self.classifier.intercept_[0])
        names = list(self.preprocess.get_feature_names_out())
        grouped: dict[str, float] = {feat: 0.0 for feat in ALL_FEATURES}
        for idx, encoded_name in enumerate(names):
            contrib = float(dense[idx] * coef[idx])
            matched = _match_source_feature(encoded_name)
            grouped[matched] += contrib
        total = intercept + sum(grouped.values())
        return intercept, total, grouped


def _match_source_feature(encoded_name: str) -> str:
    if encoded_name.startswith("numeric__"):
        return encoded_name.removeprefix("numeric__")
    if encoded_name.startswith("categorical__"):
        rest = encoded_name.removeprefix("categorical__")
        for feat in sorted(CATEGORICAL_FEATURES, key=len, reverse=True):
            if rest.startswith(f"{feat}_"):
                return feat
    return encoded_name


def build_synthetic_bundle(seed: int = SYNTHETIC_SEED) -> SyntheticDemoBundle:
    """Train a reproducible synthetic logistic model strictly on fictional data."""
    df, target, split = generate_synthetic_dataset(seed=seed)
    dev_mask = (split == "dev").to_numpy()
    eval_mask = (split == "eval").to_numpy()

    x_dev = df.loc[dev_mask].reset_index(drop=True)
    y_dev = target[dev_mask]
    x_eval = df.loc[eval_mask].reset_index(drop=True)
    y_eval = target[eval_mask]

    # Split dev into train and calibration subsets.
    cal_cut = int(len(x_dev) * 0.8)
    x_train, y_train = x_dev.iloc[:cal_cut], y_dev[:cal_cut]
    x_cal, y_cal = x_dev.iloc[cal_cut:], y_dev[cal_cut:]

    numeric_pipe = make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True),
        StandardScaler(),
    )
    categorical_pipe = make_pipeline(
        SimpleImputer(strategy="constant", fill_value="__MISSING__", keep_empty_features=True),
        OneHotEncoder(handle_unknown="ignore", min_frequency=20),
    )
    preprocess = ColumnTransformer(
        [
            ("numeric", numeric_pipe, list(NUMERIC_FEATURES)),
            ("categorical", categorical_pipe, list(CATEGORICAL_FEATURES)),
        ],
        sparse_threshold=1.0,
    )
    x_train_m = preprocess.fit_transform(x_train)
    clf = LogisticRegression(C=0.3, max_iter=600, random_state=seed)
    clf.fit(x_train_m, y_train)

    cal_raw = clf.predict_proba(preprocess.transform(x_cal))[:, 1]
    cal_logit = logit(np.clip(cal_raw, 1e-6, 1 - 1e-6)).reshape(-1, 1)
    calibrator = LogisticRegression(C=100.0, max_iter=500, random_state=seed)
    calibrator.fit(cal_logit, y_cal)

    dev_raw = clf.predict_proba(preprocess.transform(x_dev))[:, 1]
    dev_scores = calibrator.predict_proba(logit(np.clip(dev_raw, 1e-6, 1 - 1e-6)).reshape(-1, 1))[:, 1]

    eval_raw = clf.predict_proba(preprocess.transform(x_eval))[:, 1]
    eval_scores = calibrator.predict_proba(logit(np.clip(eval_raw, 1e-6, 1 - 1e-6)).reshape(-1, 1))[:, 1]

    edges = np.unique(np.quantile(dev_scores, np.arange(1, 10) / 10)).tolist()

    eval_pred = eval_scores >= SYNTHETIC_THRESHOLD
    tp = int(np.sum(eval_pred & (y_eval == 1)))
    fp = int(np.sum(eval_pred & (y_eval == 0)))
    fn = int(np.sum(~eval_pred & (y_eval == 1)))
    tn = int(np.sum(~eval_pred & (y_eval == 0)))
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    specificity = tn / (tn + fp) if (tn + fp) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    eval_metrics = {
        "n": int(len(y_eval)),
        "charged_off": int(y_eval.sum()),
        "prevalence": float(y_eval.mean()),
        "roc_auc": float(roc_auc_score(y_eval, eval_scores)),
        "ap": float(average_precision_score(y_eval, eval_scores)),
        "brier": float(brier_score_loss(y_eval, eval_scores)),
        "mean_prediction": float(eval_scores.mean()),
        "threshold": SYNTHETIC_THRESHOLD,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": float(precision),
        "recall": float(recall),
        "specificity": float(specificity),
        "f1": float(f1),
        "flagged_share": float(eval_pred.mean()),
    }

    return SyntheticDemoBundle(
        preprocess=preprocess,
        classifier=clf,
        calibrator=calibrator,
        threshold=SYNTHETIC_THRESHOLD,
        version=SYNTHETIC_VERSION,
        eval_metrics=eval_metrics,
        reference_df=x_dev,
        eval_df=x_eval,
        eval_target=y_eval,
        reference_scores=dev_scores,
        eval_scores=eval_scores,
        band_edges=edges,
    )
