# Analytical Limitations & Known Risks

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 1, Task 6 — Consolidated Limitations Log

---

## 1. Scope & Sampling Limitations

1. **Issued loans only (selection/approval bias):** `accepted_2007_to_2018Q4.csv.gz` excludes rejected loan applications. Policy simulations reflect *historical cutoffs on funded loans only* and cannot estimate rejected-applicant approval rates or false negatives.
2. **Single historical US lender (2007–2018):** Findings reflect LendingClub's historical US peer-to-peer borrower base and macroeconomic environment (pre-COVID). Do **not** extrapolate directly to modern or non-US lending portfolios.
3. **Excluded post-2018 period:** Does not cover 2019–2020Q3 originations or pandemic-era credit stress.

## 2. Temporal & Outcome Limitations

4. **Static snapshot, no monthly payment tape:** No month-by-month repayment or status transition history exists. Roll-rate analysis and cash-flow IRR/XIRR cannot be calculated.
5. **No explicit default date, charge-off date, or observation date:** Exact fixed-horizon default rates (e.g., 12m/24m PD) are **unsupported**. Late-March / early-April 2019 is an *inferred* snapshot window based on `last_pymnt_d`, `next_pymnt_d`, `last_credit_pull_d`, and Kaggle `lastUpdated` (`2019-04-10`).
6. **Severe right-censoring on recent vintages:** `88.0%` of 2018 36m loans and `90.0%` of 2018 60m loans are unresolved. Only term-mature cohorts (`36m: 2011–2015`, `60m: 2011–2013`) should be used for lifetime charge-off comparisons.

## 3. Financial & Accounting Limitations

7. **Estimated proxy for gross and net principal loss:** No explicit `charged_off_principal` column exists. Using `funded_amnt - total_rec_prncp - (recoveries - collection_recovery_fee)` produces **`86` negative net loss values (`< -$0.01`)**, proving `recoveries` may include non-principal items (accrued interest, fees, settlements). Always label as **estimated proxy**.
8. **Recovery lag censoring:** Post-charge-off collections take months or years; more recent charge-offs in mature cohorts may still be collecting additional recoveries.
9. **Interest rate ≠ realized revenue:** `int_rate` is contractual origination pricing, ignoring defaults, prepayments, and servicing fees.
10. **Historical exclusions ≠ guaranteed future savings:** Policy simulation outcomes are retrospective counterfactuals subject to macroeconomic shifts and borrower behavior changes.

## 4. Data Quality & Metadata Limitations

11. **Older local data dictionary mirror:** `LCDataDictionary.xlsx` covers `55` columns in `LoanStats`, `27` in `browseNotes` only, and leaves `69` newer columns undocumented.
12. **Outliers/sentinels & missingness drift:** `dti` (`-1.0`, `999.0`), `annual_inc` (`$0` to `$110M`), `emp_length` (`6.50%` missing), and `2,255` pre-origination `last_credit_pull_d` values require explicit flagging rather than silent deletion. Many extended bureau/joint/hardship columns were introduced in later years, causing temporal missingness drift.
13. **Original-source TOS caveat:** Although Kaggle lists `CC0: Public Domain`, LendingClub historically restricted raw data redistribution. Raw and borrower-level records must remain local and excluded from Git/public publishing.
