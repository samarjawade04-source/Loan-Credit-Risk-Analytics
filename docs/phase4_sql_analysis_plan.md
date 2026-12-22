# Phase 4 — Canonical 20-Question SQL Analysis Implementation Plan

**Project:** Loan & Credit Risk Analytics  
**Phase:** Phase 4, Task 1 — SQL Analysis Plan (NO Production Business Queries Executed Yet)  
**Target Warehouse:** PostgreSQL `19.0` (`loan_credit_risk`, schemas: `analytics`, `audit`)  
**Bound Dataset:** `fact_loans` (`2,260,668` rows, Load Run `bbabdf8f-2e94-4cfe-b3b6-d635287dcfc7`, Cleaning Run `20261222T133151Z_97aedc5e`)  
**Currency Standard:** Strictly **USD (`$`)**, English (US) formatting (`docs/presentation_standards.md`)  
**Precision Standard:** Exact `NUMERIC(14,2)` (`ROUND_HALF_UP`), signed financial proxies preserved (`docs/financial_precision_policy.md`)  

> **Holdout Freeze Rule:** Policy simulation (`Q19`) and chronological holdout evaluation (`Q20`) are **reserved exclusively for Phase 6**. In Phase 4, cohort-rate questions (`Q02`–`Q10`, `Q13`, `Q16`, `Q18`) restrict outcome evaluation to **Development cohorts** (`36m_dev: 2011–2014`, `60m_dev: 2011–2012`) or descriptive portfolio exposure (`Q01`, `Q11`, `Q12`, `Q14`, `Q15`, `Q17`). **Zero holdout outcome rates are calculated or exposed in Phase 4.**

---

## 1. SQL Technique Coverage Matrix

| Required Technique | Covered In |
| :--- | :--- |
| `JOIN`s (Star Schema) | `Q01`–`Q18` (`fact_loans` joined to `dim_date`, `dim_grade`, `dim_status`, `dim_term`, `dim_geography`, `dim_purpose`) |
| `CTE`s (`WITH`) | `Q02`, `Q06`, `Q10`, `Q12`, `Q14`, `Q15`, `Q16`, `Q18` |
| Subqueries (scalar / derived) | `Q05`, `Q07`, `Q10`, `Q14` |
| `CASE` expressions | `Q01`, `Q03`, `Q04`, `Q08`, `Q09`, `Q13`, `Q17` |
| Conditional aggregation (`FILTER`) | `Q01`–`Q10`, `Q13`, `Q16`, `Q17`, `Q18` |
| Window functions (`SUM/AVG OVER`) | `Q11`, `Q12`, `Q14`, `Q15`, `Q17` |
| Ranking (`RANK` / `DENSE_RANK`) | `Q10`, `Q14`, `Q18` |
| `LAG()` (YoY / MoM change) | `Q11`, `Q12` |
| Cumulative totals (Pareto) | `Q14` (`SUM(...) OVER (ORDER BY ... ROWS UNBOUNDED PRECEDING)`) |
| `EXPLAIN (ANALYZE, BUFFERS)` | `Q01`, `Q02`, `Q10`, `Q11`, `Q14`, `Q17`, `Q18` |

---

## 2. Canonical 20 Business Questions — Implementation Specification

### `Q01` — Overall Portfolio KPIs (`sql/queries/q01_portfolio_kpis.sql`)
- **Objective:** Executive snapshot of portfolio size, funded/requested USD, outstanding principal, status mix, weighted contractual `int_rate`, and signed CO loss proxies (`KPI-01`–`04`, `KPI-05a`, `KPI-06`, `KPI-07`, `KPI-08`, `KPI-11`).
- **Tables & Joins:** `fact_loans f JOIN dim_status s`.
- **Population & Filters:** All `2,260,668` valid loans (`CO` subset for `KPI-07`/`08`).
- **SQL Features:** `FILTER (WHERE ...)`, `CASE`, exact `NUMERIC` sums, `NULLIF` zero-denominator guard.
- **Expected Output:** 1-row summary + status breakdown table.
- **Validation:** Exact `$0.00` match vs. `docs/kpi_benchmarks.json` (`KPI-01`–`08`, `11`).
- **Limitations / Misinterpretations:** `KPI-05a` mixes mature & immature vintages (not PD); `int_rate` ≠ yield; `out_prncp` ≠ expected loss; proxies ≠ audited GAAP loss.

### `Q02` — Risk by Credit Grade (`sql/queries/q02_risk_by_grade.sql`)
- **Objective:** Compare charge-off rate (`KPI-05b`) and net loss rate proxy (`KPI-09`) across grades `A`–`G` and sub-grades `A1`–`G5`, stratified by term.
- **Tables & Joins:** `fact_loans f JOIN dim_grade g JOIN dim_status s JOIN dim_term t`.
- **Population & Filters:** Mature **dev cohorts only** (`cohort_split = 'dev' AND is_resolved = TRUE AND is_legacy_policy = FALSE`).
- **SQL Features:** `CTE`, `FILTER`, `ORDER BY g.grade_rank`.
- **Expected Output:** `grade`, `sub_grade`, `term_months`, `loans`, `funded_usd`, `co_rate_pct`, `net_loss_rate_pct`, `wavg_int_rate`.
- **Validation:** Sum of `36m_dev` = `320,563`, `60m_dev` = `17,517`; matches `KPI-05b` & `KPI-09` dev benchmarks.
- **Limitations:** Lifetime dev-cohort snapshot only; grades are LendingClub's own underwriting outputs.

### `Q03` — Risk by Income Band (`sql/queries/q03_risk_by_income_band.sql`)
- **Objective:** Risk and proxy loss metrics across the `7` approved `income_band` tiers (flagging `> $1M` sensitivity).
- **Tables & Joins:** `fact_loans f JOIN dim_status s JOIN dim_term t`.
- **Population & Filters:** Mature **dev cohorts only**, stratified by `term_months`.
- **SQL Features:** `CASE` ordering, `FILTER`, sensitivity count `flag_inc_gt_1m`.
- **Expected Output:** `income_band`, `term_months`, `loans`, `co_rate_pct`, `net_loss_rate_pct`, `inc_gt_1m_cnt`.
- **Validation:** Total loans = `338,080` (`320,563 + 17,517`); zero unmapped bands.
- **Limitations:** `Zero / Missing` and `> $1M` extreme incomes distort simple averages; never drop genuine outliers.

### `Q04` — Risk by DTI Band (`sql/queries/q04_risk_by_dti_band.sql`)
- **Objective:** Evaluate charge-off and proxy loss rates across the `7` approved `dti_band` tiers including anomalies (`-1.0`, `>= 100%`, `999.0`).
- **Tables & Joins:** `fact_loans f JOIN dim_status s JOIN dim_term t`.
- **Population & Filters:** Mature **dev cohorts only**, stratified by `term_months`.
- **SQL Features:** `CASE` band sort, `FILTER`, anomaly flag counts (`flag_dti_negative`, `flag_dti_eq_999`, `flag_dti_gt_100`).
- **Expected Output:** Band-level table + separate anomaly flag summary.
- **Validation:** Totals reconcile to dev cohorts; no negative/999 rows silently dropped.
- **Limitations:** Extreme/missing DTI values require dedicated sensitivity interpretation.

### `Q05` — Risk by Loan Purpose (`sql/queries/q05_risk_by_purpose.sql`)
- **Objective:** Risk stratification across all `14` `purpose` categories with minimum-volume guardrail flags (`n < 500`).
- **Tables & Joins:** `fact_loans f JOIN dim_purpose p JOIN dim_status s JOIN dim_term t`.
- **Population & Filters:** Mature **dev cohorts only**, stratified by `term_months`.
- **SQL Features:** Derived subquery for portfolio volume share, `CASE` low-volume flag.
- **Expected Output:** `purpose`, `term_months`, `loans`, `volume_share_pct`, `co_rate_pct`, `net_loss_rate_pct`, `low_volume_flag`.
- **Validation:** Reconciles to dev cohort totals; `14` or fewer active purposes in dev window.
- **Limitations:** Small categories (e.g., `educational`) have unstable rates; display counts alongside percentages.

### `Q06` — Risk by Loan Term (`sql/queries/q06_risk_by_term.sql`)
- **Objective:** Compare `36m` vs. `60m` portfolio size, maturity composition, and dev-cohort risk.
- **Tables & Joins:** `fact_loans f JOIN dim_term t JOIN dim_status s`.
- **Population & Filters:** Portfolio structural counts (`2,260,668`) + dev-cohort risk rates (`36m_dev`, `60m_dev`).
- **SQL Features:** Two `CTE`s (portfolio mix + dev outcomes) joined on `term_months`.
- **Expected Output:** 2-row comparison table (`36`, `60`).
- **Validation:** Matches `KPI-05b` and `KPI-09` dev benchmarks exactly (`13.1316%`, `25.9120%`, `6.4782%`, `16.8532%`).
- **Limitations:** Never mix `36m` and `60m` maturity windows when comparing vintage performance.

### `Q07` — Regional Risk (`sql/queries/q07_regional_risk.sql`)
- **Objective:** State-level (`addr_state`, up to `51` jurisdictions) exposure and dev-cohort risk with small-state guardrails.
- **Tables & Joins:** `fact_loans f JOIN dim_geography geo JOIN dim_status s JOIN dim_term t`.
- **Population & Filters:** Mature **dev cohorts only**, stratified by `term_months`.
- **SQL Features:** Scalar subquery for dev-cohort baseline rate, `CASE` low-sample flag (`n < 200`).
- **Expected Output:** `addr_state`, `term_months`, `loans`, `funded_usd`, `co_rate_pct`, `delta_vs_avg_pp`, `low_sample_flag`.
- **Validation:** Reconciles to dev cohort totals.
- **Limitations:** Tiny jurisdictions (e.g., `IA`) exhibit extreme sampling variance; geographic proxy bias caveat.

### `Q08` — Risk by Employment Length (`sql/queries/q08_risk_by_emp_length.sql`)
- **Objective:** Compare risk across `emp_length_clean` categories, explicitly preserving `'Unknown / Missing'`.
- **Tables & Joins:** `fact_loans f JOIN dim_status s JOIN dim_term t`.
- **Population & Filters:** Mature **dev cohorts only**, stratified by `term_months`.
- **SQL Features:** `CASE` ordinal sorting (`< 1 year`..`10+ years`, `Unknown / Missing`), `FILTER`.
- **Expected Output:** `emp_length_clean`, `term_months`, `loans`, `co_rate_pct`, `net_loss_rate_pct`.
- **Validation:** Reconciles to dev cohort totals; missing rows retained explicitly.
- **Limitations:** `6.50%` portfolio-wide missingness (`146,907` rows) may correlate with self-employment/retirement.

### `Q09` — Loan-to-Income Analysis (`sql/queries/q09_lti_analysis.sql`)
- **Objective:** Analyze `lti_band` (`funded_amnt / annual_inc`) across eligible loans (`annual_inc > 0`) plus separate `'Undefined (inc <= 0 / NULL)'` band.
- **Tables & Joins:** `fact_loans f JOIN dim_status s JOIN dim_term t`.
- **Population & Filters:** Mature **dev cohorts only**, stratified by `term_months`.
- **SQL Features:** `CASE` band ordering, `FILTER`, explicit check of `flag_lti_undefined`.
- **Expected Output:** `lti_band`, `term_months`, `loans`, `avg_lti`, `co_rate_pct`, `net_loss_rate_pct`.
- **Validation:** Reconciles to dev cohort totals; undefined rows never coerced to `0`.
- **Limitations:** Sensitive to extreme reported incomes (`> $1M`); excludes `1,671` undefined loans portfolio-wide from numeric LTI averages.

### `Q10` — High-Risk Segment Ranking (`sql/queries/q10_high_risk_ranking.sql`)
- **Objective:** Rank `grade × purpose` segments in dev cohorts using minimum volume threshold (`n >= 500`) to avoid small-sample noise.
- **Tables & Joins:** `fact_loans f JOIN dim_grade g JOIN dim_purpose p JOIN dim_status s JOIN dim_term t`.
- **Population & Filters:** Mature **dev cohorts only** (`36m_dev`, `60m_dev`), filtered `loans >= 500`.
- **SQL Features:** `CTE`, subquery, `RANK()`, `DENSE_RANK()` partitioned by `term_months`.
- **Expected Output:** Top-ranked segments with `rank_num`, `dense_rank_num`, `loans`, `co_rate_pct`, `net_loss_rate_pct`.
- **Validation:** Verify monotonic ordering and non-negative loss rates (or signed values if negative).
- **Limitations:** In-sample dev ranking only — requires Phase 6 holdout check before policy claims.

### `Q11` — Monthly Origination Trends (`sql/queries/q11_monthly_origination_trends.sql`)
- **Objective:** Track loan count, funded USD, and weighted avg `int_rate` across all `139` contiguous months (`2007-06`–`2018-12`).
- **Tables & Joins:** `fact_loans f JOIN dim_date d`.
- **Population & Filters:** All `2,260,668` valid loans (origination volume only — **no outcome rates**).
- **SQL Features:** `LAG()` (MoM % growth), `AVG() OVER` (3-month rolling volume).
- **Expected Output:** `139` monthly rows.
- **Validation:** Sum of monthly counts = `2,260,668`, sum of funded USD = `$34,004,208,600.00`.
- **Limitations:** Volume only; `2007-06` is the earliest observed month.

### `Q12` — Year-over-Year Origination Growth (`sql/queries/q12_yoy_origination_growth.sql`)
- **Objective:** Annual origination volume, funded USD, and YoY growth (`2007–2018`).
- **Tables & Joins:** `fact_loans f JOIN dim_date d`.
- **Population & Filters:** All `2,260,668` valid loans (origination volume only).
- **SQL Features:** `CTE`, `LAG()`, `NULLIF`, cumulative running funded USD (`SUM() OVER`).
- **Expected Output:** `12` annual rows (`2007`–`2018`).
- **Validation:** Total = `2,260,668` loans, `$34,004,208,600.00`.
- **Limitations:** `2007` is a partial year (`Jun–Dec 2007`), inflating `2008` YoY % growth.

### `Q13` — Comparable Vintage Performance (`sql/queries/q13_comparable_vintage_performance.sql`)
- **Objective:** Quarterly/annual dev-cohort vintage performance (`36m_dev: 2011–2014`, `60m_dev: 2011–2012`) alongside structural unresolved % for excluded recent vintages (without exposing holdout outcome rates).
- **Tables & Joins:** `fact_loans f JOIN dim_date d JOIN dim_term t JOIN dim_status s`.
- **Population & Filters:** Stratified by `term_months` and `cohort_split`; outcome rates shown **strictly for `dev` only**; `holdout` rows masked to structural counts & unresolved %.
- **SQL Features:** `CASE` masking, `FILTER`.
- **Expected Output:** Vintage table by `term_months × issue_year`.
- **Validation:** Exact count sum = `2,260,668`.
- **Limitations:** `2016–2018` (`36m`) and `2014–2018` (`60m`) heavily right-censored; holdout outcomes frozen until Phase 6.

### `Q14` — Loss Concentration / Pareto (`sql/queries/q14_loss_concentration_pareto.sql`)
- **Objective:** Cumulative signed `net_principal_loss_proxy` concentration across credit grades (`KPI-12`) and `sub_grade` (`A1–G5`).
- **Tables & Joins:** `fact_loans f JOIN dim_grade g JOIN dim_status s`.
- **Population & Filters:** Standard `'Charged Off'` (`268,559` loans, descriptive portfolio).
- **SQL Features:** `CTE`, subquery, `RANK()`, cumulative `SUM() OVER (ORDER BY net_loss DESC ROWS UNBOUNDED PRECEDING)`.
- **Expected Output:** Grade Pareto (`7` rows) + sub-grade Pareto (`35` rows) with cumulative %.
- **Validation:** Grade shares match `docs/kpi_benchmarks.json` (`A=3.8585%`..`G=2.6603%`, cumulative = **`100.0000%`**); sum = `$2,728,895,582.55`.
- **Limitations:** Inherits `KPI-08` signed proxy caveat; descriptive portfolio view (not holdout policy metric).

### `Q15` — Recovery Performance (`sql/queries/q15_recovery_performance.sql`)
- **Objective:** Gross & net recovery rates (`KPI-10`), collection fee drag, and the `3` approved recovery sensitivity scenarios by grade (`A–G`).
- **Tables & Joins:** `fact_loans f JOIN dim_grade g JOIN dim_status s`.
- **Population & Filters:** Standard `'Charged Off'` (`268,559` loans).
- **SQL Features:** `CTE`, signed vs. capped-at-zero interpretive check (`GREATEST(0, net_principal_loss_proxy)`), `SUM() OVER` share.
- **Expected Output:** Portfolio sensitivity table (`3` scenarios) + grade recovery breakdown.
- **Validation:** Exact match vs. `docs/kpi_benchmarks.json` (`gross=10.8285%`, `net=9.0242%`, `signed=$2,728,895,582.55`, `capped=$2,728,964,874.19`).
- **Limitations:** Recovery composition unverified; newer charge-offs have shorter recovery windows.

### `Q16` — Risk vs. Interest Rate (`sql/queries/q16_risk_vs_interest_rate.sql`)
- **Objective:** Compare funded-amount-weighted contractual `int_rate` (`KPI-11`) against dev-cohort charge-off & net loss rate proxies by grade & term.
- **Tables & Joins:** `fact_loans f JOIN dim_grade g JOIN dim_status s JOIN dim_term t`.
- **Population & Filters:** Mature **dev cohorts only**, stratified by `term_months`.
- **SQL Features:** `CTE`, weighted-average formula, `FILTER`.
- **Expected Output:** `grade`, `term_months`, `wavg_int_rate`, `co_rate_pct`, `net_loss_rate_pct`, `spread_proxy_pp`.
- **Validation:** Reconciles to dev totals; contractual `int_rate` never labeled as realized revenue/IRR.
- **Limitations:** Contractual spread ignores servicing costs, prepayments, taxes, and timing of cash flows.

### `Q17` — Outstanding Exposure by Segment (`sql/queries/q17_outstanding_exposure.sql`)
- **Objective:** Decompose `$9,510,384,856.44` snapshot `out_prncp` (`KPI-04`) by status, term, and grade.
- **Tables & Joins:** `fact_loans f JOIN dim_status s JOIN dim_term t JOIN dim_grade g`.
- **Population & Filters:** Unresolved active/delinquent loans (`out_prncp > 0`).
- **SQL Features:** `CASE` bucket grouping, `FILTER`, `SUM() OVER` share of total exposure.
- **Expected Output:** Exposure matrix summing exactly to `$9,510,384,856.44`.
- **Validation:** Exact `$0.00` match vs. `KPI-04` and `docs/portfolio_reconciliation.csv`.
- **Limitations:** Snapshot balance only (~Mar/Apr 2019 inferred) — **not** expected loss.

### `Q18` — Combined Risk Segmentation (`sql/queries/q18_combined_risk_segmentation.sql`)
- **Objective:** Multi-dimensional `grade × term × dti_band` risk matrix in dev cohorts with minimum-sample guardrail (`n >= 250`).
- **Tables & Joins:** `fact_loans f JOIN dim_grade g JOIN dim_term t JOIN dim_status s`.
- **Population & Filters:** Mature **dev cohorts only** (`36m_dev`, `60m_dev`).
- **SQL Features:** `CTE`, `DENSE_RANK()`, `FILTER`, `CASE` sample guardrail.
- **Expected Output:** Multi-dimensional matrix with `loans`, `funded_usd`, `co_rate_pct`, `net_loss_rate_pct`, `risk_rank`.
- **Validation:** Total unfiltered cell counts reconcile to `338,080` dev loans.
- **Limitations:** In-sample descriptive segmentation; requires Phase 6 chronological holdout validation.

### `Q19` — Historical Policy Simulation *(RESERVED FOR PHASE 6)*
- **Status:** **NOT executed in Phase 4.** Specification preserved for Phase 6 using **only** `analytics.vw_policy_origination_features` (`26` whitelist cols; `0` leakage) to compute `KPI-13`–`15`.

### `Q20` — Out-of-Time Policy Backtesting *(RESERVED FOR PHASE 6)*
- **Status:** **NOT executed in Phase 4.** Specification preserved for Phase 6 using frozen holdout tracks (`36m: 2015`, `60m: 2013`) and September maturity-buffer sensitivity flags. **Holdout performance remains strictly frozen until Phase 6.**

---

## 3. Execution & Validation Protocol (Phase 4 Tasks 2+)

1. Author `sql/queries/q01_*.sql`–`q18_*.sql` in clean, modular, commented SQL files.
2. Execute via a reproducible Python runner (`src/run_sql_analyses.py`) exporting **aggregate-only** CSV/JSON results under `docs/sql_results/` (zero borrower IDs, zero holdout outcome rates).
3. Run `EXPLAIN (ANALYZE, BUFFERS)` on `Q01`, `Q02`, `Q10`, `Q11`, `Q14`, `Q17`, and `Q18` and record timings.
4. Cross-validate SQL outputs against `docs/kpi_benchmarks.json` (`$0.00` USD tolerance, `±0.0001 pct pts` ratio tolerance) via automated `pytest` tests.
