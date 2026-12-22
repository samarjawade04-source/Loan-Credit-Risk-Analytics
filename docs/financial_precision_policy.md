# Financial Precision & Rounding Policy

**Project:** Loan & Credit Risk Analytics  
**Status:** **APPROVED** (Phase 2, Task 5)  
**Production Run Bound:** `20261222T133151Z_97aedc5e` (`loans_cleaned.parquet` SHA-256 `893ea220dab653e0f0c318e6c1fcc1a35a234dcc0cbd939a493aa84188ec9d79`)

---

## 1. Approved Standard

All monetary columns in the cleaned Parquet dataset (`loans_cleaned.parquet`) and future PostgreSQL warehouse tables use:

- **Type:** `decimal128(14, 2)` (Parquet) / `NUMERIC(14, 2)` (PostgreSQL) *(with `decimal128(12, 2)` for `installment` and `total_rec_late_fee`)*
- **Rounding mode:** Exact decimal **`ROUND_HALF_UP`** per row during cleaning (`parse_decimal` in `src/clean_data.py`).
- **Signed value preservation:** Negative values (including negative `net_principal_loss_proxy` on `'Charged Off'` loans and tiny negative `total_rec_late_fee` adjustments) are **never** silently floored to zero.
- **No binary floating-point equality:** Financial validation assertions use exact `Decimal` arithmetic only.

---

## 2. Source-Precision vs. Cleaned-Precision Benchmarks (Verified Independently)

Raw-source streaming verification directly against `data/raw/accepted_2007_to_2018Q4.csv.gz` (without calling `src/clean_data.py` transformation functions) confirmed the following exact relationship between unrounded raw source values, Phase 1 historical benchmarks, and approved `DECIMAL(14,2)` cleaned values:

### Standard `'Charged Off'` Loans (`n = 268,559`)

| Metric | Raw Unrounded `Decimal` Sum | Phase 1 Historical Report | Cleaned `DECIMAL(14,2)` (`ROUND_HALF_UP`) | Delta (`Cleaned − Raw`) | Sub-Cent Source Rows |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `gross_principal_loss_proxy` | `$2,999,584,427.15` | `$2,999,584,427.15` | `$2,999,584,427.15` | `$0.00` | `0` |
| `recoveries` | `$324,810,542.54536313085114` | `$324,810,542.55` | `$324,810,542.55` | `+$0.004637` (`$0.00` rounded) | `24` |
| `collection_recovery_fee` | `$54,121,686.288082061206533746` | `$54,121,686.29` | **`$54,121,697.95`** | **`+$11.661918`** (**`+$11.66`**) | **`155,711`** |
| `net_recovery_amount` | `$270,688,856.257281...` | `$270,688,856.26` | **`$270,688,844.60`** | **`-$11.66`** | — |
| `net_principal_loss_proxy` | `$2,728,895,570.892719...` | `$2,728,895,570.89` | **`$2,728,895,582.55`** | **`+$11.66`** | — |

- **Relative magnitude:** `+$11.66 / $54,121,686.29 = +0.0000215%` (`+0.00000043%` of `$2.73B` net loss proxy).
- **Portfolio-wide `collection_recovery_fee`:** Raw unrounded sum `$54,216,619.196082183405735550` (Phase 1 `profiling_metrics.json`: `$54,216,619.2`) vs. cleaned `DECIMAL(14,2)` sum **`$54,216,630.84`** (delta `+$11.64` across all loans).
- **Portfolio-wide `recoveries`:** Raw unrounded sum `$325,262,956.86289283607364` vs. cleaned `DECIMAL(14,2)` sum **`$325,262,956.86`**.

### Negative Net Principal Loss Proxy Boundary (`< -$0.01`)

| Evaluation Method | Count (`< -$0.01`) | Explanation |
| :--- | ---: | :--- |
| Exact raw unrounded `Decimal` | **`85`** | `1` additional row equals **exact `-$0.01`** (`co_raw_eq_m001 = 1`) |
| Cleaned `DECIMAL(14,2)` (`ROUND_HALF_UP`) | **`85`** | `0` boundary shifts between raw and rounded `Decimal` |
| IEEE-754 binary `float64` (Phase 1) | **`86`** | Binary representation artifact on the exact `-$0.01` row (`float(raw) < -0.01`) |

---

## 3. Governance Rules

1. **Preserve Phase 1 evidence:** `docs/profiling_metrics.json` and historical Phase 1 reports remain unmodified as original profiling evidence.
2. **Do not regenerate production Parquet:** The `+$11.66` quantization delta is material-free (`0.00002%`) and explicitly approved under `DECIMAL(14,2)` `ROUND_HALF_UP`.
3. **Validator separation:** `src/validate_data.py` validates exact `DECIMAL(14,2)` expectations (`$54,121,697.95`, `$2,728,895,582.55`, `85` rows `< -$0.01`) while preserving historical Phase 1 unrounded benchmarks in `HISTORICAL_PHASE1_UNROUNDED`.
4. **Analytical disclosures:** Future SQL/Power BI reports continue to label loss metrics as **estimated signed proxies** (never audited GAAP principal losses) and note the `DECIMAL(14,2)` `ROUND_HALF_UP` policy.
