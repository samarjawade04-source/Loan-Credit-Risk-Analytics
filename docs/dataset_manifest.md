# Dataset Manifest — Loan & Credit Risk Analytics

**Phase:** Phase 1, Task 4B — Dataset Acquisition & Integrity Verification  
**Verification Date:** `2026-12-22`  
**Status:** Acquired & integrity-verified locally (**not yet approved for cleaning, SQL modeling, or KPI finalization**)

---

## 1. Verified Source Metadata

### Primary Dataset
- **Title:** `All Lending Club loan data`
- **Kaggle Reference:** `wordsforthewise/lending-club` (Dataset ID `902`, Version `3`)
- **Publisher:** Nathan George (`wordsforthewise`)
- **Source URL:** `https://www.kaggle.com/datasets/wordsforthewise/lending-club`
- **Last Updated (Kaggle API):** `2019-04-10T18:03:34.347Z`
- **License (Kaggle API & HTML JSON-LD):** `CC0: Public Domain` (`https://creativecommons.org/publicdomain/zero/1.0/`)
- **Original Provenance:** LendingClub historical download portal (`https://www.lendingclub.com/info/download-data.action`), preprocessed by publisher (`https://github.com/nateGeorge/preprocess_lending_club_data`) to strip `%` from `int_rate` and `revol_util` and cast them to floats.
- **Original-source redistribution:** The original portal now redirects to the current banking site. Its historical download terms could not be recovered. Keep the raw source, borrower records, mirrored workbook and detailed export artifacts local. See the [final publication audit](internal/final_project_audit.md) for the reviewed release scope.
- **Extraction Source (Local):** Extracted `accepted_2007_to_2018Q4.csv.gz` only from `the local archive download` (`1,356,507,910` bytes, unchanged). Rejected-loan files were **not** extracted.

### Companion Data Dictionary
- **Filename:** `LCDataDictionary.xlsx`
- **Provenance / Mirror URL:** `https://raw.githubusercontent.com/CorySimon/lendingClub/master/data/LCDataDictionary.xlsx`
- **Reason for External Mirror:** Kaggle dataset does not bundle `LCDataDictionary.xlsx`.
- **Download Timestamp:** `2026-12-22` (UTC `10:14`)

---

## 2. Local Files, Sizes & Cryptographic Hashes

| File Path | Size (Bytes) | Expected Source Size | SHA-256 | Integrity Check |
| :--- | ---: | ---: | :--- | :--- |
| `data/raw/accepted_2007_to_2018Q4.csv.gz` | `392,582,231` | `392,582,231` (Kaggle API) | `55c16f75120f897683f02e7aabcf080d0e4a20c4832feb1d592cfa941bd62a2d` | **PASS** (exact size match, streaming gzip CRC/ISIZE OK; in-stream decompressed size `1,675,133,810` B matches Kaggle API exactly) |
| `data/raw/LCDataDictionary.xlsx` | `19,457` | `19,457` (HTTP `HEAD`) | `fa0f1c336b551ff4ad7f3ce6e4646f2ff975443a037671ec0cd1413fa3704fc4` | **PASS** (exact size match, opens cleanly with `openpyxl` read-only mode) |

- **Git Ignore Verification:** **PASS**
  - `.gitignore:55:*.gz` excludes `data/raw/accepted_2007_to_2018Q4.csv.gz`
  - `.gitignore:44:*.xlsx` excludes `data/raw/LCDataDictionary.xlsx`
  - Neither file appears in `git status --short`.

---

## 3. Verified CSV Structure & Streaming Scan Results

Scanned using `csv.reader` over `gzip.open(..., mode="rt", encoding="utf-8", errors="strict")` (never loaded full wide CSV into RAM).

| Check | Result |
| :--- | :--- |
| HTML error page check | `False` |
| Encoding (full strict scan) | `UTF-8` (`0` decode errors) |
| Delimiter / Quote character | `,` / `"` |
| Column count | **`151`** |
| Total post-header records scanned | **`2,260,701`** |
| Blank rows | **`0`** |
| Wrong column count (malformed) rows | **`0`** |
| Non-numeric `id` rows (embedded footer/summary text) | **`33`** (e.g., lines `421097–421098`, `528963–528964`, `651666–651667`, `749522–749523`, `877718–877719`, ...) |
| Rows with `151` columns & numeric `id` | **`2,260,668`** |

Reconciliation: `2,260,668 + 33 = 2,260,701`.

### All 151 Verified CSV Columns

`id`, `member_id`, `loan_amnt`, `funded_amnt`, `funded_amnt_inv`, `term`, `int_rate`, `installment`, `grade`, `sub_grade`, `emp_title`, `emp_length`, `home_ownership`, `annual_inc`, `verification_status`, `issue_d`, `loan_status`, `pymnt_plan`, `url`, `desc`, `purpose`, `title`, `zip_code`, `addr_state`, `dti`, `delinq_2yrs`, `earliest_cr_line`, `fico_range_low`, `fico_range_high`, `inq_last_6mths`, `mths_since_last_delinq`, `mths_since_last_record`, `open_acc`, `pub_rec`, `revol_bal`, `revol_util`, `total_acc`, `initial_list_status`, `out_prncp`, `out_prncp_inv`, `total_pymnt`, `total_pymnt_inv`, `total_rec_prncp`, `total_rec_int`, `total_rec_late_fee`, `recoveries`, `collection_recovery_fee`, `last_pymnt_d`, `last_pymnt_amnt`, `next_pymnt_d`, `last_credit_pull_d`, `last_fico_range_high`, `last_fico_range_low`, `collections_12_mths_ex_med`, `mths_since_last_major_derog`, `policy_code`, `application_type`, `annual_inc_joint`, `dti_joint`, `verification_status_joint`, `acc_now_delinq`, `tot_coll_amt`, `tot_cur_bal`, `open_acc_6m`, `open_act_il`, `open_il_12m`, `open_il_24m`, `mths_since_rcnt_il`, `total_bal_il`, `il_util`, `open_rv_12m`, `open_rv_24m`, `max_bal_bc`, `all_util`, `total_rev_hi_lim`, `inq_fi`, `total_cu_tl`, `inq_last_12m`, `acc_open_past_24mths`, `avg_cur_bal`, `bc_open_to_buy`, `bc_util`, `chargeoff_within_12_mths`, `delinq_amnt`, `mo_sin_old_il_acct`, `mo_sin_old_rev_tl_op`, `mo_sin_rcnt_rev_tl_op`, `mo_sin_rcnt_tl`, `mort_acc`, `mths_since_recent_bc`, `mths_since_recent_bc_dlq`, `mths_since_recent_inq`, `mths_since_recent_revol_delinq`, `num_accts_ever_120_pd`, `num_actv_bc_tl`, `num_actv_rev_tl`, `num_bc_sats`, `num_bc_tl`, `num_il_tl`, `num_op_rev_tl`, `num_rev_accts`, `num_rev_tl_bal_gt_0`, `num_sats`, `num_tl_120dpd_2m`, `num_tl_30dpd`, `num_tl_90g_dpd_24m`, `num_tl_op_past_12m`, `pct_tl_nvr_dlq`, `percent_bc_gt_75`, `pub_rec_bankruptcies`, `tax_liens`, `tot_hi_cred_lim`, `total_bal_ex_mort`, `total_bc_limit`, `total_il_high_credit_limit`, `revol_bal_joint`, `sec_app_fico_range_low`, `sec_app_fico_range_high`, `sec_app_earliest_cr_line`, `sec_app_inq_last_6mths`, `sec_app_mort_acc`, `sec_app_open_acc`, `sec_app_revol_util`, `sec_app_open_act_il`, `sec_app_num_rev_accts`, `sec_app_chargeoff_within_12_mths`, `sec_app_collections_12_mths_ex_med`, `sec_app_mths_since_last_major_derog`, `hardship_flag`, `hardship_type`, `hardship_reason`, `hardship_status`, `deferral_term`, `hardship_amount`, `hardship_start_date`, `hardship_end_date`, `payment_plan_start_date`, `hardship_length`, `hardship_dpd`, `hardship_loan_status`, `orig_projected_additional_accrued_interest`, `hardship_payoff_balance_amount`, `hardship_last_payment_amount`, `disbursement_method`, `debt_settlement_flag`, `debt_settlement_flag_date`, `settlement_status`, `settlement_date`, `settlement_amount`, `settlement_percentage`, `settlement_term`.

---

## 4. Data Dictionary Inspection & Coverage

- **Worksheets:** `LoanStats` (59 rows, 56 unique entries), `browseNotes` (93 rows), `RejectStats` (12 rows).
- **CSV vs. `LoanStats` sheet comparison:**
  - **In BOTH:** `55` fields
  - **In CSV ONLY:** `96` fields (newer credit bureau, joint application, hardship, debt settlement, `verification_status`, `chargeoff_within_12_mths`, etc.) — **this mirror is an older version of `LCDataDictionary.xlsx`**.
  - **In Dictionary ONLY:** `1` field (`is_inc_v`, legacy name superseded by `verification_status`).

### Verified Core & Financial Outcome Definitions (`LoanStats` sheet)

| Field | In CSV | Documented Definition |
| :--- | :--- | :--- |
| `id` | Yes | A unique LC assigned ID for the loan listing. |
| `loan_amnt` | Yes | The listed amount of the loan applied for by the borrower. If at some point in time, the credit department reduces the loan amount, then it will be reflected in this value. |
| `funded_amnt` | Yes | The total amount committed to that loan at that point in time. |
| `issue_d` | Yes | The month which the loan was funded |
| `term` | Yes | The number of payments on the loan. Values are in months and can be either 36 or 60. |
| `loan_status` | Yes | Current status of the loan |
| `total_rec_prncp` | Yes | Principal received to date |
| `out_prncp` | Yes | Remaining outstanding principal for total amount funded |
| `recoveries` | Yes | post charge off gross recovery |
| `collection_recovery_fee` | Yes | post charge off collection fee |
| `last_pymnt_d` | Yes | Last month payment was received |
| `last_credit_pull_d` | Yes | The most recent month LC pulled credit for this loan |

---

## 5. Known Limitations & Missing Event Fields

1. **No explicit default date, charge-off date, or charged-off principal column** exists in the 151 columns.
2. **No dated monthly payment/status history (panel tape)** exists; this is a single static snapshot per loan.
3. **33 embedded non-numeric `id` rows** (quarterly summary/footer text lines from concatenated LendingClub exports) exist inside the CSV and must be explicitly handled during profiling/cleaning.
4. **Older dictionary version:** `LCDataDictionary.xlsx` covers only 55 of 151 CSV columns.
5. **Observation/snapshot date unverified:** Maximum `last_pymnt_d` and `last_credit_pull_d` must **not** be assumed as the official snapshot extraction date without auditing.
6. **Financial KPI formulas not finalized:** Loss accounting reconciliation (`funded_amnt`, `total_rec_prncp`, `out_prncp`, `recoveries`, `collection_recovery_fee`) has not yet been profiled.

---

## 6. Remaining Verification Requirements (Next Phase)

1. Obtain a newer `LCDataDictionary` mirror covering the remaining 96 CSV columns (especially hardship and settlement fields) if those columns will be used.
2. Detailed chunked data profiling: exact contents of the 33 non-numeric `id` rows, duplicate `id` check, `loan_status` distribution, `issue_d` min/max range, missingness rates, and accounting reconciliation of financial outcome fields.
3. Feasibility audit of comparable vintages, net principal loss definitions, and leakage-free chronological holdout backtesting.
