# Business Requirements & Canonical 20 SQL Business Questions

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 1, Task 7 — Finalized Canonical Scope & Feasibility  
**Dataset:** `data/raw/accepted_2007_to_2018Q4.csv.gz` (`2,260,668` unique issued loans, `151` columns)

---

## 1. Stakeholder & Portfolio Objectives

1. **Portfolio Health & Exposure:** Quantify issued loan counts, requested vs. funded principal, active outstanding balance, and contractual interest-rate pricing across 2007–2018.
2. **Risk Segmentation:** Identify credit grades, income/DTI/LTI bands, loan purposes, terms, employment lengths, and states associated with elevated charge-offs and estimated principal losses.
3. **Loss & Recovery Economics:** Estimate gross and net principal loss proxies, post-charge-off recoveries, collection fee drag, and loss concentration.
4. **Vintage & Trend Comparability:** Analyze monthly/YoY origination trends and comparable term-mature vintages without confounding by right-censoring.
5. **Retrospective Policy Simulation & Chronological Holdout:** Evaluate interpretable origination-time cutoff rules on mature development vs. frozen holdout cohorts without data leakage.

---

## 2. Canonical 20 SQL Business Questions (Master Blueprint, Page 4)

| # | Canonical SQL Business Question | Feasibility | Supporting Evidence & Scope Notes |
| ---: | :--- | :--- | :--- |
| **01** | **Overall portfolio KPIs** | **Supported** | Exact counts & sums across `2,260,668` unique IDs (`loan_amnt`, `funded_amnt`, `out_prncp`, status mix, weighted `int_rate`); proxy loss metrics labeled as estimated proxies. |
| **02** | **Risk by credit grade** | **Supported** | Complete `grade` (`A`–`G`) and `sub_grade` (`A1`–`G5`), `0` nulls. Report resolved-cohort charge-off rates separately by `term`. |
| **03** | **Risk by income band** | **Supported with limitations** | `annual_inc` has `4` nulls, `1,667` zeros, `583` `> $1M`, max `$110M`. Use explicit bands + flags; do not delete genuine high-income outliers. |
| **04** | **Risk by DTI band** | **Supported with limitations** | `dti` has `1,711` nulls, `2` negatives (`-1.0`), `2,561` `> 100`, `135` equal to `999.0`. Flag anomalies explicitly and keep separate band/sensitivity view. |
| **05** | **Risk by loan purpose** | **Supported** | Complete `purpose` (`14` categories, `0` nulls). Flag low-volume categories (e.g., `educational`: `424` loans total). |
| **06** | **Risk by loan term** | **Supported** | Complete `term` (`36 months`: `1,609,754`; `60 months`: `650,914`). Always evaluate maturity cutoffs separately by term. |
| **07** | **Regional risk** | **Supported** | Complete `addr_state` (`51` jurisdictions, `0` nulls). Flag tiny jurisdictions (e.g., `IA`: `14` loans total) when ranking rates. |
| **08** | **Risk by employment length** | **Supported with limitations** | `emp_length` has `146,907` nulls (`6.50%`). Preserve `NULL` and map to explicit `'Unknown / Missing'` band in BI/SQL reporting. |
| **09** | **Loan-to-income analysis** | **Supported with limitations** | Derived ratio `funded_amnt / annual_inc` (and/or `loan_amnt / annual_inc`). Undefined for `1,671` loans (`4` missing + `1,667` zero `annual_inc`); sensitive to extreme incomes. |
| **10** | **High-risk segment ranking** | **Supported** | SQL window functions (`RANK` / `DENSE_RANK`) over grade/purpose/state segments within mature resolved cohorts using minimum-volume thresholds. |
| **11** | **Monthly origination trends** | **Supported** | `issue_d` spans `139` contiguous months (`2007-06` to `2018-12`), `0` nulls, `0` parse failures. |
| **12** | **Year-over-year origination growth** | **Supported** | Annual `issue_d` aggregates using SQL `LAG()` across `2007–2018` (note `2007` is a partial year starting June `2007-06`). |
| **13** | **Comparable vintage performance** | **Supported with limitations** | Supported strictly for term-mature cohorts (`36m: 2011–2015`, `60m: 2011–2013`). `2016–2018` (36m) and `2014–2018` (60m) are heavily right-censored. |
| **14** | **Loss concentration / Pareto** | **Supported with limitations** | Cumulative totals via SQL window functions over segments/loans using the **Estimated Net Principal Loss Proxy** (inherits proxy recovery caveat). |
| **15** | **Recovery performance** | **Supported with limitations** | `recoveries` (`$324.81M`) and `collection_recovery_fee` (`$54.12M`) available for `268,559` `Charged Off` loans. `86` loans have negative net loss proxy; recovery lag may censor newer charge-offs. |
| **16** | **Risk vs. interest rate** | **Supported** | Compare funded-amount-weighted contractual `int_rate` against resolved-cohort charge-off & proxy loss rates. **Never** present `int_rate` as realized revenue/return. |
| **17** | **Outstanding exposure by segment** | **Supported** | Exact `SUM(out_prncp)` (`$9,510,384,856` portfolio-wide) by grade, term, state, purpose, and status as of the inferred ~Mar/Apr 2019 snapshot. |
| **18** | **Combined risk segmentation** | **Supported with limitations** | Multi-dimensional `grade × term × DTI/income/purpose` risk matrix on mature cohorts using CTEs, `CASE` bands, and conditional aggregates (apply min-sample guardrails). |
| **19** | **Historical policy simulation** | **Supported with limitations** | Retrospective cutoff simulation using **origination-time whitelist features only** on mature issued loans. Cannot measure rejected applicants; exclusions ≠ guaranteed future savings. |
| **20** | **Out-of-time policy backtesting** | **Supported with limitations** | **Retrospective historical policy simulation with chronological holdout** (`36m`: `2011–2014` dev → `2015` holdout; `60m`: `2011–2012` dev → `2013` holdout). Not a verified point-in-time historical backtest (snapshot cannot reconstruct outcome availability at origination decision date). |

*Count summary:* `9` **Supported**, `11` **Supported with limitations**, `0` **Unsupported** (all 20 canonical questions are analytically feasible with documented guardrails).

---

## 3. Separately Documented Unsupported Analyses (Out of Scope)

These are **not** replacements for the canonical 20 questions, but are explicitly flagged as unsupported with this dataset:

1. **Total Applicant Approval / Rejection Rates:** Dataset contains issued loans only (`rejected_2007_to_2018Q4.csv.gz` excluded).
2. **Exact Fixed-Horizon Default Rates (e.g., 12m / 24m PD):** No `default_date`, `chargeoff_date`, or monthly payment/status tape.
3. **Monthly Delinquency Roll Rates:** Static snapshot only; no month-by-month status transition history.
4. **Realized Investor IRR / XIRR:** No dated cash-flow schedule or investor servicing/tax adjustments.

---

## 4. Technical SQL & Validation Requirements (Preserved for Phase 2)

- **Required SQL techniques to demonstrate across the 20 queries:** `JOIN`s, `CTE`s, subqueries, `CASE` expressions, conditional aggregates (`FILTER` / `SUM(CASE ...)`), window functions, ranking (`RANK` / `DENSE_RANK`), `LAG()`, and cumulative running totals (`SUM(...) OVER (...)`).
- **Performance benchmarking:** Run `EXPLAIN ANALYZE` on key analytical queries after PostgreSQL indexing.
- **Independent validation:** Cross-validate **at least five (5) KPIs** independently across Python (`pandas`/NumPy), PostgreSQL SQL, and Excel/Power BI.
