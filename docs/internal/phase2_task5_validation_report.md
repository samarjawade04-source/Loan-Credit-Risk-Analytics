# Phase 2, Task 5 — Independent Full-Dataset Validation Report

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 2, Task 5 — Independent Full-Dataset Validation & Automated Data Quality Testing  
**Production Run ID Validated:** `20261222T133151Z_97aedc5e`  
**Overall Recommendation:** **`PASS`** (Production Parquet outputs verified read-only; no data defects found; ready for Phase 2 Task 6 / PostgreSQL Phase 3 handoff pending approval)  
**Machine-Readable Results:** `docs/data_validation_results.json`  
**Precision Policy:** `docs/financial_precision_policy.md`

> **Read-Only Guarantee:** `data/raw/accepted_2007_to_2018Q4.csv.gz`, `data/processed/loans_cleaned.parquet`, `data/processed/audit_non_loan_rows.parquet`, `data/processed/cleaning_run_manifest.json`, and `docs/profiling_metrics.json` were **not** modified during Task 5.

---

## 1. Criterion-by-Criterion Validation Summary

| # | Criterion | Expected | Actual / Evidence | Status |
| ---: | :--- | :--- | :--- | :---: |
| 1 | Raw input file size & SHA-256 | `392,582,231` B; `55c16f75...d62a2d` | Exact match | **PASS** |
| 2 | Production `loans_cleaned.parquet` hash/size | `150,406,716` B; `893ea220...ec9d79` | Exact match (`72` cols, `46` row groups) | **PASS** |
| 3 | Quarantine `audit_non_loan_rows.parquet` hash/size | `2,346` B; `3f1d3aaf...72857d0` | Exact match (`4` cols, `33` rows) | **PASS** |
| 4 | Manifest consistency & run ID | `20261222T133151Z_97aedc5e`, `SUCCESS`, `v1.0.0` | Exact match; `0` `.tmp*` files; manifest untouched | **PASS** |
| 5 | Exact raw-to-clean `loan_id` set membership | `2,260,668` IDs, `0` missing/extra/dup | Independent streaming diff: `0` missing, `0` extra, `0` dup | **PASS** |
| 6 | Quarantine exact line & text match | `33` (`32` summary + `1` divider), `0` unexpected | `quarantine_exact_match = true` | **PASS** |
| 7 | Record-level `loan_status_raw` preservation | `0` mismatches across `2,260,668` rows | Independent check: `0` mismatches | **PASS** |
| 8 | Exact 72-column Arrow schema & nullability | Names, order, types, nullability match | Exact match across both Parquet files | **PASS** |
| 9 | All 9 exact `loan_status_raw` counts | Exact Phase 1 counts | Exact match | **PASS** |
| 10 | Nullable `is_charged_off` & `is_legacy_policy` | `TRUE`=`268,559`, `FALSE`=`1,076,751`, `NULL`=`915,358`; legacy=`2,749` | Exact match | **PASS** |
| 11 | DQ flags (`7`), LTI eligibility & `emp_length` | `2, 135, 2561, 1667, 583, 1671, 2255`; LTI=`2,258,997`; emp null=`146,907` | Exact match | **PASS** |
| 12 | Amounts, month-level dates & band domains | `$500..$40k`; `2007-06-01..2018-12-01` (`day==1`); exact band sets | Exact match | **PASS** |
| 13 | Portfolio-wide financial sums (`DECIMAL(14,2)`) | All 6 approved totals | Exact match (`0` discrepancies) | **PASS** |
| 14 | Charged Off proxies & record-level formulas | `268,559` CO rows; exact formula; non-CO strictly `NULL` | `0` formula mismatches; `0` non-CO non-nulls | **PASS** |
| 15 | Financial precision & rounding verification | `155,711` sub-cent fee rows; `+$11.66` delta; `85` vs `86` explained | Independently proven (see Section 2) | **PASS** |
| 16 | Frozen cohorts, Sept buffer & zero overlap | Exact `36m`/`60m` dev/holdout/Sept counts; `0` overlap | Exact match; `0` legacy in mature cohorts | **PASS** |
| 17 | Feature whitelist & leakage blacklist | `26` whitelist, `18` blacklist, `0` overlap, no ID/split key | Exact match | **PASS** |
| 18 | Automated validator & regression suites | All pass | `validate_data.py` `PASS`; **`41 passed`**, `0 failed` | **PASS** |

---

## 2. Independent Financial Precision Verification

Performed via standalone read-only script (no imports from `src/clean_data.py`; `53.59s`, `491.81 MB` RSS):

- **Sub-cent source values (standard `'Charged Off'`):** `155,711` rows in `collection_recovery_fee` and `24` rows in `recoveries`.
- **Unrounded raw `Decimal` fee sum:** `$54,121,686.288082061206533746` (matches Phase 1 `$54,121,686.29`).
- **Cleaned `DECIMAL(14,2)` (`ROUND_HALF_UP`) fee sum:** **`$54,121,697.95`** (exact cumulative rounding delta: **`+$11.661917938793466254`**, `+0.0000215%`).
- **Propagated proxy totals:** `net_recovery_amount = $270,688,844.60` (`-$11.66`), `net_principal_loss_proxy = $2,728,895,582.55` (`+$11.66`).
- **Negative net loss proxy (`< -$0.01`) proof:**
  - Exact unrounded raw `Decimal`: **`85`** rows strictly `< -$0.01` (`+ 1` row equal to **exact `-$0.01`**).
  - Cleaned `DECIMAL(14,2)` (`ROUND_HALF_UP`): **`85`** rows (`0` boundary shifts).
  - Binary IEEE-754 `float64`: **`86`** rows (proving Phase 1's `86` was a float64 artifact on the exact `-$0.01` row!).

---

## 3. Automated Validation Execution Results

| Command | Result | Duration |
| :--- | :--- | ---: |
| `.\.venv\Scripts\python.exe src\validate_data.py` | **`PASS`** (all 6 validator modules) | `<3s` |
| `.\.venv\Scripts\python.exe -m pytest tests\test_cleaning_validation.py -v --tb=short` | **`6 passed, 0 failed, 0 skipped, 0 errors`** | `2.29s` |
| `.\.venv\Scripts\python.exe -m pytest tests\test_cleaning_unit.py tests\test_cleaning_integration.py tests\test_cleaning_validation.py -v --tb=short` | **`41 passed, 0 failed, 0 skipped, 0 errors`** (`29` unit + `6` integration + `6` validation) | `20.44s` |

*(No code coverage percentage is claimed because no coverage instrumentation tool was run.)*

---

## 4. Defects Found & Fixed During Task 5

- **Production data defects:** **`0`** (zero regeneration needed).
- **Validator bug caught and fixed in `src/validate_data.py`:** On the initial Task 5 run, `validate_financials` raised `AssertionError: Non-CO rows have 268559 non-null values in gross_principal_loss_proxy` because `len(non_co_mask)` (full dataset length) was used instead of `len(filtered)` (non-CO length). Fixed cleanly to `filtered = fin_tbl[pcol].filter(non_co_mask); non_null_other = len(filtered) - filtered.null_count` and re-verified (`41/41` pass).
- **Validator precision expectations updated:** Updated `src/validate_data.py` to exact `DECIMAL(14,2)` `ROUND_HALF_UP` expectations (`$54,121,697.95`, `$2,728,895,582.55`, `85` negative rows) while keeping historical Phase 1 unrounded/float64 benchmarks documented separately in `HISTORICAL_PHASE1_UNROUNDED`.

---

## 5. Files Created / Modified in Task 5

- Created: `docs/financial_precision_policy.md`
- Created: `docs/data_validation_results.json`
- Created: `docs/internal/phase2_task5_validation_report.md`
- Updated: `src/validate_data.py` (modular validators, exact `Decimal` assertions, record-level formula/NULL/band/cohort checks)
- Updated: `tests/test_cleaning_validation.py` (`1` wrapper test → `6` criterion-specific validation tests)
- Updated: `docs/internal/data_validation_plan.md` (cross-reference to approved precision policy & `85` exact Decimal count)
- Updated: `PROJECT_STATUS.md`

---

## 6. Final Recommendation

**`PASS`** — All independent raw-to-clean, schema, data-quality, financial precision, cohort, and leakage checks passed with zero production data defects. Phase 2 is **not** marked complete yet; awaiting user approval before proceeding to **Phase 2, Task 6**.
