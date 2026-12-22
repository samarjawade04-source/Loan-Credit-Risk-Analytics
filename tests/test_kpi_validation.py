"""Independent automated tests for KPI benchmarks and cross-platform fixtures."""

from __future__ import annotations

import csv
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from calculate_kpi_benchmarks import (  # noqa: E402
    PINNED_COLS,
    PINNED_LOANS_SHA256,
    PINNED_ROWS,
    PINNED_RUN_ID,
    safe_div,
)

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"
BENCH_JSON = DOCS_DIR / "kpi_benchmarks.json"
BENCH_CSV = DOCS_DIR / "kpi_benchmarks.csv"
PORT_CSV = DOCS_DIR / "portfolio_reconciliation.csv"
COH_CSV = DOCS_DIR / "cohort_reconciliation.csv"


def _load_benchmarks() -> dict:
    return json.loads(BENCH_JSON.read_text(encoding="utf-8"))


def test_safe_div_zero_denominator_and_rounding() -> None:
    assert safe_div(Decimal("100"), Decimal("0")) is None
    assert safe_div(Decimal("0"), Decimal("0")) is None
    assert safe_div(Decimal("1"), Decimal("3"), Decimal("0.0001")) == Decimal("0.3333")
    assert safe_div(Decimal("2"), Decimal("3"), Decimal("0.0001")) == Decimal("0.6667")


def test_benchmark_dataset_identity_and_no_borrower_ids() -> None:
    data = _load_benchmarks()
    ident = data["dataset_identity"]
    assert ident["run_id"] == PINNED_RUN_ID
    assert ident["loans_parquet_sha256"] == PINNED_LOANS_SHA256
    assert ident["cleaned_rows"] == PINNED_ROWS
    assert ident["cleaned_columns"] == PINNED_COLS
    # Confirm no loan_id column leaked into aggregate CSV fixtures
    for p in (BENCH_CSV, PORT_CSV, COH_CSV):
        with open(p, "r", encoding="utf-8", newline="") as fh:
            header = next(csv.reader(fh))
        assert "loan_id" not in header
        assert "id" not in header


def test_independent_kpi_arithmetic_reconciliation() -> None:
    data = _load_benchmarks()
    by_id = {k["kpi_id"]: k for k in data["kpis"]}
    assert len(by_id) == 19

    # KPI-01..04
    assert by_id["KPI-01"]["actual_value"] == "2260668"
    assert Decimal(by_id["KPI-02"]["actual_value"]) == Decimal("34016115925.00")
    assert Decimal(by_id["KPI-03"]["actual_value"]) == Decimal("34004208600.00")
    assert Decimal(by_id["KPI-04"]["actual_value"]) == Decimal("9510384856.44")

    # KPI-05a snapshot CO share (manually computed: 268559 / 2260668 * 100)
    exp_05a = (Decimal("268559") * Decimal("100") / Decimal("2260668")).quantize(Decimal("0.0001"), ROUND_HALF_UP)
    assert Decimal(by_id["KPI-05a"]["actual_value"]) == exp_05a
    assert by_id["KPI-05a"]["numerator"] == "268559"
    assert by_id["KPI-05a"]["denominator"] == "2260668"

    # KPI-06 default status rate (40 / 2260668 * 100)
    exp_06 = (Decimal("40") * Decimal("100") / Decimal("2260668")).quantize(Decimal("0.000001"), ROUND_HALF_UP)
    assert Decimal(by_id["KPI-06"]["actual_value"]) == exp_06

    # KPI-07 & KPI-08 signed loss proxies
    gross = Decimal(by_id["KPI-07"]["actual_value"])
    net = Decimal(by_id["KPI-08"]["actual_value"])
    co = data["charged_off_financial_totals"]
    assert gross == Decimal("2999584427.15")
    assert net == Decimal("2728895582.55")
    assert Decimal(co["recoveries"]) - Decimal(co["collection_recovery_fee"]) == Decimal(co["net_recovery_amount"])
    assert gross - Decimal(co["net_recovery_amount"]) == net
    assert co["neg_net_loss_lt_m001_count"] == 85
    assert co["neg_net_loss_lt_0_count"] == 86

    # KPI-10 recovery rates
    exp_rec_g = (Decimal(co["recoveries"]) * Decimal("100") / gross).quantize(Decimal("0.0001"), ROUND_HALF_UP)
    exp_rec_n = (Decimal(co["net_recovery_amount"]) * Decimal("100") / gross).quantize(Decimal("0.0001"), ROUND_HALF_UP)
    assert by_id["KPI-10"]["actual_value"] == f"gross={exp_rec_g};net={exp_rec_n}"

    # KPI-11 weighted avg interest rate
    exp_11 = (Decimal(by_id["KPI-11"]["numerator"]) / Decimal(by_id["KPI-11"]["denominator"])).quantize(Decimal("0.0001"), ROUND_HALF_UP)
    assert Decimal(by_id["KPI-11"]["actual_value"]) == exp_11

    # KPI-12 grade Pareto shares sum to 100.0000%
    pareto = data["grade_loss_concentration_descriptive"]
    loss_sum = sum(Decimal(v["co_net_loss_proxy"]) for v in pareto.values())
    share_sum = sum(Decimal(v["loss_share_pct"]) for v in pareto.values())
    vol_share_sum = sum(Decimal(v["funded_volume_share_pct"]) for v in pareto.values())
    assert loss_sum == net
    assert share_sum == Decimal("100.0000")
    assert vol_share_sum == Decimal("100.0000")


def test_recovery_sensitivity_identities() -> None:
    data = _load_benchmarks()
    sens = {r["scenario"]: r for r in data["recovery_sensitivity"]}
    assert set(sens.keys()) == {
        "net_recovery_credit_baseline",
        "gross_principal_loss_0pct_recovery",
        "capped_at_zero_interpretive_check",
    }
    base = Decimal(sens["net_recovery_credit_baseline"]["aggregate_loss_proxy_usd"])
    gross = Decimal(sens["gross_principal_loss_0pct_recovery"]["aggregate_loss_proxy_usd"])
    capped = Decimal(sens["capped_at_zero_interpretive_check"]["aggregate_loss_proxy_usd"])
    assert gross - base == Decimal(sens["gross_principal_loss_0pct_recovery"]["delta_vs_baseline_usd"])
    assert capped - base == Decimal(sens["capped_at_zero_interpretive_check"]["delta_vs_baseline_usd"])
    assert capped > base  # proves signed negative rows were preserved (not pre-floored)


def test_portfolio_and_cohort_reconciliation_no_double_counting() -> None:
    data = _load_benchmarks()
    port = {r["group_key"]: r for r in data["portfolio_reconciliation"]}
    assert (
        port["standard_resolved_total"]["loan_count"]
        + port["unresolved_total"]["loan_count"]
        + port["legacy_policy_total"]["loan_count"]
        == port["all_issued_loans"]["loan_count"]
    )
    # Out principal sits exclusively on unresolved exposure
    assert Decimal(port["standard_resolved_total"]["out_prncp_usd"]) == Decimal("0.00")
    assert Decimal(port["legacy_policy_total"]["out_prncp_usd"]) == Decimal("0.00")
    assert Decimal(port["unresolved_total"]["out_prncp_usd"]) == Decimal(port["all_issued_loans"]["out_prncp_usd"])

    # Cohort reconciliation sums exactly to total loans
    coh = data["cohort_reconciliation"]
    assert sum(r["total_chronological"] for r in coh) == PINNED_ROWS
    by_c = {r["cohort_key"]: r for r in coh}
    for key in ("36m_dev", "36m_holdout", "60m_dev", "60m_holdout", "excluded"):
        r = by_c[key]
        assert r["standard_resolved"] + r["unresolved_count"] + r["legacy_excluded_count"] == r["total_chronological"]
        assert r["standard_fully_paid"] + r["standard_charged_off"] == r["standard_resolved"]


def test_unsupported_and_deferred_kpis_have_no_fabricated_values() -> None:
    data = _load_benchmarks()
    by_id = {k["kpi_id"]: k for k in data["kpis"]}
    for uid in ("KPI-16", "KPI-17", "KPI-18"):
        assert by_id[uid]["status"] == "UNSUPPORTED"
        assert by_id[uid]["actual_value"] == ""
    for did in ("KPI-13", "KPI-14", "KPI-15"):
        assert by_id[did]["status"] == "DEFERRED_TO_POLICY_SIMULATION"
        assert by_id[did]["actual_value"] == ""
    # Holdout outcomes intentionally excluded from KPI-05b and KPI-09
    assert "holdout" not in by_id["KPI-05b"]["actual_value"]
    assert "holdout" not in by_id["KPI-09"]["actual_value"]
