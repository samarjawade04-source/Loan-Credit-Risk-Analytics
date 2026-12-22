"""Validate Phase 4 SQL exports against the frozen fixtures and cleaned Parquet."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pyarrow.parquet as pq
import pytest

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "docs" / "sql_results"
BENCH_JSON = ROOT / "docs" / "kpi_benchmarks.json"
SUMMARY_JSON = ROOT / "docs" / "sql_execution_summary.json"
LOANS = ROOT / "data" / "processed" / "loans_cleaned.parquet"


def _read_csv(name: str) -> list[dict[str, str]]:
    with open(RESULTS_DIR / name, "r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def test_all_18_outputs_exist_and_no_q19_q20() -> None:
    summary = json.loads(SUMMARY_JSON.read_text(encoding="utf-8"))
    assert summary["queries_executed"] == 18
    qids = [q["query_id"] for q in summary["queries"]]
    assert qids == [f"Q{i:02d}" for i in range(1, 19)]
    assert summary["supporting_queries_executed"] == 4
    assert [q["query_id"] for q in summary["supporting_queries"]] == ["Q01", "Q04", "Q14", "Q15"]
    outputs = summary["queries"] + summary["supporting_queries"]
    assert {ROOT / q["output_csv"] for q in outputs} == set(RESULTS_DIR.glob("*.csv"))
    for q in outputs:
        assert (ROOT / q["sql_file"]).is_file()
        with (ROOT / q["output_csv"]).open(encoding="utf-8", newline="") as fh:
            header, *rows = csv.reader(fh)
        assert len(header) == q["column_count"] and len(rows) == q["row_count"]
        assert all(len(row) == len(header) for row in rows)
    assert not list(RESULTS_DIR.glob("q19*"))
    assert not list(RESULTS_DIR.glob("q20*"))
    # Confirm zero borrower-level loan_id columns in any aggregate CSV
    for p in RESULTS_DIR.glob("*.csv"):
        with open(p, "r", encoding="utf-8", newline="") as fh:
            hdr = next(csv.reader(fh))
        assert "loan_id" not in hdr and "id" not in hdr


def test_q01_cross_validates_against_python_benchmarks() -> None:
    bench = json.loads(BENCH_JSON.read_text(encoding="utf-8"))
    kpi_by_id = {k["kpi_id"]: k for k in bench["kpis"]}
    q01 = _read_csv("q01_portfolio_kpis.csv")[0]

    assert q01["total_loans"] == kpi_by_id["KPI-01"]["actual_value"]
    assert Decimal(q01["requested_loan_amnt_usd"]) == Decimal(kpi_by_id["KPI-02"]["actual_value"])
    assert Decimal(q01["funded_principal_usd"]) == Decimal(kpi_by_id["KPI-03"]["actual_value"])
    assert Decimal(q01["out_prncp_usd"]) == Decimal(kpi_by_id["KPI-04"]["actual_value"])
    assert Decimal(q01["snapshot_co_share_pct"]) == Decimal(kpi_by_id["KPI-05a"]["actual_value"])
    assert Decimal(q01["default_status_rate_pct"]) == Decimal(kpi_by_id["KPI-06"]["actual_value"])
    assert Decimal(q01["co_gross_loss_proxy_usd"]) == Decimal(kpi_by_id["KPI-07"]["actual_value"])
    assert Decimal(q01["co_net_loss_proxy_usd"]) == Decimal(kpi_by_id["KPI-08"]["actual_value"])
    assert Decimal(q01["wavg_contractual_int_rate_pct"]) == Decimal(kpi_by_id["KPI-11"]["actual_value"])
    assert int(q01["co_neg_lt_m001_cnt"]) == 85
    assert int(q01["co_neg_lt_0_cnt"]) == 86


def test_q06_dev_cohort_rates_match_kpi05b_and_kpi09() -> None:
    q06 = {r["term_months"]: r for r in _read_csv("q06_risk_by_term.csv")}
    assert int(q06["36"]["dev_resolved_loans"]) == 320_563
    assert int(q06["60"]["dev_resolved_loans"]) == 17_517
    assert Decimal(q06["36"]["dev_co_rate_pct"]) == Decimal("13.1316")
    assert Decimal(q06["60"]["dev_co_rate_pct"]) == Decimal("25.9120")
    assert Decimal(q06["36"]["dev_net_loss_rate_pct"]) == Decimal("6.4782")
    assert Decimal(q06["60"]["dev_net_loss_rate_pct"]) == Decimal("16.8532")


def test_dev_segment_denominators_and_q10_rank_threshold() -> None:
    q06 = {r["term_months"]: r for r in _read_csv("q06_risk_by_term.csv")}
    segment_files = (
        "q02_risk_by_grade.csv",
        "q03_risk_by_income_band.csv",
        "q04_risk_by_dti_band.csv",
        "q05_risk_by_purpose.csv",
        "q07_regional_risk.csv",
        "q08_risk_by_emp_length.csv",
        "q09_lti_analysis.csv",
        "q16_risk_vs_interest_rate.csv",
        "q18_combined_risk_segmentation.csv",
    )
    for filename in segment_files:
        all_rows = _read_csv(filename)
        for term, benchmark in q06.items():
            rows = [r for r in all_rows if r["term_months"] == term]
            assert sum(int(r["loans"]) for r in rows) == int(benchmark["dev_resolved_loans"]), filename
            assert sum(Decimal(r["funded_usd"]) for r in rows) == Decimal(benchmark["dev_funded_usd"]), filename
            if "charged_off_count" in rows[0]:
                assert sum(int(r["charged_off_count"]) for r in rows) == int(benchmark["dev_co_count"]), filename
                for row in rows:
                    rate = _four_places(_pct(int(row["charged_off_count"]), int(row["loans"])))
                    assert Decimal(row["co_rate_pct"]) == rate, filename
            if filename == "q05_risk_by_purpose.csv":
                for row in rows:
                    share = _four_places(_pct(Decimal(row["funded_usd"]), Decimal(benchmark["dev_funded_usd"])))
                    assert Decimal(row["volume_share_pct"]) == share
                    assert row["low_volume_flag"] == str(int(row["loans"]) < 500)

    q10 = _read_csv("q10_high_risk_ranking.csv")
    for term in q06:
        rows = [r for r in q10 if r["term_months"] == term]
        assert rows and all(int(r["loans"]) >= 500 for r in rows)
        rates = [Decimal(r["net_loss_rate_pct"]) for r in rows]
        assert rates == sorted(rates, reverse=True)
        dense_ranks = {rate: rank for rank, rate in enumerate(sorted(set(rates), reverse=True), start=1)}
        for rank, (row, rate) in enumerate(zip(rows, rates), start=1):
            assert int(row["loss_rank"]) == rank
            assert int(row["loss_dense_rank"]) == dense_ranks[rate]


def test_q11_q12_origination_totals_and_q13_holdout_masked() -> None:
    q11 = _read_csv("q11_monthly_origination_trends.csv")
    assert len(q11) == 139
    assert sum(int(r["loans"]) for r in q11) == 2_260_668
    assert sum(Decimal(r["funded_usd"]) for r in q11) == Decimal("34004208600.00")

    q12 = _read_csv("q12_yoy_origination_growth.csv")
    assert len(q12) == 12
    assert sum(int(r["loans"]) for r in q12) == 2_260_668
    assert Decimal(q12[-1]["cumulative_funded_usd"]) == Decimal("34004208600.00")
    running_funded = Decimal("0.00")
    for row in q12:
        months = [r for r in q11 if r["issue_date"][:4] == row["issue_year"]]
        assert len(months) == (7 if row["issue_year"] == "2007" else 12)
        assert int(row["loans"]) == sum(int(r["loans"]) for r in months)
        assert Decimal(row["funded_usd"]) == sum(Decimal(r["funded_usd"]) for r in months)
        running_funded += Decimal(row["funded_usd"])
        assert Decimal(row["cumulative_funded_usd"]) == running_funded

    q13 = _read_csv("q13_comparable_vintage_performance.csv")
    assert sum(int(r["total_loans"]) for r in q13) == 2_260_668
    for r in q13:
        if r["cohort_split"] != "dev":
            assert r["dev_co_rate_pct_masked_holdout"] == ""
            assert r["dev_net_loss_rate_pct_masked_holdout"] == ""


def test_q14_pareto_q15_recovery_and_q17_exposure() -> None:
    bench = json.loads(BENCH_JSON.read_text(encoding="utf-8"))
    q14 = _read_csv("q14_loss_concentration_pareto.csv")
    assert len(q14) == 7
    assert sum(Decimal(r["net_loss_proxy_usd"]) for r in q14) == Decimal("2728895582.55")
    assert Decimal(q14[-1]["cumulative_loss_share_pct"]) == Decimal("100.0000")
    for r in q14:
        g = r["grade"]
        assert Decimal(r["loss_share_pct"]) == Decimal(bench["grade_loss_concentration_descriptive"][g]["loss_share_pct"])

    q15 = _read_csv("q15_recovery_performance.csv")
    assert sum(Decimal(r["net_loss_proxy_signed_usd"]) for r in q15) == Decimal("2728895582.55")
    assert sum(Decimal(r["net_loss_proxy_capped_zero_usd"]) for r in q15) == Decimal("2728964874.19")
    assert sum(int(r["neg_lt_m001_cnt"]) for r in q15) == 85
    assert sum(int(r["neg_lt_0_cnt"]) for r in q15) == 86

    q17 = _read_csv("q17_outstanding_exposure.csv")
    exposure = sum(Decimal(r["out_prncp_usd"]) for r in q17)
    assert exposure == Decimal("9510384856.44")
    for row in q17:
        assert Decimal(row["share_of_total_exposure_pct"]) == _four_places(
            _pct(Decimal(row["out_prncp_usd"]), exposure)
        )


def _pct(numerator: int | Decimal, denominator: int | Decimal) -> Decimal:
    return Decimal(numerator) * 100 / denominator


def _four_places(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


@pytest.fixture(scope="module")
def source_aggregates():
    """Build aggregate expectations directly from the pinned local Parquet in bounded batches."""
    statuses = defaultdict(Counter)
    anomalies = defaultdict(Counter)
    regions = defaultdict(Counter)
    cells = defaultdict(Counter)
    subgrades = defaultdict(Counter)
    dev_vintages = defaultdict(Counter)
    columns = [
        "loan_status_raw", "loan_amnt", "funded_amnt", "out_prncp", "cohort_split",
        "term_months", "addr_state", "dti", "dti_band", "grade", "sub_grade",
        "gross_principal_loss_proxy", "net_principal_loss_proxy", "issue_date",
    ]
    for batch in pq.ParquetFile(LOANS).iter_batches(batch_size=50_000, columns=columns, use_threads=False):
        for values in zip(*(column.to_pylist() for column in batch.columns)):
            (status, requested, funded, outstanding, split, term, state,
             dti, band, grade, subgrade, gross, net, issue_date) = values
            totals = statuses[status]
            totals["loans"] += 1
            totals["requested_usd"] += requested
            totals["funded_usd"] += funded
            totals["out_prncp_usd"] += outstanding
            charged_off = status == "Charged Off"
            if charged_off:
                segment = subgrades[grade, subgrade]
                segment["co_loans"] += 1
                segment["gross_loss_proxy_usd"] += gross
                segment["net_loss_proxy_usd"] += net
                segment["capped_net_loss_usd"] += max(net, Decimal("0.00"))
            if split == "dev" and (charged_off or status == "Fully Paid"):
                flags = anomalies[term]
                flags["loans"] += 1
                flags["dti_missing_cnt"] += dti is None
                if dti is not None:
                    flags["dti_neg_cnt"] += dti < 0
                    flags["dti_999_cnt"] += dti == 999
                    flags["dti_gt_100_cnt"] += dti > 100
                    flags["dti_eq_100_cnt"] += dti == 100
                for group in (regions[term, state], cells[term, grade, band], dev_vintages[term, issue_date.year]):
                    group["loans"] += 1
                    group["funded_usd"] += funded
                    group["charged_off_count"] += charged_off
                if charged_off:
                    cells[term, grade, band]["net_loss_usd"] += net
                    dev_vintages[term, issue_date.year]["net_loss_usd"] += net
    return statuses, anomalies, regions, cells, subgrades, dev_vintages


def test_q01_status_and_q04_anomaly_tables_match_parquet(source_aggregates) -> None:
    statuses, anomalies, *_ = source_aggregates
    actual = _read_csv("q01_status_breakdown.csv")
    assert [r["loan_status_raw"] for r in actual] == sorted(statuses)
    total_loans = sum(s["loans"] for s in statuses.values())
    for row in actual:
        expected = statuses[row["loan_status_raw"]]
        assert int(row["loans"]) == expected["loans"]
        assert Decimal(row["snapshot_loan_share_pct"]) == _four_places(_pct(expected["loans"], total_loans))
        for metric in ("requested_usd", "funded_usd", "out_prncp_usd"):
            assert Decimal(row[metric]) == expected[metric]

    actual = _read_csv("q04_dti_anomalies.csv")
    assert [int(r["term_months"]) for r in actual] == sorted(anomalies)
    for row in actual:
        expected = anomalies[int(row["term_months"])]
        for metric, value in row.items():
            if metric != "term_months":
                assert int(value) == expected[metric]


def test_q07_matches_frozen_order_and_independent_term_baselines(source_aggregates) -> None:
    _, _, regions, *_ = source_aggregates
    result_file = "q07_regional_risk.csv"
    with (ROOT / "tests/fixtures/q07_task2_baseline.csv").open(encoding="utf-8", newline="") as fh:
        assert _read_csv(result_file) == list(csv.DictReader(fh))

    totals = defaultdict(Counter)
    for (term, _), group in regions.items():
        totals[term].update(group)
    actual = _read_csv(result_file)
    assert len(actual) == len(regions) == 95
    for row in actual:
        term = int(row["term_months"])
        group = regions[term, row["addr_state"]]
        term_co = _pct(totals[term]["charged_off_count"], totals[term]["loans"])
        state_co = _pct(group["charged_off_count"], group["loans"])
        assert int(row["loans"]) == group["loans"]
        assert Decimal(row["funded_usd"]) == group["funded_usd"]
        assert int(row["charged_off_count"]) == group["charged_off_count"]
        assert Decimal(row["co_rate_pct"]) == _four_places(state_co)
        assert Decimal(row["delta_vs_term_avg_pp"]) == _four_places(state_co - term_co)
        assert row["low_sample_flag"] == str(group["loans"] < 200)


def test_q13_development_vintage_rates_match_parquet(source_aggregates) -> None:
    *_, dev_vintages = source_aggregates
    actual = [r for r in _read_csv("q13_comparable_vintage_performance.csv") if r["cohort_split"] == "dev"]
    assert len(actual) == len(dev_vintages) == 6
    for row in actual:
        source = dev_vintages[int(row["term_months"]), int(row["issue_year"])]
        assert int(row["total_loans"]) == source["loans"]
        assert Decimal(row["dev_co_rate_pct_masked_holdout"]) == _four_places(
            _pct(source["charged_off_count"], source["loans"])
        )
        assert Decimal(row["dev_net_loss_rate_pct_masked_holdout"]) == _four_places(
            _pct(source["net_loss_usd"], source["funded_usd"])
        )


def test_q14_subgrade_pareto_and_q15_scenarios_match_parquet(source_aggregates) -> None:
    *_, subgrades, _ = source_aggregates
    ordered = sorted(subgrades, key=lambda key: (-subgrades[key]["net_loss_proxy_usd"], key[1]))
    actual = _read_csv("q14_subgrade_pareto.csv")
    assert len(ordered) == len(actual) == 35
    assert [(r["grade"], r["sub_grade"]) for r in actual] == ordered
    signed_total = sum(group["net_loss_proxy_usd"] for group in subgrades.values())
    cumulative = Decimal("0.00")
    last_loss = None
    rank = 0
    for row_number, (row, key) in enumerate(zip(actual, ordered), start=1):
        group = subgrades[key]
        net = group["net_loss_proxy_usd"]
        if net != last_loss:
            rank = row_number
        last_loss = net
        cumulative += net
        assert int(row["loss_rank"]) == rank
        assert int(row["co_loans"]) == group["co_loans"]
        assert Decimal(row["gross_loss_proxy_usd"]) == group["gross_loss_proxy_usd"]
        assert Decimal(row["net_loss_proxy_usd"]) == net
        assert Decimal(row["loss_share_pct"]) == _four_places(_pct(net, signed_total))
        assert Decimal(row["cumulative_loss_share_pct"]) == _four_places(_pct(cumulative, signed_total))
    assert actual[-1]["cumulative_loss_share_pct"] == "100.0000"

    totals = [
        signed_total,
        sum(group["gross_loss_proxy_usd"] for group in subgrades.values()),
        sum(group["capped_net_loss_usd"] for group in subgrades.values()),
    ]
    bench = json.loads(BENCH_JSON.read_text(encoding="utf-8"))["recovery_sensitivity"]
    actual = _read_csv("q15_recovery_scenarios.csv")
    assert len(actual) == len(bench) == len(totals) == 3
    for row, scenario, total in zip(actual, bench, totals):
        assert row["scenario"] == scenario["scenario"]
        assert int(row["eligible_population"]) == scenario["eligible_population"] == 268_559
        assert Decimal(row["aggregate_loss_proxy_usd"]) == Decimal(scenario["aggregate_loss_proxy_usd"]) == total
        assert Decimal(row["delta_vs_baseline_usd"]) == Decimal(scenario["delta_vs_baseline_usd"]) == total - signed_total


def test_q18_retains_small_cells_and_ranks_only_eligible_cells(source_aggregates) -> None:
    _, _, _, cells, *_ = source_aggregates
    actual = _read_csv("q18_combined_risk_segmentation.csv")
    assert len(actual) == len(cells) == 56
    assert sum(int(r["loans"]) for r in actual) == 338_080
    assert len({(r["term_months"], r["grade"], r["dti_band"]) for r in actual}) == len(cells)
    eligible_rates = defaultdict(set)
    for (term, _, _), group in cells.items():
        if group["loans"] >= 250:
            eligible_rates[term].add(_four_places(_pct(group["net_loss_usd"], group["funded_usd"])))
    ranks = {term: {rate: rank for rank, rate in enumerate(sorted(rates, reverse=True), start=1)}
             for term, rates in eligible_rates.items()}
    for row in actual:
        term = int(row["term_months"])
        group = cells[term, row["grade"], row["dti_band"]]
        rate = _four_places(_pct(group["net_loss_usd"], group["funded_usd"]))
        assert int(row["loans"]) == group["loans"]
        assert Decimal(row["funded_usd"]) == group["funded_usd"]
        assert Decimal(row["co_rate_pct"]) == _four_places(_pct(group["charged_off_count"], group["loans"]))
        assert Decimal(row["net_loss_rate_pct"]) == rate
        assert row["low_sample_flag"] == str(group["loans"] < 250)
        assert row["term_loss_rank"] == ("" if group["loans"] < 250 else str(ranks[term][rate]))
