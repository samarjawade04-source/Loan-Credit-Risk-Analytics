# Cleaned Dataset Schema — `loans_cleaned.parquet`

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 2, Task 1 — Design Specification (NOT Yet Generated)  
**Expected Row Count:** **`2,260,668`** unique loan records (`33` non-loan rows quarantined separately to `data/processed/audit_non_loan_rows.parquet`)  
**Total Columns:** **`72`** (`40` selected source + `15` derived temporal/band + `7` outcome/financial proxy + `10` data-quality/cohort flags)

> **Selection Policy:** Retains only fields required for the **20 canonical SQL business questions**, **16 feasible KPIs** (`KPI-01`–`KPI-15`, including `KPI-05a`/`KPI-05b`), **data quality auditing**, and **origination-time policy simulation**. Excludes `member_id` (100% null), `policy_code` (constant `1`), free-text/identifying fields (`url`, `emp_title`, `title`, `desc`, `zip_code`), and all unneeded undocumented bureau/hardship/settlement fields.
>
> *Note:* `verification_status` and `application_type` are absent from the older local `LoanStats` sheet but are retained as verified core categorical columns (`0%` missing, `3` and `2` exact values respectively) and flagged as such in metadata.

---

## 1. Selected Source Columns (`40`)

| Source Column | Cleaned Name | Parquet Type | Future PostgreSQL Type | Nullable | Transformation Rule | Validation Rule | Feature Availability | Intended Use |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- | :--- |
| `id` | `loan_id` | `int64` | `BIGINT PRIMARY KEY` | No | Strip whitespace, cast integer | Unique, non-null, `> 0` | `identifier` | PK, joins, `KPI-01` |
| `loan_amnt` | `loan_amnt` | `decimal128(14,2)` | `NUMERIC(14,2)` | No | Parse decimal (2 dp) | `>= 500`, `<= 40000` | `origination_whitelist` | `KPI-02`, Q01 |
| `funded_amnt` | `funded_amnt` | `decimal128(14,2)` | `NUMERIC(14,2)` | No | Parse decimal (2 dp) | `>= 500`, `<= 40000` | `origination_whitelist` | `KPI-03`, `KPI-07–15`, Q01–20 |
| `funded_amnt_inv` | `funded_amnt_inv` | `decimal128(14,2)` | `NUMERIC(14,2)` | No | Parse decimal (2 dp) | `>= 0`, `<= 40000` | `origination_whitelist` | Reconciliation audit |
| `term` | `term_raw` | `string` | `VARCHAR(16)` | No | Trim whitespace | IN (`'36 months'`, `'60 months'`) | `origination_whitelist` | Audit preservation |
| `int_rate` | `int_rate` | `decimal128(6,2)` | `NUMERIC(6,2)` | No | Parse decimal (already stripped `%`) | `> 0`, `< 50` | `origination_whitelist` | `KPI-11`, Q16 |
| `installment` | `installment` | `decimal128(12,2)` | `NUMERIC(12,2)` | No | Parse decimal (2 dp) | `> 0` | `origination_whitelist` | Q01, policy checks |
| `grade` | `grade` | `string` | `CHAR(1)` | No | Trim, uppercase | IN (`A`–`G`) | `origination_whitelist` | Q02, Q10, Q18–20 |
| `sub_grade` | `sub_grade` | `string` | `CHAR(2)` | No | Trim, uppercase | Regex `^[A-G][1-5]$` | `origination_whitelist` | Q02, Q10 |
| `emp_length` | `emp_length_raw` | `string` | `VARCHAR(16)` | Yes | Trim; empty → `NULL` | Known 11 values or `NULL` | `origination_whitelist` | Audit preservation |
| `home_ownership` | `home_ownership` | `string` | `VARCHAR(16)` | No | Trim, uppercase | IN (`MORTGAGE`,`RENT`,`OWN`,`ANY`,`OTHER`,`NONE`) | `origination_whitelist` | Q18, segmentation |
| `annual_inc` | `annual_inc` | `decimal128(14,2)` | `NUMERIC(14,2)` | Yes | Parse decimal; preserve `0` & extremes | `>= 0` or `NULL` | `origination_whitelist` | Q03, Q09, Q18–20 |
| `verification_status` | `verification_status` | `string` | `VARCHAR(24)` | No | Trim *(core CSV; absent in old `LoanStats`)* | IN (`Source Verified`,`Not Verified`,`Verified`) | `origination_whitelist` | Segmentation |
| `issue_d` | `issue_date` | `date32` | `DATE` | No | Parse `Mon-YYYY` → `YYYY-MM-01` | `2007-06-01` to `2018-12-01` | `split_key` | Q11–13, cohorts |
| `loan_status` | `loan_status_raw` | `string` | `VARCHAR(64)` | No | Trim; **exact original string preserved** | IN exact 9 observed statuses | `outcome` | Audit, `KPI-05–15` |
| `purpose` | `purpose` | `string` | `VARCHAR(32)` | No | Trim, lowercase | `14` observed categories | `origination_whitelist` | Q05, Q10, Q18–20 |
| `addr_state` | `addr_state` | `string` | `CHAR(2)` | No | Trim, uppercase | `51` US codes (50 + DC) | `origination_whitelist` | Q07, Q10, Q14 |
| `dti` | `dti` | `decimal128(8,2)` | `NUMERIC(8,2)` | Yes | Parse decimal; preserve negatives & `999.0` | Numeric or `NULL` | `origination_whitelist` | Q04, Q18–20 |
| `delinq_2yrs` | `delinq_2yrs` | `int16` | `SMALLINT` | Yes | Parse integer | `>= 0` or `NULL` | `origination_whitelist` | Policy simulation |
| `earliest_cr_line` | `earliest_cr_line` | `date32` | `DATE` | Yes | Parse `Mon-YYYY` → `YYYY-MM-01` | Valid date or `NULL` | `origination_whitelist` | Credit history age |
| `fico_range_low` | `fico_range_low` | `int16` | `SMALLINT` | No | Parse integer | `300`–`850` | `origination_whitelist` | Risk segmentation / policy |
| `fico_range_high` | `fico_range_high` | `int16` | `SMALLINT` | No | Parse integer | `>= fico_range_low` | `origination_whitelist` | Risk segmentation / policy |
| `inq_last_6mths` | `inq_last_6mths` | `int16` | `SMALLINT` | Yes | Parse integer | `>= 0` or `NULL` | `origination_whitelist` | Policy simulation |
| `open_acc` | `open_acc` | `int16` | `SMALLINT` | Yes | Parse integer | `>= 0` or `NULL` | `origination_whitelist` | Policy simulation |
| `pub_rec` | `pub_rec` | `int16` | `SMALLINT` | Yes | Parse integer | `>= 0` or `NULL` | `origination_whitelist` | Policy simulation |
| `revol_bal` | `revol_bal` | `decimal128(14,2)` | `NUMERIC(14,2)` | No | Parse decimal | `>= 0` | `origination_whitelist` | Policy simulation |
| `revol_util` | `revol_util` | `decimal128(8,2)` | `NUMERIC(8,2)` | Yes | Parse decimal (already stripped `%`) | `>= 0` or `NULL` | `origination_whitelist` | Policy simulation |
| `total_acc` | `total_acc` | `int16` | `SMALLINT` | Yes | Parse integer | `>= 0` or `NULL` | `origination_whitelist` | Policy simulation |
| `initial_list_status` | `initial_list_status` | `string` | `CHAR(1)` | No | Trim, lowercase | IN (`'w'`, `'f'`) | `origination_whitelist` | Segmentation |
| `application_type` | `application_type` | `string` | `VARCHAR(16)` | No | Trim *(core CSV; absent in old `LoanStats`)* | IN (`'Individual'`, `'Joint App'`) | `origination_whitelist` | Segmentation |
| `out_prncp` | `out_prncp` | `decimal128(14,2)` | `NUMERIC(14,2)` | No | Parse decimal (2 dp) | `>= 0`, `<= funded_amnt` | `post_origination_leakage` | `KPI-04`, Q17 |
| `total_pymnt` | `total_pymnt` | `decimal128(14,2)` | `NUMERIC(14,2)` | No | Parse decimal (2 dp) | `>= 0` | `post_origination_leakage` | Identity A audit |
| `total_rec_prncp` | `total_rec_prncp` | `decimal128(14,2)` | `NUMERIC(14,2)` | No | Parse decimal (2 dp) | `>= 0` | `post_origination_leakage` | `KPI-07`, `KPI-08`, Q14–15 |
| `total_rec_int` | `total_rec_int` | `decimal128(14,2)` | `NUMERIC(14,2)` | No | Parse decimal (2 dp) | `>= 0` | `post_origination_leakage` | Identity A audit |
| `total_rec_late_fee` | `total_rec_late_fee` | `decimal128(12,2)` | `NUMERIC(12,2)` | No | Parse decimal (2 dp; preserve tiny negatives) | Numeric | `post_origination_leakage` | Identity A audit |
| `recoveries` | `recoveries` | `decimal128(14,2)` | `NUMERIC(14,2)` | No | Parse decimal (2 dp) | `>= 0` | `outcome` | `KPI-08–10`, Q15 |
| `collection_recovery_fee` | `collection_recovery_fee` | `decimal128(14,2)` | `NUMERIC(14,2)` | No | Parse decimal (2 dp) | `>= 0`, `<= recoveries` | `outcome` | `KPI-08–10`, Q15 |
| `last_pymnt_d` | `last_pymnt_date` | `date32` | `DATE` | Yes | Parse `Mon-YYYY` → `YYYY-MM-01` | Valid date or `NULL` | `post_origination_leakage` | Temporal audit |
| `next_pymnt_d` | `next_pymnt_date` | `date32` | `DATE` | Yes | Parse `Mon-YYYY` → `YYYY-MM-01` | Valid date or `NULL` | `post_origination_leakage` | Temporal audit |
| `last_credit_pull_d` | `last_credit_pull_date` | `date32` | `DATE` | Yes | Parse `Mon-YYYY` → `YYYY-MM-01` | Valid date or `NULL` | `post_origination_leakage` | Temporal audit |

*(Exact count of selected source columns above = **`40`** — `30` origination/identifier/split columns + `10` post-origination/outcome/audit columns. Adding `15` derived + `7` outcome/proxy + `10` quality/cohort = **`72` total columns** — cleanly bounded and ~180–260 MB Snappy Parquet!)*

---

## 2. Derived Analytical, Temporal & Band Columns (`15`)

| Cleaned Name | Parquet Type | PostgreSQL Type | Nullable | Exact Formula / Rule | Feature Availability |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `issue_year` | `int16` | `SMALLINT` | No | `YEAR(issue_date)` (`2007`–`2018`) | `split_key` |
| `issue_month` | `int8` | `SMALLINT` | No | `MONTH(issue_date)` (`1`–`12`) | `split_key` |
| `issue_quarter` | `int8` | `SMALLINT` | No | `((MONTH(issue_date) - 1) // 3) + 1` (`1`–`4`) | `split_key` |
| `vintage` | `string` | `VARCHAR(7)` | No | `YYYY-Q#` (e.g., `'2015-Q4'`) | `split_key` |
| `term_months` | `int8` | `SMALLINT` | No | `36` if `'36 months'` else `60` | `origination_whitelist` |
| `income_band` | `string` | `VARCHAR(24)` | No | `< $30k`, `$30k–$49.9k`, `$50k–$74.9k`, `$75k–$99.9k`, `$100k–$149.9k`, `$150k+`, `Zero / Missing` | `derived_origination` |
| `dti_band` | `string` | `VARCHAR(32)` | No | `< 10%`, `10%–19.9%`, `20%–29.9%`, `30%–39.9%`, `40%–99.9%`, `>= 100% / Anomaly (incl. 999)`, `Negative / Missing` | `derived_origination` |
| `loan_size_band` | `string` | `VARCHAR(20)` | No | `< $5k`, `$5k–$9.9k`, `$10k–$14.9k`, `$15k–$24.9k`, `$25k–$40k` | `derived_origination` |
| `loan_to_income_ratio` | `float64` | `DOUBLE PRECISION` | Yes | `funded_amnt / annual_inc` if `annual_inc > 0`, else `NULL` (`2,258,997` eligible) | `derived_origination` |
| `lti_band` | `string` | `VARCHAR(28)` | No | `< 0.10`, `0.10–0.19`, `0.20–0.29`, `0.30–0.39`, `0.40+`, `Undefined (inc <= 0 / NULL)` | `derived_origination` |
| `emp_length_clean` | `string` | `VARCHAR(24)` | No | Trim `emp_length_raw`; `NULL` → `'Unknown / Missing'` | `derived_origination` |
| `emp_length_years` | `int8` | `SMALLINT` | Yes | `'< 1 year'` → `0`, `'1 year'`..`'9 years'` → `1`..`9`, `'10+ years'` → `10`, else `NULL` | `derived_origination` |
| `fico_midpoint` | `float32` | `REAL` | No | `(fico_range_low + fico_range_high) / 2.0` | `derived_origination` |
| `credit_history_months` | `int16` | `SMALLINT` | Yes | `(YEAR(issue_date)-YEAR(earliest_cr_line))*12 + (MONTH(issue_date)-MONTH(earliest_cr_line))` | `derived_origination` |
| `policy_feature_eligible` | `bool` | `BOOLEAN` | No | Always `TRUE` marker for metadata parity with whitelist view | `derived_origination` |

---

## 3. Outcome & Signed Financial Proxy Columns (`7`)

> **Strictly excluded from origination-time policy feature whitelist.** Never silently floor negative values to zero.

| Cleaned Name | Parquet Type | PostgreSQL Type | Nullable | Exact Formula / Rule |
| :--- | :--- | :--- | :---: | :--- |
| `outcome_group` | `string` | `VARCHAR(32)` | No | Exact mapping of all `9` `loan_status_raw` strings (`resolved_good`, `resolved_charged_off`, `unresolved_default_status`, `unresolved_active`, `unresolved_delinquent`, `legacy_policy_fully_paid`, `legacy_policy_charged_off`) |
| `is_resolved` | `bool` | `BOOLEAN` | No | `TRUE` iff `loan_status_raw IN ('Fully Paid', 'Charged Off')` |
| `is_charged_off` | `bool` | `BOOLEAN` | Yes | `TRUE` if `'Charged Off'`, `FALSE` if `'Fully Paid'`, else `NULL` *(never marks unresolved as `FALSE`)* |
| `is_legacy_policy` | `bool` | `BOOLEAN` | No | `TRUE` iff `loan_status_raw LIKE 'Does not meet the credit policy.%'` (`2,749` rows) |
| `gross_principal_loss_proxy` | `decimal128(14,2)` | `NUMERIC(14,2)` | Yes | `funded_amnt - total_rec_prncp` if `loan_status_raw == 'Charged Off'`, else `NULL` (**signed**) |
| `net_recovery_amount` | `decimal128(14,2)` | `NUMERIC(14,2)` | Yes | `recoveries - collection_recovery_fee` if `loan_status_raw == 'Charged Off'`, else `NULL` |
| `net_principal_loss_proxy` | `decimal128(14,2)` | `NUMERIC(14,2)` | Yes | `gross_principal_loss_proxy - net_recovery_amount` if `loan_status_raw == 'Charged Off'`, else `NULL` (**signed**) |

---

## 4. Data Quality & Cohort Membership Flags (`10`)

| Cleaned Name | Parquet Type | PostgreSQL Type | Rule |
| :--- | :--- | :--- | :--- |
| `flag_dti_negative` | `bool` | `BOOLEAN` | `dti < 0` (`2` rows expected) |
| `flag_dti_eq_999` | `bool` | `BOOLEAN` | `dti == 999.0` (`135` rows expected) |
| `flag_dti_gt_100` | `bool` | `BOOLEAN` | `dti > 100` (`2,561` rows expected) |
| `flag_inc_zero` | `bool` | `BOOLEAN` | `annual_inc == 0` (`1,667` rows expected) |
| `flag_inc_gt_1m` | `bool` | `BOOLEAN` | `annual_inc > 1_000_000` (`583` rows expected) |
| `flag_lti_undefined` | `bool` | `BOOLEAN` | `annual_inc IS NULL OR annual_inc <= 0` (`1,671` rows expected) |
| `flag_pull_before_issue` | `bool` | `BOOLEAN` | `last_credit_pull_date < issue_date` (`2,255` rows expected) |
| `is_mature_cohort` | `bool` | `BOOLEAN` | `(term_months == 36 AND issue_year BETWEEN 2011 AND 2015) OR (term_months == 60 AND issue_year BETWEEN 2011 AND 2013)` |
| `cohort_split` | `string` | `VARCHAR(16)` | `'dev'` (`36m: 2011–2014`, `60m: 2011–2012`), `'holdout'` (`36m: 2015`, `60m: 2013`), `'excluded'` (all others) |
| `is_sept_buffer_eligible` | `bool` | `BOOLEAN` | `TRUE` for `36m` `issue_date <= 2015-09-01` (from `2011-01-01`) or `60m` `issue_date <= 2013-09-01` (from `2011-01-01`) |
