# Data Quality Report — Phase 1, Task 5

**Project:** Loan & Credit Risk Analytics  
**Source File:** `data/raw/accepted_2007_to_2018Q4.csv.gz` (read-only)  
**Profiling Script:** `src/profile_raw_data.py`  
**Metrics Artifact:** `docs/profiling_metrics.json` (aggregate-only, no borrower PII)  
**Column Profile:** `docs/column_profile.csv` (`151` columns)  
**Execution:** `2026-12-22T10:23:42Z` | Elapsed: `312.7s` | Peak RSS: `~813.4 MB` (well within 12 GB RAM)

---

## 1. Structural Data Quality

| Metric | Count |
| :--- | ---: |
| Total columns | `151` |
| Total post-header records scanned | `2,260,701` |
| Blank rows | `0` |
| Wrong-column-count (malformed) rows | `0` |
| Embedded non-numeric `id` rows (footer/summary text) | **`33`** |
| Valid numeric-`id` loan records | **`2,260,668`** |
| Unique numeric loan IDs | **`2,260,668`** |
| Duplicate IDs | **`0`** |
| Exact duplicate rows | **`0`** |
| Conflicting duplicate IDs | **`0`** |

**Classification of the 33 non-numeric `id` rows:**
- `32` quarterly funding summary lines (`Total amount funded in policy code 1: ...` / `Total amount funded in policy code 2: ...`, each with `1` non-empty column).
- `1` divider row at line `1,651,667`: `Loans that do not meet the credit policy` (`1` non-empty column).
- None were silently dropped; all `2,260,701` records reconcile exactly (`2,260,668 + 33 = 2,260,701`).

---

## 2. Column-Level Overview (All 151 Columns)

The full per-column table remains local as `docs/column_profile.csv`.

- **Entirely missing (`100%` null):** `1` column (`member_id`).
- **Constant among non-null values (`distinct = 1`):** `4` columns (`policy_code` — always `1`, 0% missing; `hardship_type`, `deferral_term`, `hardship_length` — each `99.5171%` missing with only `10,917` non-null rows).
- **Parsing integrity:** `0` numeric parse failures and `0` `Mon-YYYY` date parse failures across all numeric and date columns.
- **Dictionary coverage:** `55` columns in `LoanStats`, `27` in `browseNotes` only, `69` undocumented in the local `LCDataDictionary.xlsx` mirror.
- **Note on capped distinct counts:** Columns with `>=50,000` distinct values are marked as capped in `column_profile.csv` (`distinct_is_capped = True`) to keep RAM usage strictly bounded.

---

## 3. Core Business Field Summaries (`n = 2,260,668`)

### Numeric Fields

| Field | Missing | Min | Median (p50) | Mean | Max | Sum | Flags |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `loan_amnt` | `0` | `500.00` | `12,900.00` | `15,046.93` | `40,000.00` | `$34,016,115,925` | 0 neg, 0 zero |
| `funded_amnt` | `0` | `500.00` | `12,875.00` | `15,041.66` | `40,000.00` | `$34,004,208,600` | 0 neg, 0 zero |
| `funded_amnt_inv` | `0` | `0.00` | `12,800.00` | `15,023.44` | `40,000.00` | `$33,963,004,961` | 233 zeros |
| `int_rate` | `0` | `5.31` | `12.62` | `13.09` | `30.99` | — | Float (no `%` symbol) |
| `installment` | `0` | `4.93` | `377.99` | `445.81` | `1,719.83` | `$1,007,821,219` | 0 neg, 0 zero |
| `annual_inc` | `4` | `0.00` | `65,000.00` | `77,992.43` | `110,000,000.00` | — | **Extreme max (`$110M`), 1,667 zeros** |
| `dti` | `1,711` | `-1.00` | `17.84` | `18.82` | `999.00` | — | **2 negative values, sentinel/extreme `999.0`** |

### Key Categoricals

- **`term`:** `36 months` (`1,609,754` | `71.2%`), `60 months` (`650,914` | `28.8%`)
- **`grade`:** `B` (`663,557`), `C` (`650,053`), `A` (`433,027`), `D` (`324,424`), `E` (`135,639`), `F` (`41,800`), `G` (`12,168`)
- **`verification_status`:** `Source Verified` (`886,231`), `Not Verified` (`744,806`), `Verified` (`629,631`)
- **`home_ownership`:** `MORTGAGE` (`1,111,450`), `RENT` (`894,929`), `OWN` (`253,057`), `ANY` (`996`), `OTHER` (`182`), `NONE` (`54`)
- **`emp_length`:** `10+ years` (`748,005`), `<MISSING>` (`146,907` | `6.50%`), remaining 10 buckets populated
- **`purpose` (top 4):** `debt_consolidation` (`1,277,877`), `credit_card` (`516,971`), `home_improvement` (`150,457`), `other` (`139,440`)
- **`addr_state`:** `51` jurisdictions (50 states + DC; `IA` has only `14` loans; top: `CA` `314,533`, `NY` `186,389`, `TX` `186,335`, `FL` `161,991`)

---

## 4. Loan Status & Temporal Audit

### Exact `loan_status` Counts

| `loan_status` | Count | Share |
| :--- | ---: | ---: |
| `Fully Paid` | `1,076,751` | `47.63%` |
| `Current` | `878,317` | `38.85%` |
| `Charged Off` | `268,559` | `11.88%` |
| `Late (31-120 days)` | `21,467` | `0.95%` |
| `In Grace Period` | `8,436` | `0.37%` |
| `Late (16-30 days)` | `4,349` | `0.19%` |
| `Does not meet the credit policy. Status:Fully Paid` | `1,988` | `0.09%` |
| `Does not meet the credit policy. Status:Charged Off` | `761` | `0.03%` |
| `Default` | `40` | `<0.01%` |

*(No default/non-default mapping has been finalized yet.)*

### Temporal Coverage & Sequence Checks

| Date Field | Min (`YYYYMM`) | Max (`YYYYMM`) | Distinct Months | Latest Peak Month |
| :--- | :---: | :---: | :---: | :--- |
| `issue_d` | `200706` | `201812` | `139` | `201812` (`40,134`) |
| `last_pymnt_d` | `200712` | `201903` | `136` | `201903` (`853,003`) |
| `next_pymnt_d` | `200801` | `201905` | `106` | `201904` (`912,221`) |
| `last_credit_pull_d` | `200705` | `201904` | `141` | `201903` (`1,371,381`); `201904` (`2`) |

- **Date sequence anomalies:**
  - `last_pymnt_d < issue_d`: `0`
  - `next_pymnt_d < issue_d`: `0`
  - `next_pymnt_d < last_pymnt_d`: `0`
  - `last_credit_pull_d < issue_d`: **`2,255` rows** (pre-origination credit pull dates)
- **Observation-date evidence (NOT assumed):** The sharp concentration of `last_pymnt_d` (`201903`: `853,003`), `next_pymnt_d` (`201904`: `912,221`), and `last_credit_pull_d` (`201903`: `1,371,381`), alongside Kaggle's `lastUpdated` (`2019-04-10T18:03:34.347Z`), points to an extraction window around **late March / early April 2019**, though no explicit `as_of_date` field exists in the CSV.

### Right-Censoring by Origination Year (`Current` Share)

- `2007–2012`: `0` `Current` (fully resolved)
- `2013`: `6` `Current` (virtually resolved)
- `2014`: `11,919` `Current` (long-term 60m tail)
- `2015`: `43,299` `Current`
- `2016`: `134,061` `Current`
- `2017`: `261,851` `Current`
- `2018`: `427,181` `Current` (heavily right-censored)

---

## 5. Financial Field Reconciliation (No KPI Formulas Finalized)

### Aggregate Totals by Key Statuses

| `loan_status` | Rows | `funded_amnt` | `total_rec_prncp` | `out_prncp` | `recoveries` | `collection_recovery_fee` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `Fully Paid` | `1,076,751` | `$15,210,022,825` | `$15,210,022,797` | `$0` | `$0` | `$0` |
| `Charged Off` | `268,559` | `$4,177,988,425` | `$1,178,403,998` | `$0` | `$324,810,543` | `$54,121,686` |
| `Current` | `878,317` | `$14,002,818,250` | `$4,877,056,940` | `$9,125,761,310` | `$0` | `$0` |
| `Late (31-120 days)` | `21,467` | `$363,792,975` | `$119,546,609` | `$244,246,366` | `$0` | `$0` |
| `In Grace Period` | `8,436` | `$149,085,700` | `$57,041,338` | `$92,044,362` | `$0` | `$0` |
| `Late (16-30 days)` | `4,349` | `$75,633,975` | `$27,684,089` | `$47,949,886` | `$0` | `$0` |
| `Policy: Fully Paid` | `1,988` | `$17,254,600` | `$17,254,599` | `$0` | `$0` | `$0` |
| `Policy: Charged Off` | `761` | `$7,037,825` | `$2,192,181` | `$0` | `$452,414` | `$94,933` |
| `Default` | `40` | `$574,025` | `$191,092` | `$382,933` | `$0` | `$0` |

### Discrepancy Checks

- `loan_amnt != funded_amnt` (`>$0.01`): `2,065` rows (`$11,907,325.00` total difference)
- `funded_amnt != funded_amnt_inv` (`>$0.01`): `151,111` rows (`$41,203,639.19` total difference)
- `total_rec_prncp > funded_amnt` (`>$0.01`): `82` rows (`$2.06` total excess; `0` rows `>$1.00`)
- `out_prncp > funded_amnt` (`>$0.01`): **`0` rows**
- `collection_recovery_fee > recoveries` (`>$0.01`): **`0` rows**
- Negative `total_rec_late_fee`: `8` tiny negative values (rounding magnitude `<$0.00005`)

### Accounting Identity Residuals

1. **Identity A:** `total_pymnt - (total_rec_prncp + total_rec_int + total_rec_late_fee + recoveries)`
   - Range: `[-$0.01, +$0.01]`, median `$0.00`, `0` rows `>$1.00` (`51` rows `>$0.01` rounding only).
2. **Identity B:** `funded_amnt - (total_rec_prncp + out_prncp)`
   - `Current`: **exact `$0.00`** on all `878,317` rows.
   - `Default`: **exact `$0.00`** on all `40` rows.
   - `Fully Paid`: sum `$27.66` (`p50 = $0.00`, only `4` rows `>$1.00`, max `$2.00`).
   - `Charged Off`: **`$2,999,584,427.15`** across `268,559` loans (mean `$11,169.18`, median `$9,502.43`, min `$0.00`, max `$40,000.00`).
   - `Policy: Charged Off`: **`$4,845,644.10`** across `761` loans.

---

## 6. Key Data Quality Issues & Blockers for Next Phase

1. **33 embedded footer/summary rows** must be explicitly separated during ingestion (never silently dropped).
2. **Severe right-censoring on 2016–2018 vintages** (especially 60-month loans) requires explicit seasoning rules before comparing vintage performance.
3. **No explicit default/charge-off dates or monthly payment tape** — fixed-horizon PD (e.g., 12m/24m default rate) is not strictly supported.
4. **Outliers/sentinels:** `annual_inc` max `$110M` & `1,667` zeros; `dti` has `2` negative rows & `max = 999.0`.
5. **69 undocumented columns** in the local `LCDataDictionary.xlsx` mirror (core/financial fields are all documented).
6. **`2,255` pre-origination `last_credit_pull_d`** dates (`last_credit_pull_d < issue_d`).
