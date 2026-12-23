# Phase 3, Task 3 — Transactional Bulk Loading Report

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 3, Task 3 — Transactional Bulk Loading  
**Database / User:** `loan_credit_risk` / `loan_analyst` (`PostgreSQL 19.0` on `localhost:5432`)  
**Load Run ID:** `bbabdf8f-2e94-4cfe-b3b6-d635287dcfc7`  
**Bound Cleaning Run ID:** `20261222T133151Z_97aedc5e` (`loans_cleaned.parquet` SHA-256 `893ea220...ec9d79`)  
**Overall Status:** **`PASS` (`SUCCESS`)**

---

## 1. Execution Summary

| Metric | Rolled-Back Sample Test | Production Load |
| :--- | ---: | ---: |
| Command | `src\load_warehouse.py --sample-rows 1000 --rollback-test` | `src\load_warehouse.py --batch-size 50000` |
| Rows copied to staging | `1,000` | **`2,260,668`** |
| Quarantine rows copied | `33` | **`33`** |
| Total duration | `5.70s` | **`604.09s`** (`10m 06s`) |
| Index build + `ANALYZE` duration | Deferred | **`36.50s`** |
| Peak RSS memory (approx.) | `395.94 MB` | **`790.79 MB`** |
| Final database size | — | **`1,767 MB`** (`1,853,192,735` B) |
| Free disk space preflight | — | `272.74 GiB` |
| Status | `ROLLED_BACK_OK` | **`SUCCESS`** |

---

## 2. Exact Table Row Counts

| Table | Expected | Actual | Status |
| :--- | ---: | ---: | :---: |
| `staging.loans_raw_clean` | `2,260,668` | `2,260,668` | **PASS** |
| `analytics.fact_loans` | `2,260,668` | `2,260,668` | **PASS** |
| `audit.non_loan_rows` | `33` | `33` | **PASS** |
| `analytics.dim_date` | `139` | `139` | **PASS** |
| `analytics.dim_grade` | `35` | `35` | **PASS** |
| `analytics.dim_status` | `9` | `9` | **PASS** |
| `analytics.dim_term` | `2` | `2` | **PASS** |
| `analytics.dim_geography` | `51` | `51` | **PASS** |
| `analytics.dim_purpose` | `14` | `14` | **PASS** |

---

## 3. Exact SQL-vs-Python Reconciliation (`$0.00` Tolerance)

- **Portfolio-wide sums (`loan_amnt`, `funded_amnt`, `out_prncp`, `total_rec_prncp`, `recoveries`, `collection_recovery_fee`):** **`portfolio_sums_exact_match = true`** (exact match against `docs/kpi_benchmarks.json`).
- **Standard `'Charged Off'` (`268,559` loans):** **`charged_off_sums_exact_match = true`** (exact match on `gross_principal_loss_proxy`, `recoveries`, `collection_recovery_fee`, `net_recovery_amount`, `net_principal_loss_proxy`, **`85`** `< -$0.01`, **`86`** `< $0.00`).
- **All 9 `loan_status_raw` counts:** Exact match (`FP: 1,076,751`, `Current: 878,317`, `CO: 268,559`, `Late 31-120: 21,467`, `Grace: 8,436`, `Late 16-30: 4,349`, `Legacy FP: 1,988`, `Legacy CO: 761`, `Default: 40`).
- **Frozen cohort structural counts (zero holdout rates exposed):**
  - `36m_dev`: `320,563` | `36m_holdout`: `283,173`
  - `60m_dev`: `17,517` | `60m_holdout`: `34,392`
  - `excluded`: `1,605,023` (total = `2,260,668`)
- **Governance views:**
  - `analytics.vw_policy_origination_features`: **`31` columns** (`5` metadata + `26` whitelist, **`0` blacklisted leakage columns**).
  - `analytics.vw_mature_resolved_cohorts`: **`655,488` rows** (`320,563 + 283,026 + 17,517 + 34,382`).
- **Deferred indexes (`sql/04_create_indexes.sql`):** All `7` indexes created and `ANALYZE` executed post-load.

---

## 4. Discrepancies & Next Step

- **Discrepancies:** **`0`** (zero dropped rows, zero duplicate IDs, zero constraint violations, exact `$0.00` financial reconciliation).
- **Security & Privacy:** Zero credentials exposed, zero borrower-level records displayed, zero holdout outcome rates exposed, production Parquet files untouched.
- **Next Step:** Await user approval to proceed to **Phase 3, Task 4** (canonical SQL business queries, `EXPLAIN ANALYZE` benchmarks, and cross-platform SQL-vs-Python KPI validation).
