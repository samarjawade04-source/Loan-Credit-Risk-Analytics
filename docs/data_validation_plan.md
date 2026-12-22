# Data Validation & Automated Testing Plan

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 2, Task 1 — Testing Plan (NOT Yet Executed)  
**Framework:** `pytest` (already installed in `.venv`: `pytest 9.2.0`)

---

## 1. Test Suite Architecture

1. **Unit Tests (`tests/test_cleaning_unit.py`):** Fast tests (`<2s`) on small synthetic DataFrames covering edge cases, boundary values, parsing, flags, signed loss proxies, and cohort assignment logic.
2. **Full-Dataset Validation (`tests/test_cleaning_validation.py`):** Read-only checks against the generated `data/processed/loans_cleaned.parquet`, `audit_non_loan_rows.parquet`, and `cleaning_run_manifest.json` verifying exact Phase 1 reconciled expectations (using PyArrow selective column reads so RAM stays tiny).

---

## 2. Planned Test Cases & Verified Expected Values

| # | Test Category | Synthetic Unit Test | Full-Dataset Validation (Verified Phase 1 Expected Values) |
| ---: | :--- | :--- | :--- |
| 1 | **Row reconciliation** | Mix of numeric IDs + footer text rows → asserts exact split | `cleaned == 2,260,668`, `quarantined == 33`, sum `== 2,260,701` |
| 2 | **Unique & non-null IDs** | Duplicate ID raises ValueError; non-numeric quarantined | `0` nulls, `2,260,668` unique `loan_id` |
| 3 | **Outcome categories** | Maps all 9 strings; unresolved → `is_charged_off = NULL` | Exact counts match Phase 1 (`FP: 1,076,751`, `CO: 268,559`, `Current: 878,317`, `Default: 40`, etc.) |
| 4 | **Date parsing & anomalies** | Parses `Jun-2007` → `2007-06-01`; flags `last_credit_pull_d < issue_d` | `issue_date` `2007-06-01` to `2018-12-01`; `flag_pull_before_issue == 2,255` |
| 5 | **Missing-value handling** | Empty `emp_length` → raw `NULL`, clean `'Unknown / Missing'` | `emp_length_raw` null `== 146,907`; `dti` null `== 1,711`; `annual_inc` null `== 4` |
| 6 | **Band boundary conditions** | Tests exact edges (`$30k`, `$50k`, `10%`, `20%`, `999.0`, `-1.0`, `0.10`, `0.40`) | Zero unexpected/unmapped band labels |
| 7 | **LTI eligibility** | `annual_inc == 0` or `NULL` → `loan_to_income_ratio = NULL`, `flag_lti_undefined = True` | `2,258,997` non-null `loan_to_income_ratio`; `1,671` undefined (`1,667` zero + `4` null) |
| 8 | **Anomaly flags** | Negative/999/`>100` DTI & zero/`>1M` income flagged, rows kept | `dti_neg == 2`, `dti_999 == 135`, `dti_gt_100 == 2,561`, `inc_zero == 1,667`, `inc_gt_1m == 583` |
| 9 | **Financial precision & totals** | Decimal arithmetic preserves cents with no float drift | `SUM(loan_amnt) == $34,016,115,925.00`; `SUM(funded_amnt) == $34,004,208,600.00`; `SUM(out_prncp) == $9,510,384,856.44` (within `±$0.05` decimal tolerance) |
| 10 | **Signed loss proxies** | Recovery `>` unpaid principal keeps **negative** net loss (not floored) | `CO`: `gross == $2,999,584,427.15`, `rec == $324,810,542.55`, `fee == $54,121,697.95` (`DECIMAL(14,2)` `ROUND_HALF_UP`; raw unrounded `$54,121,686.29`), `net_proxy == $2,728,895,582.55`; **`85`** rows `< -$0.01` exact `Decimal` (`86` historical float64 artifact — see `docs/financial_precision_policy.md`) |
| 11 | **Cohort & split integrity** | Verifies `dev`/`holdout`/`excluded` never overlap | `36m` dev `320,563`, holdout `283,173` (`283,026` resolved); `60m` dev `17,517`, holdout `34,392` (`34,382` resolved); `0` overlap |
| 12 | **September buffer flag** | Tests `2015-09-01` (`True`) vs `2015-10-01` (`False`) | `36m` `194,363` rows (`194,357` resolved); `60m` `22,503` rows (`22,503` resolved) |
| 13 | **Leakage prevention** | Asserts whitelist ∩ blacklist `== ∅` | Policy feature whitelist excludes all post-origination/outcome columns |
| 14 | **Parquet schema consistency** | Validates fixed `pa.Schema` matches `docs/cleaned_schema.md` | Exact `72` columns and declared PyArrow types |
| 15 | **Determinism / reproducibility** | Two runs on same small fixture produce identical values | Re-run produces identical row counts, sums, and manifest metrics |

---

## 3. Acceptance Gate Before PostgreSQL Loading

PostgreSQL schema creation and loading (Phase 2, Task 3) may begin **only** when:
- All unit tests pass (`pytest tests/test_cleaning_unit.py`)
- All full-dataset validation tests pass (`pytest tests/test_cleaning_validation.py`)
- `data/processed/cleaning_run_manifest.json` confirms successful atomic write and zero unexpected parse errors.
