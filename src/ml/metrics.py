"""Evaluation with identical denominators and reproducible paired intervals."""

import numpy as np
from sklearn.metrics import (average_precision_score, brier_score_loss, log_loss,
                             precision_recall_curve, roc_auc_score, roc_curve)


def ratio(numerator, denominator):
    return float(numerator / denominator) if denominator else 0.0


def confusion(y, p, threshold):
    flagged = p >= threshold
    positives = y == 1
    tp = int(np.count_nonzero(flagged & positives))
    fp = int(np.count_nonzero(flagged & ~positives))
    fn = int(positives.sum()) - tp
    tn = len(y) - tp - fp - fn
    return {
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn), "specificity": ratio(tn, tn + fp),
        "flagged_share": ratio(tp + fp, len(y)),
    }


def metrics(y, p, threshold):
    if np.unique(y).tolist() != [0, 1] or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Metrics require both classes and finite probabilities")
    fpr, tpr, _ = roc_curve(y, p)
    return {
        "n": len(y), "charged_off": int(y.sum()), "prevalence": float(y.mean()),
        "mean_prediction": float(p.mean()), "roc_auc": roc_auc_score(y, p),
        "ap": average_precision_score(y, p), "ks": float((tpr - fpr).max()),
        "brier": brier_score_loss(y, p), "log_loss": log_loss(y, p),
        **confusion(y, p, threshold),
    }


def threshold_table(y, p, funded_cents, thresholds):
    rows = []
    total_cents = int(funded_cents.sum())
    for threshold in thresholds:
        retained = p < threshold
        cents = int(funded_cents[retained].sum())
        rows.append({
            "threshold": float(threshold), **confusion(y, p, threshold),
            "loan_retention": float(retained.mean()), "funded_retention": ratio(cents, total_cents),
            "retained_funded_usd": f"{cents // 100}.{cents % 100:02d}",
        })
    return rows


def bands(y, p, edges, minimum):
    group = np.searchsorted(edges, p, side="left")
    rows = []
    for index in range(len(edges) + 1):
        mask = group == index
        count = int(mask.sum())
        if count >= minimum:
            rows.append({"band": index + 1, "n": count, "charged_off": int(y[mask].sum()),
                         "observed": float(y[mask].mean()), "predicted": float(p[mask].mean())})
    return rows


def curve_points(y, p):
    x, y_roc, _ = roc_curve(y, p)
    precision, recall, _ = precision_recall_curve(y, p)

    def compress(a, b):
        indices = np.linspace(0, len(a) - 1, min(250, len(a)), dtype=int)
        return np.column_stack((a[indices], b[indices])).tolist()

    return {"roc": compress(x, y_roc), "pr": compress(recall, precision)}


def bootstrap_scores(y, p, seed, replicates):
    """Stratified case bootstrap using score tie groups and integer multiplicities."""
    groups = np.unique(-p, return_inverse=True)[1]
    size = int(groups.max()) + 1
    positive = np.flatnonzero(y == 1)
    negative = np.flatnonzero(y == 0)
    loss = (p - y) ** 2
    rng = np.random.default_rng(seed)
    draws = np.empty((replicates, 3))
    for index in range(replicates):
        a = rng.choice(positive, len(positive))
        b = rng.choice(negative, len(negative))
        cases = np.bincount(groups[a], minlength=size)
        controls = np.bincount(groups[b], minlength=size)
        tpr = np.cumsum(cases) / len(a)
        fpr = np.cumsum(controls) / len(b)
        precision = np.divide(tpr * len(a), tpr * len(a) + fpr * len(b),
                              out=np.zeros_like(tpr), where=(tpr + fpr) > 0)
        draws[index] = (np.trapezoid(np.r_[0.0, tpr], np.r_[0.0, fpr]),
                        np.sum(cases / len(a) * precision),
                        (loss[a].sum() + loss[b].sum()) / len(y))
    return draws


def intervals(draws):
    endpoints = np.quantile(draws, [.025, .975], axis=0).T
    return {name: bounds.tolist() for name, bounds in zip(("roc_auc", "ap", "brier"), endpoints)}


def subgroup_table(population, y, p, threshold, config):
    fields = {
        "grade": population["grade"],
        "income_band": population["income_band"],
        "vintage_quarter": population["issue_date"].dt.to_period("Q").astype(str),
    }
    rows = []
    for dimension, series in fields.items():
        for group in sorted(series.dropna().unique()):
            mask = series.eq(group).fillna(False).to_numpy(dtype=bool)
            n = int(mask.sum())
            events = int(y[mask].sum())
            valid = n >= config["subgroup_min_size"] and min(events, n - events) >= config["subgroup_min_class"]
            row = {"dimension": dimension, "group": str(group), "n": n, "suppressed": not valid}
            if valid:
                result = metrics(y[mask], p[mask], threshold)
                row.update({k: result[k] for k in ("prevalence", "mean_prediction", "roc_auc", "ap", "brier",
                                                   "recall", "specificity", "fp", "fn")})
            rows.append(row)
    return rows
