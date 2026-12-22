# PostgreSQL Warehouse Schema Design

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 3, Task 1 — Design Specification (NOT Yet Created)  
**Target Engine:** PostgreSQL `19.0` (`loan_credit_risk` database, schemas: `staging`, `analytics`, `audit`)  
**Source Dataset:** `data/processed/loans_cleaned.parquet` (`2,260,668` rows, `72` columns, Run ID `20261222T133151Z_97aedc5e`, SHA-256 `893ea220...ec9d79`)

---

## 1. Schema Architecture (Star Schema + Staging + Audit)

```mermaid
flowchart LR
    P["loans_cleaned.parquet (72 cols, 2.26M rows)"] --> S["staging.loans_raw_clean"]
    A["audit_non_loan_rows.parquet (33 rows)"] --> AQ["audit.non_loan_rows"]
    S --> DD["analytics.dim_date"]
    S --> DG["analytics.dim_grade"]
    S --> DS["analytics.dim_status"]
    S --> DT["analytics.dim_term"]
    S --> DGE["analytics.dim_geography"]
    S --> DP["analytics.dim_purpose"]
    S --> FL["analytics.fact_loans (PK: loan_id)"]
    DD --> FL
    DG --> FL
    DS --> FL
    DT --> FL
    DGE --> FL
    DP --> FL
    FL --> VW1["vw_policy_origination_features (26 whitelist cols)"]
    FL --> VW2["vw_mature_resolved_cohorts"]
```

---

## 2. Dimension Tables (`analytics` Schema)

| Table | Grain | Primary Key | Key Columns | Expected Rows |
| :--- | :--- | :--- | :--- | ---: |
| `analytics.dim_date` | 1 row per month (`YYYY-MM-01`) | `issue_date DATE` | `issue_year SMALLINT`, `issue_month SMALLINT`, `issue_quarter SMALLINT`, `vintage VARCHAR(7)` | `139` (plus extra date keys if needed) |
| `analytics.dim_grade` | 1 row per `sub_grade` | `grade_key SMALLINT` | `grade CHAR(1)`, `sub_grade CHAR(2) UNIQUE`, `grade_rank SMALLINT` (`1–35`) | `35` (`A1–G5`) |
| `analytics.dim_status` | 1 row per exact `loan_status_raw` | `status_key SMALLINT` | `loan_status_raw VARCHAR(64) UNIQUE`, `outcome_group VARCHAR(32)`, `is_resolved BOOLEAN`, `is_charged_off BOOLEAN NULL`, `is_legacy_policy BOOLEAN` | `9` |
| `analytics.dim_term` | 1 row per loan term | `term_key SMALLINT` | `term_raw VARCHAR(16) UNIQUE`, `term_months SMALLINT UNIQUE` | `2` (`36`, `60`) |
| `analytics.dim_geography` | 1 row per state/jurisdiction | `state_key SMALLINT` | `addr_state CHAR(2) UNIQUE` | `51` (`50` + `DC`) |
| `analytics.dim_purpose` | 1 row per loan purpose | `purpose_key SMALLINT` | `purpose VARCHAR(32) UNIQUE` | `14` |

*(No surrogate keys invented for `dim_date`: `issue_date DATE` is naturally compact, monotonic, and matches month-level `date32` precision directly.)*

---

## 3. Fact Table (`analytics.fact_loans`)

- **Grain:** **1 row per unique issued loan** (`2,260,668` rows expected).
- **Primary Key:** `loan_id BIGINT PRIMARY KEY` (strictly non-null, `> 0`).
- **Foreign Keys (all `NOT NULL`):**
  - `issue_date` → `analytics.dim_date(issue_date)`
  - `grade_key` → `analytics.dim_grade(grade_key)`
  - `status_key` → `analytics.dim_status(status_key)`
  - `term_key` → `analytics.dim_term(term_key)`
  - `state_key` → `analytics.dim_geography(state_key)`
  - `purpose_key` → `analytics.dim_purpose(purpose_key)`
- **Key Constraints (`CHECK`):**
  - `loan_amnt BETWEEN 500.00 AND 40000.00`
  - `funded_amnt BETWEEN 500.00 AND 40000.00`
  - `int_rate > 0 AND int_rate < 50`
  - `fico_range_low BETWEEN 300 AND 850 AND fico_range_high >= fico_range_low`
  - `EXTRACT(DAY FROM issue_date) = 1` (month-level precision)
  - `cohort_split IN ('dev', 'holdout', 'excluded')`
  - **No** `CHECK (net_principal_loss_proxy >= 0)` — signed negative proxy values (`85` `< -$0.01`, `86` `< $0.00`) are explicitly preserved!
  - Exact 1:1 column mapping for all **`72` cleaned columns** is recorded in `docs/source_to_target_mapping.csv`.

---

## 4. Audit & Staging Tables

| Table | Purpose | Key Columns |
| :--- | :--- | :--- |
| `staging.loans_raw_clean` | `UNLOGGED` bulk-load target mirroring all `72` Parquet columns identically | Exact `72` cleaned columns (`loan_id`..`is_sept_buffer_eligible`) |
| `audit.non_loan_rows` | Quarantined non-loan summary/divider rows (`33` rows) | `source_line_number BIGINT PRIMARY KEY`, `chunk_index INTEGER`, `raw_id_text TEXT`, `classification VARCHAR(64)` |
| `audit.load_runs` | Transactional load audit & hash binding | `load_run_id UUID PK`, `cleaning_run_id VARCHAR(64)`, `loans_parquet_sha256 CHAR(64)`, `rows_loaded BIGINT`, `status VARCHAR(16)`, `started_at TIMESTAMPTZ`, `completed_at TIMESTAMPTZ` |

---

## 5. Planned Indexes (Created **After** Bulk Load)

1. `idx_fact_loans_issue_date` ON `analytics.fact_loans (issue_date)` — time-series & vintage queries (Q11–Q13)
2. `idx_fact_loans_cohort_term` ON `analytics.fact_loans (term_key, cohort_split, is_mature_cohort)` — cohort filtering
3. `idx_fact_loans_status` ON `analytics.fact_loans (status_key)` — outcome filtering & snapshot KPIs
4. `idx_fact_loans_grade` ON `analytics.fact_loans (grade_key)` — credit-grade risk & Pareto (Q02, Q10, Q14)
5. `idx_fact_loans_purpose` ON `analytics.fact_loans (purpose_key)` — purpose segmentation (Q05)
6. `idx_fact_loans_state` ON `analytics.fact_loans (state_key)` — regional risk (Q07)
7. `idx_fact_loans_co_partial` ON `analytics.fact_loans (grade_key, issue_date)` WHERE `gross_principal_loss_proxy IS NOT NULL` — fast Charged Off loss/recovery queries (Q14–Q15)

---

## 6. Governance Views (Leakage Prevention)

- **`analytics.vw_policy_origination_features`:** Exposes `loan_id`, `issue_date` (split key only — never predictor), `cohort_split`, `is_mature_cohort`, `is_sept_buffer_eligible`, and the **`26` approved origination-time whitelist fields**. Excludes all `18` post-origination/outcome blacklist columns.
- **`analytics.vw_mature_resolved_cohorts`:** Joins `fact_loans` with `dim_status` and `dim_term`, filtering `is_mature_cohort = TRUE AND is_resolved = TRUE AND is_legacy_policy = FALSE`.

---

## 7. Secure Local Credential Setup (Required Before Task 2)

Do **not** commit credentials or hardcode passwords. Before executing Phase 3 Task 2:
1. Copy `.env.example` to `.env` locally (already ignored by `.gitignore`).
2. Fill in `PGHOST=localhost`, `PGPORT=5432`, `PGDATABASE=loan_credit_risk`, `PGUSER=<local_user>`, `PGPASSWORD=<local_password>`.
3. Confirm the Windows service `postgresql-x64-19` is `Running` and verify connectivity locally with:
   ```powershell
   & "C:\Program Files\PostgreSQL\19\bin\psql.exe" -h localhost -p 5432 -U <local_user> -d postgres -c "SELECT version();"
   ```
