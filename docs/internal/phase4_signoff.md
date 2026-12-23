# Phase 4 sign-off — PostgreSQL analyses

**Task 3 decision — PASS for the approved Phase 4 scope, submitted for approval.**

PostgreSQL 19.0 holds 2,260,668 fact loans from warehouse load `bbabdf8f-2e94-4cfe-b3b6-d635287dcfc7`, bound to cleaning run `20261222T133151Z_97aedc5e`. All 18 canonical analyses and four supporting queries ran against one repeatable-read, read-only snapshot. The runner recorded 20.354 seconds across the canonical SELECTs and 2.965 seconds across the supporting SELECTs, excluding EXPLAIN and export time. The aggregate exports contain no borrower identifiers. The two raw inputs and both processed Parquet files still match the signed-off hashes. [Task 3 execution summary](../sql_execution_summary.json) · [Task 2 execution record](phase4_task2_execution_summary.json)

## Q07 performance and equivalence

The original correlated aggregate ran 95 times, once per state and term row. The revised query aggregates state and term once, then computes each term baseline from the state charge-off counts and loan counts. The geography foreign key ensures every fact row maps to one state. The baseline is weighted by loans. State and term rates retain numeric precision through subtraction, with the percentage-point delta rounded once at the end.

| Same-session EXPLAIN (ANALYZE, BUFFERS) | Task 2 query | Task 3 query |
| --- | ---: | ---: |
| Execution time | 84.415 s | 1.031 s |
| Planning time | 14.984 ms | 1.545 ms |
| Shared blocks read | 7,323,825 | 76,307 |
| Temporary blocks read / written | 2,622 / 2,627 | 0 / 0 |
| Correlated aggregate loops | 95 | 0 |

The optimized plan was **81.8× faster** in this run and met the two-second target. The full runner measured 0.957 seconds for Q07 including result retrieval. All 95 ordered rows and all eight columns matched the frozen Task 2 CSV exactly. An independent Parquet check also matched the output on all 338,080 eligible development loans, including the term baselines, deltas and flags. The detailed comparison fixture remains local at `tests/fixtures/q07_task2_baseline.csv`. [Full before-and-after plans](phase4_q07_benchmark.json) · [Frozen SQL](../../sql/benchmarks/q07_task2_baseline.sql)

## Audit against the approved analysis plan

For segmented development outcomes, the standard denominator is eligible resolved, non-legacy development loans in the same term and segment. The charge-off rate divides standard charge-offs by that count. The net loss proxy rate divides signed estimated net principal loss by funded principal in the same denominator population. Q10 and Q18 apply the stated sample rules to rankings. Where percentages use a different denominator, the table identifies it. [Approved analysis plan](phase4_sql_analysis_plan.md)

| Analysis | Export rows | Scope, denominator and reconciliation |
| --- | ---: | --- |
| Q01 — Portfolio KPIs | 1 + 9 | Issued portfolio of 2,260,668 loans. Snapshot shares use all issued loans. Contractual pricing uses funded-dollar weighting. Standard charge-offs supply the loss proxies. Exact benchmark matches and an independent Parquet check cover the nine raw status counts and USD totals. |
| Q02 — Grade risk | 67 | Observed sub-grades with their parent grade, within term. Development loan counts, funded USD and charge-off counts reconcile to Q06. Contractual pricing is funded-dollar weighted. |
| Q03 — Income bands | 12 | Observed development income bands within term. Counts and funded USD reconcile to Q06. The greater-than-$1 million flag retains the outliers. An unobserved band contributes no rows. |
| Q04 — DTI bands and flags | 8 + 2 | Observed development DTI bands within term. The separate table covers missing, negative, exactly 100, above 100, and the 999 sentinel. The last two flags overlap. All counts are zero in this development population, confirmed independently from Parquet. Portfolio-wide anomaly counts remain documented in Phase 2. |
| Q05 — Loan purpose | 26 | Term-specific development counts reconcile to Q06. Volume share uses total development funded USD for that term. Cells below 500 loans carry a low-volume flag. |
| Q06 — Term risk | 2 | Portfolio mix uses all issued loans. Outcome rates use 320,563 resolved non-legacy 36-month development loans and 17,517 60-month development loans. Both charge-off and signed loss proxy rates match the Python benchmarks exactly. |
| Q07 — Regional risk | 95 | Development state-by-term results use a term-wide charge-off baseline and flag cells under 200. Exact ordered Task 2 equivalence and independent Parquet reconciliation passed. |
| Q08 — Employment length | 24 | Development buckets within term, including explicit unknown/missing employment length. Counts, funded USD and charge-off rates reconcile. |
| Q09 — Loan-to-income | 10 | Development buckets within term. Average LTI uses the existing precomputed non-null ratio for eligible incomes. Monetary sums and risk-rate numerators use exact numeric values. Counts and funded USD reconcile to Q06. |
| Q10 — High-risk ranking | 46 | Grade-by-purpose development cells within term, restricted to at least 500 loans. Sorting and dense ranks by signed loss proxy rate were checked. Grade and purpose break ties in the display rank. |
| Q11 — Monthly originations | 139 | June 2007 through December 2018. Counts sum to 2,260,668 and funded USD sums to $34,004,208,600.00. MoM uses prior-month funded USD. The rolling average uses up to three observed months. |
| Q12 — Annual originations | 12 | Annual counts and funded USD reconcile to Q11. YoY uses prior-year funded USD. The cumulative sum matches $34,004,208,600.00. The 2007 base contains June–December only and is flagged. |
| Q13 — Comparable vintages | 21 | Structural counts reconcile to the full portfolio. Charge-off and signed loss proxy inputs are filtered to development before aggregation. Six development vintage rows match Parquet. Every non-development outcome rate is null. Holdout structural counts and unresolved share follow the approved plan. |
| Q14 — Loss Pareto | 7 + 35 | Grade and sub-grade use the same 268,559 standard charge-offs and the full signed USD loss proxy denominator. Each export ends at 100.0000% cumulative share and totals $2,728,895,582.55. Grade shares match the benchmark. Sub-grade amounts, order and cumulative shares match Parquet. |
| Q15 — Recovery | 7 + 3 | Standard charge-offs only. Gross and net recovery rates use the gross loss proxy as the denominator. Fee drag uses gross recoveries. The standalone three-scenario table matches both Parquet and the Phase 2 benchmarks at exact cents. |
| Q16 — Risk and interest rate | 14 | Grade-by-term development counts and funded USD reconcile to Q06. Contractual pricing is funded-dollar weighted. The spread is contractual pricing less the signed net loss proxy rate in percentage points. |
| Q17 — Outstanding exposure | 52 | Breakdown by status bucket, term and grade per the Phase 4 plan. The denominator is total positive snapshot principal outstanding. Each share reconciles to its denominator and the total matches $9,510,384,856.44. |
| Q18 — Combined risk segmentation | 56 | Grade-by-term-by-DTI development matrix. All cells remain visible. The 39 cells with at least 250 loans receive a term-specific dense rank. The 17 smaller cells have null ranks and cannot affect eligible ranks. All cells, their metrics and eligible ranks reconcile to Parquet on 338,080 loans. |

The implemented SQL covers star-schema joins, CTEs, derived subqueries, `CASE`, conditional `FILTER` aggregation, `SUM` and `AVG` windows, `RANK`, `DENSE_RANK`, `LAG`, and Pareto cumulative totals. Q05 demonstrates a derived subquery after the Q07 rewrite. The runner records `EXPLAIN (ANALYZE, BUFFERS)` for Q01, Q02, Q07, Q10, Q11, Q14, Q17 and Q18. The Q07 benchmark command reproduces full plans. [Reproduction commands](../../README.md#local-data-and-warehouse)

## Reconciliation, privacy and sign-off gate

The final applicable suite returned **63 passed, 0 failed, 0 skipped, 1 deselected in 89.78 seconds**. It covered all 47 cleaning and KPI tests, 11 SQL tests, and five live warehouse tests. The warehouse tests used read-only sessions. The one legacy test that attempts an INSERT into the production term dimension was deselected. A separate read-only preflight verified the reload guard, and a session-local clone of the term table rejected the invalid row with the expected CHECK violation and rolled it back.

```powershell
$env:PGOPTIONS = '-c default_transaction_read_only=on -c statement_timeout=120000 -c lock_timeout=5000'
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider -q -k 'not test_rerun_protection_and_rollback_safety'
Remove-Item Env:PGOPTIONS
```

| Q15 sensitivity scenario | Estimated loss proxy (USD) | Change from signed baseline (USD) |
| --- | ---: | ---: |
| Net recovery credit, signed baseline | $2,728,895,582.55 | $0.00 |
| Zero recovery credit, gross proxy | $2,999,584,427.15 | $270,688,844.60 |
| Capped-at-zero interpretive check | $2,728,964,874.19 | $69,291.64 |

The signed baseline preserves 85 values below -$0.01 and 86 values below $0.00. The earlier Phase 1 count of 86 below -$0.01 came from a binary floating-point boundary artifact. The approved cent-level rounding policy accounts for the documented $11.66 source-to-cleaned standard charge-off fee difference. CSV money columns retain exact two-decimal numeric USD values. This report applies U.S. dollar presentation formatting. [Financial precision policy](../financial_precision_policy.md) · [Presentation standards](../presentation_standards.md)

The narrow Git exceptions cover the named aggregate reports, schema/profile fixtures, and the frozen Q07 test fixture. Credential files, raw inputs, processed borrower-level artifacts, historical cohort CSV with outcome counts, and unapproved CSVs remain ignored. No Git commit or remote operation was performed.

The issued-loans-only sample covers one historical U.S. lender. The inferred March/April 2019 snapshot, right-censoring and uneven recovery windows limit time comparisons. There are no explicit default or charge-off dates, monthly payment tapes, or verified point-in-time outcome histories. The signed amounts are estimates subject to uncertainty in recovery composition. Contractual rates describe origination pricing, and outstanding principal describes snapshot exposure. The dictionary leaves 69 newer source columns undocumented. The original LendingClub redistribution terms remain unverified, so borrower-level data stays local. [Methodological limitations](../limitations.md)

Q19–Q20, policy simulation and chronological holdout outcome rates remain reserved for Phase 6 with the original term-separated cohorts and September-buffer sensitivity. Development ranks are for prioritizing further analysis. Excel/Power BI validation and later-phase work remain pending. Phase 4 is submitted for approval before proceeding.
