# Phase 2, Task 3 — Synthetic Unit & Small-Sample Integration Test Report

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 2, Task 3 — Synthetic Unit Testing & Small-Sample Integration Testing  
**Environment:** Python `3.13.7` (`.venv`), `pytest 9.2.0`, `pandas`, `pyarrow`, Windows  
**Execution Date:** `2026-12-22`  
**Production Outputs Written:** **None** (verified absent: `loans_cleaned.parquet`, `audit_non_loan_rows.parquet`, `cleaning_run_manifest.json`, `docs/cleaning_log.csv`)

---

## 1. Implementation Review Summary

Reviewed against approved Phase 1 & Phase 2 specifications (`docs/cleaned_schema.md`, `docs/cleaning_rules.md`, `docs/internal/cleaning_pipeline_design.md`, `docs/internal/data_validation_plan.md`, `docs/kpi_definitions.md`, `docs/cohort_definition.md`, `docs/feature_availability.md`):

- `src/clean_data.py` implements the exact **72-column** `CLEANED_ARROW_SCHEMA` (`40` selected source + `15` derived + `7` outcome/proxy + `10` quality/cohort flags) and the `AUDIT_ARROW_SCHEMA` (`4` columns).
- `src/validate_data.py` checks manifest hashes, schema equality, row reconciliation, ID uniqueness, exact status counts, flag counts, financial sums, signed negative proxy count, cohort splits, and leakage whitelist/blacklist disjointness.
- Production raw-file SHA-256 (`55c16f75120f897683f02e7aabcf080d0e4a20c4832feb1d592cfa941bd62a2d`) and size (`392,582,231` B) verification remain mandatory by default (`verify_sha256: bool = True`).
- No functional defects requiring edits to `src/clean_data.py` or `src/validate_data.py` were discovered.

### Minor Non-Blocking Notes Observed During Review
1. `docs/cleaned_schema.md` header text on lines 6 and 14 still references `63` / `31` from an earlier draft, though line 59 explicitly documents the correct total of `40` + `15` + `7` + `10` = `72` columns implemented in code.
2. `publish_outputs_atomically` in `src/clean_data.py` unlinks `manifest_path` before swapping Parquet files (safe against stale-manifest acceptance), though if `json.dump` fails mid-write, the `.json.tmp` file is not unlinked inside that helper.
3. `raw_id.isdigit()` in `transform_chunk` matches non-ASCII Unicode digits (e.g., superscripts); not an issue for ASCII Lending Club IDs, could optionally be tightened to `re.fullmatch(r"[0-9]+", raw_id)`.

---

## 2. Test Execution Results

### 2.1 Initial Synthetic Unit Test Run (Baseline)
Command:
```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_cleaning_unit.py -v --tb=short
```
- **Collected:** `16`
- **Passed:** `16`
- **Failed:** `0`
- **Skipped:** `0`
- **Errors:** `0`
- **Duration:** `1.52s`

### 2.2 Strengthened Unit + Small-Sample Integration Test Run
Command:
```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_cleaning_unit.py tests\test_cleaning_integration.py -v --tb=short
```
- **Collected:** `32` (`26` unit + `6` integration)
- **Passed:** `32`
- **Failed:** `0`
- **Skipped:** `0`
- **Errors:** `0`
- **Duration:** `26.62s`

> **Coverage Measurement Note:** A code coverage percentage is **not** claimed because no coverage measurement tool (`pytest-cov` / `coverage.py`) was run. Coverage was verified structurally against every required specification item listed below.

---

## 3. Unit Test Coverage Additions (`tests/test_cleaning_unit.py`)

Added `10` new unit tests (from `16` → `26` tests), without modifying or weakening any existing assertion:

1. `test_quarantine_metadata_in_transform_chunk` — verifies quarantine routing, `source_line_number`, `chunk_index`, `raw_id_text`, `classification`, and `AUDIT_ARROW_SCHEMA`.
2. `test_unexpected_loan_status_term_and_missing_columns_raise` — verifies strict rejection of unknown `loan_status`, invalid `term`, and missing source columns.
3. `test_parse_int_and_decimal_null_and_invalid_edge_cases` — covers `parse_decimal` rounding (`10.004`, `-10.005`), null/empty guards, and `parse_int` (`.0` float-formatted ints, null/empty, invalid strings, non-integrals).
4. `test_date_precision_pull_before_issue_and_credit_history_months` — verifies month-level `date(YYYY, MM, 1)` precision, `issue_year`/`month`/`quarter`/`vintage`, `credit_history_months`, `flag_pull_before_issue`, and invalid/missing date errors.
5. `test_extreme_income_and_missing_values_not_zeroed` — verifies `flag_inc_gt_1m` boundary (`1,000,000.00` vs `1,000,000.01` vs `110,000,000.00`) and confirms missing numeric/date/employment/outcome/proxy fields stay `None` (never silently zeroed).
6. `test_all_analytical_band_boundaries_complete` — exhaustively tests every boundary of `income_band`, `dti_band`, `loan_size_band`, and `lti_band`.
7. `test_all_outcome_group_mappings_and_proxy_nullability` — verifies exact 9-status `outcome_group` mapping and confirms financial proxies are populated **only** for `'Charged Off'`.
8. `test_negative_net_loss_threshold_and_extended_cohort_boundaries` — verifies `-0.01` vs `-0.02` threshold for `co_neg_net_loss_count`, extended 2010–2016 cohort boundaries for `36m`/`60m`, September cutoff flags, and invalid `term_months` rejection.
9. `test_required_leakage_columns_blacklisted` — verifies all 18 post-origination/outcome columns are blacklisted and disjoint from `ORIGINATION_POLICY_WHITELIST`, and confirms `loan_id` and `issue_date` are excluded from the whitelist.
10. `test_publish_failure_during_manifest_write_leaves_no_success_manifest` — monkeypatches `json.dump` to fail during atomic publication and verifies prior manifest is removed and temp Parquet files are gone.

---

## 4. Small-Sample Integration Test Results (`tests/test_cleaning_integration.py`)

All tests executed inside isolated pytest `tmp_path` directories:

1. **`test_production_sha_check_remains_mandatory_by_default`:** Passed. Default `verify_sha256=True` rejects sample files with `Raw size mismatch`.
2. **`test_synthetic_multichunk_integration_with_independent_expectations`:** Passed.
   - `12` raw post-header rows across `3` chunks (`chunk_size=4`) → `10` cleaned loan rows + `2` quarantined rows (`quarterly_funding_summary`, `legacy_policy_divider`).
   - Exact `72`-column `CLEANED_ARROW_SCHEMA` verified on every row group (`3` row groups).
   - Hand-calculated totals matched exactly: `loan_amnt = $104,999.99`, `funded_amnt = $104,999.99`, `out_prncp = $12,750.75`, `CO gross = $4,500.00`, `CO recoveries = $1,800.00`, `CO fee = $250.00`, `CO net = $2,950.00` (with `1` negative net loss proxy preserved at `-$200.00`).
   - `lti_eligible_records = 8` (`1004` zero income and `1005` missing income excluded).
   - PyArrow `decimal128(14, 2)` comparison with `Decimal("-0.01")` (as used by `src/validate_data.py`) passed.
   - Manifest SHA-256 hashes, `run_id`, and `cleaning_log.csv` matched actual outputs; zero `.tmp*` files remained.
3. **`test_reproducibility_across_different_chunk_sizes`:** Passed. Runs with `chunk_size=3` and `chunk_size=7` produced identical logical Arrow tables (sorted by `loan_id`), counts, and financial totals.
4. **`test_failure_safety_duplicate_id_and_invalid_row_cleanup`:** Passed. Both duplicate IDs across chunks and unexpected invalid non-numeric rows raised `ValueError`, wrote no manifest, and left zero `.tmp*` files.
5. **`test_failure_safety_during_write_and_publication_with_prior_success`:** Passed.
   - Simulated write failure on chunk 2 preserved the prior successful output Parquet and manifest intact with zero `.tmp*` files.
   - Simulated `os.replace` failure during publication unlinked the prior manifest so incomplete/mixed-run outputs cannot be accepted as `SUCCESS`, with zero `.tmp*` files.
6. **`test_bounded_real_source_sample_integration`:** Passed.
   - Bounded to the first **`50,000`** post-header rows extracted read-only from `data/raw/accepted_2007_to_2018Q4.csv.gz` into `tmp_path` (`chunk_size=15_000`, `4` row groups).
   - No borrower-level records exposed in reports or console output.
   - Independently reconciled via `csv.DictReader` + `Decimal` (without invoking pipeline helpers): exact match on raw/cleaned/quarantined counts, unique non-null `loan_id`, `loan_status_raw` counts, `loan_amnt`/`funded_amnt`/`out_prncp` sums, Charged Off loss/recovery/fee/net totals, `72`-column `CLEANED_ARROW_SCHEMA`, and manifest SHA-256 hashes.

---

## 5. Readiness Recommendation

**READY** for Phase 2, Task 4 (Full-Dataset Cleaning & Full-Dataset Validation), subject to user approval.

- Production raw integrity checks remain enforced by default (never pass `--skip-sha-check` for production).
- No PostgreSQL database, schema, table, or `.env` file was created.
- No raw files or final production output paths were modified.
- `tests/test_cleaning_validation.py` was **not** executed (deferred until after full-dataset cleaning is approved).
