"""Independent checks for the Phase 5 aggregate exports and execution evidence."""

import csv
import json
import math
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

import nbformat
import pyarrow.dataset as ds
import pytest


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs/phase5_results"
sys.path.insert(0, str(ROOT / "src"))

from phase5_analysis import categorical_test, holm, wilson  # noqa: E402


def _rows(directory, filename):
    with (directory / filename).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_statistical_assumption_gates_and_known_intervals():
    assert holm([.04, .01, .03, .002]) == pytest.approx([.06, .03, .06, .008])
    assert wilson(50, 100) == pytest.approx((.40383153, .59616847))
    assert wilson(0, 100) == pytest.approx((0, .03699350))
    sparse = categorical_test({"A": (250, 0), "B": (250, 1), "C": (249, 25)}, 250)
    assert sparse["included_n"] == 500
    assert sparse["omitted_levels"] == "C"
    assert sparse["minimum_expected"] == .5
    assert sparse["p"] is None


def test_portfolio_quality_matches_phase2_and_annual_sql():
    validated = json.loads((ROOT / "docs/data_validation_results.json").read_text(encoding="utf-8"))
    published = _rows(RESULTS, "portfolio_quality.csv")
    full = {row["field"]: int(row["count"]) for row in published if row["issue_year"] == "All"}
    assert {k: full[k] for k in validated["data_quality_flags"] if k.startswith("flag_")} == {
        k: v for k, v in validated["data_quality_flags"].items() if k.startswith("flag_")
    }
    assert full["emp_length_raw"] == validated["data_quality_flags"]["emp_length_missing"]
    yearly = {row["issue_year"]: int(row["loans"])
              for row in _rows(ROOT / "docs/sql_results", "q12_yoy_origination_growth.csv")}
    yearly["All"] = sum(yearly.values())
    for field in full:
        rows = [row for row in published if row["field"] == field]
        assert len(rows) == len(yearly)
        assert sum(int(row["count"]) for row in rows if row["issue_year"] != "All") == full[field]
        for row in rows:
            assert int(row["issued_loans"]) == yearly[row["issue_year"]]
            assert float(row["share"]) == pytest.approx(int(row["count"]) / int(row["issued_loans"]))
    distributions = _rows(RESULTS, "portfolio_distributions.csv")
    for row in distributions:
        assert int(row["observed"]) + int(row["missing"]) == yearly["All"]
        if row["unit"] == "USD":
            assert all(Decimal(row[k]).as_tuple().exponent == -2 for k in ("min", "median", "p90", "p99", "max"))


def test_development_counts_and_grade_effect_match_sql():
    directory = ROOT / "docs/sql_results"
    totals = {row["term_months"]: row for row in _rows(directory, "q06_risk_by_term.csv")}
    grades = _rows(directory, "q02_risk_by_grade.csv")
    q13 = {(row["term_months"], row["issue_year"]): row for row in
           _rows(directory, "q13_comparable_vintage_performance.csv") if row["cohort_split"] == "dev"}
    rates = _rows(RESULTS, "development_rate_intervals.csv")
    assert Counter(row["view"] for row in rates) == {"term": 2, "grade": 14, "vintage": 6}
    for row in rates:
        term, label, view = row["term_months"], row["segment"], row["view"]
        if view == "term":
            n, events = (int(totals[term][key]) for key in ("dev_resolved_loans", "dev_co_count"))
        elif view == "grade":
            rows = [r for r in grades if r["term_months"] == term and r["grade"] == label]
            n, events = (sum(int(r[key]) for r in rows) for key in ("loans", "charged_off_count"))
        else:
            vintage = q13[term, label]
            n = int(vintage["total_loans"])
            assert float(row["rate"]) * 100 == pytest.approx(float(vintage["dev_co_rate_pct_masked_holdout"]), abs=.00005)
            events = round(n * Decimal(vintage["dev_co_rate_pct_masked_holdout"]) / 100)
        assert int(row["loans"]) == n and int(row["charged_off"]) == events
        assert float(row["ci_low"]) <= events / n <= float(row["ci_high"])

    associations = _rows(RESULTS, "development_associations.csv")
    for term in totals:
        estimate, = [row for row in associations if row["term_months"] == term and row["field"] == "grade"]
        grade_rates = [row for row in rates if row["term_months"] == term and row["view"] == "grade"
                       and int(row["loans"]) >= int(estimate["minimum_group_n"])]
        n = sum(int(r["loans"]) for r in grade_rates)
        share = sum(int(r["charged_off"]) for r in grade_rates) / n
        # Independent 2-by-k identity for Pearson chi-square.
        chi_square = sum(int(r["loans"]) * (float(r["rate"]) - share) ** 2 / (share * (1 - share))
                         for r in grade_rates)
        assert float(estimate["effect"]) == pytest.approx(math.sqrt(chi_square / n))
        assert int(estimate["included_n"]) == n

    contrasts = _rows(RESULTS, "development_grade_contrasts.csv")
    assert {row["term_months"] for row in contrasts} == set(totals)
    for row in contrasts:
        term = row["term_months"]
        by_grade = {r["segment"]: r for r in rates if r["term_months"] == term and r["view"] == "grade"}
        difference = 100 * (float(by_grade["F"]["rate"]) - float(by_grade["A"]["rate"]))
        assert row["contrast"] == "F minus A"
        assert int(row["n_f"]) == int(by_grade["F"]["loans"]) >= 250
        assert int(row["n_a"]) == int(by_grade["A"]["loans"]) >= 250
        assert float(row["risk_difference_pp"]) == pytest.approx(difference)
        assert float(row["ci_low_pp"]) < difference < float(row["ci_high_pp"])


def test_numeric_rank_effect_matches_independent_frequency_calculation():
    # Filter to the development population before loading the analysis columns.
    loans = ds.dataset(ROOT / "data/processed/loans_cleaned.parquet", format="parquet")
    eligible = ((ds.field("cohort_split") == "dev") & ds.field("is_mature_cohort") &
                ds.field("is_resolved") & ~ds.field("is_legacy_policy"))
    rows = loans.to_table(columns=["term_months", "is_charged_off", "int_rate"], filter=eligible)
    counts = {(term, outcome): Counter() for term in (36, 60) for outcome in (True, False)}
    for term, outcome, rate in zip(*(column.to_pylist() for column in rows.columns)):
        counts[term, outcome][rate] += 1

    exported = [row for row in _rows(RESULTS, "development_associations.csv") if row["field"] == "int_rate"]
    assert len(exported) == 2
    for row in exported:
        term = int(row["term_months"])
        off, paid = counts[term, True], counts[term, False]
        lower_paid = twice_u = 0
        for rate in sorted(off.keys() | paid.keys()):
            twice_u += off[rate] * (2 * lower_paid + paid[rate])
            lower_paid += paid[rate]
        assert float(row["effect"]) == pytest.approx(twice_u / (off.total() * paid.total()) - 1)
        assert int(row["included_n"]) == off.total() + paid.total()


def test_aggregate_inventory_and_fresh_notebook_outputs():
    csv_names = {"portfolio_distributions.csv", "portfolio_quality.csv", "development_associations.csv",
                 "development_distributions.csv", "development_rate_intervals.csv", "development_grade_contrasts.csv"}
    assert {path.name for path in RESULTS.glob("*.csv")} == csv_names
    for filename in csv_names:
        rows = _rows(RESULTS, filename)
        assert rows and not {"id", "loan_id", "member_id", "cohort_split"}.intersection(rows[0])
    assert len(list((RESULTS / "charts").glob("*.png"))) == 8
    execution = json.loads((RESULTS / "notebook_execution.json").read_text(encoding="utf-8"))
    assert len(execution) == 2
    for entry in execution:
        assert entry["error_outputs"] == 0 and entry["figure_outputs"] == 4
        source_path = ROOT / entry["notebook"]
        notebook = nbformat.read(source_path, as_version=4)
        code = [cell for cell in notebook.cells if cell.cell_type == "code"]
        if all(cell.execution_count is None for cell in code):
            # Publication leaves notebook sources clean and archives executed evidence locally.
            archive = nbformat.read(source_path.parent / ".local" / source_path.name, as_version=4)
            executed = [cell for cell in archive.cells if cell.cell_type == "code"]
            assert [cell.source for cell in executed] == [cell.source for cell in code]
            code = executed
        assert [cell.execution_count for cell in code] == list(range(1, len(code) + 1))
