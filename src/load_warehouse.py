"""Bounded-memory transactional bulk loader for PostgreSQL warehouse (Phase 3 Task 3).

Streams data/processed/loans_cleaned.parquet (2,260,668 rows, 72 cols) in PyArrow
batches via psycopg COPY FROM STDIN into staging.loans_raw_clean, loads quarantine
records into audit.non_loan_rows, populates 6 dimensions and analytics.fact_loans,
creates deferred secondary indexes (sql/04_create_indexes.sql), runs ANALYZE, and
reconciles counts/sums/views against docs/kpi_benchmarks.json.

Credentials loaded strictly from local .env via src/db_config.py (never logged).
Usage:
  .venv\\Scripts\\python.exe src\\load_warehouse.py --sample-rows 1000 --rollback-test
  .venv\\Scripts\\python.exe src\\load_warehouse.py --batch-size 50000
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import time
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import psutil
import pyarrow.parquet as pq

from db_config import PROJECT_ROOT, connect

LOANS_PARQUET = PROJECT_ROOT / "data" / "processed" / "loans_cleaned.parquet"
AUDIT_PARQUET = PROJECT_ROOT / "data" / "processed" / "audit_non_loan_rows.parquet"
MANIFEST_JSON = PROJECT_ROOT / "data" / "processed" / "cleaning_run_manifest.json"
BENCHMARK_JSON = PROJECT_ROOT / "docs" / "kpi_benchmarks.json"
INDEXES_SQL = PROJECT_ROOT / "sql" / "04_create_indexes.sql"

EXPECTED_LOANS_SHA256 = "893ea220dab653e0f0c318e6c1fcc1a35a234dcc0cbd939a493aa84188ec9d79"
EXPECTED_AUDIT_SHA256 = "3f1d3aafeafb262cf0aca3379d3a0cb036e99fbd0323006b5a6de424172857d0"
EXPECTED_CLEANING_RUN_ID = "20261222T133151Z_97aedc5e"
EXPECTED_CLEANED_ROWS = 2_260_668
EXPECTED_AUDIT_ROWS = 33
EXPECTED_COLS = 72


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


def _fmt_cell(val: Any) -> Any:
    """Pass exact Python types cleanly to psycopg COPY writer (None -> SQL NULL)."""
    if val is None:
        return None
    if isinstance(val, (Decimal, int, float, bool, date, str)):
        return val
    return str(val)


def verify_preflight(conn: Any, *, allow_reload: bool, rollback_test: bool) -> dict[str, Any]:
    loans_sha = sha256_file(LOANS_PARQUET)
    audit_sha = sha256_file(AUDIT_PARQUET)
    if loans_sha != EXPECTED_LOANS_SHA256:
        raise ValueError(f"loans_cleaned.parquet SHA-256 mismatch: {loans_sha}")
    if audit_sha != EXPECTED_AUDIT_SHA256:
        raise ValueError(f"audit_non_loan_rows.parquet SHA-256 mismatch: {audit_sha}")

    free_gib = round(shutil.disk_usage(PROJECT_ROOT).free / (1024**3), 2)
    if free_gib < 5.0:
        raise RuntimeError(f"Insufficient disk space: {free_gib} GiB free")

    pf = pq.ParquetFile(LOANS_PARQUET)
    if len(pf.schema_arrow) != EXPECTED_COLS:
        raise ValueError(f"Expected {EXPECTED_COLS} columns, got {len(pf.schema_arrow)}")

    with conn.cursor() as cur:
        cur.execute("SELECT current_database(), current_user;")
        db_name, db_user = cur.fetchone()
        if db_name != "loan_credit_risk":
            raise ValueError(f"Unexpected database: {db_name}")

        cur.execute(
            "SELECT COUNT(*) FROM information_schema.columns "
            "WHERE table_schema = 'staging' AND table_name = 'loans_raw_clean';"
        )
        stg_cols = cur.fetchone()[0]
        if stg_cols != EXPECTED_COLS:
            raise ValueError(f"staging.loans_raw_clean column count {stg_cols} != {EXPECTED_COLS}")

        # Verify target tables are empty unless --allow-reload
        counts: dict[str, int] = {}
        for tbl in ("staging.loans_raw_clean", "analytics.fact_loans", "audit.non_loan_rows"):
            cur.execute(f"SELECT COUNT(*) FROM {tbl};")
            counts[tbl] = int(cur.fetchone()[0])
        if not rollback_test and not allow_reload and any(v > 0 for v in counts.values()):
            raise RuntimeError(f"Target tables are not empty: {counts}. Pass --allow-reload to truncate.")

    return {
        "database": db_name,
        "user": db_user,
        "free_gib": free_gib,
        "loans_sha256": loans_sha,
        "audit_sha256": audit_sha,
        "initial_counts": counts,
    }


def _populate_dimensions_and_fact(cur: Any) -> dict[str, int]:
    # 1. dim_date
    cur.execute("""
        INSERT INTO analytics.dim_date (issue_date, issue_year, issue_month, issue_quarter, vintage)
        SELECT DISTINCT issue_date, issue_year, issue_month, issue_quarter, vintage
        FROM staging.loans_raw_clean
        ORDER BY issue_date
        ON CONFLICT (issue_date) DO NOTHING;
    """)

    # 2. dim_grade (deterministic alphabetical rank A1=1..G5=35)
    cur.execute("""
        INSERT INTO analytics.dim_grade (grade_key, grade, sub_grade, grade_rank)
        SELECT ROW_NUMBER() OVER (ORDER BY sub_grade)::SMALLINT,
               grade,
               sub_grade,
               ROW_NUMBER() OVER (ORDER BY sub_grade)::SMALLINT
        FROM (SELECT DISTINCT grade, sub_grade FROM staging.loans_raw_clean) AS g
        ON CONFLICT (sub_grade) DO NOTHING;
    """)

    # 3. dim_status
    cur.execute("""
        INSERT INTO analytics.dim_status (
            status_key, loan_status_raw, outcome_group, is_resolved, is_charged_off, is_legacy_policy
        )
        SELECT ROW_NUMBER() OVER (ORDER BY loan_status_raw)::SMALLINT,
               loan_status_raw,
               outcome_group,
               is_resolved,
               is_charged_off,
               is_legacy_policy
        FROM (
            SELECT DISTINCT loan_status_raw, outcome_group, is_resolved, is_charged_off, is_legacy_policy
            FROM staging.loans_raw_clean
        ) AS s
        ON CONFLICT (loan_status_raw) DO NOTHING;
    """)

    # 4. dim_term
    cur.execute("""
        INSERT INTO analytics.dim_term (term_key, term_raw, term_months)
        SELECT ROW_NUMBER() OVER (ORDER BY term_months)::SMALLINT,
               term_raw,
               term_months
        FROM (SELECT DISTINCT term_raw, term_months FROM staging.loans_raw_clean) AS t
        ON CONFLICT (term_months) DO NOTHING;
    """)

    # 5. dim_geography
    cur.execute("""
        INSERT INTO analytics.dim_geography (state_key, addr_state)
        SELECT ROW_NUMBER() OVER (ORDER BY addr_state)::SMALLINT,
               addr_state
        FROM (SELECT DISTINCT addr_state FROM staging.loans_raw_clean) AS geo
        ON CONFLICT (addr_state) DO NOTHING;
    """)

    # 6. dim_purpose
    cur.execute("""
        INSERT INTO analytics.dim_purpose (purpose_key, purpose)
        SELECT ROW_NUMBER() OVER (ORDER BY purpose)::SMALLINT,
               purpose
        FROM (SELECT DISTINCT purpose FROM staging.loans_raw_clean) AS p
        ON CONFLICT (purpose) DO NOTHING;
    """)

    # 7. fact_loans (1:1 from staging joined to dimensions; zero drops/dups)
    cur.execute("""
        INSERT INTO analytics.fact_loans (
            loan_id, issue_date, grade_key, status_key, term_key, state_key, purpose_key,
            loan_amnt, funded_amnt, funded_amnt_inv, int_rate, installment,
            emp_length_raw, home_ownership, annual_inc, verification_status,
            dti, delinq_2yrs, earliest_cr_line, fico_range_low, fico_range_high,
            inq_last_6mths, open_acc, pub_rec, revol_bal, revol_util, total_acc,
            initial_list_status, application_type,
            out_prncp, total_pymnt, total_rec_prncp, total_rec_int, total_rec_late_fee,
            recoveries, collection_recovery_fee,
            last_pymnt_date, next_pymnt_date, last_credit_pull_date,
            income_band, dti_band, loan_size_band, loan_to_income_ratio, lti_band,
            emp_length_clean, emp_length_years, fico_midpoint, credit_history_months,
            policy_feature_eligible,
            gross_principal_loss_proxy, net_recovery_amount, net_principal_loss_proxy,
            flag_dti_negative, flag_dti_eq_999, flag_dti_gt_100,
            flag_inc_zero, flag_inc_gt_1m, flag_lti_undefined, flag_pull_before_issue,
            is_mature_cohort, cohort_split, is_sept_buffer_eligible
        )
        SELECT
            s.loan_id,
            s.issue_date,
            g.grade_key,
            st.status_key,
            t.term_key,
            geo.state_key,
            p.purpose_key,
            s.loan_amnt, s.funded_amnt, s.funded_amnt_inv, s.int_rate, s.installment,
            s.emp_length_raw, s.home_ownership, s.annual_inc, s.verification_status,
            s.dti, s.delinq_2yrs, s.earliest_cr_line, s.fico_range_low, s.fico_range_high,
            s.inq_last_6mths, s.open_acc, s.pub_rec, s.revol_bal, s.revol_util, s.total_acc,
            s.initial_list_status, s.application_type,
            s.out_prncp, s.total_pymnt, s.total_rec_prncp, s.total_rec_int, s.total_rec_late_fee,
            s.recoveries, s.collection_recovery_fee,
            s.last_pymnt_date, s.next_pymnt_date, s.last_credit_pull_date,
            s.income_band, s.dti_band, s.loan_size_band, s.loan_to_income_ratio, s.lti_band,
            s.emp_length_clean, s.emp_length_years, s.fico_midpoint, s.credit_history_months,
            s.policy_feature_eligible,
            s.gross_principal_loss_proxy, s.net_recovery_amount, s.net_principal_loss_proxy,
            s.flag_dti_negative, s.flag_dti_eq_999, s.flag_dti_gt_100,
            s.flag_inc_zero, s.flag_inc_gt_1m, s.flag_lti_undefined, s.flag_pull_before_issue,
            s.is_mature_cohort, s.cohort_split, s.is_sept_buffer_eligible
        FROM staging.loans_raw_clean AS s
        JOIN analytics.dim_grade AS g ON s.sub_grade = g.sub_grade
        JOIN analytics.dim_status AS st ON s.loan_status_raw = st.loan_status_raw
        JOIN analytics.dim_term AS t ON s.term_months = t.term_months
        JOIN analytics.dim_geography AS geo ON s.addr_state = geo.addr_state
        JOIN analytics.dim_purpose AS p ON s.purpose = p.purpose;
    """)

    counts: dict[str, int] = {}
    for tbl in (
        "analytics.dim_date", "analytics.dim_grade", "analytics.dim_status",
        "analytics.dim_term", "analytics.dim_geography", "analytics.dim_purpose",
        "analytics.fact_loans", "staging.loans_raw_clean", "audit.non_loan_rows",
    ):
        cur.execute(f"SELECT COUNT(*) FROM {tbl};")
        counts[tbl] = int(cur.fetchone()[0])
    return counts


def reconcile_against_benchmarks(cur: Any) -> dict[str, Any]:
    bench = json.loads(BENCHMARK_JSON.read_text(encoding="utf-8"))
    exp_port = bench["portfolio_financial_totals"]
    exp_co = bench["charged_off_financial_totals"]

    cur.execute("""
        SELECT COUNT(*), COUNT(DISTINCT loan_id),
               SUM(loan_amnt), SUM(funded_amnt), SUM(out_prncp),
               SUM(total_rec_prncp), SUM(recoveries), SUM(collection_recovery_fee)
        FROM analytics.fact_loans;
    """)
    row_cnt, uniq_cnt, la, fa, op, trp, rec_all, fee_all = cur.fetchone()
    assert row_cnt == EXPECTED_CLEANED_ROWS and uniq_cnt == EXPECTED_CLEANED_ROWS
    assert str(la) == exp_port["loan_amnt"], f"loan_amnt {la} != {exp_port['loan_amnt']}"
    assert str(fa) == exp_port["funded_amnt"], f"funded_amnt {fa} != {exp_port['funded_amnt']}"
    assert str(op) == exp_port["out_prncp"], f"out_prncp {op} != {exp_port['out_prncp']}"
    assert str(trp) == exp_port["total_rec_prncp"], f"total_rec_prncp {trp}"
    assert str(rec_all) == exp_port["recoveries_all_loans"], f"recoveries {rec_all}"
    assert str(fee_all) == exp_port["collection_recovery_fee_all_loans"], f"fee {fee_all}"

    cur.execute("""
        SELECT COUNT(*),
               SUM(f.gross_principal_loss_proxy),
               SUM(f.recoveries),
               SUM(f.collection_recovery_fee),
               SUM(f.net_recovery_amount),
               SUM(f.net_principal_loss_proxy),
               SUM(CASE WHEN f.net_principal_loss_proxy < -0.01 THEN 1 ELSE 0 END),
               SUM(CASE WHEN f.net_principal_loss_proxy < 0 THEN 1 ELSE 0 END)
        FROM analytics.fact_loans AS f
        JOIN analytics.dim_status AS s ON f.status_key = s.status_key
        WHERE s.loan_status_raw = 'Charged Off';
    """)
    co_cnt, co_g, co_r, co_f, co_nr, co_nl, neg_m001, neg_0 = cur.fetchone()
    assert co_cnt == exp_co["loan_count"]
    assert str(co_g) == exp_co["gross_principal_loss_proxy"]
    assert str(co_r) == exp_co["recoveries"]
    assert str(co_f) == exp_co["collection_recovery_fee"]
    assert str(co_nr) == exp_co["net_recovery_amount"]
    assert str(co_nl) == exp_co["net_principal_loss_proxy_signed"]
    assert int(neg_m001) == exp_co["neg_net_loss_lt_m001_count"]
    assert int(neg_0) == exp_co["neg_net_loss_lt_0_count"]

    # Status counts
    cur.execute("""
        SELECT s.loan_status_raw, COUNT(*)
        FROM analytics.fact_loans AS f
        JOIN analytics.dim_status AS s ON f.status_key = s.status_key
        GROUP BY s.loan_status_raw
        ORDER BY 1;
    """)
    status_counts = {r[0]: int(r[1]) for r in cur.fetchall()}

    # Cohort structural counts (NO holdout outcome rates!)
    cur.execute("""
        SELECT CASE WHEN f.cohort_split = 'excluded' THEN 'excluded'
                    ELSE t.term_months::text || 'm_' || f.cohort_split END AS ck,
               COUNT(*)
        FROM analytics.fact_loans AS f
        JOIN analytics.dim_term AS t ON f.term_key = t.term_key
        GROUP BY 1
        ORDER BY 1;
    """)
    cohort_counts = {r[0]: int(r[1]) for r in cur.fetchall()}
    exp_cohorts = {r["cohort_key"]: r["total_chronological"] for r in bench["cohort_reconciliation"]}
    assert cohort_counts == exp_cohorts, f"Cohort mismatch: {cohort_counts} != {exp_cohorts}"

    # Governance view verification (5 metadata + 26 whitelist = 31 cols, 0 leakage)
    cur.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'analytics' AND table_name = 'vw_policy_origination_features'
        ORDER BY ordinal_position;
    """)
    policy_cols = [r[0] for r in cur.fetchall()]
    assert len(policy_cols) == 31, f"Expected 31 cols in policy view, got {len(policy_cols)}"

    cur.execute("SELECT COUNT(*) FROM analytics.vw_mature_resolved_cohorts;")
    mature_resolved_cnt = int(cur.fetchone()[0])

    cur.execute("SELECT pg_database_size(current_database()), pg_size_pretty(pg_database_size(current_database()));")
    db_bytes, db_pretty = cur.fetchone()

    return {
        "portfolio_sums_exact_match": True,
        "charged_off_sums_exact_match": True,
        "status_counts": status_counts,
        "cohort_counts": cohort_counts,
        "policy_view_column_count": len(policy_cols),
        "mature_resolved_view_rows": mature_resolved_cnt,
        "db_size_bytes": int(db_bytes),
        "db_size_pretty": db_pretty,
    }


def run_load(*, batch_size: int, sample_rows: int | None, rollback_test: bool, allow_reload: bool) -> dict[str, Any]:
    t0 = time.perf_counter()
    proc = psutil.Process(os.getpid())
    peak_rss_mb = proc.memory_info().rss / (1024 * 1024)
    load_run_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)

    with connect() as conn:
        preflight = verify_preflight(conn, allow_reload=allow_reload, rollback_test=rollback_test)
        pf = pq.ParquetFile(LOANS_PARQUET)
        col_names = pf.schema_arrow.names
        copy_sql = f"COPY staging.loans_raw_clean ({', '.join(col_names)}) FROM STDIN"

        audit_tbl = pq.read_table(AUDIT_PARQUET)
        audit_cols = audit_tbl.schema.names
        audit_copy_sql = f"COPY audit.non_loan_rows ({', '.join(audit_cols)}) FROM STDIN"

        copied = 0
        try:
            with conn.cursor() as cur:
                if not rollback_test:
                    cur.execute(
                        "INSERT INTO audit.load_runs (load_run_id, cleaning_run_id, loans_parquet_sha256, status, started_at) "
                        "VALUES (%s, %s, %s, 'RUNNING', %s);",
                        (load_run_id, EXPECTED_CLEANING_RUN_ID, preflight["loans_sha256"], started_at),
                    )
                    if allow_reload:
                        cur.execute("TRUNCATE TABLE analytics.fact_loans, staging.loans_raw_clean, audit.non_loan_rows CASCADE;")

                # Stream Parquet batches via psycopg COPY
                with cur.copy(copy_sql) as copy:
                    for batch in pf.iter_batches(batch_size=batch_size):
                        cols = [batch.column(i).to_pylist() for i in range(len(col_names))]
                        n = batch.num_rows
                        for i in range(n):
                            if sample_rows is not None and copied >= sample_rows:
                                break
                            copy.write_row([_fmt_cell(c[i]) for c in cols])
                            copied += 1
                        peak_rss_mb = max(peak_rss_mb, proc.memory_info().rss / (1024 * 1024))
                        if sample_rows is not None and copied >= sample_rows:
                            break

                # Quarantine rows
                with cur.copy(audit_copy_sql) as acopy:
                    acols = [audit_tbl.column(i).to_pylist() for i in range(len(audit_cols))]
                    for i in range(audit_tbl.num_rows):
                        acopy.write_row([_fmt_cell(c[i]) for c in acols])

                counts = _populate_dimensions_and_fact(cur)

                if rollback_test:
                    conn.rollback()
                    return {
                        "mode": "ROLLBACK_TEST",
                        "sample_rows_copied": copied,
                        "counts_inside_tx": counts,
                        "duration_seconds": round(time.perf_counter() - t0, 2),
                        "peak_rss_mb_approx": round(peak_rss_mb, 2),
                        "status": "ROLLED_BACK_OK",
                    }

                assert counts["staging.loans_raw_clean"] == EXPECTED_CLEANED_ROWS
                assert counts["analytics.fact_loans"] == EXPECTED_CLEANED_ROWS
                assert counts["audit.non_loan_rows"] == EXPECTED_AUDIT_ROWS

                cur.execute(
                    "UPDATE audit.load_runs SET rows_loaded = %s, status = 'SUCCESS', completed_at = %s WHERE load_run_id = %s;",
                    (counts["analytics.fact_loans"], datetime.now(timezone.utc), load_run_id),
                )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            if not rollback_test:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO audit.load_runs (load_run_id, cleaning_run_id, loans_parquet_sha256, rows_loaded, status, started_at, completed_at, notes) "
                        "VALUES (%s, %s, %s, %s, 'FAILED', %s, %s, %s) "
                        "ON CONFLICT (load_run_id) DO UPDATE SET status='FAILED', completed_at=EXCLUDED.completed_at, notes=EXCLUDED.notes;",
                        (load_run_id, EXPECTED_CLEANING_RUN_ID, preflight["loans_sha256"], copied, started_at, datetime.now(timezone.utc), str(exc)[:500]),
                    )
                conn.commit()
            raise

        # Post-load deferred indexes + ANALYZE + exact reconciliation
        t_idx = time.perf_counter()
        with conn.cursor() as cur:
            cur.execute(INDEXES_SQL.read_text(encoding="utf-8"))
            cur.execute("ANALYZE analytics.fact_loans;")
            cur.execute("ANALYZE analytics.dim_date, analytics.dim_grade, analytics.dim_status, analytics.dim_term, analytics.dim_geography, analytics.dim_purpose;")
        conn.commit()
        idx_seconds = round(time.perf_counter() - t_idx, 2)

        with conn.cursor() as cur:
            recon = reconcile_against_benchmarks(cur)

        return {
            "mode": "PRODUCTION_LOAD",
            "load_run_id": load_run_id,
            "cleaning_run_id": EXPECTED_CLEANING_RUN_ID,
            "preflight": preflight,
            "table_counts": counts,
            "index_and_analyze_seconds": idx_seconds,
            "total_duration_seconds": round(time.perf_counter() - t0, 2),
            "peak_rss_mb_approx": round(peak_rss_mb, 2),
            "reconciliation": recon,
            "status": "SUCCESS",
        }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-size", type=int, default=50_000)
    ap.add_argument("--sample-rows", type=int, default=None)
    ap.add_argument("--rollback-test", action="store_true")
    ap.add_argument("--allow-reload", action="store_true")
    args = ap.parse_args()
    res = run_load(
        batch_size=args.batch_size,
        sample_rows=args.sample_rows,
        rollback_test=args.rollback_test,
        allow_reload=args.allow_reload,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
