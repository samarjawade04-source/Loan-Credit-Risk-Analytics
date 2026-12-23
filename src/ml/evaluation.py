"""Produce aggregate-only evaluation evidence for a previously frozen run."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import PercentFormatter

from .data import features, model_frame
from .metrics import bands, bootstrap_scores, curve_points, intervals, metrics, subgroup_table, threshold_table
from .models import calibrated, quality

COLORS = {"prevalence": "#7c8695", "grade": "#9467a4", "logistic": "#2366a5", "lightgbm": "#087d69"}
LABELS = {"prevalence": "Training prevalence", "grade": "Grade only", "logistic": "Logistic", "lightgbm": "LightGBM"}


def evaluate(bundle, decision, population):
    config = bundle.config
    x = model_frame(population[features(config)], config)
    y = population["target"].to_numpy()
    funded = population["funded_cents"].to_numpy()
    raw = bundle.raw_probabilities(x)
    result = {"quality": quality(population, x), "models": {}, "preferred": decision["preferred"]}
    bootstrap = {}
    for name, probabilities in raw.items():
        chosen = decision["models"][name]
        threshold = chosen["threshold"]
        p = calibrated(probabilities, *bundle.calibrators[name])
        definition = metrics(y, p, threshold)
        bootstrap[name] = bootstrap_scores(y, p, config["seed"] + 10, config["bootstrap_replicates"])
        threshold_rows = sorted(set([*config["thresholds"], threshold]))
        sept = population["is_sept_buffer_eligible"].to_numpy(dtype=bool)
        result["models"][name] = {
            "metrics": definition,
            "raw_metrics": metrics(y, probabilities, threshold),
            "confidence_intervals": intervals(bootstrap[name]),
            "calibration": chosen["calibration"], "threshold": threshold,
            "thresholds": threshold_table(y, p, funded, threshold_rows),
            "risk_bands": bands(y, p, chosen["band_edges"], config["subgroup_min_size"]),
            "calibration_bands": bands(y, p, np.arange(1, 11) / 20, config["subgroup_min_size"]),
            "curves": curve_points(y, p),
            "september_sensitivity": metrics(y[sept], p[sept], threshold),
        }
        if name in ("logistic", "lightgbm"):
            result["models"][name]["subgroups"] = subgroup_table(population, y, p, threshold, config)
    result["paired_lightgbm_minus_logistic_ci"] = intervals(bootstrap["lightgbm"] - bootstrap["logistic"])
    return result


def make_charts(result, directory):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), layout="constrained")
    for key, axis, xlabel, ylabel in [
        ("roc", axes[0], "False positive rate", "True positive rate"),
        ("pr", axes[1], "Recall", "Precision"),
    ]:
        for name, record in result["models"].items():
            points = np.asarray(record["curves"][key])
            score = record["metrics"]["roc_auc" if key == "roc" else "ap"]
            axis.plot(*points.T, color=COLORS[name], label=f"{LABELS[name]} · {score:.3f}", lw=2)
        axis.set(xlabel=xlabel, ylabel=ylabel, xlim=(0, 1), ylim=(0, 1))
        axis.legend(loc="lower right" if key == "roc" else "upper right", frameon=False)
        axis.grid(alpha=.18)
    fig.suptitle("2015 retrospective discrimination · eligible 36-month loans")
    fig.savefig(directory / "discrimination.png", dpi=170)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.3), layout="constrained")
    axis = axes[0]
    axis.plot([0, .55], [0, .55], "--", color="#9da6b2", label="Perfect calibration")
    for name, record in result["models"].items():
        rows = record["calibration_bands"]
        axis.plot([r["predicted"] for r in rows], [r["observed"] for r in rows], "o-",
                  color=COLORS[name], label=LABELS[name])
    axis.set(xlabel="Mean predicted share", ylabel="Observed charge-off share")
    axis.legend(frameon=False, fontsize=8)
    axis.xaxis.set_major_formatter(PercentFormatter(1))
    axis.yaxis.set_major_formatter(PercentFormatter(1))
    axis = axes[1]
    preferred = result["preferred"]
    rows = result["models"][preferred]["risk_bands"]
    bins = np.arange(len(rows))
    axis.bar(bins - .18, [r["predicted"] for r in rows], width=.36, color="#7ca6cc", label="Predicted")
    axis.bar(bins + .18, [r["observed"] for r in rows], width=.36, color="#175985", label="Observed")
    axis.set(xticks=bins, xticklabels=[r["band"] for r in rows],
             xlabel="Frozen validation score band", ylabel="Charge-off share", title=LABELS[preferred])
    axis.yaxis.set_major_formatter(PercentFormatter(1))
    axis.legend(frameon=False, fontsize=8)
    fig.suptitle("2015 retrospective calibration and score bands")
    fig.savefig(directory / "calibration.png", dpi=170)
    plt.close(fig)
