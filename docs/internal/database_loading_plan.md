# Transactional Bulk Loading Plan (`2,260,668` Loans)

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 3, Task 1 — Loading Architecture (NOT Yet Executed)  
**Source:** `data/processed/loans_cleaned.parquet` (`150.4 MB`, `46` row groups, `72` cols) + `audit_non_loan_rows.parquet` (`33` rows)

---

## 1. Execution Sequence (Single Transaction per Stage, Idempotent)

1. **Pre-Flight Verification:**
   - Load credentials from local `.env` via `python-dotenv` (never hardcoded or logged).
   - Verify `loans_cleaned.parquet` SHA-256 (`893ea220dab653e0f0c318e6c1fcc1a35a234dcc0cbd939a493aa84188ec9d79`) and `audit_non_loan_rows.parquet` SHA-256 (`3f1d3aafeafb262cf0aca3379d3a0cb036e99fbd0323006b5a6de424172857d0`).
   - Record start row in `audit.load_runs` (`status = 'RUNNING'`).
2. **Truncate & Stream `COPY` into `staging.loans_raw_clean`:**
   - `staging.loans_raw_clean` is `UNLOGGED` with **no secondary indexes or FKs** during load for maximum throughput.
   - Iterate `pq.ParquetFile.iter_batches(batch_size=50_000)` (~`46` batches, keeping Python RSS well under `500 MB`).
   - Stream each batch via `psycopg` `COPY ... FROM STDIN` (`format=text`, explicit NULL marker `\N`, exact string formatting of `Decimal` values so zero float rounding occurs).
   - Run inside a single transaction (`COMMIT` only after all `2,260,668` rows load cleanly; `ROLLBACK` on any exception).
3. **Load `audit.non_loan_rows`:**
   - Transactional insert of all `33` rows from `audit_non_loan_rows.parquet`; assert `COUNT(*) = 33`.
4. **Populate Dimensions (Idempotent Upserts):**
   - `INSERT ... SELECT DISTINCT ... ON CONFLICT DO NOTHING` into `dim_date`, `dim_grade`, `dim_status`, `dim_term`, `dim_geography`, `dim_purpose`.
   - Assert exact expected row counts (`139`, `35`, `9`, `2`, `51`, `14`).
5. **Load `analytics.fact_loans` (Drop/Defer Non-PK Indexes):**
   - Within one transaction: `TRUNCATE analytics.fact_loans;` (only during approved full reload) + `INSERT INTO analytics.fact_loans SELECT ... FROM staging.loans_raw_clean JOIN dims ...`.
   - Assert `COUNT(*) = 2,260,668` and `COUNT(DISTINCT loan_id) = 2,260,668`.
6. **Build Secondary Indexes, Views & `ANALYZE`:**
   - Create the `7` planned indexes (including partial CO index).
   - Create `analytics.vw_policy_origination_features` and `analytics.vw_mature_resolved_cohorts`.
   - Run `ANALYZE analytics.fact_loans;` and dimension tables so PostgreSQL planner statistics are exact for `EXPLAIN ANALYZE`.
7. **Post-Load SQL-vs-Python Reconciliation & Manifest Update:**
   - Reconcile exact counts, `loan_status` breakdown, DQ flags, cohorts, and all `DECIMAL(14,2)` financial sums against `docs/kpi_benchmarks.json` (`$0.00` tolerance for counts & USD sums; `±0.0001 pct pts` for percentages).
   - Update `audit.load_runs` to `status = 'SUCCESS'`; optionally `TRUNCATE staging.loans_raw_clean` after sign-off to reclaim disk space.

---

## 2. Failure Recovery & Safety Guarantees

- **Atomicity:** Any `COPY`, constraint, FK, or reconciliation failure rolls back the active transaction and marks `audit.load_runs.status = 'FAILED'`.
- **Re-runnability:** Because `staging` and `fact_loans` are loaded from the immutable SHA-256-verified Parquet files, a clean rerun is 100% deterministic.
- **Memory & Disk Footprint:** Peak Python RSS `~350–500 MB`; estimated PostgreSQL storage `~1.0–1.5 GB` including indexes (vs. `~274 GiB` free disk space).
- **Security:** Least-privilege `analytics_reader` role option for future Power BI read-only access (Phase 3/4).
