"""Phase 5 aggregate EDA and term-separated development statistics."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from scipy import stats

from calculate_kpi_benchmarks import verify_pinned_dataset


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs/phase5_results"
PARQUET = ROOT / "data/processed/loans_cleaned.parquet"
BATCH_SIZE = 50_000
TERMS = (36, 60)
GRADES = tuple("ABCDEFG")
DEV_YEARS = {36: tuple(range(2011, 2015)), 60: (2011, 2012)}
DISTRIBUTIONS = {
    "funded_amnt": ("USD", 100),
    "annual_inc": ("USD", 100),
    "int_rate": ("percent", 100),
    "dti": ("percent", 100),
    "fico_range_low": ("points", 1),
    "loan_to_income_ratio": ("ratio", None),
}
MISSING_FIELDS = ("emp_length_raw", "annual_inc", "dti", "revol_util", "credit_history_months")
ANOMALY_FLAGS = (
    "flag_inc_zero", "flag_inc_gt_1m", "flag_dti_negative", "flag_dti_eq_999",
    "flag_dti_gt_100", "flag_lti_undefined", "flag_pull_before_issue",
)
CATEGORIES = {
    "grade": ("q02_risk_by_grade", 250),
    "income_band": ("q03_risk_by_income_band", 250),
    "dti_band": ("q04_risk_by_dti_band", 250),
    "purpose": ("q05_risk_by_purpose", 500),
    "addr_state": ("q07_regional_risk", 200),
    "emp_length_clean": ("q08_risk_by_emp_length", 250),
    "lti_band": ("q09_lti_analysis", 250),
}


def sql_rows(stem: str) -> list[dict[str, str]]:
    with (ROOT / f"docs/sql_results/{stem}.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def export(name: str, rows: list[dict]) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    target = RESULTS / f"{name}.csv"
    temporary = target.with_suffix(".csv.tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(target)


def _observed(array: pa.Array, scale: int | None) -> np.ndarray:
    array = pc.drop_null(array)
    if scale == 100:
        # Arrow Decimal multiplication and the integer cast retain exact cents/ticks.
        array = pc.cast(pc.multiply(array, pa.scalar(100, type=pa.int16())), pa.int64())
    return array.to_numpy(zero_copy_only=False)


def _distribution(field: str, values: np.ndarray, population: int) -> dict:
    unit, scale = DISTRIBUTIONS[field]
    ordered = np.sort(values)
    result = {"field": field, "unit": unit, "population": population,
              "observed": len(ordered), "missing": population - len(ordered)}
    for name, percentile in (("min", 0), ("p10", 10), ("median", 50), ("p90", 90), ("p99", 99), ("max", 100)):
        if len(ordered) == 0:
            result[name] = None
            continue
        value = ordered[max(0, (percentile * len(ordered) + 99) // 100 - 1)]
        result[name] = Decimal(int(value)) / scale if scale else float(value)
        if scale == 100:
            result[name] = result[name].quantize(Decimal("0.01"))
    return result


def portfolio() -> dict:
    identity = verify_pinned_dataset()
    columns = list(dict.fromkeys(("issue_year", *DISTRIBUTIONS, *MISSING_FIELDS, *ANOMALY_FLAGS)))
    values = {field: [] for field in DISTRIBUTIONS}
    quality = {field: np.zeros(12, dtype=np.int64) for field in (*MISSING_FIELDS, *ANOMALY_FLAGS)}
    yearly = np.zeros(12, dtype=np.int64)
    for batch in pq.ParquetFile(PARQUET).iter_batches(batch_size=BATCH_SIZE, columns=columns, use_threads=False):
        year_indices = batch.column("issue_year").to_numpy() - 2007
        yearly += np.bincount(year_indices, minlength=12)
        for field, (_, scale) in DISTRIBUTIONS.items():
            values[field].append(_observed(batch.column(field), scale))
        for field in quality:
            flag = pc.is_null(batch.column(field)) if field in MISSING_FIELDS else batch.column(field)
            quality[field] += np.bincount(year_indices[flag.to_numpy(zero_copy_only=False)], minlength=12)

    population = int(yearly.sum())
    arrays = {field: np.concatenate(parts) for field, parts in values.items()}
    distributions = [_distribution(field, array, population) for field, array in arrays.items()]
    quality_rows = []
    for field, counts in quality.items():
        for year, denominator, count in zip(["All", *range(2007, 2019)],
                                            [population, *yearly], [counts.sum(), *counts]):
            quality_rows.append({"issue_year": year, "kind": "missing" if field in MISSING_FIELDS else "flag",
                                 "field": field, "issued_loans": int(denominator), "count": int(count),
                                 "share": int(count) / int(denominator)})

    annual = sql_rows("q12_yoy_origination_growth")
    monthly = sql_rows("q11_monthly_origination_trends")
    kpi = sql_rows("q01_portfolio_kpis")[0]
    funded = Decimal(int(arrays["funded_amnt"].sum())) / 100
    benchmark = json.loads((ROOT / "docs/kpi_benchmarks.json").read_text(encoding="utf-8"))
    if (population != int(kpi["total_loans"])
        or list(yearly) != [int(row["loans"]) for row in annual]
        or funded != Decimal(benchmark["portfolio_financial_totals"]["funded_amnt"])
        or funded != Decimal(kpi["funded_principal_usd"])
        or funded != sum(Decimal(row["funded_usd"]) for row in monthly)):
        raise ValueError("Phase 5 portfolio totals do not reconcile with Phase 2 and Phase 4")

    export("portfolio_distributions", distributions)
    export("portfolio_quality", quality_rows)
    histograms = {}
    for field, bounds in {"funded_amnt": (0, 4_000_000, 20), "annual_inc": (0, 25_000_000, 25),
                          "dti": (0, 6_000, 24)}.items():
        lower, upper, bins = bounds
        counts, edges = np.histogram(arrays[field], bins=bins, range=(lower, upper))
        histograms[field] = (counts, edges / 100, len(arrays[field]))
    return {"identity": identity, "kpi": kpi, "distributions": distributions, "quality": quality_rows,
            "histograms": histograms, "annual": annual, "monthly": monthly,
            "status": sql_rows("q01_status_breakdown"), "pareto": sql_rows("q14_loss_concentration_pareto"),
            "scenarios": sql_rows("q15_recovery_scenarios")}


def wilson(events: int, total: int, confidence: float = 0.95) -> tuple[float, float]:
    return tuple(stats.binomtest(events, total).proportion_ci(confidence, method="wilson"))


def holm(p_values: list[float]) -> list[float]:
    adjusted = [0.0] * len(p_values)
    running = 0.0
    for rank, index in enumerate(sorted(range(len(p_values)), key=p_values.__getitem__)):
        running = max(running, (len(p_values) - rank) * p_values[index])
        adjusted[index] = min(1.0, running)
    return adjusted


def categorical_test(groups: dict, minimum: int) -> dict:
    """Test eligible groups only, and require every expected cell to be at least five."""
    retained = [counts for counts in groups.values() if counts[0] >= minimum]
    omitted = [str(label) for label, counts in groups.items() if counts[0] < minimum]
    table = np.array([(co, n - co) for n, co in retained], dtype=np.int64)
    n, events = sum(x[0] for x in retained), sum(x[1] for x in retained)
    result = {"included_n": n, "charged_off_n": events, "minimum_group_n": minimum,
              "omitted_levels": " | ".join(sorted(omitted)), "level_n": len(retained),
              "test": "Pearson chi-square", "effect_measure": "Cramer's V",
              "minimum_expected": None, "statistic": None, "degrees_of_freedom": None,
              "effect": None, "p": None, "assumption": "insufficient groups or outcomes"}
    if len(retained) < 2 or not 0 < events < n:
        return result
    expected_min = float(stats.contingency.expected_freq(table).min())
    result["minimum_expected"] = expected_min
    if expected_min < 5:
        result["assumption"] = "expected cell below five"
        return result
    test = stats.chi2_contingency(table, correction=False)
    result.update(statistic=float(test.statistic), degrees_of_freedom=int(test.dof),
                  effect=math.sqrt(test.statistic / n), p=float(test.pvalue), assumption="expected cells at least five")
    return result


def _development_data() -> tuple[dict, dict]:
    columns = ("cohort_split", "is_mature_cohort", "is_resolved", "is_legacy_policy",
               "is_charged_off", "term_months", "issue_year", "grade", *DISTRIBUTIONS)
    parts = {(term, co, field): [] for term in TERMS for co in (True, False) for field in DISTRIBUTIONS}
    counts = Counter()
    for batch in pq.ParquetFile(PARQUET).iter_batches(batch_size=BATCH_SIZE, columns=columns, use_threads=False):
        mask = pc.equal(batch.column("cohort_split"), "dev")
        for field in ("is_mature_cohort", "is_resolved"):
            mask = pc.and_(mask, batch.column(field))
        batch = batch.filter(pc.and_(mask, pc.invert(batch.column("is_legacy_policy"))))
        if not batch.num_rows:
            continue
        years = batch.column("issue_year").to_numpy()
        terms = batch.column("term_months").to_numpy()
        grades = np.array(batch.column("grade").to_pylist())
        outcomes = batch.column("is_charged_off").to_numpy(zero_copy_only=False)
        counts.update(zip(terms.tolist(), years.tolist(), grades.tolist(), outcomes.tolist()))
        for term in TERMS:
            for co in (True, False):
                group = batch.filter(pa.array((terms == term) & (outcomes == co)))
                for field, (_, scale) in DISTRIBUTIONS.items():
                    parts[term, co, field].append(_observed(group.column(field), scale))
    if any(term not in DEV_YEARS or year not in DEV_YEARS[term] for term, year, _, _ in counts):
        raise ValueError("Development data contains an unexpected term or vintage")
    return {key: np.concatenate(chunks) for key, chunks in parts.items()}, counts


def _rate_row(term: int, view: str, label: str | int, co: int, n: int) -> dict:
    low, high = wilson(co, n)
    return {"term_months": term, "view": view, "segment": label, "loans": n, "charged_off": co,
            "rate": co / n, "ci_low": low, "ci_high": high, "eligible_for_segment_comparison": n >= 250}


def _risk_difference(high: dict, low: dict) -> dict:
    # Newcombe's independent Wilson-score interval. Bonferroni across two term contrasts.
    if not (high["eligible_for_segment_comparison"] and low["eligible_for_segment_comparison"]):
        raise ValueError("Grade contrast requires at least 250 loans in each grade")
    confidence = 0.975
    l1, h1 = wilson(high["charged_off"], high["loans"], confidence)
    l0, h0 = wilson(low["charged_off"], low["loans"], confidence)
    p1, p0 = high["rate"], low["rate"]
    delta = p1 - p0
    return {"term_months": high["term_months"], "contrast": "F minus A", "n_f": high["loans"],
            "n_a": low["loans"], "risk_difference_pp": delta * 100,
            "ci_low_pp": (delta - math.hypot(p1 - l1, h0 - p0)) * 100,
            "ci_high_pp": (delta + math.hypot(h1 - p1, p0 - l0)) * 100,
            "interval_confidence": confidence}


def development() -> dict:
    verify_pinned_dataset()
    arrays, counts = _development_data()
    q06 = {int(row["term_months"]): row for row in sql_rows("q06_risk_by_term")}
    vintage = sql_rows("q13_comparable_vintage_performance")
    outcome_columns = ("dev_co_rate_pct_masked_holdout", "dev_net_loss_rate_pct_masked_holdout")
    if any(row[column] for row in vintage if row["cohort_split"] != "dev" for column in outcome_columns):
        raise ValueError("Phase 4 vintage fixture contains non-development outcome rates")

    summary, distributions, tests, rates, contrasts = [], [], [], [], []
    category_tables = {field: sql_rows(stem) for field, (stem, _) in CATEGORIES.items()}
    for term in TERMS:
        group_counts = {co: sum(n for (t, _, _, flag), n in counts.items() if (t, flag) == (term, co))
                        for co in (True, False)}
        n, co_n = sum(group_counts.values()), group_counts[True]
        if (n, co_n) != (int(q06[term]["dev_resolved_loans"]), int(q06[term]["dev_co_count"])):
            raise ValueError(f"Q06 development denominator mismatch for {term} months")
        baseline = _rate_row(term, "term", "All grades", co_n, n)
        rates.append(baseline)
        summary.append(baseline)
        for field, (_, minimum) in CATEGORIES.items():
            grouped = Counter()
            charged = Counter()
            for row in category_tables[field]:
                if int(row["term_months"]) == term:
                    grouped[row[field]] += int(row["loans"])
                    charged[row[field]] += int(row["charged_off_count"])
            if (sum(grouped.values()), sum(charged.values())) != (n, co_n):
                raise ValueError(f"Development totals mismatch for {term} months and {field}")
            if field == "grade":
                grade_rates = {}
                for grade in GRADES:
                    checked_co = sum(size for (t, _, g, flag), size in counts.items()
                                     if t == term and g == grade and flag)
                    checked_all = sum(size for (t, _, g, _flag), size in counts.items()
                                      if t == term and g == grade)
                    if (checked_all, checked_co) != (grouped[grade], charged[grade]):
                        raise ValueError(f"Q02 development grade count mismatch for {term} months and {grade}")
                    grade_rates[grade] = _rate_row(term, "grade", grade, charged[grade], grouped[grade])
                rates.extend(grade_rates.values())
                contrasts.append(_risk_difference(grade_rates["F"], grade_rates["A"]))
            pairs = {label: (size, charged[label]) for label, size in grouped.items()}
            tests.append({"term_months": term, "family": "categorical", "field": field, "available_n": n,
                          **categorical_test(pairs, minimum)})

        for row in vintage:
            if row["cohort_split"] != "dev" or int(row["term_months"]) != term:
                continue
            year = int(row["issue_year"])
            counts_year = {co: sum(size for (t, y, _, flag), size in counts.items() if (t, y, flag) == (term, year, co))
                           for co in (True, False)}
            interval = _rate_row(term, "vintage", year, counts_year[True], sum(counts_year.values()))
            rounded = (Decimal(interval["charged_off"]) * 100 / interval["loans"]).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )
            if interval["loans"] != int(row["total_loans"]) or rounded != Decimal(row[outcome_columns[0]]):
                raise ValueError(f"Q13 development vintage mismatch for {term} months and {year}")
            rates.append(interval)

        for field in DISTRIBUTIONS:
            off, paid = arrays[term, True, field], arrays[term, False, field]
            for label, group, status in (("Charged Off", off, True), ("Fully Paid", paid, False)):
                distributions.append({"term_months": term, "outcome": label,
                                      **_distribution(field, group, group_counts[status])})
            if min(len(off), len(paid)) < 250:
                raise ValueError(f"Insufficient observations for the planned numeric comparison of {term} / {field}")
            test = stats.mannwhitneyu(off, paid, alternative="two-sided", method="asymptotic", use_continuity=True)
            tests.append({"term_months": term, "family": "numeric", "field": field, "available_n": n,
                          "included_n": len(off) + len(paid), "charged_off_n": len(off), "minimum_group_n": 250,
                          "omitted_levels": "", "level_n": 2, "test": "Mann–Whitney U",
                          "effect_measure": "rank-biserial (Charged Off minus Fully Paid)", "minimum_expected": None,
                          "statistic": float(test.statistic), "degrees_of_freedom": None,
                          "effect": 2 * test.statistic / (len(off) * len(paid)) - 1, "p": float(test.pvalue),
                          "assumption": "both outcomes at least 250; asymptotic variance accounts for ties"})

    p_values = [row["p"] for row in tests if row["p"] is not None]
    adjusted = iter(holm(p_values))
    for row in tests:
        row["p_holm"] = next(adjusted) if row["p"] is not None else None
        row["reject_at_0_05"] = row["p_holm"] < 0.05 if row["p_holm"] is not None else None
        for key in ("p", "p_holm"):
            if row[key] == 0:
                row[key] = "<1e-300"
    export("development_associations", tests)
    export("development_distributions", distributions)
    export("development_rate_intervals", rates)
    export("development_grade_contrasts", contrasts)
    later_vintages = [row for row in vintage if row["cohort_split"] == "excluded"
                      and int(row["issue_year"]) > max(DEV_YEARS[int(row["term_months"])])]
    return {"summary": summary, "tests": tests, "distributions": distributions,
            "rates": rates, "contrasts": contrasts, "later_vintages": later_vintages,
            "matrix": sql_rows("q18_combined_risk_segmentation"),
            "price": sql_rows("q16_risk_vs_interest_rate"),
            "high_risk": sql_rows("q10_high_risk_ranking")}
