"""Train-only transformations, validation protocol and stable score interface."""

from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

from .data import features, model_frame, windows
from .metrics import metrics, threshold_table

MODEL_NAMES = ("prevalence", "grade", "logistic", "lightgbm")


def preprocessor(config):
    numeric = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                            StandardScaler())
    categorical = make_pipeline(
        SimpleImputer(strategy="constant", fill_value="__MISSING__", keep_empty_features=True),
        OneHotEncoder(handle_unknown="ignore", min_frequency=25),
    )
    return ColumnTransformer(
        [("numeric", numeric, config["numeric"]), ("categorical", categorical, config["categorical"])],
        sparse_threshold=1.0,
    )


def log_odds(probabilities):
    return logit(np.clip(probabilities, 1e-6, 1 - 1e-6)).reshape(-1, 1)


def calibrated(probabilities, method, estimator):
    if method == "sigmoid":
        return estimator.predict_proba(log_odds(probabilities))[:, 1]
    if method == "isotonic":
        return estimator.predict(probabilities)
    return probabilities


@dataclass
class ModelBundle:
    config: dict
    preprocess: ColumnTransformer
    classifiers: dict
    prevalence: float
    grade_rates: dict
    calibrators: dict

    def raw_probabilities(self, x, matrix=None):
        if matrix is None:
            matrix = self.preprocess.transform(x)
        # Both estimators receive the exact trained column order.
        lightgbm = self.classifiers["lightgbm"].booster_.predict(matrix, num_threads=self.config["threads"])
        return {
            "prevalence": np.full(len(x), self.prevalence),
            "grade": x["grade"].map(self.grade_rates).fillna(self.prevalence).to_numpy(),
            "logistic": self.classifiers["logistic"].predict_proba(matrix)[:, 1],
            "lightgbm": lightgbm,
        }

    def predict(self, frame, decision, model=None):
        """Validate origination input and return probabilities and frozen flags."""
        if model is None:
            model = decision["preferred"]
        if model not in MODEL_NAMES:
            raise ValueError("Unknown scoring model")
        x = model_frame(frame, self.config)
        raw = self.raw_probabilities(x)[model]
        probability = calibrated(raw, *self.calibrators[model])
        threshold = decision["models"][model]["threshold"]
        return pd.DataFrame({"probability": probability, "flagged": probability >= threshold},
                            index=frame.index)


def quality(group, x):
    return {
        "n": len(group), "charged_off": int(group["target"].sum()),
        "start": group["issue_date"].min().strftime("%Y-%m"),
        "end": group["issue_date"].max().strftime("%Y-%m"),
        "missing": {name: int(count) for name, count in x.isna().sum().items()},
    }


def fit_candidates(config, train, train_y, tune, tune_y):
    records = {}
    fitted = {}
    with threadpool_limits(limits=config["threads"]):
        for name in ("logistic", "lightgbm"):
            records[name] = []
            best = (-np.inf, -np.inf)
            for params in config[f"{name}_grid"]:
                if name == "logistic":
                    model = LogisticRegression(max_iter=800, random_state=config["seed"], **params)
                    model.fit(train, train_y)
                    scores = model.predict_proba(tune)[:, 1]
                    iterations = int(model.n_iter_[0])
                    if iterations >= model.max_iter:
                        raise ValueError("Logistic optimization did not converge")
                else:
                    model = lgb.LGBMClassifier(
                        n_estimators=config["max_iterations"], learning_rate=.05, objective="binary",
                        random_state=config["seed"], n_jobs=config["threads"], deterministic=True,
                        force_col_wise=True, verbosity=-1, **params,
                    )
                    model.fit(train, train_y, eval_X=tune, eval_y=tune_y, eval_metric="binary_logloss",
                              callbacks=[lgb.early_stopping(config["early_stopping_rounds"], verbose=False)])
                    scores = model.booster_.predict(tune, num_threads=config["threads"])
                    iterations = int(model.best_iteration_)
                ap = average_precision_score(tune_y, scores)
                brier = brier_score_loss(tune_y, scores)
                record = {"parameters": params, "iterations": iterations, "ap": ap, "brier": brier}
                records[name].append(record)
                if (ap, -brier) > best:
                    best = (ap, -brier)
                    fitted[name] = model
            records[name] = {"candidates": records[name], "selected": max(
                records[name], key=lambda item: (item["ap"], -item["brier"])
            )}
    return fitted, records


def calibration_choice(cal_y, cal_p, select_y, select_p):
    candidates = [
        ("identity", None),
        ("sigmoid", LogisticRegression(C=100, max_iter=500).fit(log_odds(cal_p), cal_y)),
        ("isotonic", IsotonicRegression(out_of_bounds="clip").fit(cal_p, cal_y)),
    ]
    scores = {method: brier_score_loss(select_y, calibrated(select_p, method, estimator))
              for method, estimator in candidates}
    # Prefer the simpler mapping within 0.0001 Brier on the disjoint selection slice.
    best = min(scores.values())
    choice = next(candidate for candidate in candidates if scores[candidate[0]] <= best + .0001)
    return choice, scores


def choose_threshold(rows, recall_floor):
    feasible = [row for row in rows if row["recall"] >= recall_floor]
    pool = feasible or rows
    if feasible:
        return max(pool, key=lambda row: (row["precision"], row["specificity"], row["threshold"]))
    return max(pool, key=lambda row: (row["recall"], row["precision"], row["threshold"]))


def train_models(population, config):
    parts = windows(population, config, ("train", "tune", "calibrate", "select"))
    frames = {key: model_frame(part[features(config)], config) for key, part in parts.items()}
    targets = {key: part["target"].to_numpy() for key, part in parts.items()}
    transform = preprocessor(config).fit(frames["train"])
    train = transform.transform(frames["train"])
    tune = transform.transform(frames["tune"])
    models, grid = fit_candidates(config, train, targets["train"], tune, targets["tune"])
    grade_rates = parts["train"].groupby("grade", observed=True)["target"].mean().to_dict()
    bundle = ModelBundle(config, transform, models, float(targets["train"].mean()), grade_rates, {})
    cal_raw = bundle.raw_probabilities(frames["calibrate"])
    select_raw = bundle.raw_probabilities(frames["select"])
    decision = {"models": {}}
    validation = {}
    for name in MODEL_NAMES:
        if name in ("logistic", "lightgbm"):
            choice, scores = calibration_choice(targets["calibrate"], cal_raw[name],
                                                targets["select"], select_raw[name])
        else:
            choice, scores = ("identity", None), {}
        bundle.calibrators[name] = choice
        probabilities = calibrated(select_raw[name], *choice)
        select = parts["select"]
        rows = threshold_table(targets["select"], probabilities, select["funded_cents"].to_numpy(),
                               config["thresholds"])
        chosen = choose_threshold(rows, config["selection_recall_floor"])
        edges = np.unique(np.quantile(probabilities, np.arange(1, 10) / 10))
        # Equality belongs to the lower band, so a constant score stays in one band.
        decision["models"][name] = {
            "calibration": choice[0], "threshold": chosen["threshold"], "band_edges": edges.tolist()
        }
        validation[name] = {
            "calibrator_brier": scores, "uncalibrated": metrics(targets["select"], select_raw[name], chosen["threshold"]),
            "selected": metrics(targets["select"], probabilities, chosen["threshold"]),
            "thresholds": rows, "selected_threshold": chosen,
        }
    lg, lr = (validation[name]["selected"] for name in ("lightgbm", "logistic"))
    decision["preferred"] = ("lightgbm" if lg["ap"] - lr["ap"] >= config["lightgbm_min_ap_uplift"]
                             and lg["brier"] - lr["brier"] <= config["lightgbm_max_brier_degradation"]
                             else "logistic")
    return bundle, decision, {
        "quality": {name: quality(part, frames[name]) for name, part in parts.items()},
        "search": grid, "validation": validation,
    }
