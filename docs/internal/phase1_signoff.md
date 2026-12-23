# Phase 1 Final Acceptance Audit & Sign-Off

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 1, Task 7 — Final Corrections, Verification & Dataset Sign-Off  
**Audit Date:** `2026-12-22`  
**Recommendation:** **`GO (CONDITIONAL)` for Phase 2** (Data Cleaning, Staging & PostgreSQL Loading)

---

## 1. Phase 1 Acceptance Audit Table

| # | Acceptance Criterion | Status | Supporting Evidence |
| ---: | :--- | :---: | :--- |
| 1 | Dataset source & acquisition manifest | **PASS** | `docs/dataset_manifest.md` documents Kaggle `wordsforthewise/lending-club` v3, API metadata, provenance, and `LCDataDictionary.xlsx` mirror. |
| 2 | Raw file integrity & SHA-256 | **PASS** | `accepted_2007_to_2018Q4.csv.gz` (`392,582,231` B, SHA-256 `55c16f75...d62a2d`, gzip CRC OK); `LCDataDictionary.xlsx` (`19,457` B, SHA-256 `fa0f1c33...04fc4`). |
| 3 | Exact structural reconciliation | **PASS** | `2,260,701` post-header records = `2,260,668` unique numeric-`id` loans + `33` non-loan footer/divider rows (`0` blank, `0` malformed, `0` duplicates). |
| 4 | Field-level data dictionary & coverage limitations | **CONDITIONAL PASS** | `docs/data_dictionary.md` covers all `151` columns (`55` `LoanStats`, `27` `browseNotes_only`, `69` undocumented). Older mirror restricts use of undocumented columns. |
| 5 | Profiling script & aggregate outputs | **PASS** | `src/profile_raw_data.py` (peak RSS `~813.4 MB`), `docs/column_profile.csv`, `docs/profiling_metrics.json`, `docs/data_quality_report.md`, `notebooks/01_profiling.ipynb`. |
| 6 | Business requirements | **PASS** | `docs/business_requirements.md` aligned to Master Blueprint objectives, SQL technique requirements, `EXPLAIN ANALYZE`, and ≥5 KPI cross-validation. |
| 7 | Canonical 20 SQL questions | **PASS** | Exact 20 questions (`01`–`20`) from page 4 restored and individually assessed (`9` Supported, `11` Supported with limitations, `0` Unsupported). |
| 8 | KPI feasibility & definitions | **PASS** | `19` uniquely identified metrics reconciled 1:1 across `docs/kpi_definitions.md` and `docs/internal/kpi_feasibility_matrix.md` (`7` Supported, `9` Limited, `3` Unsupported). |
| 9 | Outcome mapping | **PASS** | Preserves all `9` exact `loan_status` strings; keeps `Default` separate from `Charged Off`; never treats unresolved loans as successes; excludes legacy policy loans from primary backtests. |
| 10 | Cohort eligibility & temporal limitations | **CONDITIONAL PASS** | Frozen splits (`36m: 2011–2014` → `2015`; `60m: 2011–2012` → `2013`) with September buffer sensitivity; late-Mar/early-Apr 2019 explicitly marked *inferred*. |
| 11 | Cleaning specifications | **PASS** | `docs/cleaning_rules.md` defines reproducible rules, anomaly flags, LTI eligibility, band boundaries, whitelist/blacklist, and signed financial preservation. |
| 12 | Feature availability & leakage controls | **PASS** | `docs/feature_availability.md` + whitelist/blacklist in `docs/cleaning_rules.md` enforce strict separation of origination vs. post-origination fields. |
| 13 | Raw & processed data Git ignore protection | **PASS** | Verified via `git check-ignore -v`: `*.gz`, `*.xlsx`, and `*.parquet` (including `data/raw/` and `data/processed/`) are ignored by `.gitignore`. |
| 14 | Dataset licensing & redistribution limitations | **CONDITIONAL PASS** | Kaggle API & JSON-LD declare `CC0: Public Domain`; however, original LendingClub historical TOS popup is **unverified**. Redistribution permission is **not** conclusively verified. |

---

## 2. Approved Analytical Scope (Phase 2+)

- **In scope:** All `20` canonical SQL business questions using `2,260,668` valid unique loans (`33` non-loan rows quarantined), term-separated mature cohorts (`36m` primary, `60m` secondary), signed estimated loss proxies (with recovery sensitivity), and **retrospective historical policy simulation with chronological holdout**.
- **Explicitly out of scope (unsupported):** Total applicant approval/rejection rates, exact fixed-horizon 12m/24m PD, monthly delinquency roll rates, and realized investor IRR/XIRR.

---

## 3. Remaining Limitations & Publication Restrictions

1. **Licensing / Redistribution Restriction:** Do **not** publish, commit, or redistribute raw CSVs, processed loan-level files, or borrower-level records. Only publish code, documentation, SQL/DAX logic, and **aggregated** portfolio insights/charts.
2. **Proxy Loss Metrics:** `86` `Charged Off` loans with `net_loss_proxy < -$0.01` prove the simple principal-recovery assumption is unreliable. Always report signed gross and net loss proxies with sensitivity checks; never claim audited GAAP losses.
3. **Inferred Observation Date & Snapshot Design:** Late-March / early-April 2019 is inferred (no official `as_of_date`). Point-in-time historical outcome availability cannot be reconstructed from a single snapshot.
4. **Undocumented Columns:** `69` newer CSV columns lack definitions in the local `LCDataDictionary.xlsx` mirror and are excluded from primary KPIs.
5. **Infrastructure Items (Pending Phase 2):** Parent Desktop `.git` repo remains untouched; `psql` requires full path `C:\Program Files\PostgreSQL\19\bin\psql.exe`; no `.env` or PostgreSQL database created yet; no Git commit or remote yet.

---

## 4. Final Recommendation

**`GO (CONDITIONAL)` for Phase 2 — Data Cleaning, Parquet Staging, and PostgreSQL Schema/Loading**, subject to the publication restrictions, frozen holdout boundaries, signed-proxy safeguards, and leakage controls documented above.
