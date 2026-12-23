"""Bounded TreeSHAP on development data and individual fictional examples."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.special import expit

from .data import features, model_frame


def transformed_fields(bundle):
    encoded = bundle.preprocess.get_feature_names_out().tolist()
    all_features = features(bundle.config)
    origin = []
    for column in encoded:
        name = column.split("__", 1)[1]
        origin.append(next(feature for feature in all_features
                           if name == feature or name.startswith(feature + "_")))
    return encoded, origin


def contributions(bundle, x, origin):
    booster = bundle.classifiers["lightgbm"].booster_
    matrix = bundle.preprocess.transform(x)
    values = booster.predict(matrix, pred_contrib=True, num_threads=bundle.config["threads"])
    if sparse.issparse(values):
        values = values.toarray()
    if not np.allclose(values.sum(axis=1), booster.predict(matrix, raw_score=True,
                                                          num_threads=bundle.config["threads"]), atol=1e-8):
        raise ValueError("TreeSHAP contributions do not sum to the raw score")
    summed = np.column_stack([values[:, :-1][:, np.array(origin) == name].sum(axis=1)
                              for name in features(bundle.config)])
    return summed, values[:, -1]


def fictional(config, count=72):
    rng = np.random.default_rng(config["seed"] + 100)
    x = pd.DataFrame({
        "loan_amnt": rng.integers(20, 110, count) * 250, "annual_inc": rng.integers(25, 125, count) * 1000,
        "dti": rng.uniform(7, 35, count), "delinq_2yrs": rng.integers(0, 3, count),
        "fico_range_low": rng.integers(650, 770, count), "inq_last_6mths": rng.integers(0, 5, count),
        "open_acc": rng.integers(4, 18, count), "pub_rec": rng.integers(0, 2, count),
        "revol_bal": rng.integers(400, 18_000, count), "revol_util": rng.uniform(9, 91, count),
        "total_acc": rng.integers(19, 39, count), "grade": rng.choice(list("ABCDEFG"), count),
        "emp_length_clean": rng.choice(["1 year", "3 years", "10+ years"], count),
        "home_ownership": rng.choice(["RENT", "MORTGAGE"], count),
        "verification_status": rng.choice(["Verified", "Not Verified"], count),
        "purpose": rng.choice(["debt_consolidation", "credit_card", "home_improvement"], count),
    })
    return x[features(config)]


def explain(bundle, decision, population, directory):
    config = bundle.config
    names = features(config)
    encoded, origin = transformed_fields(bundle)
    training = population[population["issue_date"] < config["train"][1]]
    sample = training.sample(n=min(config["shap_sample"], len(training)), random_state=config["seed"])
    x = model_frame(sample[names], config)
    shap, _ = contributions(bundle, x, origin)
    gbm = bundle.classifiers["lightgbm"].booster_
    gain = gbm.feature_importance(importance_type="gain")
    split = gbm.feature_importance(importance_type="split")
    order = np.argsort(np.abs(shap).mean(axis=0))[::-1]
    overview = [
        {"feature": names[i], "mean_absolute_shap": float(np.abs(shap[:, i]).mean()),
         "mean_signed_shap": float(shap[:, i].mean()),
         "gain": float(gain[np.array(origin) == names[i]].sum()),
         "splits": int(split[np.array(origin) == names[i]].sum())}
        for i in order
    ]
    coefficients = bundle.classifiers["logistic"].coef_[0]
    contrasts = []
    for name in names:
        indices = [i for i, feature in enumerate(origin) if feature == name]
        reference = indices[0] if name in config["categorical"] else None
        for i in indices:
            effect = coefficients[i] - (0 if reference is None else coefficients[reference])
            contrasts.append({"feature": name, "encoded": encoded[i],
                              "reference": None if reference is None else encoded[reference],
                              "coefficient": float(coefficients[i]), "contrast_log_odds": float(effect),
                              "odds_ratio": float(np.exp(effect))})
    fiction = model_frame(fictional(config), config)
    contributions_fiction, base = contributions(bundle, fiction, origin)
    scores = bundle.predict(fiction, decision, "lightgbm")
    cases = [{"example": f"Fictional {i + 1}", "input": fiction.iloc[i].to_dict(),
              "expected_raw_log_odds": float(base[i]),
              "raw_probability": float(expit(base[i] + contributions_fiction[i].sum())),
              "calibrated_probability": float(scores.iloc[i]["probability"]),
              "flagged": bool(scores.iloc[i]["flagged"]),
              "contributions": dict(zip(names, contributions_fiction[i].tolist()))} for i in range(3)]
    dependence = {}
    for name in ("grade", "dti", "revol_util"):
        values = x[name]
        labels = values if name == "grade" else pd.cut(values, [0, 10, 20, 30, 40, 60, 100, np.inf],
                                                       include_lowest=True)
        series = pd.DataFrame({"band": labels, "value": shap[:, names.index(name)]})
        rows = series.groupby("band", observed=True)["value"].agg(["count", "mean"])
        dependence[name] = [{"band": str(label), "n": int(row["count"]), "mean_shap": float(row["mean"])}
                            for label, row in rows.iterrows() if row["count"] >= 30]
    plot_summary(overview, contributions_fiction, order, names, dependence, directory)
    return {"development_shap_n": len(sample), "importance": overview, "logistic_odds_ratios": contrasts,
            "fictional_examples": cases, "aggregate_dependence": dependence}


def plot_summary(overview, fictional_values, order, names, dependence, directory):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    top = list(reversed(overview[:8]))
    axes[0].barh([r["feature"] for r in top], [r["mean_absolute_shap"] for r in top], color="#2366a5")
    axes[0].set(xlabel="Mean absolute SHAP · raw log odds", title="Development sample · aggregate importance")
    for rank, index in enumerate(order[:8][::-1]):
        jitter = np.sin(np.arange(len(fictional_values)) * 2.4) * .15
        axes[1].scatter(fictional_values[:, index], rank + jitter, s=12, color="#087d69", alpha=.55)
    axes[1].axvline(0, color="#8090a2", ls="--")
    axes[1].set(yticks=range(8), yticklabels=[names[i] for i in order[:8][::-1]],
                xlabel="SHAP contribution · raw log odds", title="Fictional example score contributions")
    fig.savefig(directory / "shap_summary.png", dpi=170)
    plt.close(fig)
    fig, axes = plt.subplots(1, len(dependence), figsize=(11, 3.8), layout="constrained")
    for axis, (name, rows) in zip(axes, dependence.items()):
        axis.axhline(0, color="#8090a2", ls="--")
        labels = [r["band"] for r in rows]
        axis.plot(labels, [r["mean_shap"] for r in rows], "o-", color="#2366a5")
        axis.tick_params(axis="x", rotation=40, labelsize=8)
        axis.set(title=name, ylabel="Mean SHAP · raw log odds")
    fig.suptitle("Development sample associations · groups with at least 30 records")
    fig.savefig(directory / "shap_dependence.png", dpi=170)
    plt.close(fig)
