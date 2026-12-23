# ML feature dictionary and leakage controls

All 16 predictors must be present in the approved origination view and cleaner whitelist. The date and outcome select records, and the input schema rejects all extra columns. The listed lender grade is an origination-time signal that incorporates LendingClub's underwriting judgment. This is not an independent scorecard benchmark.

| Predictor | Meaning / model representation |
| --- | --- |
| `loan_amnt` | Requested USD principal. Numeric. |
| `annual_inc` | Reported annual USD income. Nonpositive values join missing inputs. Numeric. |
| `dti` | Debt-to-income percentage at origination. Outside 0–100 becomes missing. Numeric. |
| `delinq_2yrs` | Delinquencies in the prior two years. Numeric count. |
| `fico_range_low` | Lower endpoint of the origination FICO range. Numeric score. |
| `inq_last_6mths` | Prior six-month inquiries. Numeric count. |
| `open_acc` | Open credit lines. Numeric count. |
| `pub_rec` | Derogatory public records. Numeric count. |
| `revol_bal` | Origination revolving USD balance. Numeric. |
| `revol_util` | Origination revolving utilization percentage. Numeric. |
| `total_acc` | Total credit lines. Numeric count. |
| `grade` | Lender grade A–G. Categorical and grade baseline input. |
| `emp_length_clean` | Standardized employment-length label. Categorical. |
| `home_ownership` | Reported housing tenure. Categorical. |
| `verification_status` | Origination income verification status. Categorical. |
| `purpose` | Stated borrowing purpose. Categorical. |

## Exclusions from prediction

| Exclusion reason | Fields |
| --- | --- |
| Identity and traceability | `loan_id`, `source_line_number` |
| Time, cohort selection and status bookkeeping | `issue_date`, `issue_year`, `issue_month`, `issue_quarter`, `vintage`, `term_raw`, `term_months`, `cohort_split`, `is_mature_cohort`, `is_sept_buffer_eligible`, `policy_feature_eligible`, `is_legacy_policy`, `is_resolved` |
| Target or related status | `loan_status_raw`, `outcome_group`, `is_charged_off` |
| Post-origination and financial proxies | `out_prncp`, `total_pymnt`, `total_rec_prncp`, `total_rec_int`, `total_rec_late_fee`, `recoveries`, `collection_recovery_fee`, `last_pymnt_date`, `next_pymnt_date`, `last_credit_pull_date`, `gross_principal_loss_proxy`, `net_recovery_amount`, `net_principal_loss_proxy` |
| Retention only or closely related amount and lender pricing outputs | `funded_amnt`, `funded_amnt_inv`, `int_rate`, `installment`, `sub_grade` |
| Location, alternate encodings and unused origination attributes | `addr_state`, `emp_length_raw`, `emp_length_years`, `earliest_cr_line`, `fico_range_high`, `fico_midpoint`, `credit_history_months`, `initial_list_status`, `application_type` |
| Derived reporting bands and ratios | `income_band`, `dti_band`, `loan_size_band`, `loan_to_income_ratio`, `lti_band` |
| Data quality reporting | `flag_dti_negative`, `flag_dti_eq_999`, `flag_dti_gt_100`, `flag_inc_zero`, `flag_inc_gt_1m`, `flag_lti_undefined`, `flag_pull_before_issue` |

The public scoring interface accepts only the predictor names above. Numeric inputs must be numeric or null and cannot be infinite. Categoricals must be strings or null. Any additional raw field is outside the model contract. Availability is enforced structurally against [the feature audit](feature_availability.md), [cleaned schema](cleaned_schema.md) and [SQL governance views](../sql/03_create_views.sql).
