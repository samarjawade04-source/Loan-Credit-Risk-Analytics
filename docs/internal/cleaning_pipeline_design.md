# Data Cleaning Pipeline Design — `src/clean_data.py`

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 2, Task 1 — Implementation Plan (NOT Yet Executed)  
**Target Environment:** Python `3.13.7` (`.venv`), `pandas 3.1.2`, `pyarrow 27.0.0`, 12 GB RAM, `267.83 GiB` free disk space

---

## 1. Deterministic 15-Step Transformation Sequence

1. **Pre-flight & Integrity Check:** Confirm free disk space (`>= 5 GiB`), verify `data/raw/accepted_2007_to_2018Q4.csv.gz` size (`392,582,231` B) and SHA-256 (`55c16f75120f897683f02e7aabcf080d0e4a20c4832feb1d592cfa941bd62a2d`) before reading. Abort immediately on mismatch.
2. **Initialize Temporary Outputs:** Create temp paths inside `data/processed/`:
   - `loans_cleaned.parquet.tmp`
   - `audit_non_loan_rows.parquet.tmp`
   - Never write directly to final filenames until all validations pass.
3. **Chunked Gzip CSV Ingestion:** Stream `data/raw/accepted_2007_to_2018Q4.csv.gz` using `pandas.read_csv(..., compression='gzip', usecols=SELECTED_40_COLS, dtype=str, keep_default_na=False, encoding='utf-8', chunksize=50_000)`. *(Fallback: `chunksize=25_000` if RSS exceeds 1.5 GB.)*
4. **Quarantine Non-Loan Summary/Divider Rows:** Separate rows where `id.strip()` is not all digits into `audit_rows` (`33` expected: `32` funding summary rows + `1` policy divider row). Record source line number, raw `id` text, and chunk index. Never silently drop.
5. **Identifier Validation:** Cast remaining `id` → `loan_id` (`int64`). Maintain a compact `seen_ids` set/check across chunks to assert zero duplicates (`2,260,668` unique IDs).
6. **Numeric Type Conversion:** Parse financial/numeric columns using `Decimal`/float64 → `pyarrow.decimal128(p, s)` with strict failure counts (fail if any unexpected parse error occurs).
7. **Date Parsing:** Parse `Mon-YYYY` strings (`issue_d`, `earliest_cr_line`, `last_pymnt_d`, `next_pymnt_d`, `last_credit_pull_d`) into first-of-month `DATE` (`date32`). Assert `0` parse failures.
8. **Category Standardization:** Trim whitespace and standardize case per `docs/cleaned_schema.md`, while preserving **exact original `loan_status_raw`** strings.
9. **Missing-Value Handling:** Convert empty strings (`""`) to `NULL` explicitly (preserve missing values; map `emp_length_clean` to `'Unknown / Missing'` without altering `emp_length_raw`).
10. **Financial Precision & Signed Proxies:** Preserve signed `gross_principal_loss_proxy`, `net_recovery_amount`, and `net_principal_loss_proxy` for `'Charged Off'` rows only (never floor negative values to zero).
11. **Data Quality Flags:** Compute all `7` anomaly flags (`flag_dti_*`, `flag_inc_*`, `flag_lti_undefined`, `flag_pull_before_issue`).
12. **Outcome Classification:** Compute `outcome_group`, `is_resolved`, `is_charged_off` (`NULL` for unresolved/legacy), and `is_legacy_policy`.
13. **Derived Analytical Fields & Cohort Membership:** Compute temporal keys (`issue_year`, `issue_month`, `issue_quarter`, `vintage`), `term_months`, standardized bands (`income_band`, `dti_band`, `loan_size_band`, `lti_band`), `loan_to_income_ratio`, `fico_midpoint`, `credit_history_months`, `is_mature_cohort`, `cohort_split`, and `is_sept_buffer_eligible` (using frozen Phase 1 boundaries).
14. **Streaming Parquet Write:** Convert each cleaned chunk to a `pyarrow.Table` enforcing a **fixed pre-declared `pa.Schema`**, write incrementally via `pq.ParquetWriter(..., compression='snappy')`, and release chunk memory immediately (never concatenate all chunks in RAM).
15. **Atomic Verification, Swap & Manifest:**
    - Close writers and re-read row counts + aggregate reconciliation checksums from `loans_cleaned.parquet.tmp` and `audit_non_loan_rows.parquet.tmp`.
    - Assert `cleaned_rows + quarantined_rows == 2,260,701` and `cleaned_rows == 2,260,668`.
    - Atomically replace targets with `os.replace()` only after every check passes.
    - Write `data/processed/cleaning_run_manifest.json` **last** (containing timestamp, SHA-256 of raw + outputs, row counts, elapsed seconds, peak RSS, and Phase 1 reconciliation deltas).
    - On any exception: delete `.tmp` files (or leave unpromoted) and exit non-zero so partial outputs can never be mistaken for valid datasets.

---

## 2. Memory & Storage Estimates (12 GB RAM)

| Component | Estimate | Notes |
| :--- | :--- | :--- |
| Peak Python RSS (`chunksize=50_000`, `40` source cols) | `~350–650 MB` | Well under 12 GB RAM (Phase 1 full 151-col profiler peaked at `813 MB`) |
| `data/processed/loans_cleaned.parquet` (Snappy, `72` cols) | `~150–260 MB` | Columnar compression on `2.26M` rows |
| `data/processed/audit_non_loan_rows.parquet` (`33` rows) | `< 15 KB` | Quarantined summary/divider records |
| `data/processed/cleaning_run_manifest.json` | `< 10 KB` | Provenance, hashes, and reconciliation stats |
| Free disk space verified (`C:\`) | `267.83 GiB` | Ample (>1,000× required) |

---

## 3. Expected Output Artifacts (When Executed in Phase 2 Task 2)

- Code: `src/clean_data.py`
- Processed data (Git-ignored): `data/processed/loans_cleaned.parquet`, `data/processed/audit_non_loan_rows.parquet`, `data/processed/cleaning_run_manifest.json`
- Tests: `tests/test_cleaning_unit.py`, `tests/test_cleaning_validation.py`
- Note: All `.parquet` and `data/processed/*` outputs are excluded by `.gitignore`.
