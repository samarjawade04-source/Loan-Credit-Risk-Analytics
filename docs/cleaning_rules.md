# Data Cleaning & Feature Governance Specification

**Phase:** Phase 1, Task 7 — Finalized Rules (NOT Yet Implemented)  
**Rule:** Raw files in `data/raw/` remain strictly read-only. Cleaning runs in Phase 2 into `data/processed/` and PostgreSQL.

---

## 1. Record-Level & Integrity Rules

1. **Quarantine exactly `33` verified non-loan rows:** Separate the `32` `"Total amount funded in policy code 1/2: ..."` rows and `1` `"Loans that do not meet the credit policy"` divider row (line `1,651,667`) into an explicit audit table/log (`audit_non_loan_rows`). Assert `loan_rows + quarantined_rows == 2,260,701`.
2. **Preserve all `2,260,668` unique loan records:** Assert `COUNT(*) == COUNT(DISTINCT id) == 2,260,668` unless new verified evidence justifies a documented exclusion.
3. **Preserve exact original `loan_status` strings** (`9` distinct values) alongside a derived `outcome_group` mapping column.
4. **Preserve raw `NULL`s and source precision:** Never silently drop or mean-impute missing risk fields. Map `emp_length IS NULL` (`146,907` rows, `6.50%`) to explicit display band `'Unknown / Missing'` in SQL/BI views.

---

## 2. Anomaly Flags & Financial Safeguards (Preserve Values — Do Not Silently Delete)

| Domain | Verified Evidence | Cleaning / Flagging Rule |
| :--- | :--- | :--- |
| **`dti`** | `1,711` nulls; `2` negative (`-1.0`); `2,561` `> 100`; `135` `== 999.0` | Keep original value; add `flag_dti_negative`, `flag_dti_eq_999`, `flag_dti_gt_100`. Put flagged/missing rows in dedicated band/sensitivity checks. |
| **`annual_inc`** | `4` nulls; `0` negatives; `1,667` zeros; `583` `> $1M`; max `$110M` | Keep original value; add `flag_inc_zero`, `flag_inc_gt_1m`. Never delete genuine high-income borrowers. |
| **Loan-to-income (`LTI`)** | Derived `funded_amnt / annual_inc` (and/or `loan_amnt / annual_inc`) | Compute **only** when `annual_inc > 0` (`2,258,997` eligible loans); return `NULL` for `1,671` loans (`4` missing + `1,667` zero `annual_inc`). Add `flag_lti_undefined`. |
| **Dates (`Mon-YYYY`)** | `0` parse failures; `2,255` rows with `last_credit_pull_d < issue_d` | Parse to first-of-month `DATE` (`YYYY-MM-01`); keep rows and add `flag_pull_before_issue`. |
| **Financial rounding & signed proxies** | Identity A max `±$0.01`; `82` rows `total_rec_prncp > funded_amnt` (`$2.06` total); `8` negative `total_rec_late_fee` (`<$0.00005`); `86` `CO` rows with `net_loss_proxy < -$0.01` | Store monetary fields as `NUMERIC(14,2)` (preserving raw precision in staging). **Preserve signed `gross_loss_proxy` and `net_loss_proxy` values** — never silently floor negative values to zero. |
| **Undocumented columns (`69`) & `browseNotes_only` (`27`)** | `55` `LoanStats`, `27` `browseNotes_only`, `69` undocumented | Restrict primary KPIs and policy simulations to documented `LoanStats` / verified core fields. Do not rely on undocumented hardship/settlement columns for causal claims. |
| **Constant / all-null columns** | `member_id` (`100%` null); `policy_code` (always `1`) | Exclude `member_id` and `policy_code` from analytical/modeling views (retain in raw archive reference). |

---

## 3. Standardized Analytical Band Boundaries (SQL `CASE` Specs)

- **Income bands (`annual_inc`):** `< $30k`, `$30k–$49.9k`, `$50k–$74.9k`, `$75k–$99.9k`, `$100k–$149.9k`, `$150k+`, `Zero / Missing` (flag `> $1M` separately for sensitivity).
- **DTI bands (`dti`):** `< 10%`, `10%–19.9%`, `20%–29.9%`, `30%–39.9%`, `40%–99.9%`, `>= 100% / Anomaly (incl. 999)`, `Negative / Missing`.
- **Loan size bands (`funded_amnt`):** `< $5k`, `$5k–$9.9k`, `$10k–$14.9k`, `$15k–$24.9k`, `$25k–$40k`.
- **Loan-to-income bands (`funded_amnt / annual_inc`):** `< 0.10`, `0.10–0.19`, `0.20–0.29`, `0.30–0.39`, `0.40+`, `Undefined (inc <= 0 / NULL)`.
- **Vintage bands (`issue_d`):** `issue_year` (`2007`–`2018`) and `issue_quarter` (`YYYY-Q#`), plus `term` (`36 months` / `60 months`) and `cohort_eligibility_flag`.

---

## 4. Feature Governance: Whitelist vs. Leakage Blacklist

- **Origination-Time Feature Whitelist (permitted for Questions 19–20 policy simulation):**
  `loan_amnt`, `funded_amnt`, `term`, `int_rate`, `installment`, `grade`, `sub_grade`, `emp_length`, `home_ownership`, `annual_inc`, `verification_status`, `purpose`, `addr_state`, `dti`, `delinq_2yrs`, `earliest_cr_line`, `fico_range_low`, `fico_range_high`, `inq_last_6mths`, `open_acc`, `pub_rec`, `revol_bal`, `revol_util`, `total_acc`, `initial_list_status`, `application_type` *(split key: `issue_d`, never used as a predictor)*.
- **Post-Origination Leakage Blacklist (STRICTLY prohibited as predictors):**
  `loan_status`, `out_prncp`, `out_prncp_inv`, `total_pymnt`, `total_pymnt_inv`, `total_rec_prncp`, `total_rec_int`, `total_rec_late_fee`, `recoveries`, `collection_recovery_fee`, `last_pymnt_d`, `last_pymnt_amnt`, `next_pymnt_d`, `last_credit_pull_d`, `last_fico_range_high`, `last_fico_range_low`, `pymnt_plan`, all `hardship_*` & `deferral_term` fields, all `debt_settlement_*` & `settlement_*` fields.
- **Excluded Identifiers / Free-Text:** `id` (primary key only), `member_id`, `url`, `emp_title`, `title`, `desc`, `zip_code`.
