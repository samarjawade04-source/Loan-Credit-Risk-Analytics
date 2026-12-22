"""Independent read-only validation of the PostgreSQL warehouse (Phase 3 Task 4).

Verifies exact Parquet-to-PostgreSQL loan_id set membership, foreign keys, constraints,
financial totals ($0.00 tolerance), signed proxies, governance views, all 7 indexes,
representative EXPLAIN ANALYZE plans, rerun protection, and rollback safety.

Zero credentials, borrower-level records, or holdout outcome rates are printed.
Usage:
  .venv\\Scripts\\python.exe src\\validate_warehouse.py
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from typing import Any

import pyarrow.parquet as pq
from psycopg.errors import CheckViolation

from db_config import PROJECT_ROOT, connect
from load_warehouse import LOANS_PARQUET, verify_preflight

BENCHMARK_JSON = PROJECT_ROOT / "docs" / "kpi_benchmarks.json"

EXPECTED_INDEXES: frozenset[str] = frozenset({
    "idx_fact_loans_issue_date",
    "idx_fact_loans_cohort_term",
    "idx_fact_loans_status",
    "idx_fact_loans_grade",
    "idx_fact_loans_purpose",
    "idx_fact_loans_state",
    "idx_fact_loans_co_partial",
})

LEAKAGE_BLACKLIST: frozenset[str] = frozenset({
    "loan_status_raw", "outcome_group", "is_resolved", "is_charged_off",
    "is_legacy_policy", "out_prncp", "total_pymnt", "total_rec_prncp",
    "total_rec_int", "total_rec_late_fee", "recoveries",
    "collection_recovery_fee", "last_pymnt_date", "next_pymnt_date",
    "last_credit_pull_date", "gross_principal_loss_proxy",
    "net_recovery_amount", "net_principal_loss_proxy",
})


def validate_id_membership(cur: Any) -> dict[str, Any]:
    """Exact loan_id set membership comparison between Parquet and fact_loans."""
    pq_ids: set[int] = set(pq.read_table(LOANS_PARQUET, columns=["loan_id"])["loan_id"].to_pylist())
    cur.execute("SELECT loan_id FROM analytics.fact_loans;")
    db_ids: set[int] = {r[0] for r in cur.fetchall()}

    missing_in_db = len(pq_ids - db_ids)
    extra_in_db = len(db_ids - pq_ids)
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT loan_id), COUNT(*) FILTER (WHERE loan_id IS NULL) FROM analytics.fact_loans;")
    total, uniq, nulls = cur.fetchone()

    assert missing_in_db == 0 and extra_in_db == 0
    assert total == uniq == len(pq_ids) == 2_260_668 and nulls == 0
    return {
        "parquet_ids": len(pq_ids),
        "db_ids": len(db_ids),
        "missing_in_db": missing_in_db,
        "extra_in_db": extra_in_db,
        "duplicates": total - uniq,
        "nulls": nulls,
    }


def validate_constraints_and_fks(cur: Any) -> dict[str, Any]:
    cur.execute("""
        SELECT contype, COUNT(*)
        FROM pg_constraint
        WHERE conrelid = 'analytics.fact_loans'::regclass
        GROUP BY contype
        ORDER BY contype;
    """)
    ctypes = {r[0]: int(r[1]) for r in cur.fetchall()}
    assert ctypes.get("p") == 1
    assert ctypes.get("f") == 6
    assert ctypes.get("c") == 11

    # Explicit orphan check across all 6 FKs
    fk_checks = [
        ("issue_date", "analytics.dim_date", "issue_date"),
        ("grade_key", "analytics.dim_grade", "grade_key"),
        ("status_key", "analytics.dim_status", "status_key"),
        ("term_key", "analytics.dim_term", "term_key"),
        ("state_key", "analytics.dim_geography", "state_key"),
        ("purpose_key", "analytics.dim_purpose", "purpose_key"),
    ]
    orphans = {}
    for fcol, dtable, dcol in fk_checks:
        cur.execute(
            f"SELECT COUNT(*) FROM analytics.fact_loans f "
            f"LEFT JOIN {dtable} d ON f.{fcol} = d.{dcol} WHERE d.{dcol} IS NULL;"
        )
        orphans[fcol] = int(cur.fetchone()[0])
    assert all(v == 0 for v in orphans.values())
    return {"fact_loans_constraints": ctypes, "fk_orphans": orphans}


def validate_financials_statuses_cohorts(cur: Any) -> dict[str, Any]:
    bench = json.loads(BENCHMARK_JSON.read_text(encoding="utf-8"))
    exp_p = bench["portfolio_financial_totals"]
    exp_c = bench["charged_off_financial_totals"]

    cur.execute("""
        SELECT SUM(loan_amnt), SUM(funded_amnt), SUM(out_prncp),
               SUM(total_rec_prncp), SUM(recoveries), SUM(collection_recovery_fee)
        FROM analytics.fact_loans;
    """)
    vals = [str(v) for v in cur.fetchone()]
    keys = ("loan_amnt", "funded_amnt", "out_prncp", "total_rec_prncp", "recoveries_all_loans", "collection_recovery_fee_all_loans")
    for k, v in zip(keys, vals):
        assert v == exp_p[k], f"Portfolio {k}: {v} != {exp_p[k]}"

    cur.execute("""
        SELECT COUNT(*),
               SUM(f.gross_principal_loss_proxy), SUM(f.recoveries),
               SUM(f.collection_recovery_fee), SUM(f.net_recovery_amount),
               SUM(f.net_principal_loss_proxy),
               COUNT(*) FILTER (WHERE f.net_principal_loss_proxy < -0.01),
               COUNT(*) FILTER (WHERE f.net_principal_loss_proxy < 0)
        FROM analytics.fact_loans f
        JOIN analytics.dim_status s ON f.status_key = s.status_key
        WHERE s.loan_status_raw = 'Charged Off';
    """)
    co_cnt, co_g, co_r, co_f, co_nr, co_nl, lt_m001, lt_0 = cur.fetchone()
    assert co_cnt == exp_c["loan_count"]
    assert str(co_g) == exp_c["gross_principal_loss_proxy"]
    assert str(co_r) == exp_c["recoveries"]
    assert str(co_f) == exp_c["collection_recovery_fee"]
    assert str(co_nr) == exp_c["net_recovery_amount"]
    assert str(co_nl) == exp_c["net_principal_loss_proxy_signed"]
    assert int(lt_m001) == exp_c["neg_net_loss_lt_m001_count"]
    assert int(lt_0) == exp_c["neg_net_loss_lt_0_count"]

    # Non-CO proxy columns must be strictly NULL
    cur.execute("""
        SELECT COUNT(*)
        FROM analytics.fact_loans f
        JOIN analytics.dim_status s ON f.status_key = s.status_key
        WHERE s.loan_status_raw <> 'Charged Off'
          AND (f.gross_principal_loss_proxy IS NOT NULL
               OR f.net_recovery_amount IS NOT NULL
               OR f.net_principal_loss_proxy IS NOT NULL);
    """)
    non_co_non_null = int(cur.fetchone()[0])
    assert non_co_non_null == 0

    # Status counts
    cur.execute("""
        SELECT s.loan_status_raw, COUNT(*)
        FROM analytics.fact_loans f
        JOIN analytics.dim_status s ON f.status_key = s.status_key
        GROUP BY 1 ORDER BY 1;
    """)
    actual_status = {r[0]: int(r[1]) for r in cur.fetchall()}
    assert sum(actual_status.values()) == 2_260_668

    # Cohort structural counts only (NO holdout outcome rates)
    cur.execute("""
        SELECT CASE WHEN f.cohort_split = 'excluded' THEN 'excluded'
                    ELSE t.term_months::text || 'm_' || f.cohort_split END,
               COUNT(*)
        FROM analytics.fact_loans f
        JOIN analytics.dim_term t ON f.term_key = t.term_key
        GROUP BY 1 ORDER BY 1;
    """)
    actual_cohorts = {r[0]: int(r[1]) for r in cur.fetchall()}
    exp_cohorts = {r["cohort_key"]: r["total_chronological"] for r in bench["cohort_reconciliation"]}
    assert actual_cohorts == exp_cohorts

    return {
        "portfolio_sums_exact_match": True,
        "charged_off_sums_exact_match": True,
        "neg_lt_m001": int(lt_m001),
        "neg_lt_0": int(lt_0),
        "non_co_non_null_proxies": non_co_non_null,
        "status_counts": actual_status,
        "cohort_counts": actual_cohorts,
    }


def validate_views(cur: Any) -> dict[str, Any]:
    cur.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'analytics' AND table_name = 'vw_policy_origination_features';
    """)
    pcols = {r[0] for r in cur.fetchall()}
    leaked = sorted(pcols & LEAKAGE_BLACKLIST)
    assert len(pcols) == 31 and not leaked

    cur.execute("""
        SELECT COUNT(*),
               COUNT(*) FILTER (WHERE is_legacy_policy = TRUE),
               COUNT(*) FILTER (WHERE is_resolved = FALSE)
        FROM analytics.vw_mature_resolved_cohorts;
    """)
    mr_rows, mr_leg, mr_unres = cur.fetchone()
    assert mr_rows == 655_488 and mr_leg == 0 and mr_unres == 0
    return {
        "policy_view_cols": len(pcols),
        "leaked_cols": leaked,
        "mature_resolved_rows": int(mr_rows),
        "mature_resolved_legacy": int(mr_leg),
        "mature_resolved_unresolved": int(mr_unres),
    }


def validate_indexes_and_explain(cur: Any) -> dict[str, Any]:
    cur.execute("""
        SELECT indexname
        FROM pg_indexes
        WHERE schemaname = 'analytics' AND tablename = 'fact_loans';
    """)
    actual_idx = {r[0] for r in cur.fetchall()}
    missing = sorted(EXPECTED_INDEXES - actual_idx)
    assert not missing, f"Missing indexes: {missing}"

    plans: dict[str, list[str]] = {}
    queries = {
        "q01_portfolio_summary": (
            "EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) "
            "SELECT COUNT(*), SUM(funded_amnt), SUM(out_prncp) FROM analytics.fact_loans;"
        ),
        "q11_monthly_trend_indexed": (
            "EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) "
            "SELECT issue_date, COUNT(*) FROM analytics.fact_loans "
            "WHERE issue_date >= '2018-01-01' GROUP BY issue_date ORDER BY issue_date;"
        ),
        "q14_co_partial_index": (
            "EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) "
            "SELECT grade_key, SUM(net_principal_loss_proxy) FROM analytics.fact_loans "
            "WHERE gross_principal_loss_proxy IS NOT NULL GROUP BY grade_key ORDER BY grade_key;"
        ),
    }
    for name, sql in queries.items():
        cur.execute(sql)
        lines = [r[0] for r in cur.fetchall()]
        # Capture top plan node + Execution Time line concisely
        plans[name] = [lines[0], lines[-1]]
    return {"indexes_present": sorted(EXPECTED_INDEXES), "explain_highlights": plans}


def validate_rerun_protection_and_rollback(conn: Any) -> dict[str, Any]:
    # 1. Rerun protection: verify_preflight must raise when tables are non-empty and allow_reload=False
    blocked = False
    try:
        verify_preflight(conn, allow_reload=False, rollback_test=False)
    except RuntimeError as exc:
        if "not empty" in str(exc):
            blocked = True
        else:
            raise
    assert blocked, "Rerun protection failed to block non-empty target tables"

    # Exercise the live constraint definition in a session-local copy.
    with conn.cursor() as cur:
        cur.execute("CREATE TEMP TABLE phase_audit_term (LIKE analytics.dim_term INCLUDING CONSTRAINTS) ON COMMIT DROP")
    try:
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("INSERT INTO pg_temp.phase_audit_term VALUES (98, '36 months', 36)")
            cur.execute("INSERT INTO pg_temp.phase_audit_term VALUES (99, '48 months', 48)")
    except CheckViolation:
        pass
    else:
        raise AssertionError("CHECK constraint failed to reject invalid term_months=48")

    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM pg_temp.phase_audit_term")
        assert cur.fetchone()[0] == 0, "Savepoint rollback left a temporary term row"
        cur.execute("SELECT COUNT(*) FROM analytics.dim_term;")
        term_cnt = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM analytics.fact_loans;")
        fact_cnt = int(cur.fetchone()[0])
    assert term_cnt == 2 and fact_cnt == 2_260_668
    return {"rerun_protection_blocked": blocked, "rollback_safety_ok": True, "fact_rows_after": fact_cnt}


def run_all() -> dict[str, Any]:
    with connect() as conn:
        with conn.cursor() as cur:
            ids = validate_id_membership(cur)
            fks = validate_constraints_and_fks(cur)
            fin = validate_financials_statuses_cohorts(cur)
            views = validate_views(cur)
            idx = validate_indexes_and_explain(cur)
        safety = validate_rerun_protection_and_rollback(conn)

    return {
        "status": "PASS",
        "id_membership": ids,
        "constraints_and_fks": fks,
        "financials_statuses_cohorts": fin,
        "governance_views": views,
        "indexes_and_explain": idx,
        "safety_checks": safety,
    }


if __name__ == "__main__":
    try:
        print(json.dumps(run_all(), indent=2))
    except Exception as exc:
        print(f"WAREHOUSE VALIDATION FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
