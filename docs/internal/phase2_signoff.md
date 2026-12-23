# Phase 2 Final Sign-Off — Data Cleaning, Validation & KPI Benchmarks

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 2, Task 8 — Final Phase 2 Sign-Off  
**Sign-Off Date:** `2026-12-22`  
**Bound Production Run ID:** `20261222T133151Z_97aedc5e` (`schema v1.0.0`, `kpi_definitions v1.0.0`)  
**Phase 2 Status:** **COMPLETE — `GO (CONDITIONAL)` FOR PHASE 3** *(subject to preserved Phase 1 licensing, dictionary, and temporal limitations below)*

---

## 1. Criterion-by-Criterion Phase 2 Acceptance Audit

| # | Acceptance Criterion | Status | Supporting Evidence |
| ---: | :--- | :---: | :--- |
| 1 | Cleaned schema & pipeline design | **PASS** | `docs/cleaned_schema.md` (`72` cols: `40` source + `15` derived + `7` outcome/proxy + `10` flags), `docs/internal/cleaning_pipeline_design.md`, `docs/internal/data_validation_plan.md`. |
| 2 | Production cleaning pipeline & ASCII ID hardening | **PASS** | `src/clean_data.py` (streaming `50,000`-row chunks, mandatory SHA-256 preflight, strict `^[0-9]+$` ID validation, manifest-last atomic publication with `.json.tmp` cleanup). |
| 3 | Independent reconciliation script preserved in `src/` | **PASS** | `src/independent_reconcile.py` preserved with portable `Path(__file__).resolve().parent.parent` path resolution, zero sensitive outputs, compiles cleanly (`py_compile`). |
| 4 | Production Parquet generation & resource discipline | **PASS** | `46` chunks in `303.31s`, peak RSS `586.17 MB`. `loans_cleaned.parquet` (`150,406,716` B, `2,260,668` rows, `46` row groups, `72` cols); `audit_non_loan_rows.parquet` (`2,346` B, `33` rows, `4` cols). |
| 5 | Cryptographic hashes & Git ignore protection | **PASS** | Raw gzip (`55c16f75...d62a2d`), cleaned Parquet (`893ea220...ec9d79`), quarantine Parquet (`3f1d3aaf...72857d0`) verified unchanged; all raw/processed artifacts ignored by `.gitignore`. |
| 6 | Exact raw-to-clean record reconciliation | **PASS** | `2,260,701` raw = `2,260,668` unique cleaned + `33` quarantined (`32` summary + `1` divider); `0` missing/extra/dup IDs; `0` record-level `loan_status_raw` mismatches. |
| 7 | Financial precision & signed-value policy | **PASS** | `docs/financial_precision_policy.md` locks `DECIMAL(14,2)` `ROUND_HALF_UP`, documents `+$11.66` drift across `155,711` sub-cent fee rows, `85` exact `Decimal` `< -$0.01` vs. `86` float64 artifact, distinct `86` `< $0.00`, and signed preservation. |
| 8 | KPI benchmarks & recovery sensitivity | **PASS** | `src/calculate_kpi_benchmarks.py` (`24.85s`, `397.73 MB` RSS); `13` computed (`KPI-01`–`KPI-12`, dev-only for `05b`/`09`), `3` deferred (`KPI-13`–`15`), `3` unsupported (`KPI-16`–`18`); 3 approved recovery sensitivity views; `docs/kpi_benchmarks.{json,csv}`, `docs/portfolio_reconciliation.csv`, `docs/cohort_reconciliation.csv`. |
| 9 | Frozen cohort eligibility & leakage governance | **PASS** | `36m: 2011–2014 → 2015` (`320,563` / `283,173` total, `283,026` resolved); `60m: 2011–2012 → 2013` (`17,517` / `34,392` total, `34,382` resolved); `0` dev/holdout overlap; `0` legacy in mature cohorts; `26` whitelist ∩ `18` blacklist = `∅`; holdout rates strictly withheld. |
| 10 | Automated regression test suite | **PASS** | **`47 passed, 0 failed, 0 skipped, 0 errors`** in `48.40s` (`29` unit + `6` integration + `6` validation + `6` KPI). *(No code coverage percentage claimed.)* |
| 11 | Reproducible cleaning notebook | **PASS** | `notebooks/02_cleaning.ipynb` (`18` cells, `275,612` B, executed cleanly from fresh kernel in `34s`, `0` errors, aggregate-only charts, zero borrower IDs). |
| 12 | USD presentation standards & documentation | **PASS** | `docs/presentation_standards.md` (USD `$`, EN-US, semantic palette, 6 terminology safeguards); `README.md`, `PROJECT_STATUS.md`, and Task 3–7 reports complete. |
| 13 | Licensing, dictionary & temporal limitations | **CONDITIONAL PASS** | Preserved from Phase 1: LendingClub historical TOS popup unverified (no raw/borrower redistribution), `69` undocumented CSV columns in local mirror, inferred ~Mar/Apr 2019 snapshot date, and proxy-loss caveats. |
| 14 | Privacy & no-borrower-exposure safeguard | **PASS** | Zero raw rows, zero `loan_id`s, zero PII/free-text fields, and zero holdout outcome rates in notebooks, benchmark fixtures, or reports. |

---

## 2. Reconciled Phase 2 Output Hashes & Key Metrics

- **Raw Input:** `data/raw/accepted_2007_to_2018Q4.csv.gz` — `392,582,231` B, SHA-256 `55c16f75120f897683f02e7aabcf080d0e4a20c4832feb1d592cfa941bd62a2d`
- **Cleaned Loans:** `data/processed/loans_cleaned.parquet` — `150,406,716` B, SHA-256 `893ea220dab653e0f0c318e6c1fcc1a35a234dcc0cbd939a493aa84188ec9d79` (`2,260,668` rows, `72` cols, `46` row groups)
- **Quarantine Audit:** `data/processed/audit_non_loan_rows.parquet` — `2,346` B, SHA-256 `3f1d3aafeafb262cf0aca3379d3a0cb036e99fbd0323006b5a6de424172857d0` (`33` rows, `4` cols)
- **Portfolio Totals (USD):** `loan_amnt = $34,016,115,925.00`, `funded_amnt = $34,004,208,600.00`, `out_prncp = $9,510,384,856.44`, `total_rec_prncp = $21,489,393,643.58`, CO `gross_loss_proxy = $2,999,584,427.15`, CO `net_loss_proxy = $2,728,895,582.55`.

---

## 3. Preserved Limitations & Phase 3 Infrastructure Notes

1. **Redistribution / licensing:** Publish only code, SQL/DAX logic, documentation, and aggregated insights — never raw CSVs or borrower-level records.
2. **Analytical limitations:** Proxy losses ≠ audited GAAP losses; recovery composition unverified; contractual `int_rate` ≠ realized yield; inferred ~Mar/Apr 2019 snapshot; `69` undocumented CSV columns excluded from primary KPIs.
3. **Phase 3 prerequisites (not yet created):** PostgreSQL `19.0` target database & `.env` credentials; `psql` requires full path `C:\Program Files\PostgreSQL\19\bin\psql.exe`; parent Desktop `.git` directory remains untouched; no Git commit/remote yet.

---

## 4. Final Phase 2 Sign-Off Decision

**`PHASE 2 COMPLETE — GO (CONDITIONAL) FOR PHASE 3`** (PostgreSQL schema creation, Parquet loading, indexing, canonical 20 SQL queries, and cross-platform SQL-vs-Python KPI validation).
