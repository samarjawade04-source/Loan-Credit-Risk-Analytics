"""Synthetic and completed-run checks for the locked Q19/Q20 policy process."""

import json
import sys
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.dataset as ds
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import run_phase6 as run
from phase6_metrics import choose_policy, decimal_ratio, read_grain, summarize, validate_grain


def test_origination_feature_rules_and_missing_values():
    batch = pa.record_batch({
        "grade": ["E", "F", "G", None, "D", "D"],
        "dti": [Decimal("29.99"), Decimal("30.00"), Decimal("29.99"), None, Decimal("-1.00"), None],
    })
    baseline = {"max_grade": None, "dti_below": None}
    assert run._policy_mask(batch, baseline).to_pylist() == [True] * 6
    assert run._policy_mask(batch, {"max_grade": "E", "dti_below": None}).to_pylist() == [
        True, False, False, False, True, True
    ]
    assert run._policy_mask(batch, {"max_grade": "F", "dti_below": 30}).to_pylist() == [
        True, False, False, False, False, False
    ]


def test_shared_selection_enforces_both_floors_and_both_terms():
    design = run.design_config()
    design["policies"] = [p for p in design["policies"]
                          if p["policy"] in {"retain_all", "grade_C", "grade_D", "grade_E", "grade_E_dti_30"}]
    grain = {}
    for term in (36, 60):
        for policy, n, funding, loss in (
            ("retain_all", 100, 100, 20),
            ("grade_C", 79 if term == 60 else 90, 90, 5),
            ("grade_D", 95, 79 if term == 60 else 90, 5),
            ("grade_E", 90, 90, 10),
            ("grade_E_dti_30", 90, 90, 10),
        ):
            grain[term, "full", policy, "retained"] = {"loans": n, "funded_usd": funding, "net_loss_proxy_usd": loss}
    assert choose_policy(grain, design) == "grade_E"
    assert choose_policy(grain, design, 96) == "retain_all"
    assert decimal_ratio(0, 0) is None


def test_signed_proxy_and_capped_sensitivity_are_separate():
    money = pa.decimal128(14, 2)
    batch = pa.record_batch({
        "is_charged_off": [True, True, False],
        "funded_amnt": pa.array([Decimal("800.00"), Decimal("500.00"), Decimal("900.00")], type=money),
        "gross_principal_loss_proxy": pa.array([Decimal("100.00"), Decimal("10.00"), None], type=money),
        "net_principal_loss_proxy": pa.array([Decimal("90.00"), Decimal("-0.05"), None], type=money),
    })
    metrics = run._slice_metrics(batch)
    assert metrics["net_loss_proxy_usd"] == Decimal("89.95")
    assert metrics["capped_loss_proxy_usd"] == Decimal("90.00")
    assert metrics["negative_proxy_count"] == 1
    assert metrics["charged_off_funded_usd"] == Decimal("1300.00")
    assert metrics["fully_paid_funded_usd"] == Decimal("900.00")


def test_holdout_gate_rejects_tampering_before_outcome_access(tmp_path, monkeypatch):
    freeze, digest = tmp_path / "lock.json", tmp_path / "lock.sha256"
    freeze.write_text('{"altered": true}', encoding="utf-8")
    digest.write_text("0" * 64 + "  lock.json\n", encoding="ascii")
    monkeypatch.setattr(run, "FREEZE", freeze)
    monkeypatch.setattr(run, "DIGEST", digest)
    monkeypatch.setattr(run, "evaluate_sql", lambda *args: pytest.fail("SQL outcome access before verification"))
    monkeypatch.setattr(run, "evaluate_parquet", lambda *args: pytest.fail("Parquet outcome access before verification"))
    with pytest.raises(ValueError, match="hash mismatch"):
        run.run_holdout({}, {}, None, {})


def test_locked_evaluation_evidence_and_kpis():
    design = run.design_config()
    identity = run.verify_pinned_dataset()
    freeze, digest, dev = run.verify_freeze(design, identity)
    receipt = json.loads((run.RESULTS / "q20_reconciliation.json").read_bytes())
    assert datetime.fromisoformat(freeze["frozen_at_utc"]) < datetime.fromisoformat(receipt["holdout_gate_verified_at_utc"])
    assert receipt["policy_freeze_sha256"] == digest
    assert receipt["sql_python_exact_match"]
    for name, expected in receipt["output_sha256"].items():
        assert run.file_hash(run.RESULTS / name) == expected
    rules = [r for r in design["policies"] if r["policy"] in receipt["evaluated_policies"]]
    hold = read_grain(run.read_rows(run.RESULTS / "q20_holdout_aggregates.csv"))
    validate_grain(dev, design, "dev", design["policies"])
    validate_grain(hold, design, "holdout", rules)
    selected = freeze["selected_policy"]["policy"]
    assert set(receipt["evaluated_policies"]) == {"retain_all", selected}
    for row in summarize(hold, "holdout", design):
        term, window, policy = row["term_months"], row["evaluation_window"], row["policy"]
        retained, excluded = (hold[term, window, policy, d] for d in ("retained", "excluded"))
        assert (row["retained_loans"], row["retained_funded_usd"]) == (retained["loans"], retained["funded_usd"])
        assert row["excluded_net_loss_proxy_usd"] == excluded["net_loss_proxy_usd"]
        assert row["excluded_fully_paid"] == excluded["loans"] - excluded["charged_off"]
        assert row["excluded_fully_paid_funded_usd"] == excluded["fully_paid_funded_usd"]


def test_locked_evaluation_matches_independent_holdout_scan():
    design = run.design_config()
    freeze, _, _ = run.verify_freeze(design, run.verify_pinned_dataset())
    selected = freeze["selected_policy"]
    catalog = ds.dataset(run.LOANS_PATH, format="parquet")
    actual = read_grain(run.read_rows(run.RESULTS / "q20_holdout_aggregates.csv"))
    # Read by chronological term and dates, independently of the split and buffer flags.
    for c in design["cohorts"]:
        term = c["term"]
        start, end, sept = (date.fromisoformat(c[k]) for k in ("holdout_start", "holdout_end", "sept_end"))
        filters = ((ds.field("term_months") == term) & (ds.field("issue_date") >= start)
                   & (ds.field("issue_date") < end) & ds.field("loan_status_raw").isin(["Fully Paid", "Charged Off"]))
        columns = ["issue_date", "grade", "dti", "loan_status_raw", "funded_amnt", "net_principal_loss_proxy"]
        totals = defaultdict(lambda: [0, Decimal("0.00"), 0, Decimal("0.00"), Decimal("0.00")])
        for batch in catalog.to_batches(columns=columns, filter=filters, batch_size=50_000, use_threads=False):
            for issued, grade, dti, status, funded, loss in zip(*(a.to_pylist() for a in batch.columns)):
                retained = ((selected["max_grade"] is None or grade <= selected["max_grade"])
                            and (selected["dti_below"] is None or dti is not None and 0 <= dti < selected["dti_below"]))
                outcome = status == "Charged Off"
                for window in ("full", "september") if issued < sept else ("full",):
                    target = totals[window, "retained" if retained else "excluded"]
                    target[0] += 1
                    target[1] += funded
                    target[2] += outcome
                    target[3] += loss if outcome else Decimal("0.00")
                    target[4] += funded if not outcome else Decimal("0.00")
        for window in ("full", "september"):
            for decision in ("retained", "excluded"):
                row = actual[term, window, selected["policy"], decision]
                assert totals[window, decision] == [row[k] for k in
                    ("loans", "funded_usd", "charged_off", "net_loss_proxy_usd", "fully_paid_funded_usd")]
