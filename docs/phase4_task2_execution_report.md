# Phase 4, Task 2 — SQL Business Analyses Execution Report (`Q01`–`Q18`)

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 4, Task 2 — Canonical SQL Implementation, Execution & Cross-Validation  
**Database:** `loan_credit_risk` (`PostgreSQL 19.0`, `2,260,668` loans)  
**Overall Status:** **`PASS`** (`18/18` queries executed cleanly, `5/5` cross-validation tests passed, `0` discrepancies; `Q19`–`Q20` strictly reserved for Phase 6)

---

## 1. Execution Summary (`src/run_sql_analyses.py`)

| Query ID | SQL File | Rows | Cols | Elapsed (ms) | `EXPLAIN` Execution Time |
| :--- | :--- | ---: | ---: | ---: | :--- |
| `Q01` | `sql/queries/q01_portfolio_kpis.sql` | `1` | `22` | `2,203.94` | `2,101.227 ms` |
| `Q02` | `sql/queries/q02_risk_by_grade.sql` | `67` | `9` | `1,081.42` | `1,145.116 ms` |
| `Q03` | `sql/queries/q03_risk_by_income_band.sql` | `12` | `8` | `851.55` | — |
| `Q04` | `sql/queries/q04_risk_by_dti_band.sql` | `8` | `10` | `856.86` | — |
| `Q05` | `sql/queries/q05_risk_by_purpose.sql` | `26` | `9` | `1,849.71` | — |
| `Q06` | `sql/queries/q06_risk_by_term.sql` | `2` | `11` | `2,156.63` | — |
| `Q07` | `sql/queries/q07_regional_risk.sql` | `95` | `8` | **`89,938.94`** | *(correlated subquery candidate for Task 3 CTE optimization)* |
| `Q08` | `sql/queries/q08_risk_by_emp_length.sql` | `24` | `7` | `775.89` | — |
| `Q09` | `sql/queries/q09_lti_analysis.sql` | `10` | `9` | `789.74` | — |
| `Q10` | `sql/queries/q10_high_risk_ranking.sql` | `46` | `9` | `1,038.31` | `1,126.031 ms` |
| `Q11` | `sql/queries/q11_monthly_origination_trends.sql` | `139` | `7` | `890.72` | `935.846 ms` |
| `Q12` | `sql/queries/q12_yoy_origination_growth.sql` | `12` | `7` | `843.79` | — |
| `Q13` | `sql/queries/q13_comparable_vintage_performance.sql` | `21` | `9` | `1,448.74` | — |
| `Q14` | `sql/queries/q14_loss_concentration_pareto.sql` | `7` | `7` | `644.54` | `729.239 ms` |
| `Q15` | `sql/queries/q15_recovery_performance.sql` | `7` | `14` | `676.25` | — |
| `Q16` | `sql/queries/q16_risk_vs_interest_rate.sql` | `14` | `8` | `923.19` | — |
| `Q17` | `sql/queries/q17_outstanding_exposure.sql` | `52` | `6` | `1,193.89` | `1,273.577 ms` |
| `Q18` | `sql/queries/q18_combined_risk_segmentation.sql` | `56` | `9` | `921.86` | `1,027.283 ms` |

- **Total elapsed (18 queries):** `109,085.97 ms` (`1m 49s`, with `17/18` queries finishing in `0.64–2.20s`).
- **Performance finding:** `Q07` took `89.94s` because the correlated scalar subquery computing term-level baseline charge-off rate re-scans dev rows for each of `95` `state × term` groups; replacing it with a `CTE` join (as in `Q05`) will reduce runtime to `<2s`.
- **Machine-readable summary:** `docs/sql_execution_summary.json` and `18` aggregate CSVs in `docs/sql_results/`.

---

## 2. SQL-vs-Python Cross-Validation Results (`tests/test_sql_analyses.py`)

Command: `.\.venv\Scripts\python.exe -m pytest tests\test_sql_analyses.py -v --tb=short`  
Result: **`5 passed, 0 failed, 0 skipped, 0 errors`** (`0.16s`)

- **`Q01` vs. `docs/kpi_benchmarks.json` (`KPI-01`–`08`, `KPI-11`):** Exact match (`$0.00` USD tolerance, `0.0000 pct pts` ratio tolerance), including `85` `< -$0.01` and `86` `< $0.00`.
- **`Q06` vs. `KPI-05b` & `KPI-09` (dev only):** `36m_dev = 320,563` (`13.1316%` CO, `6.4782%` net loss proxy); `60m_dev = 17,517` (`25.9120%` CO, `16.8532%` net loss proxy) — exact match.
- **`Q11` / `Q12` origination totals:** `139` months, `12` years, `2,260,668` loans, `$34,004,208,600.00` funded USD — exact match.
- **`Q13` holdout mask check:** `2,260,668` total loans reconciled; **all** non-`dev` rows have empty/masked outcome rate fields.
- **`Q14` Pareto / `Q15` Recovery / `Q17` Exposure:** Grade shares match exactly and sum to **`100.0000%`** (`$2,728,895,582.55`); capped-at-zero interpretive check = `$2,728,964,874.19`; `out_prncp` sums to **`$9,510,384,856.44`**.
- **Privacy & scope checks:** Zero `loan_id` columns in any output CSV; `Q19` and `Q20` not implemented or executed.

---

## 3. Discrepancies, Limitations & Next Step

- **Numerical discrepancies:** **`0`**.
- **Observed optimization opportunity:** `Q07` correlated subquery (`89.94s`) — candidate for `CTE` rewrite during Task 3 / Phase 5 tuning if desired.
- **Preserved limitations:** Proxy losses ≠ audited GAAP losses; recovery composition unverified; `int_rate` ≠ yield; `out_prncp` ≠ expected loss; snapshot right-censoring; `Q19`–`Q20` and holdout evaluation strictly deferred to **Phase 6**.
- **Next Step:** Await user approval before proceeding to **Phase 4, Task 3**.
