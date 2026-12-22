# Feature Availability & Leakage Audit

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 1, Task 5 — Detailed Data Profiling  
**Dataset:** `data/raw/accepted_2007_to_2018Q4.csv.gz` (`151` columns, `2,260,668` unique loan records)

> **Purpose:** Classify fields by when their information becomes known so future **historical lending policy simulations** and **chronological holdout backtests** strictly avoid **target leakage**. No lending rules or models are built yet.

---

## 1. Classification Summary

| Category | Count / Scope | Safe for Origination-Time Policy Simulation / Backtesting? |
| :--- | :--- | :--- |
| **Known at Origination** | Core loan terms, pricing/grade, borrower profile, application-time credit bureau attributes | **Yes** (verify `issue_d` vintage completeness before use) |
| **Post-Origination Information** | Ongoing payment balances, last payment/credit pull, hardship & settlement events | **No — Leakage risk** |
| **Outcome-Related Information** | Snapshot loan status and post charge-off recoveries | **No — Target / Outcome only** |
| **Uncertain Timing** | Columns that may be updated over the loan's life or reflect legacy policy-era differences | **Exclude from strict origination-time models until verified** |
| **Identifier or Sensitive / Free-Text** | IDs, URLs, truncated geography, free-text borrower fields | **Exclude from modeling & never expose raw values** |

---

## 2. Field-by-Field Classification

### A. Known at Origination (Candidate Features for Policy Simulation / Risk Scoring)

- **Loan Terms & Structure:** `loan_amnt`, `funded_amnt`, `funded_amnt_inv`, `term`, `int_rate`, `installment`, `grade`, `sub_grade`, `initial_list_status`, `issue_d` *(split variable, not predictor)*, `disbursement_method`, `application_type`, `purpose`
- **Borrower Demographics & Financials:** `emp_length`, `home_ownership`, `annual_inc`, `verification_status`, `dti`, `annual_inc_joint`, `dti_joint`, `verification_status_joint` *(joint fields ~94.7% missing)*
- **Origination Credit Bureau Snapshot:** `delinq_2yrs`, `earliest_cr_line`, `fico_range_low`, `fico_range_high`, `inq_last_6mths`, `mths_since_last_delinq`, `mths_since_last_record`, `open_acc`, `pub_rec`, `revol_bal`, `revol_util`, `total_acc`, `collections_12_mths_ex_med`, `mths_since_last_major_derog`, `acc_now_delinq`, `tot_coll_amt`, `tot_cur_bal`, `total_rev_hi_lim`, `acc_open_past_24mths`, `avg_cur_bal`, `bc_open_to_buy`, `bc_util`, `chargeoff_within_12_mths`, `delinq_amnt`, `mo_sin_old_il_acct`, `mo_sin_old_rev_tl_op`, `mo_sin_rcnt_rev_tl_op`, `mo_sin_rcnt_tl`, `mort_acc`, `mths_since_recent_bc`, `mths_since_recent_bc_dlq`, `mths_since_recent_inq`, `mths_since_recent_revol_delinq`, `num_accts_ever_120_pd`, `num_actv_bc_tl`, `num_actv_rev_tl`, `num_bc_sats`, `num_bc_tl`, `num_il_tl`, `num_op_rev_tl`, `num_rev_accts`, `num_rev_tl_bal_gt_0`, `num_sats`, `num_tl_120dpd_2m`, `num_tl_30dpd`, `num_tl_90g_dpd_24m`, `num_tl_op_past_12m`, `pct_tl_nvr_dlq`, `percent_bc_gt_75`, `pub_rec_bankruptcies`, `tax_liens`, `tot_hi_cred_lim`, `total_bal_ex_mort`, `total_bc_limit`, `total_il_high_credit_limit`
- **Extended Bureau / Secondary Applicant (high missingness):** `open_acc_6m`, `open_act_il`, `open_il_12m`, `open_il_24m`, `mths_since_rcnt_il`, `total_bal_il`, `il_util`, `open_rv_12m`, `open_rv_24m`, `max_bal_bc`, `all_util`, `inq_fi`, `total_cu_tl`, `inq_last_12m`, `revol_bal_joint`, `sec_app_fico_range_low`, `sec_app_fico_range_high`, `sec_app_earliest_cr_line`, `sec_app_inq_last_6mths`, `sec_app_mort_acc`, `sec_app_open_acc`, `sec_app_revol_util`, `sec_app_open_act_il`, `sec_app_num_rev_accts`, `sec_app_chargeoff_within_12_mths`, `sec_app_collections_12_mths_ex_med`, `sec_app_mths_since_last_major_derog`
- **Constant:** `policy_code` *(always `1` in loan rows — zero predictive variance)*

> **Note on `grade`, `sub_grade`, `int_rate`:** These are LendingClub's *own* origination underwriting outputs. Acceptable when simulating rules relative to historical LendingClub decisions; evaluate carefully if building an independent credit-risk scorecard.

### B. Post-Origination Information (**CRITICAL LEAKAGE — Exclude from Origination Models**)

- **Payment & Balance State:** `out_prncp`, `out_prncp_inv`, `total_pymnt`, `total_pymnt_inv`, `total_rec_prncp`, `total_rec_int`, `total_rec_late_fee`, `last_pymnt_d`, `last_pymnt_amnt`, `next_pymnt_d`, `pymnt_plan`
- **Updated Credit Bureau Pulls:** `last_credit_pull_d`, `last_fico_range_high`, `last_fico_range_low`
- **Hardship Programs (post-issue):** `hardship_flag`, `hardship_type`, `hardship_reason`, `hardship_status`, `deferral_term`, `hardship_amount`, `hardship_start_date`, `hardship_end_date`, `payment_plan_start_date`, `hardship_length`, `hardship_dpd`, `hardship_loan_status`, `orig_projected_additional_accrued_interest`, `hardship_payoff_balance_amount`, `hardship_last_payment_amount`
- **Debt Settlement (post-issue):** `debt_settlement_flag`, `debt_settlement_flag_date`, `settlement_status`, `settlement_date`, `settlement_amount`, `settlement_percentage`, `settlement_term`

### C. Outcome-Related Information (**Target / Loss-Analysis Only — Exclude from Predictors**)

- `loan_status`
- `recoveries`
- `collection_recovery_fee`

### D. Uncertain Timing / Undocumented Historical Consistency

- `funded_amnt` / `funded_amnt_inv` *(nearly equal to `loan_amnt` for modern vintages, but differed on 2,065 / 151,111 rows, mostly older vintages — verify whether loan amounts were adjusted post-listing).*
- `addr_state`, `zip_code` *(available at origination, though 3-digit `zip_code` is high-cardinality and can carry geographic/proxy bias).*
- **Missingness drift over time:** Bureau fields like `open_acc_6m` (~38.3% missing) and joint/sec_app fields (~94.7–98.4% missing) were introduced in later years, so naive use across 2007–2018 creates temporal missingness leakage.

### E. Identifiers, Free-Text & High-Risk / Sensitive Fields

- **Identifiers:** `id` (unique primary key), `member_id` (100% missing), `url` (contains loan ID)
- **Free-text / Potentially Identifying / High-cardinality:** `emp_title` (~7.4% missing, ≥50k distinct), `title` (~1.0% missing, ≥50k distinct), `desc` (~94.4% missing, borrower narrative text)
- **Geography:** `zip_code` (3-digit prefix, 956 distinct)
