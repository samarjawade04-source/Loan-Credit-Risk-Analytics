# Data Dictionary — Accepted Lending Club Loans (151 Columns)

> **Provenance:** Definitions from `data/raw/LCDataDictionary.xlsx` (`CorySimon/lendingClub` mirror). Columns absent from that mirror are explicitly labeled **Undocumented in local dictionary mirror** (no invented definitions).

> **Summary:** `55` in `LoanStats`, `27` in `browseNotes` only, `69` undocumented. Legacy dict-only entry: `is_inc_v` (superseded by `verification_status`).

| # | Column Name | Inferred Type | Missing % | Dictionary Source | Verified Definition |
| ---: | :--- | :--- | ---: | :--- | :--- |
| 1 | `id` | `numeric` | 0.0% | LoanStats | A unique LC assigned ID for the loan listing. |
| 2 | `member_id` | `all_null` | 100.0% | LoanStats | A unique LC assigned Id for the borrower member. |
| 3 | `loan_amnt` | `numeric` | 0.0% | LoanStats | The listed amount of the loan applied for by the borrower. If at some point in time, the credit department reduces the loan amount, then it will be reflected in this value. |
| 4 | `funded_amnt` | `numeric` | 0.0% | LoanStats | The total amount committed to that loan at that point in time. |
| 5 | `funded_amnt_inv` | `numeric` | 0.0% | LoanStats | The total amount committed by investors for that loan at that point in time. |
| 6 | `term` | `string_or_categorical` | 0.0% | LoanStats | The number of payments on the loan. Values are in months and can be either 36 or 60. |
| 7 | `int_rate` | `numeric` | 0.0% | LoanStats | Interest Rate on the loan |
| 8 | `installment` | `numeric` | 0.0% | LoanStats | The monthly payment owed by the borrower if the loan originates. |
| 9 | `grade` | `string_or_categorical` | 0.0% | LoanStats | LC assigned loan grade |
| 10 | `sub_grade` | `string_or_categorical` | 0.0% | LoanStats | LC assigned loan subgrade |
| 11 | `emp_title` | `string_or_categorical` | 7.3858% | LoanStats | The job title supplied by the Borrower when applying for the loan.* |
| 12 | `emp_length` | `string_or_categorical` | 6.4984% | LoanStats | Employment length in years. Possible values are between 0 and 10 where 0 means less than one year and 10 means ten or more years. |
| 13 | `home_ownership` | `string_or_categorical` | 0.0% | LoanStats | The home ownership status provided by the borrower during registration. Our values are: RENT, OWN, MORTGAGE, OTHER. |
| 14 | `annual_inc` | `numeric` | 0.0002% | LoanStats | The annual income provided by the borrower during registration. |
| 15 | `verification_status` | `string_or_categorical` | 0.0% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 16 | `issue_d` | `date_mon_yyyy` | 0.0% | LoanStats | The month which the loan was funded |
| 17 | `loan_status` | `string_or_categorical` | 0.0% | LoanStats | Current status of the loan |
| 18 | `pymnt_plan` | `string_or_categorical` | 0.0% | LoanStats | Indicates if a payment plan has been put in place for the loan |
| 19 | `url` | `string_or_categorical` | 0.0% | LoanStats | URL for the LC page with listing data. |
| 20 | `desc` | `string_or_categorical` | 94.4235% | LoanStats | Loan description provided by the borrower |
| 21 | `purpose` | `string_or_categorical` | 0.0% | LoanStats | A category provided by the borrower for the loan request. |
| 22 | `title` | `string_or_categorical` | 1.0318% | LoanStats | The loan title provided by the borrower |
| 23 | `zip_code` | `string_or_categorical` | 0.0% | LoanStats | The first 3 numbers of the zip code provided by the borrower in the loan application. |
| 24 | `addr_state` | `string_or_categorical` | 0.0% | LoanStats | The state provided by the borrower in the loan application |
| 25 | `dti` | `numeric` | 0.0757% | LoanStats | A ratio calculated using the borrower’s total monthly debt payments on the total debt obligations, excluding mortgage and the requested LC loan, divided by the borrower’s self-reported monthly income. |
| 26 | `delinq_2yrs` | `numeric` | 0.0013% | LoanStats | The number of 30+ days past-due incidences of delinquency in the borrower's credit file for the past 2 years |
| 27 | `earliest_cr_line` | `date_mon_yyyy` | 0.0013% | LoanStats | The month the borrower's earliest reported credit line was opened |
| 28 | `fico_range_low` | `numeric` | 0.0% | LoanStats | The lower boundary of range the borrower’s FICO belongs to. |
| 29 | `fico_range_high` | `numeric` | 0.0% | LoanStats | The upper boundary of range the borrower’s FICO belongs to. |
| 30 | `inq_last_6mths` | `numeric` | 0.0013% | LoanStats | The number of inquiries by creditors during the past 6 months. |
| 31 | `mths_since_last_delinq` | `numeric` | 51.246% | LoanStats | The number of months since the borrower's last delinquency. |
| 32 | `mths_since_last_record` | `numeric` | 84.1128% | LoanStats | The number of months since the last public record. |
| 33 | `open_acc` | `numeric` | 0.0013% | LoanStats | The number of open credit lines in the borrower's credit file. |
| 34 | `pub_rec` | `numeric` | 0.0013% | LoanStats | Number of derogatory public records |
| 35 | `revol_bal` | `numeric` | 0.0% | LoanStats | Total credit revolving balance |
| 36 | `revol_util` | `numeric` | 0.0797% | LoanStats | Revolving line utilization rate, or the amount of credit the borrower is using relative to all available revolving credit. |
| 37 | `total_acc` | `numeric` | 0.0013% | LoanStats | The total number of credit lines currently in the borrower's credit file |
| 38 | `initial_list_status` | `string_or_categorical` | 0.0% | LoanStats | The initial listing status of the loan. Possible values are – W, F |
| 39 | `out_prncp` | `numeric` | 0.0% | LoanStats | Remaining outstanding principal for total amount funded |
| 40 | `out_prncp_inv` | `numeric` | 0.0% | LoanStats | Remaining outstanding principal for portion of total amount funded by investors |
| 41 | `total_pymnt` | `numeric` | 0.0% | LoanStats | Payments received to date for total amount funded |
| 42 | `total_pymnt_inv` | `numeric` | 0.0% | LoanStats | Payments received to date for portion of total amount funded by investors |
| 43 | `total_rec_prncp` | `numeric` | 0.0% | LoanStats | Principal received to date |
| 44 | `total_rec_int` | `numeric` | 0.0% | LoanStats | Interest received to date |
| 45 | `total_rec_late_fee` | `numeric` | 0.0% | LoanStats | Late fees received to date |
| 46 | `recoveries` | `numeric` | 0.0% | LoanStats | post charge off gross recovery |
| 47 | `collection_recovery_fee` | `numeric` | 0.0% | LoanStats | post charge off collection fee |
| 48 | `last_pymnt_d` | `date_mon_yyyy` | 0.1074% | LoanStats | Last month payment was received |
| 49 | `last_pymnt_amnt` | `numeric` | 0.0% | LoanStats | Last total payment amount received |
| 50 | `next_pymnt_d` | `date_mon_yyyy` | 59.5094% | LoanStats | Next scheduled payment date |
| 51 | `last_credit_pull_d` | `date_mon_yyyy` | 0.0032% | LoanStats | The most recent month LC pulled credit for this loan |
| 52 | `last_fico_range_high` | `numeric` | 0.0% | LoanStats | The last upper boundary of range the borrower’s FICO belongs to pulled. |
| 53 | `last_fico_range_low` | `numeric` | 0.0% | LoanStats | The last lower boundary of range the borrower’s FICO belongs to pulled. |
| 54 | `collections_12_mths_ex_med` | `numeric` | 0.0064% | LoanStats | Number of collections in 12 months excluding medical collections |
| 55 | `mths_since_last_major_derog` | `numeric` | 74.3096% | LoanStats | Months since most recent 90-day or worse rating |
| 56 | `policy_code` | `numeric` | 0.0% | LoanStats | publicly available policy_code=1 new products not publicly available policy_code=2 |
| 57 | `application_type` | `string_or_categorical` | 0.0% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 58 | `annual_inc_joint` | `numeric` | 94.6604% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 59 | `dti_joint` | `numeric` | 94.6606% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 60 | `verification_status_joint` | `string_or_categorical` | 94.8807% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 61 | `acc_now_delinq` | `numeric` | 0.0013% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 62 | `tot_coll_amt` | `numeric` | 3.1086% | browseNotes only | Total collection amounts ever owed |
| 63 | `tot_cur_bal` | `numeric` | 3.1086% | browseNotes only | Total current balance of all accounts |
| 64 | `open_acc_6m` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 65 | `open_act_il` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 66 | `open_il_12m` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 67 | `open_il_24m` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 68 | `mths_since_rcnt_il` | `numeric` | 40.2502% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 69 | `total_bal_il` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 70 | `il_util` | `numeric` | 47.2803% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 71 | `open_rv_12m` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 72 | `open_rv_24m` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 73 | `max_bal_bc` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 74 | `all_util` | `numeric` | 38.3227% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 75 | `total_rev_hi_lim` | `numeric` | 3.1086% | browseNotes only | Total revolving high credit/credit limit |
| 76 | `inq_fi` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 77 | `total_cu_tl` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 78 | `inq_last_12m` | `numeric` | 38.313% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 79 | `acc_open_past_24mths` | `numeric` | 2.2131% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 80 | `avg_cur_bal` | `numeric` | 3.1117% | browseNotes only | Average current balance of all accounts |
| 81 | `bc_open_to_buy` | `numeric` | 3.3147% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 82 | `bc_util` | `numeric` | 3.365% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 83 | `chargeoff_within_12_mths` | `numeric` | 0.0064% | browseNotes only | Number of charge-offs within 12 months |
| 84 | `delinq_amnt` | `numeric` | 0.0013% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 85 | `mo_sin_old_il_acct` | `numeric` | 6.1518% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 86 | `mo_sin_old_rev_tl_op` | `numeric` | 3.1087% | browseNotes only | Months since oldest revolving account opened |
| 87 | `mo_sin_rcnt_rev_tl_op` | `numeric` | 3.1087% | browseNotes only | Months since most recent revolving account opened |
| 88 | `mo_sin_rcnt_tl` | `numeric` | 3.1086% | browseNotes only | Months since most recent account opened |
| 89 | `mort_acc` | `numeric` | 2.2131% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 90 | `mths_since_recent_bc` | `numeric` | 3.2474% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 91 | `mths_since_recent_bc_dlq` | `numeric` | 77.0112% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 92 | `mths_since_recent_inq` | `numeric` | 13.0685% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 93 | `mths_since_recent_revol_delinq` | `numeric` | 67.2504% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 94 | `num_accts_ever_120_pd` | `numeric` | 3.1086% | browseNotes only | Number of accounts ever 120 or more days past due |
| 95 | `num_actv_bc_tl` | `numeric` | 3.1086% | browseNotes only | Number of currently active bankcard accounts |
| 96 | `num_actv_rev_tl` | `numeric` | 3.1086% | browseNotes only | Number of currently active revolving trades |
| 97 | `num_bc_sats` | `numeric` | 2.5917% | browseNotes only | Number of satisfactory bankcard accounts |
| 98 | `num_bc_tl` | `numeric` | 3.1086% | browseNotes only | Number of bankcard accounts |
| 99 | `num_il_tl` | `numeric` | 3.1086% | browseNotes only | Number of installment accounts |
| 100 | `num_op_rev_tl` | `numeric` | 3.1086% | browseNotes only | Number of open revolving accounts |
| 101 | `num_rev_accts` | `numeric` | 3.1087% | browseNotes only | Number of revolving accounts |
| 102 | `num_rev_tl_bal_gt_0` | `numeric` | 3.1086% | browseNotes only | Number of revolving trades with balance >0 |
| 103 | `num_sats` | `numeric` | 2.5917% | browseNotes only | Number of satisfactory accounts |
| 104 | `num_tl_120dpd_2m` | `numeric` | 6.797% | browseNotes only | Number of accounts currently 120 days past due (updated in past 2 months) |
| 105 | `num_tl_30dpd` | `numeric` | 3.1086% | browseNotes only | Number of accounts currently 30 days past due (updated in past 2 months) |
| 106 | `num_tl_90g_dpd_24m` | `numeric` | 3.1086% | browseNotes only | Number of accounts 90 or more days past due in last 24 months |
| 107 | `num_tl_op_past_12m` | `numeric` | 3.1086% | browseNotes only | Number of accounts opened in past 12 months |
| 108 | `pct_tl_nvr_dlq` | `numeric` | 3.1155% | browseNotes only | Percent of trades never delinquent |
| 109 | `percent_bc_gt_75` | `numeric` | 3.3344% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 110 | `pub_rec_bankruptcies` | `numeric` | 0.0604% | browseNotes only | Number of public record bankruptcies |
| 111 | `tax_liens` | `numeric` | 0.0046% | browseNotes only | Number of tax liens |
| 112 | `tot_hi_cred_lim` | `numeric` | 3.1086% | browseNotes only | Total high credit/credit limit |
| 113 | `total_bal_ex_mort` | `numeric` | 2.2131% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 114 | `total_bc_limit` | `numeric` | 2.2131% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 115 | `total_il_high_credit_limit` | `numeric` | 3.1086% | browseNotes only | Total installment high credit/credit limit |
| 116 | `revol_bal_joint` | `numeric` | 95.2218% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 117 | `sec_app_fico_range_low` | `numeric` | 95.2217% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 118 | `sec_app_fico_range_high` | `numeric` | 95.2217% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 119 | `sec_app_earliest_cr_line` | `date_mon_yyyy` | 95.2217% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 120 | `sec_app_inq_last_6mths` | `numeric` | 95.2217% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 121 | `sec_app_mort_acc` | `numeric` | 95.2217% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 122 | `sec_app_open_acc` | `numeric` | 95.2217% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 123 | `sec_app_revol_util` | `numeric` | 95.303% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 124 | `sec_app_open_act_il` | `numeric` | 95.2217% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 125 | `sec_app_num_rev_accts` | `numeric` | 95.2217% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 126 | `sec_app_chargeoff_within_12_mths` | `numeric` | 95.2217% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 127 | `sec_app_collections_12_mths_ex_med` | `numeric` | 95.2217% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 128 | `sec_app_mths_since_last_major_derog` | `numeric` | 98.4101% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 129 | `hardship_flag` | `string_or_categorical` | 0.0% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 130 | `hardship_type` | `string_or_categorical` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 131 | `hardship_reason` | `string_or_categorical` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 132 | `hardship_status` | `string_or_categorical` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 133 | `deferral_term` | `numeric` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 134 | `hardship_amount` | `numeric` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 135 | `hardship_start_date` | `date_mon_yyyy` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 136 | `hardship_end_date` | `date_mon_yyyy` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 137 | `payment_plan_start_date` | `date_mon_yyyy` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 138 | `hardship_length` | `numeric` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 139 | `hardship_dpd` | `numeric` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 140 | `hardship_loan_status` | `string_or_categorical` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 141 | `orig_projected_additional_accrued_interest` | `numeric` | 99.6173% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 142 | `hardship_payoff_balance_amount` | `numeric` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 143 | `hardship_last_payment_amount` | `numeric` | 99.5171% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 144 | `disbursement_method` | `string_or_categorical` | 0.0% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 145 | `debt_settlement_flag` | `string_or_categorical` | 0.0% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 146 | `debt_settlement_flag_date` | `date_mon_yyyy` | 98.4851% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 147 | `settlement_status` | `string_or_categorical` | 98.4851% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 148 | `settlement_date` | `date_mon_yyyy` | 98.4851% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 149 | `settlement_amount` | `numeric` | 98.4851% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 150 | `settlement_percentage` | `numeric` | 98.4851% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
| 151 | `settlement_term` | `numeric` | 98.4851% | Undocumented | *Undocumented in local LCDataDictionary.xlsx mirror* |
