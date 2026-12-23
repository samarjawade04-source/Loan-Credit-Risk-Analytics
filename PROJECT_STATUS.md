# Project Status — Loan & Credit Risk Analytics

## 1. Completed Environment Verification (Read-Only)

- **Workspace Root:** `project root` (verified empty prior to initialization)
- **Python (Global Default):** `3.14.2` (`Python314\python.exe`) — **not used for this project**
- **Python (Project Selected):** `3.13.7` (`%LOCALAPPDATA%\Programs\Python\Python313\python.exe`)
- **Git:** `2.52.0.windows.1`
- **PostgreSQL:** `19.0-4` installed at `C:\Program Files\PostgreSQL\19`
  - `psql` CLI: `19.0` at `C:\Program Files\PostgreSQL\19\bin\psql.exe`
  - Service: `postgresql-x64-19` (`Running`, `Automatic`)
- **Power BI Desktop:** `2.161.851.0` (Microsoft Store package)
- **Microsoft Excel:** `16.0.20625.20232` (`Microsoft Office Home 2024 - en-us`)

## 2. Progress

### Advanced Edition — Phase 3 interactive application, API & deployment readiness

- Installed pinned `requirements-ml.txt` into `.venv` and verified `data/ml/phase2-final` freeze integrity (`2e46b23539fe88de...`). Isolated Streamlit `1.69.0` (`pyarrow<27`) in `.venv-streamlit` via `requirements-app.txt` without altering `constraints.txt`.
- Built shared inference layer (`src/app_core/`), FastAPI backend (`src/api/main.py`), 5-page Streamlit application (`src/app/streamlit_app.py`), Docker configs (`Dockerfile.fastapi`, `Dockerfile.streamlit`, `docker-compose.yml`, `.dockerignore`, `.env.app.example`), and Streamlit Community Cloud config (`.streamlit/config.toml`).
- Added `tests/test_phase3_app.py` (12/12 passing) and a dedicated `phase3-app` CI job in `.github/workflows/regression.yml`. Phase 2 ML tests (`8/8`) continue to pass.
- Progress and verification details tracked in [Phase 3 progress](docs/internal/advanced_phase3_progress.md).

### Advanced Edition — Phase 2 credit risk modeling

- Implemented leakage-controlled preprocessing, training prevalence and grade baselines, Logistic Regression, early-stopped LightGBM, sigmoid/isotonic comparison, frozen thresholds and a trusted-local inference interface.
- Reconciled 157,993 training loans, 162,570 validation loans and 283,026 retrospective evaluation loans against the pinned data and read-only warehouse counts. The selected logistic specification achieved 0.6787 ROC-AUC and 0.2545 average precision in 2015.
- Prepared coarse metrics, charts and fictional examples for the portfolio. Actual historical models and borrower-level evidence remain local. [Model comparison](docs/ml_model_comparison.md) · [Methodology](docs/ml_methodology.md) · [Phase 2 sign-off](docs/internal/advanced_phase2_signoff.md)

### Advanced Edition — Phase 1 repository improvements

- Tasks 1–3 were approved before this pass. The six KPI corrections, navigator fix, four screenshots and cross-platform setup structure were preserved.
- The README distinguishes the 36-month retain-all baseline from the frozen rule’s retained-loan rate. Runtime and test dependencies use a shared constraints file. Internal sign-offs and implementation records live under `docs/internal/`.
- The repository includes a GitHub Actions data-free suite, an independently generated synthetic cleaning demo and an MIT license scoped to original code.
- Current checks and limitations are recorded in the [Advanced Edition Phase 1 sign-off](docs/internal/advanced_phase1_signoff.md).

### Phase 0 — Initialization
- [x] Verified exact project root before making changes.
- [x] Initialized dedicated local Git repository on branch `main` (parent Desktop repository untouched).
- [x] Created standard folder structure (`data/raw/`, `data/processed/`, `docs/`, `notebooks/`, `src/`, `sql/`, `powerbi/screenshots/`, `tests/`).
- [x] Added `.gitignore` (excludes `.venv`, caches, `.env`/credentials, datasets, checkpoints, and large/sensitive local artifacts).
- [x] Added safe `.env.example` with placeholder PostgreSQL configuration values.
- [x] Added minimal `README.md` and `PROJECT_STATUS.md`.
- [x] Created `.venv` with Python `3.13.7` and installed project dependencies.
- [x] Verified package imports, `pip check`, and generated pinned `requirements.txt`.

### Phase 1 — Task 3: Dataset Source Research and Selection
- [x] Evaluated three credible historical Lending Club issued-loan sources (Figshare DOI `10.6084/m9.figshare.25721328`, Kaggle `wordsforthewise/lending-club`, Kaggle `ethon0426/lending-club-20072020q1`).
- [x] Documented comparison, schema availability, feasibility, limitations, and recommendations in `docs/internal/dataset_candidates.md`.
### Phase 1 — Task 4: Dataset Metadata & License Verification
- [x] Retrieved official Figshare API metadata (`https://api.figshare.com/v2/articles/25721328` and `/versions/1`); confirmed `license: null` (unspecified) — **not downloaded**.
- [x] Corrected Figshare license entry in `docs/internal/dataset_candidates.md`.
- [x] Verified official Kaggle API & HTML JSON-LD metadata for `wordsforthewise/lending-club` (v3, `CC0: Public Domain`, exact file list & sizes, LendingClub TOS caveat).
- [x] Verified HTTP `200` availability of GitHub `LCDataDictionary.xlsx` (`CorySimon/lendingClub`) and `LCDataDictionary.csv` (`d-osei/Lending-Club-Loan-Data`) via `HEAD`.
### Phase 1 — Task 4B: Dataset Acquisition & Integrity Verification
- [x] Extracted `accepted_2007_to_2018Q4.csv.gz` only from `the local archive download` into `data/raw/` (original ZIP unchanged; `.gz` kept compressed).
- [x] Verified exact compressed size (`392,582,231` B), SHA-256 (`55c16f75120f897683f02e7aabcf080d0e4a20c4832feb1d592cfa941bd62a2d`), gzip CRC/ISIZE integrity, and exact in-stream decompressed size (`1,675,133,810` B).
- [x] Downloaded `LCDataDictionary.xlsx` (`19,457` B, SHA-256 `fa0f1c336b551ff4ad7f3ce6e4646f2ff975443a037671ec0cd1413fa3704fc4`) into `data/raw/`.
- [x] Completed strict UTF-8 streaming CSV scan: `151` columns, `2,260,701` post-header rows (`2,260,668` numeric-`id` rows + `33` embedded footer/summary rows, `0` blank, `0` wrong-column-count).
- [x] Compared `LCDataDictionary.xlsx` (`LoanStats` sheet: 56 unique entries; 55 matched, 96 CSV-only, 1 dict-only `is_inc_v`) and confirmed absence of explicit default/charge-off dates, charged-off principal, and monthly payment history.
- [x] Verified both raw files are ignored by Git (`git check-ignore -v`).
### Phase 1 — Task 5: Detailed Data Profiling & Data Quality Audit
- [x] Created reproducible streaming profiler `src/profile_raw_data.py` (peak RSS `~813.4 MB`, runtime `312.7s`, strict UTF-8, read-only on `data/raw/`).
- [x] Reconciled all `2,260,701` post-header records: `2,260,668` unique numeric-`id` loan rows + `33` embedded footer/divider text rows (`0` blank, `0` malformed, `0` duplicate IDs).
- [x] Profiled all `151` columns (`docs/column_profile.csv`), aggregate metrics (`docs/profiling_metrics.json`), dictionary coverage (`docs/data_dictionary.md`: `55` `LoanStats`, `27` `browseNotes` only, `69` undocumented), leakage classification (`docs/feature_availability.md`), quality report (`docs/data_quality_report.md`), and summary notebook (`notebooks/01_profiling.ipynb`).
- [x] Completed temporal/right-censoring audit (`issue_d` `200706`–`201812`, heavy `Current` share on `2016–2018`, `2,255` `last_credit_pull_d < issue_d`) and financial accounting residual checks (Identity A within `±$0.01`; Identity B exact `$0.00` on `Current`/`Default`, `$3.004B` across `Charged Off` + policy `Charged Off`).

### Phase 1 — Task 6 & Task 7: KPI Feasibility, Canonical Scope & Final Sign-Off (**APPROVED**)
- [x] Verified profiling consistency (`SUM(loan_status) == SUM(status_by_year) == SUM(status_by_term) == 2,260,668`) and `browseNotes_only` (`27` fields).
- [x] Restored exact canonical **20 SQL business questions** from Master Blueprint page 4 (`docs/business_requirements.md`: `9` Supported, `11` Limited, `0` Unsupported; unsupported out-of-scope analyses documented separately).
- [x] Reconciled **19 unique KPIs** (`KPI-01`–`KPI-18`, including `KPI-05a` snapshot vs. `KPI-05b` resolved-cohort charge-off rate): `7` Supported, `9` Limited, `3` Unsupported across `docs/kpi_definitions.md` and `docs/internal/kpi_feasibility_matrix.md`.
- [x] Approved financial proxy definitions with signed preservation and recovery-sensitivity safeguards (`86` `CO` rows `< -$0.01`).
- [x] Froze cohort design & chronological holdouts (`36m: 2011–2014` → `2015`; `60m: 2011–2012` → `2013`) with September buffer sensitivity (`docs/cohort_definition.md`).
- [x] Finalized cleaning specifications, band boundaries, LTI eligibility, and whitelist/blacklist (`docs/cleaning_rules.md`).
- [x] Completed final Phase 1 acceptance audit (`docs/internal/phase1_signoff.md` — **officially approved with documented limitations**).

### Phase 2 — Task 1: Data Cleaning Pipeline Design & Implementation Planning
- [x] Verified `pyarrow 27.0.0`, `pandas 3.1.2`, and `267.83 GiB` free disk space on `C:\`.
- [x] Designed cleaned Parquet/PostgreSQL schema (`docs/cleaned_schema.md`: `72` columns — `40` selected source + `15` derived + `7` outcome/proxy + `10` DQ/cohort flags).
- [x] Designed deterministic chunked streaming pipeline with fixed `pa.Schema`, `.tmp` atomic swap, and final manifest (`docs/internal/cleaning_pipeline_design.md`).
- [x] Designed unit & full-dataset automated validation plan (`docs/internal/data_validation_plan.md`).
### Phase 2 — Task 2: Python Cleaning Pipeline & Automated Test Implementation
- [x] Implemented `src/clean_data.py` (72-column Arrow schema, chunked streaming, SHA-256 preflight, duplicate detection across chunks, manifest-last atomic publication, whitelist/leakage governance).
- [x] Implemented `src/validate_data.py` (read-only Phase 1 reconciliation validator).
- [x] Implemented `tests/test_cleaning_unit.py` (16 synthetic unit test functions covering all required edge cases) and `tests/test_cleaning_validation.py` (full-dataset pytest wrapper).
- [x] Verified syntax compilation, imports, CLI `--help`, and `pytest --collect-only` (full pipeline execution & test runs deferred to Phase 2 Task 3).
### Phase 2 — Task 3: Synthetic Unit Testing & Small-Sample Integration Testing
- [x] Reviewed `src/clean_data.py`, `src/validate_data.py`, tests, and approved design/governance specifications.
- [x] Executed baseline synthetic unit tests (`16 passed, 0 failed, 0 skipped, 0 errors` in `1.52s`).
- [x] Strengthened `tests/test_cleaning_unit.py` (`16` → `26` unit tests) and created `tests/test_cleaning_integration.py` (`6` isolated integration, reproducibility, and failure-safety tests including a bounded `50,000`-row real-source sample reconciled independently).
- [x] Executed combined test suite: **`32 passed, 0 failed, 0 skipped, 0 errors` in `26.62s`**.
- [x] Verified zero final production outputs written under `data/processed/` or `docs/cleaning_log.csv` and documented results in `docs/internal/phase2_task3_test_report.md`.
### Phase 2 — Task 4: Full-Dataset Cleaning & Production Parquet Generation
- [x] Resolved all 3 minor Task 3 findings (`docs/cleaned_schema.md` `72`/`40` headers, `.json.tmp` cleanup in `publish_outputs_atomically`, strict ASCII `loan_id` regex) and added regression tests (`35 passed, 0 failed, 0 skipped, 0 errors` in `19.82s`).
- [x] Passed all production preflight checks (`Python 3.13.7`, `pandas 3.1.2`, `pyarrow 27.0.0`, `274.78 GiB` free, raw size & SHA-256 verified, Git ignore verified).
- [x] Executed `.\.venv\Scripts\python.exe src\clean_data.py --chunk-size 50000` (mandatory SHA-256 enabled): `46` chunks in `303.31s`, peak RSS `586.17 MB`, `run_id=20261222T133151Z_97aedc5e`.
- [x] Generated `loans_cleaned.parquet` (`150,406,716` B, `2,260,668` rows, `46` row groups, `72` cols), `audit_non_loan_rows.parquet` (`2,346` B, `33` rows), `cleaning_run_manifest.json`, and `docs/cleaning_log.csv`.
- [x] Verified immediate integrity checks (hashes, schemas, zero temp files, exact status/flag/cohort counts). Documented two verified source-precision discrepancies (`+$11.66` `ROUND_HALF_UP` drift across `155,711` sub-cent `collection_recovery_fee` rows; `85` vs `86` `net_principal_loss_proxy < -$0.01` where exact `Decimal` gives `85`) in `docs/internal/phase2_task4_execution_report.md`.
### Phase 2 — Task 5: Independent Full-Dataset Validation & Automated DQ Testing (**PASS**)
- [x] Verified exact raw-to-clean `loan_id` set membership (`0` missing/extra/dup), record-level `loan_status_raw` preservation (`0` mismatches), and exact `33` quarantined rows (`32` summary + `1` divider) independently in `53.59s` (zero imports from `src/clean_data.py`).
- [x] Proven financial precision findings: `155,711` sub-cent `collection_recovery_fee` rows cause `+$11.661918` `ROUND_HALF_UP` delta (`$54,121,697.95` vs raw `$54,121,686.29`), and `85` exact `Decimal` rows `< -$0.01` (`+1` exact `== -$0.01` explaining Phase 1's `86` IEEE-754 float64 count). Documented in `docs/financial_precision_policy.md`.
- [x] Updated `src/validate_data.py` (exact `Decimal` checks, schema nullability, record-level formula/NULL/band/cohort/leakage validation; fixed mask-length bug) and expanded `tests/test_cleaning_validation.py` (`1` → `6` tests).
- [x] Executed `validate_data.py` (`PASS`), `pytest tests/test_cleaning_validation.py` (`6 passed in 2.29s`), and full cleaning suite (`41 passed in 20.44s`: `29` unit + `6` integration + `6` validation).
- [x] Recorded machine-readable results in `docs/data_validation_results.json` and criterion-by-criterion audit in `docs/internal/phase2_task5_validation_report.md`. Production outputs and manifest remained untouched.
### Phase 2 — Task 6: Final Financial Reconciliation & Independent KPI Benchmarks (**PASS**)
- [x] Implemented `src/calculate_kpi_benchmarks.py` (SHA-256 identity verified, bounded `100k` batch reads, exact `Decimal` `ROUND_HALF_UP`, `24.85s`, peak RSS `397.73 MB`).
- [x] Generated aggregate cross-platform benchmark fixtures (zero borrower-level IDs): `docs/kpi_benchmarks.json`, `docs/kpi_benchmarks.csv`, `docs/portfolio_reconciliation.csv`, `docs/cohort_reconciliation.csv`.
- [x] Computed `13` descriptive/dev-only KPI benchmarks (`KPI-01`–`KPI-12`, holdout outcomes frozen), deferred `3` policy-simulation KPIs (`KPI-13`–`KPI-15`), documented `3` unsupported KPIs (`KPI-16`–`KPI-18`), and computed all `3` approved recovery sensitivity views.
- [x] Created `tests/test_kpi_validation.py` (`6 passed in 0.27s`) and ran complete regression suite: **`47 passed, 0 failed, 0 skipped, 0 errors`** (`24.23s`). Documented in `docs/internal/phase2_task6_reconciliation_report.md`.
### Phase 2 — Task 7: Reproducible Cleaning Notebook, Documentation & Presentation Standards (**PASS**)
- [x] Created and executed `notebooks/02_cleaning.ipynb` (`18` cells, `34s`, `275,612` B, `0` errors, aggregate-only charts/tables, zero borrower-level data, no holdout rates).
- [x] Created `docs/presentation_standards.md` (USD-only `$` formatting, semantic palette, chart hygiene, small-nonzero % rules, mandatory metric terminology safeguards).
- [x] Updated `README.md` with reproducible Phase 1–2 commands, honest `independent_reconcile.py` location note, and verified `requirements.txt` (no changes needed).
- [x] Re-verified all 3 production SHA-256 hashes, `.gitignore` protection, and complete **`47/47` passing** regression suite (`19.45s`). Documented in `docs/internal/phase2_task7_documentation_report.md`.
### Phase 2 — Task 8: Final Phase 2 Sign-Off (**COMPLETE — GO CONDITIONAL FOR PHASE 3**)
- [x] Preserved portable `src/independent_reconcile.py` (relative `ROOT`, aggregate JSON only, `py_compile` clean) and documented execution command in `README.md`.
- [x] Verified all `20/20` required Phase 2 deliverables exist, all 3 production SHA-256 hashes unchanged, and `.gitignore` protection intact.
- [x] Executed complete regression suite: **`47 passed, 0 failed, 0 skipped, 0 errors`** (`48.40s`).
- [x] Published final acceptance audit in `docs/internal/phase2_signoff.md` — **Phase 2 marked complete** (`GO (CONDITIONAL)` for Phase 3 PostgreSQL work).

### Phase 3 — Task 1: PostgreSQL Connectivity & Warehouse Schema Design
- [x] Verified `psql (PostgreSQL) 19.0` (`C:\Program Files\PostgreSQL\19\bin\psql.exe`), `psycopg 3.3.10`, and `SQLAlchemy 2.1.10`. Confirmed `.env` is absent and sandbox blocks SCM/`localhost:5432` probing — credential setup instructions documented.
- [x] Designed star schema (`staging`, `analytics`, `audit`), 6 dimensions, `fact_loans` (grain: 1 row/loan, `loan_id PK`), 7 post-load indexes, and 2 governance views (`vw_policy_origination_features`, `vw_mature_resolved_cohorts`) in `docs/warehouse_schema_design.md`.
- [x] Mapped all `72/72` cleaned Parquet columns 1:1 in `docs/source_to_target_mapping.csv` (verified exact order/names against `CLEANED_ARROW_SCHEMA`).
- [x] Designed memory-efficient transactional `COPY` bulk-loading plan (`docs/internal/database_loading_plan.md`). No database objects or `.env` credentials created.
### Phase 3 — Task 2: `.env` Connectivity & Warehouse DDL Execution (**PASS**)
- [x] Configured local `.env` (strictly ignored by `.gitignore:21:.env`) and verified Python connectivity via `src/db_config.py`: `loan_credit_risk` as `loan_analyst` on `PostgreSQL 19.0` (zero credentials printed).
- [x] Executed `sql/01_create_schemas.sql`, `sql/02_create_tables.sql`, and `sql/03_create_views.sql` via `src/apply_ddl.py` (deferred `sql/04_create_indexes.sql` authored, **not** yet executed).
- [x] Verified `3` schemas (`staging`, `analytics`, `audit`), `10` base tables (`staging.loans_raw_clean` `72` cols, `fact_loans` `62` cols with `1` PK / `6` FKs / `11` CHECKs / `43` NOT NULLs, `6` dims, `2` audit tables), `2` governance views, and **`0`** leakage columns in `vw_policy_origination_features`. No production data loaded.
### Phase 3 — Task 3: Transactional Bulk Loading (**PASS**)
- [x] Implemented `src/load_warehouse.py` (PyArrow `50k`-row batches → `psycopg` `COPY FROM STDIN`, SHA-256 preflight, `audit.load_runs` tracking, rollback safety, rerun guard).
- [x] Passed rolled-back sample test (`1,000` loans + `33` quarantine rows in `5.7s`, `395.94 MB` RSS).
- [x] Executed full production load (`load_run_id=bbabdf8f-2e94-4cfe-b3b6-d635287dcfc7`): `2,260,668` loans, `33` quarantined, all `6` dims (`139`, `35`, `9`, `2`, `51`, `14`), `7` deferred indexes + `ANALYZE` (`36.5s`); total `604.09s`, peak RSS `790.79 MB`, DB size `1,767 MB`.
- [x] Verified exact `$0.00` SQL-vs-Python reconciliation across all portfolio & CO sums, statuses, cohorts, `vw_policy_origination_features` (`31` cols), and `vw_mature_resolved_cohorts` (`655,488` rows). Documented in `docs/internal/phase3_task3_loading_report.md`.
### Phase 3 — Task 4: Independent Warehouse Validation & Sign-Off (**COMPLETE — GO CONDITIONAL FOR PHASE 4**)
- [x] Implemented `src/validate_warehouse.py` and `tests/test_warehouse_validation.py` (read-only exact Parquet-to-DB `loan_id` set membership, FK orphan checks, constraints, exact financial sums, governance views, all `7` indexes, `3` `EXPLAIN ANALYZE` plans, rerun protection, and rollback safety).
- [x] `src/validate_warehouse.py`: **`PASS`** (`16s`); `pytest tests/test_warehouse_validation.py`: **`6 passed, 0 failed, 0 skipped, 0 errors`** (`14.79s`).
- [x] Published final acceptance audit in `docs/internal/phase3_signoff.md` — **Phase 3 marked complete** (`GO (CONDITIONAL)` for Phase 4).

### Phase 4 — Task 1: Canonical 20-Question SQL Analysis Plan (**COMPLETE**)
- [x] Created `docs/internal/phase4_sql_analysis_plan.md` covering all `20` canonical business questions (`Q01`–`Q18` specified for Phase 4 dev/portfolio scope; `Q19`–`Q20` strictly reserved for Phase 6 with holdout frozen).
- [x] Mapped required SQL techniques (`JOIN`, `CTE`, subquery, `CASE`, `FILTER`, window functions, `RANK`/`DENSE_RANK`, `LAG`, cumulative totals, `EXPLAIN ANALYZE`), USD formatting, signed financial proxies, and validation tolerances. No production business queries executed yet.
### Phase 4 — Task 2: SQL Business Analyses `Q01`–`Q18` & Cross-Validation (**PASS**)
- [x] Implemented `18` commented SQL files (`sql/queries/q01_*.sql`–`q18_*.sql`), reproducible runner `src/run_sql_analyses.py`, and exported aggregate-only CSVs in `docs/sql_results/` (`0` borrower IDs; `Q19`–`Q20` reserved for Phase 6; `Q13` holdout masked).
- [x] Executed all `18` queries (`109,085.97 ms` total; `17/18` in `0.64–2.20s`, `Q07` correlated subquery `89.94s`) and `7` `EXPLAIN (ANALYZE, BUFFERS)` benchmarks. The Task 2 evidence is preserved in `docs/internal/phase4_task2_execution_summary.json`.
- [x] Cross-validated SQL-vs-Python via `tests/test_sql_analyses.py`: **`5 passed, 0 failed, 0 skipped, 0 errors`** (`0.16s`), exact `$0.00` USD & `0.0000 pct pts` matches. Documented in `docs/internal/phase4_task2_execution_report.md`.

### Phase 4 — Task 3: SQL Completion, Optimization & Sign-Off (**PASS — APPROVED**)

- [x] Replaced the Q07 correlated aggregate with state-level pre-aggregation and term-level roll-up. Matched all 95 ordered rows exactly. Same-session `EXPLAIN (ANALYZE, BUFFERS)` measured 84.415 s before and 1.031 s after (81.8× faster). Full plans are in `docs/internal/phase4_q07_benchmark.json`.
- [x] Added Q01 status breakdown, Q04 DTI anomalies, Q14 sub-grade Pareto and Q15 three-scenario sensitivity. Q18 retains all 56 cells and ranks the 39 with at least 250 loans. Q13 filters outcome inputs to development before aggregation.
- [x] Replayed all 18 canonical and four supporting queries read-only, reconciled the changed analyses against Parquet and benchmarks, and checked denominators, SQL technique coverage, exact USD precision and holdout masking. Updated README and added exact Git exceptions for approved CSVs.
- [x] Final applicable test suite returned 63 passed, 0 failed and 1 deselected in 89.78 s. The reload guard was verified read-only and the term rollback check passed on a session-local temporary table. Production data remained intact.
- [x] Published [Phase 4 sign-off](docs/internal/phase4_signoff.md). Q19–Q20 and holdout outcome rates remain frozen for Phase 6.

### Phase 5 — Exploratory Data Analysis and Statistical Analysis (**PASS — APPROVED**)

- [x] Bound the analyses to the validated production Parquet and reused reconciled Phase 4 SQL totals. Executed the portfolio and development statistics notebooks from separate fresh kernels.
- [x] Published six aggregate-only CSVs and eight figures covering portfolio composition, distributions, data quality, originations, comparable vintages, loss and recovery, development associations, and combined risk segments.
- [x] Checked minimum segment counts and expected frequencies. Reported Wilson intervals, F-minus-A charge-off differences with simultaneous coverage, categorical Cramér’s V, numeric rank-biserial effects and Holm-adjusted results.
- [x] Reconciled new aggregates and statistics to approved benchmarks. All 28 applicable file-only tests passed in 22.46 s. The larger notebook kernel peaked at 464 MiB. Recorded findings and limitations in the [Phase 5 sign-off](docs/internal/phase5_signoff.md).

### Phase 6 — Historical Policy Simulation and Chronological Holdout (**PASS**)

- [x] Reconciled 36 Q19 development aggregates across PostgreSQL and Parquet. Selected the shared grade A–E and DTI below 30% rule using the declared development-only loss-rate objective and both 80% retention floors.
- [x] Froze the selected rule, feature whitelist, methods and development evidence before Q20. Verified SHA-256 `3e98f1a3e8b01a301f1508d95a38216efbb014933907b3fad68a11401be10e88`.
- [x] Reconciled 16 Q20 full and September holdout aggregates. Computed KPI-13–15, Wilson and Newcombe intervals, absolute and relative differences, and recovery sensitivity. Recorded the adverse 36-month holdout rate drift and both 60-month September retention measures below 80%.
- [x] Executed the policy notebook from a fresh kernel with zero errors, exported six aggregate CSVs and three figures, and passed all 34 applicable tests. Verified production fingerprints and recorded evidence in the [Phase 6 sign-off](docs/internal/phase6_signoff.md).

### Phase 7 — Power BI dashboard (**PASS**)

- [x] Completed the four-page Power BI project and standalone PBIX. Refreshed the model in Desktop, verified the exported PBIX on reopen, and captured four 2,388 × 1,492 screenshots.
- [x] Passed 193 read-only warehouse benchmark reconciliations, 143 native DAX comparisons in the reopened PBIX, and 34 file-only regression tests. Validated page layout, slicers, cross-filtering, and development versus holdout separation. The distributed model contains only approved aggregates and local calendar helpers.
- [x] Recorded evidence, refresh instructions and limitations in the [Phase 7 sign-off](docs/internal/phase7_signoff.md).

### Phase 8 — Business recommendations (**PASS**)

- [x] Verified the Phase 7 PBIX checksum and package, runtime DAX query, four screenshots, and recorded Desktop interaction checks.
- [x] Delivered the two-page [executive memo](docs/insights_memo.pdf) and [Markdown source](docs/insights_memo.md). The memo quantifies loss concentration, risk associations and holdout trade-offs, then ranks three proposed actions by impact, feasibility, risk and evidence.
- [x] Passed 58 source-to-memo checks in both formats, confirmed numerical parity and source links, and reviewed both rendered pages. Recorded evidence and limitations in the [Phase 8 sign-off](docs/internal/phase8_signoff.md).

### Phase 9 — Portfolio delivery and final quality audit (**PASS**)

- [x] Audited nine blueprint phases and all 20 business questions. The final local suite passed 75 tests, including warehouse validation and the session-local rollback test.
- [x] Prepared a recruiter-focused README and architecture diagram, captioned two-minute walkthrough, resume bullets, a LinkedIn description and interview materials.
- [x] Verified source metadata, narrowed the public release to reviewed code and analytical summaries, and kept the populated PBIX/model, raw and processed data, credentials, and detailed exports local. [Final audit](docs/internal/final_project_audit.md) · [Phase 9 sign-off](docs/internal/phase9_signoff.md)

## 3. Unresolved Issues

1. **Parent Desktop `.git` repository:** `%USERPROFILE%\Desktop` contains an unrelated `.git` directory (`master`, no commits). This project is isolated with its own `.git` repo inside `Loan-Credit-Risk-Analytics`; the parent repository was not modified.
2. **`psql` not on system `PATH`:** `C:\Program Files\PostgreSQL\19\bin` is not currently on `PATH`. Invoking `psql` requires using the full path `C:\Program Files\PostgreSQL\19\bin\psql.exe` (system `PATH` was not modified).

## 4. Next Task

The original analytical project and all four Advanced Edition phases are published on GitHub (`b4993bc`) and deployed live at **https://samar-credit-risk-analytics.streamlit.app/** (all 6 pages verified unauthenticated with `stException = 0`, synthetic-only inference, and offline deterministic AI mode). Local checks passed **`145/145`** (including **`6/6`** live PostgreSQL warehouse tests and **`49/49`** AI/adversarial SQL security tests). GitHub Actions `regression` passed on `ubuntu-latest` and `windows-latest`; `phase3-app` was fixed to remove cross-platform `&&` chaining. Pending external items: Docker Desktop daemon runtime, optional live LLM API check, and final CI run conclusion. See [final_advanced_project_audit.md](docs/final_advanced_project_audit.md).
