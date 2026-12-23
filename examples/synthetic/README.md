# Synthetic cleaning demo

The [sample CSV](loans.csv) is generated from a fixed seed (202603). It contains 24 invented loans and two invented footer rows. The generator uses hard-coded examples and pseudorandom values. It never opens the original LendingClub files or queries a database.

The 40 input columns are the selected source schema used by the production cleaner. CSV fields use text representations. The cleaner converts USD values to decimal, percentages to numeric fields and dates from month-year labels. Empty strings represent missing values.

| Columns | Contents |
| --- | --- |
| `id`, `term`, `issue_d`, `loan_status` | Artificial identifier, 36- or 60-month term, origination month and observed status |
| `loan_amnt`, `funded_amnt`, `funded_amnt_inv`, `installment`, `int_rate` | Fictional origination amounts and pricing |
| `grade` through `application_type` | Categorical and numeric borrower-profile inputs, including income, FICO, DTI and credit history |
| `out_prncp` through `last_credit_pull_d` | Fictional balance, payments, recoveries and reporting dates |

The edge cases include missing income and employment length, DTI of 999 and negative DTI, a pull date before origination, a signed negative net loss proxy and two non-loan footers. [Full output schema](../../docs/cleaned_schema.md)

Use the [README virtual environment](../../README.md#code-only-smoke-test) and run from the repository root. Replace `python` with your virtual environment’s Python if it is inactive.

```sh
python -B src/generate_synthetic_loans.py --output data/demo/loans.csv.gz
python -B src/clean_data.py --raw-path data/demo/loans.csv.gz --out-dir data/demo/processed --log-csv data/demo/cleaning.csv --chunk-size 8 --skip-sha-check
```

The cleaner should produce 24 cleaned rows, two quarantined rows and a run manifest under `data/demo/processed/`. The generator requires a new output path for each run. The SHA-256 bypass is for this synthetic input. Production inputs use the pinned SHA-256 and the production dataset validator. The demo illustrates cleaning and does not support portfolio or policy estimates.
