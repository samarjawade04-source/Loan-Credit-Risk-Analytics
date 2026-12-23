"""Data-free tests for Advanced Edition Phase 2."""

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ml.artifacts import load_frozen, seal
from ml.data import eligible, features, load_population, model_frame, read_config, windows
from ml.explain import contributions, fictional, transformed_fields
from ml.metrics import bootstrap_scores, metrics, threshold_table
from ml.models import calibrated, calibration_choice, choose_threshold, preprocessor, train_models


@pytest.fixture
def population():
    config = read_config()
    random = np.random.default_rng(90263)
    n = 600
    frame = fictional(config, n)
    dates = pd.to_datetime(np.repeat(["2012-05-01", "2014-03-01", "2014-08-01", "2014-11-01", "2015-05-01"], n // 5))
    grade = frame["grade"].map(ord)
    probability = .04 + (grade - ord("A")) * .055 + frame["dti"] * .003
    outcome = random.random(n) < probability
    frame = frame.assign(
        loan_id=np.arange(n), issue_date=dates, term_months=36, is_mature_cohort=True,
        is_legacy_policy=False, is_resolved=True, is_charged_off=outcome,
        is_sept_buffer_eligible=True, loan_status_raw=np.where(outcome, "Charged Off", "Fully Paid"),
        funded_amnt=frame["loan_amnt"], income_band="sample",
        cohort_split=np.where(dates.year == 2015, "holdout", "dev"), funded_cents=frame["loan_amnt"] * 100,
    )
    return frame


def test_target_duplicates_and_exclusions(population):
    config = read_config()
    data = population.copy()
    data.loc[0, ["loan_status_raw", "is_resolved"]] = ["Default", False]
    data.loc[1, "is_legacy_policy"] = True
    data.loc[2, "term_months"] = 60
    data.loc[3, ["loan_status_raw", "is_resolved"]] = ["Current", False]
    source = eligible(data, config, *config["train"], "dev")
    assert len(source) == 116
    assert source["target"].tolist() == source["is_charged_off"].astype(int).tolist()
    with pytest.raises(ValueError, match="duplicate"):
        eligible(pd.concat([data, data.iloc[[5]]]), config, *config["train"], "dev")
    data.loc[4, "is_charged_off"] = not data.loc[4, "is_charged_off"]
    with pytest.raises(ValueError, match="flag disagree"):
        eligible(data, config, *config["train"], "dev")


def test_projection_and_temporal_partition(tmp_path, population):
    config = read_config()
    data = population.assign(issue_date=population["issue_date"].dt.date)
    path = tmp_path / "invented.parquet"
    pq.write_table(pa.Table.from_pandas(data), path)
    dev = load_population(path, config)
    final = load_population(path, config, evaluation=True)
    assert set(dev["issue_date"].dt.year) == {2012, 2014}
    assert set(final["issue_date"].dt.year) == {2015}
    assert set(dev["loan_id"]).isdisjoint(final["loan_id"])
    assert all(len(group) == 120 for group in windows(dev, config, ("train", "tune", "calibrate", "select")).values())
    with pytest.raises(ValueError, match="incomplete"):
        windows(pd.concat([dev, final]), config, ("train", "tune", "calibrate", "select"))


def test_train_only_transform_and_strict_schema():
    config = read_config()
    frame = fictional(config, 60)
    train = frame.assign(annual_inc=50_000, home_ownership="RENT")
    future = frame.assign(annual_inc=9_000_000, home_ownership="FICTIONAL_UNKNOWN")
    future.loc[0, "annual_inc"] = np.nan
    future.loc[1, "dti"] = 999
    prep = preprocessor(config).fit(model_frame(train, config))
    serialized_before = prep.get_feature_names_out().tolist()
    result = prep.transform(model_frame(future, config))
    assert result.shape[0] == len(future)
    assert serialized_before == prep.get_feature_names_out().tolist()
    numeric = prep.named_transformers_["numeric"].named_steps["simpleimputer"]
    assert numeric.statistics_[config["numeric"].index("annual_inc")] == 50_000
    assert all("FICTIONAL_UNKNOWN" not in column for column in serialized_before)
    assert np.isnan(model_frame(future, config)["dti"].iloc[1])
    for name in ("loan_id", "total_pymnt", "province"):
        with pytest.raises(ValueError):
            features({**config, "numeric": [*config["numeric"], name]})
        with pytest.raises(ValueError):
            model_frame(future.assign(**{name: 1}), config)
    with pytest.raises(ValueError, match="Expected numeric"):
        model_frame(future.assign(dti="12"), config)


def test_metrics_and_thresholds():
    y = np.array([0, 0, 1, 1])
    p = np.array([.1, .5, .5, .9])
    report = metrics(y, p, .5)
    assert report["roc_auc"] == roc_auc_score(y, p) == .875
    assert report["ap"] == average_precision_score(y, p)
    assert report["brier"] == brier_score_loss(y, p)
    assert (report["tp"], report["fp"], report["tn"], report["fn"]) == (2, 1, 1, 0)
    rows = threshold_table(y, p, np.array([10_001, 20_002, 30_003, 40_004]), [.5, .6])
    assert rows[0]["retained_funded_usd"] == "100.01"
    assert choose_threshold(rows, .8)["threshold"] == .5
    assert choose_threshold(rows, .4)["threshold"] == .6
    assert np.array_equal(bootstrap_scores(y, p, 42, 15), bootstrap_scores(y, p, 42, 15))
    assert np.allclose(bootstrap_scores(y, np.full(4, .5), 42, 15), [.5, .5, .25])


def test_calibration_is_fit_on_dedicated_slice():
    scores = np.linspace(.03, .92, 100)
    labels = (scores > .5).astype(int)
    select = scores[::2]
    choice, evidence = calibration_choice(labels, scores, labels[::2], select)
    assert set(evidence) == {"identity", "sigmoid", "isotonic"}
    assert np.all((calibrated(select, *choice) >= 0) & (calibrated(select, *choice) <= 1))
    assert min(evidence.values()) < evidence["identity"]


def test_synthetic_pipeline_reproducibility_inference_and_freeze(tmp_path, population):
    config = {**read_config(), "threads": 1, "max_iterations": 22, "early_stopping_rounds": 5}
    dev = eligible(population, config, config["train"][0], config["select"][1], "dev")
    bundle, decision, evidence = train_models(dev, config)
    repeat, repeat_decision, _ = train_models(dev, config)
    sample = fictional(config, 8)
    assert decision == repeat_decision
    for name in decision["models"]:
        first = bundle.predict(sample, decision, name)
        second = repeat.predict(sample, repeat_decision, name)
        assert np.allclose(first.probability, second.probability, rtol=0, atol=1e-12)
        assert np.array_equal(first.flagged, first.probability >= decision["models"][name]["threshold"])
    _, origin = transformed_fields(bundle)
    shap, base = contributions(bundle, model_frame(sample, config), origin)
    assert shap.shape == (len(sample), len(features(config))) and np.isfinite(base).all()
    run = tmp_path / "run"
    seal(run, bundle, decision, {"synthetic": True}, evidence, {})
    stored, freeze, _ = load_frozen(run)
    assert freeze["decision"] == decision
    pd.testing.assert_frame_equal(stored.predict(sample, decision), bundle.predict(sample, decision))
    (run / "models.joblib").write_bytes(gzip.compress(b"altered"))
    with pytest.raises(ValueError, match="bundle differs"):
        load_frozen(run)
    (run / "freeze.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="receipt hash"):
        load_frozen(run)


def test_evaluation_gate_and_public_boundary(monkeypatch):
    import run_ml

    monkeypatch.setattr(sys, "argv", ["run_ml.py", "evaluate", "--run", "nonexistent-test-freeze"])
    monkeypatch.setattr(run_ml, "verify_pinned_dataset", lambda: {})
    monkeypatch.setattr(run_ml, "load_population", lambda *a, **k: pytest.fail("Read outcomes before freeze"))
    with pytest.raises(FileNotFoundError):
        run_ml.main()
    ignored = (ROOT / ".gitignore").read_text()
    assert "/data/" in ignored and "*.joblib" in ignored
    config = read_config()
    assert {"loan_id", "funded_amnt", "loan_status_raw", "issue_date", "out_prncp"}.isdisjoint(features(config))


def test_public_summary_contains_only_aggregate_and_fictional_records():
    summary = json.loads((ROOT / "docs/ml_results/summary.json").read_text(encoding="utf-8"))
    assert set(summary["models"]) == {"prevalence", "grade", "logistic", "lightgbm"}
    assert summary["evaluation_year"] == 2015
    assert summary["cohorts"]["evaluation"]["n"] == sum(
        summary["models"]["logistic"]["metrics"][cell] for cell in ("tp", "tn", "fp", "fn")
    )
    for model in summary["models"].values():
        assert {"curves", "subgroups", "individual_predictions", "thresholds"}.isdisjoint(model)
        assert all(band["n"] >= read_config()["subgroup_min_size"] for band in model["risk_bands"])
    for example in summary["fictional_examples"]:
        assert example["example"].startswith("Fictional ")
        assert set(example["input"]) == set(features(read_config()))
