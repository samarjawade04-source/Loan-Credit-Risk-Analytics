# Phase 2, Task 4 — Full-Dataset Cleaning & Production Parquet Execution Report

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 2, Task 4 — Full-Dataset Cleaning & Production Parquet Generation  
**Run ID:** `20261222T133151Z_97aedc5e`  
**Pipeline Status:** `SUCCESS` (`validation_status: PENDING_FULL_VALIDATION` — Task 5 not yet run)  
**Environment:** Python `3.13.7` (`.venv`), `pandas 3.1.2`, `pyarrow 27.0.0`, Windows

---

## 1. Minor Task 3 Findings Resolved & Regression Tests

1. **`docs/cleaned_schema.md`:** Updated stale draft header counts from `63` / `31` to the verified **`72` total columns** and **`40` selected source columns**.
2. **`src/clean_data.py` (`publish_outputs_atomically`):** Wrapped temporary manifest write and `os.replace` in `try ... except Exception:` to unlink `cleaning_run_manifest.json.tmp` on failure before re-raising.
3. **`src/clean_data.py` (`transform_chunk`):** Replaced `raw_id.isdigit()` with strict ASCII numeric regex `ASCII_ID_RE = re.compile(r"^[0-9]+$")`.
4. **Regression tests added in `tests/test_cleaning_unit.py`:**
   - Asserted `cleaning_run_manifest.json.tmp` is deleted when `json.dump` fails during publication.
   - Parametrized `test_non_ascii_unicode_digit_id_rejected` (`"١٢٣"`, `"²"`, `"１００１"`).
5. **Pre-execution test suite rerun:**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests\test_cleaning_unit.py tests\test_cleaning_integration.py -v --tb=short
   ```
   **Result:** **`35 passed, 0 failed, 0 skipped, 0 errors`** in `19.82s` (`29` unit + `6` integration).

---

## 2. Production Preflight Checks

| Check | Expected | Actual | Status |
| :--- | :--- | :--- | :---: |
| Python virtual environment | `3.13.7` | `3.13.7` | **PASS** |
| `pandas` / `pyarrow` imports | Installed | `3.1.2` / `27.0.0` | **PASS** |
| Available disk space | `>= 5 GiB` | `274.78 GiB` | **PASS** |
| Raw file size | `392,582,231` B | `392,582,231` B | **PASS** |
| Raw file SHA-256 | `55c16f75...d62a2d` | `55c16f75120f897683f02e7aabcf080d0e4a20c4832feb1d592cfa941bd62a2d` | **PASS** |
| Raw CSV header / source cols | `151` cols, all `40` present | `151` cols, `0` missing | **PASS** |
| Output schema length | `72` columns | `72` columns | **PASS** |
| Stale temp files in `data/processed/` | `0` | `0` entries | **PASS** |
| Git ignore protection | Ignored | `.gitignore:55:*.gz`, `:42:*.parquet`, `:36:data/processed/*` | **PASS** |

---

## 3. Production Execution Summary

**Exact command executed (mandatory SHA-256 verification enabled; `--skip-sha-check` NOT used):**
```powershell
.\.venv\Scripts\python.exe src\clean_data.py --chunk-size 50000
```

| Metric | Value |
| :--- | :--- |
| Run ID | `20261222T133151Z_97aedc5e` |
| Schema version | `1.0.0` |
| Started (UTC) | `2026-12-22T13:31:51+00:00` |
| Completed (UTC) | `2026-12-22T13:36:54+00:00` |
| Duration | `303.31s` (`5m 06s` wall clock including startup) |
| Chunks processed | `46` (`45 × 50,000` + `1 × 10,701`) |
| Peak RSS memory (approx.) | **`586.17 MB`** (well under 12 GB RAM) |
| Raw post-header records | **`2,260,701`** |
| Cleaned loan records | **`2,260,668`** |
| Quarantined non-loan records | **`33`** |
| Duplicate / missing `loan_id` | **`0`** / **`0`** |
| LTI-eligible records | **`2,258,997`** |

---

## 4. Status Distribution & Data Quality Flags

### Exact `loan_status_raw` Distribution
| Status String | Expected (Phase 1) | Actual | Match |
| :--- | ---: | ---: | :---: |
| `Fully Paid` | `1,076,751` | `1,076,751` | Exact |
| `Current` | `878,317` | `878,317` | Exact |
| `Charged Off` | `268,559` | `268,559` | Exact |
| `Late (31-120 days)` | `21,467` | `21,467` | Exact |
| `In Grace Period` | `8,436` | `8,436` | Exact |
| `Late (16-30 days)` | `4,349` | `4,349` | Exact |
| `Does not meet the credit policy. Status:Fully Paid` | `1,988` | `1,988` | Exact |
| `Does not meet the credit policy. Status:Charged Off` | `761` | `761` | Exact |
| `Default` | `40` | `40` | Exact |
| **Total** | **`2,260,668`** | **`2,260,668`** | **Exact** |

### Data Quality Flags
| Flag | Expected (Phase 1) | Actual | Match |
| :--- | ---: | ---: | :---: |
| `flag_dti_negative` | `2` | `2` | Exact |
| `flag_dti_eq_999` | `135` | `135` | Exact |
| `flag_dti_gt_100` | `2,561` | `2,561` | Exact |
| `flag_inc_zero` | `1,667` | `1,667` | Exact |
| `flag_inc_gt_1m` | `583` | `583` | Exact |
| `flag_lti_undefined` | `1,671` | `1,671` | Exact |
| `flag_pull_before_issue` | `2,255` | `2,255` | Exact |

### Frozen Cohort Membership Counts
| Cohort | Expected (Phase 1) | Actual | Match |
| :--- | ---: | ---: | :---: |
| `36m` dev (`2011–2014`) | `320,563` | `320,563` | Exact |
| `36m` holdout (`2015`, total / resolved) | `283,173` / `283,026` | `283,173` / `283,026` | Exact |
| `36m` Sept buffer holdout (`2015-01–09`) | `194,363` | `194,363` | Exact |
| `60m` dev (`2011–2012`) | `17,517` | `17,517` | Exact |
| `60m` holdout (`2013`, total / resolved) | `34,392` / `34,382` | `34,392` / `34,382` | Exact |
| `60m` Sept buffer holdout (`2013-01–09`) | `22,503` | `22,503` | Exact |
| Excluded (all other vintages/terms) | `1,605,023` | `1,605,023` | Exact |

---

## 5. Financial Reconciliation & Source-Precision Findings

### Portfolio-Wide Aggregate Totals (`2,260,668` Loans)
| Metric | Actual (`DECIMAL(14,2)`) |
| :--- | ---: |
| Requested loan amount (`loan_amnt`) | `$34,016,115,925.00` |
| Funded principal (`funded_amnt`) | `$34,004,208,600.00` |
| Outstanding principal (`out_prncp`) | `$9,510,384,856.44` |
| Received principal (`total_rec_prncp`) | `$21,489,393,643.58` |
| Recoveries (all loans) | `$325,262,956.86` |
| Collection recovery fees (all loans) | `$54,216,630.84` |

### Standard `'Charged Off'` Reconciliation (`268,559` Loans)
| Metric | Phase 1 Expected | Actual (`DECIMAL(14,2)`) | Delta | Notes |
| :--- | ---: | ---: | ---: | :--- |
| Gross principal loss proxy | `$2,999,584,427.15` | `$2,999,584,427.15` | `$0.00` | Exact match |
| Recoveries (CO) | `$324,810,542.55` | `$324,810,542.55` | `$0.00` | Exact match (raw `Decimal` sum: `$324,810,542.545363...`) |
| Collection recovery fee (CO) | `$54,121,686.29` | `$54,121,697.95` | **`+$11.66`** | **Sub-cent rounding drift** — see finding below |
| Net recovery amount (CO) | `$270,688,856.26` | `$270,688,844.60` | **`-$11.66`** | Exact arithmetic mirror of fee delta |
| Net principal loss proxy (CO) | `$2,728,895,570.89` | `$2,728,895,582.55` | **`+$11.66`** | Exact arithmetic mirror of fee delta |
| CO rows `< -$0.01` | `86` | **`85`** | **`-1` row** | **Exact Decimal count is `85`** — see finding below |

### Verified Root Causes of the Two Discrepancies (No Values Were Altered)
A read-only aggregate diagnostic against `data/raw/accepted_2007_to_2018Q4.csv.gz` confirmed:
1. **`+$11.66` on `collection_recovery_fee` (`0.0000215%` of `$54.12M`):**
   - Exact unrounded raw `Decimal` sum: `$54,121,686.288082061206533746` (matches Phase 1 `$54,121,686.29`).
   - **`155,711` `'Charged Off'` rows** carry sub-cent precision in `collection_recovery_fee`. Per-row `ROUND_HALF_UP` quantization to `DECIMAL(14,2)` introduces a cumulative drift of **`+$11.661917938793466254`** (`+$11.66`), which propagates identically into `net_recovery_amount` (`-$11.66`) and `net_principal_loss_proxy` (`+$11.66`).
2. **`85` vs `86` on `net_principal_loss_proxy < -$0.01`:**
   - Exact unrounded raw `Decimal` evaluation gives **`85`**.
   - Quantized `ROUND_HALF_UP` `Decimal` evaluation also gives **`85`** (`0` boundary shifts between raw and rounded `Decimal`).
   - The Phase 1 count of `86` reflects a likely binary IEEE-754 `float64` comparison artifact near `-$0.01`.

**Action required in Phase 2, Task 5:** Review whether `src/validate_data.py` expectations should be updated to exact `Decimal` (`DECIMAL(14,2)`) expectations (with the documented `+$11.66` quantization delta and `85` rows `< -$0.01`), OR whether `collection_recovery_fee` / `recoveries` should be stored with higher decimal scale (e.g. `DECIMAL(18,6)`). **No values were modified to force reconciliation.**

---

## 6. Production Output Artifacts & Immediate Integrity Checks

| Artifact | Size (Bytes) | Row Groups | Rows | SHA-256 |
| :--- | ---: | ---: | ---: | :--- |
| `data/processed/loans_cleaned.parquet` | `150,406,716` (`143.4 MiB`) | `46` | `2,260,668` | `893ea220dab653e0f0c318e6c1fcc1a35a234dcc0cbd939a493aa84188ec9d79` |
| `data/processed/audit_non_loan_rows.parquet` | `2,346` | `1` | `33` | `3f1d3aafeafb262cf0aca3379d3a0cb036e99fbd0323006b5a6de424172857d0` |
| `data/processed/cleaning_run_manifest.json` | — | — | — | `status: SUCCESS`, `run_id: 20261222T133151Z_97aedc5e` |
| `docs/cleaning_log.csv` | — | — | `1` run row | Matches `run_id`, counts, and `loans_sha256` |

- All expected output files exist and Parquet files are readable: **PASS**
- Exact `72`-column `CLEANED_ARROW_SCHEMA` & `4`-column `AUDIT_ARROW_SCHEMA`: **PASS**
- Manifest SHA-256 hashes match actual output files: **PASS**
- Zero leftover `.tmp*` files in `data/processed/`: **PASS**
- Original raw file unchanged (`392,582,231` B): **PASS**
- Processed outputs ignored by Git (`git status --short`): **PASS**
- Independent full-dataset validation (`src/validate_data.py` / `tests/test_cleaning_validation.py`): **NOT executed** (deferred to Phase 2, Task 5).
