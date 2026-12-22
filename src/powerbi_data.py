"""Read-only, aggregate-only inputs and benchmark reconciliation for the Power BI project."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

import psycopg
from psycopg.rows import dict_row

from db_config import PROJECT_ROOT, connect
from run_phase6 import RESULTS as POLICY_DIR, design_config, file_hash, verify_freeze, verify_pinned_dataset


DOCS = PROJECT_ROOT / "docs"
SQL_RESULTS = DOCS / "sql_results"
PBI = PROJECT_ROOT / "powerbi"
DEV = """
FROM analytics.vw_mature_resolved_cohorts
WHERE cohort_split = 'dev'
"""

QUERIES = {
    "Portfolio": """
        SELECT to_char(f.issue_date,'YYYY-MM') AS "Month", t.term_months AS "Term",
            count(*) AS "Loans", sum(f.loan_amnt) AS "Requested USD", sum(f.funded_amnt) AS "Funded USD",
            sum(f.out_prncp) AS "Outstanding USD",
            count(*) FILTER (WHERE s.loan_status_raw='Charged Off') AS "Charge offs",
            count(*) FILTER (WHERE s.loan_status_raw='Default') AS "Defaults",
            sum(f.int_rate*f.funded_amnt) AS "Weighted rate numerator",
            coalesce(sum(f.net_principal_loss_proxy),0.00) AS "Signed net loss USD"
        FROM analytics.fact_loans f
        JOIN analytics.dim_term t USING (term_key)
        JOIN analytics.dim_status s USING (status_key)
        GROUP BY 1,2 ORDER BY 1,2
    """,
    "Status": """
        SELECT t.term_months AS "Term", s.loan_status_raw AS "Status",
            count(*) AS "Loans", sum(f.out_prncp) AS "Outstanding USD"
        FROM analytics.fact_loans f
        JOIN analytics.dim_term t USING (term_key)
        JOIN analytics.dim_status s USING (status_key)
        GROUP BY 1,2 ORDER BY 1,2
    """,
    "Dev Risk": """
        SELECT term_months AS "Term", grade AS "Grade", dti_band AS "DTI",
            count(*) AS "Loans", sum(funded_amnt) AS "Funded USD",
            count(*) FILTER (WHERE is_charged_off) AS "Charge offs",
            coalesce(sum(net_principal_loss_proxy),0.00) AS "Signed net loss USD"
        """ + DEV + " GROUP BY 1,2,3 ORDER BY 1,2,3",
    "Dev Vintage": """
        SELECT term_months AS "Term", issue_year AS "Year",
            count(*) AS "Loans", sum(funded_amnt) AS "Funded USD",
            count(*) FILTER (WHERE is_charged_off) AS "Charge offs",
            coalesce(sum(net_principal_loss_proxy),0.00) AS "Signed net loss USD"
        """ + DEV + " GROUP BY 1,2 ORDER BY 1,2",
    "Loss": """
        SELECT t.term_months AS "Term", g.grade AS "Grade", sum(f.funded_amnt) AS "Funded USD",
            count(*) FILTER (WHERE s.loan_status_raw='Charged Off') AS "Charge offs",
            coalesce(sum(f.gross_principal_loss_proxy),0.00) AS "Gross loss USD",
            coalesce(sum(f.net_principal_loss_proxy),0.00) AS "Signed net loss USD",
            coalesce(sum(f.recoveries) FILTER (WHERE s.loan_status_raw='Charged Off'),0.00) AS "Recovery USD",
            coalesce(sum(f.net_recovery_amount),0.00) AS "Net recovery USD",
            coalesce(sum(f.collection_recovery_fee) FILTER (WHERE s.loan_status_raw='Charged Off'),0.00) AS "Fee USD"
        FROM analytics.fact_loans f
        JOIN analytics.dim_term t USING (term_key)
        JOIN analytics.dim_grade g USING (grade_key)
        JOIN analytics.dim_status s USING (status_key)
        GROUP BY 1,2 ORDER BY 1,2
    """,
}


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def warehouse_facts(identity, design):
    try:
        with connect() as conn:
            conn.read_only = True
            conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute("SET LOCAL statement_timeout = '90s'")
                cur.execute("SET LOCAL lock_timeout = '5s'")
                cur.execute("SET LOCAL work_mem = '32MB'")
                cur.execute("""
                    SELECT cleaning_run_id, loans_parquet_sha256, rows_loaded FROM audit.load_runs
                    WHERE load_run_id = %s::uuid AND status = 'SUCCESS'
                """, (design["warehouse_load_run"],))
                row = cur.fetchone()
                if not row or tuple(row.values()) != (
                    identity["run_id"], identity["loans_parquet_sha256"], identity["cleaned_rows"]
                ):
                    raise ValueError("PostgreSQL load does not match the approved warehouse and Parquet")
                facts = {}
                for table, query in QUERIES.items():
                    cur.execute(query)
                    facts[table] = cur.fetchall()
                    print(f"{table}: {len(facts[table])} aggregate rows", flush=True)
                return facts
    except psycopg.OperationalError as exc:
        raise SystemExit(f"Read-only warehouse extraction failed ({type(exc).__name__}, SQLSTATE {exc.sqlstate})") from None


def supplementary_facts(digest):
    q20 = json.loads((POLICY_DIR / "q20_reconciliation.json").read_bytes())
    if digest != q20["policy_freeze_sha256"] or not q20["sql_python_exact_match"] or any(
        file_hash(POLICY_DIR / name) != expected for name, expected in q20["output_sha256"].items()
    ):
        raise ValueError("Locked holdout exports failed integrity verification")

    facts = {}
    for table, category, file, source in (
        ("Dev Income", "Income", "q03_risk_by_income_band.csv", "income_band"),
        ("Dev Purpose", "Purpose", "q05_risk_by_purpose.csv", "purpose"),
        ("Dev Region", "Region", "q07_regional_risk.csv", "addr_state"),
    ):
        groups = defaultdict(lambda: {"Loans": 0, "Funded USD": Decimal("0.00"), "Charge offs": 0})
        for row in read_csv(SQL_RESULTS / file):
            count = int(row["loans"])
            label = row[source]
            if table == "Dev Region" and count < 200:
                label = "Small states pooled"
            if table == "Dev Purpose" and count < 500:
                label = "Small purposes pooled"
            group = groups[int(row["term_months"]), label]
            group["Loans"] += count
            group["Funded USD"] += Decimal(row["funded_usd"])
            group["Charge offs"] += int(row["charged_off_count"])
        facts[table] = [{"Term": term, category: label, **row} for (term, label), row in sorted(groups.items())]

    columns = {
        "Eligible loans": ("eligible_loans", int), "Eligible funded USD": ("baseline_funded_usd", Decimal),
        "Baseline CO": ("baseline_charged_off", int), "Retained loans": ("retained_loans", int),
        "Retained funded USD": ("retained_funded_usd", Decimal), "Retained CO": ("retained_charged_off", int),
        "Excluded loans": ("excluded_loans", int), "Excluded funded USD": ("excluded_funded_usd", Decimal),
        "Excluded CO": ("excluded_charged_off", int), "Excluded signed loss USD": ("excluded_net_loss_proxy_usd", Decimal),
        "Excluded fully paid": ("excluded_fully_paid", int),
        "Excluded fully paid USD": ("excluded_fully_paid_funded_usd", Decimal),
        "Retained signed loss USD": ("retained_net_loss_proxy_usd", Decimal),
    }
    for table, source, exposed in (
        ("Dev Policy", "q19_development_policies.csv", "Scenario"),
        ("Holdout", "q20_holdout_policies.csv", "Window"),
    ):
        records = read_csv(POLICY_DIR / source)
        facts[table] = [
            {"Term": int(row["term_months"]),
             exposed: row["policy"] if exposed == "Scenario" else row["evaluation_window"],
             **{name: cast(row[key]) for name, (key, cast) in columns.items()}}
            for row in records if table != "Holdout" or row["policy"] != "retain_all"
        ]
    if len(facts["Dev Policy"]) != 18 or len(facts["Holdout"]) != 4:
        raise ValueError("Approved policy table grain changed")
    return facts


def totals(rows, field):
    return sum(row[field] for row in rows)


def near_four(value):
    return value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def reconcile(facts):
    kpi = {row["kpi_id"]: row["actual_value"]
           for row in json.loads((DOCS / "kpi_benchmarks.json").read_bytes())["kpis"]}
    q01, = read_csv(SQL_RESULTS / "q01_portfolio_kpis.csv")
    portfolio = facts["Portfolio"]
    checks = []

    def check(label, actual, *expected):
        if any(actual != reference for reference in expected):
            raise ValueError(f"{label}: dashboard aggregate differs from approved reference")
        checks.append({"check": label, "value": str(actual), "references_matched": len(expected)})

    for field, reference, name in (
        ("Loans", "total_loans", "KPI-01"), ("Requested USD", "requested_loan_amnt_usd", "KPI-02"),
        ("Funded USD", "funded_principal_usd", "KPI-03"), ("Outstanding USD", "out_prncp_usd", "KPI-04"),
        ("Signed net loss USD", "co_net_loss_proxy_usd", "KPI-08"),
    ):
        check(name, totals(portfolio, field), Decimal(kpi[name]), Decimal(q01[reference]))
    loans = Decimal(totals(portfolio, "Loans"))
    check("KPI-05a snapshot CO share percent", near_four(100 * totals(portfolio, "Charge offs") / loans),
          Decimal(kpi["KPI-05a"]), Decimal(q01["snapshot_co_share_pct"]))
    check("KPI-06 Default status rate percent", (100 * totals(portfolio, "Defaults") / loans).quantize(Decimal("0.000001")),
          Decimal(kpi["KPI-06"]), Decimal(q01["default_status_rate_pct"]))
    check("KPI-11 contractual weighted rate percent",
          near_four(totals(portfolio, "Weighted rate numerator") / totals(portfolio, "Funded USD")),
          Decimal(kpi["KPI-11"]), Decimal(q01["wavg_contractual_int_rate_pct"]))
    check("KPI-07 gross loss USD", totals(facts["Loss"], "Gross loss USD"), Decimal(kpi["KPI-07"]),
          Decimal(q01["co_gross_loss_proxy_usd"]))
    for row in read_csv(SQL_RESULTS / "q11_monthly_origination_trends.csv"):
        month = row["issue_date"][:7]
        subset = [r for r in portfolio if r["Month"] == month]
        check(f"Monthly funded USD {month}", totals(subset, "Funded USD"), Decimal(row["funded_usd"]))
    for row in read_csv(SQL_RESULTS / "q13_comparable_vintage_performance.csv"):
        if row["cohort_split"] != "dev":
            continue
        term, year = int(row["term_months"]), int(row["issue_year"])
        item, = [r for r in facts["Dev Vintage"] if r["Term"] == term and r["Year"] == year]
        check(f"Development vintage loans {term}m {year}", item["Loans"], int(row["total_loans"]))
        check(f"Development vintage CO percent {term}m {year}", near_four(Decimal(100 * item["Charge offs"]) / item["Loans"]),
              Decimal(row["dev_co_rate_pct_masked_holdout"]))
    for row in read_csv(SQL_RESULTS / "q14_loss_concentration_pareto.csv"):
        subset = [r for r in facts["Loss"] if r["Grade"] == row["grade"]]
        check(f"Grade {row['grade']} signed net loss", totals(subset, "Signed net loss USD"), Decimal(row["net_loss_proxy_usd"]))
    for row in read_csv(SQL_RESULTS / "q06_risk_by_term.csv"):
        term = int(row["term_months"])
        for table in ("Dev Risk", "Dev Income", "Dev Purpose", "Dev Region"):
            scope = [r for r in facts[table] if r["Term"] == term]
            check(f"{table} {term}m loans", totals(scope, "Loans"), int(row["dev_resolved_loans"]))
            check(f"{table} {term}m charge-offs", totals(scope, "Charge offs"), int(row["dev_co_count"]))
            check(f"{table} {term}m funded USD", totals(scope, "Funded USD"), Decimal(row["dev_funded_usd"]))
        scope = [r for r in facts["Dev Risk"] if r["Term"] == term]
        check(f"KPI-09 dev signed loss rate {term}m", near_four(100 * totals(scope, "Signed net loss USD") /
                                                               totals(scope, "Funded USD")),
              Decimal(row["dev_net_loss_rate_pct"]))
    return checks


def collect():
    identity = verify_pinned_dataset()
    design = design_config()
    freeze, digest, _ = verify_freeze(design, identity)
    facts = warehouse_facts(identity, design) | supplementary_facts(digest)
    checks = reconcile(facts)
    return facts, checks, freeze, digest
