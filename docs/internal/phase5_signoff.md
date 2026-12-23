# Phase 5 sign-off — Exploratory and statistical analysis

**Decision — PASS.** The Phase 5 criteria in the master blueprint (pp. 5 and 7) are met. The work uses the approved 2,260,668-loan Parquet from cleaning run 20261222T133151Z_97aedc5e and the reconciled Phase 4 SQL exports. The statistical analysis uses only mature, resolved, non-legacy development loans.

## Portfolio findings

| Finding | Interpretation and denominator |
| --- | --- |
| **$34,004,208,600.00 funded** and **$9,510,384,856.44 outstanding** | Funded principal sums all issued loans. Outstanding principal is the balance in the inferred March/April 2019 snapshot. Fully Paid represented 47.63% of issued loans, Current 38.85%, and Charged Off 11.88%. The separate Default status represented 40 loans (0.001769%). |
| **$12,875.00 median funded principal** and **$65,000.00 median reported annual income** | Median DTI was 17.84%. Each median uses the nearest observed rank among nonmissing values for that field. Reported income had 4 nulls, 1,667 zeros and 583 values above $1 million. DTI had 1,711 nulls, two negatives and 2,561 values above 100%, including 135 values equal to the 999 sentinel. |
| **146,907 loans missing employment length** | Missing employment length was 6.50% overall, 3.61% in 2012 and 8.48% in 2018. The year-specific denominator is all issued loans that year. The shift limits direct comparisons by employment category across periods. |
| **$7,936,263,150.00 funded in 2018**, up **20.52%** from 2017 | Q11 and Q12 reconcile to 139 months and 12 annual groups. The 2007 annual result covers June–December. By the inferred snapshot, 88.03% of 2018 36-month loans and 90.01% of 2018 60-month loans remained unresolved. Issuance growth and recent-cohort maturity are separate questions. |
| **Grades C, D and E accounted for 70.55% of signed loss proxy** | Denominator is the $2,728,895,582.55 estimated net principal loss proxy on 268,559 standard charge-offs. The gross recovery rate was 10.8285% and the net rate 9.0242%, both divided by the gross principal loss proxy. Collection fees were $54,121,697.95. Crediting no recoveries raises the proxy to $2,999,584,427.15. The capped-at-zero sensitivity raises it by $69,291.64 and leaves the signed baseline intact. |

## Development findings

| Term and issue years | Eligible loans | Charge-offs | Rate and pointwise 95% Wilson interval | Grade F minus A and 97.5% interval |
| --- | ---: | ---: | --- | --- |
| 36 months, 2011–2014 | 320,563 | 42,095 | 13.13% (13.02%–13.25%) | +22.83 pp (+20.93 to +24.80 pp) |
| 60 months, 2011–2012 | 17,517 | 4,539 | 25.91% (25.27%–26.57%) | +27.11 pp (+22.37 to +30.86 pp) |

The term rates use different origination windows and underwriting mixes. Within 36 months, development vintage rates ranged from 10.63% in 2011 to 13.73% in 2014, with 12.33% in 2013. F is the weakest credit grade meeting the 250-loan floor in both terms. The 36-month grade G result has 228 loans and stays descriptive. The A/F contrast uses Newcombe Wilson-score intervals and a Bonferroni adjustment across the two term contrasts.

- **Grade was the strongest tested categorical association** in both terms (Cramér’s V 0.172 and 0.159). Contractual rate had the largest absolute numeric rank-biserial effect (+0.294 and +0.218). Charged Off versus Fully Paid median contractual rates were 14.30% versus 12.39% for 36 months and 18.55% versus 16.40% for 60 months. Grade and pricing reflect lender underwriting and overlap with other features.
- **Funded amount illustrates the difference between significance and separation.** Both term comparisons passed the Holm-adjusted threshold, yet rank-biserial effects were −0.038 and +0.034. Both outcome groups had a $10,000.00 median funded amount in the 36-month cohort.
- **Grade F with DTI 20%–29.9% ranked first among eligible Q18 cells in both terms.** The signed loss proxy rate was 21.72% against $8,496,875.00 funded across 882 loans at 36 months, and 23.14% against $12,914,425.00 across 545 loans at 60 months. The rate denominator is funded principal inside each cell. All 56 descriptive cells are shown, with the 17 below 250 loans omitted from ranking.

## Statistical controls and verification

- Pearson chi-square uses mutually exclusive feature levels and both outcome classes. The minimum category count is 250 except for purpose (500) and state (200). The smallest expected cell was 62.24. The export records omitted levels, retained loan counts, expected-cell minima and effects. For example, the 60-month state test retained 15,831 of 17,517 loans.
- Two-sided Mann–Whitney U uses the asymptotic tie correction and continuity correction. The minimum observed count is 250 in each outcome, and actual counts and observed distribution quantiles are exported. Rank-biserial estimates signed separation. Holm applies to the joint family of 26 executed tests. Twenty-four rejected at adjusted 5%. The 60-month state and employment-length tests did not reject (both adjusted p ≈ 0.361).
- The notebook runner checked the Parquet fingerprint before analysis. Counts, funded USD, flags, term and grade outcomes, and development vintages reconciled to approved Phase 2 and Phase 4 results. The independent tests also reconstruct grade association from SQL counts and contractual-rate rank effects from Parquet frequencies. Money remains Decimal or integer cents through reconciliation and export. Chart scales are presentation values.
- The portfolio and statistics notebooks ran in separate fresh Python 3.13.7 kernels in 6.47 and 5.48 seconds. Their peak working sets were 464 and 299 MiB, respectively. The completed run produced six aggregate CSVs and eight inspected PNGs with zero notebook errors. The final run used Windows host loopback after the restricted sandbox reset the kernel connection during shutdown. [Execution record](../phase5_results/notebook_execution.json) · [Aggregate exports and charts](../phase5_results) · [Reproduction](../../README.md#replay-the-signed-off-evaluation-and-dashboard)
- The final file-only regression suite returned **28 passed in 22.46 seconds** across the Phase 5, Phase 4 SQL, KPI and production cleaning validation modules. All four raw and processed files matched the previously approved hashes. The six aggregate CSVs have individual Git exceptions. Credentials, raw and processed data, and unapproved CSVs remain ignored.

## Remaining limitations and Phase 6 readiness

The issued-loans-only sample covers one historical lender. The inferred observation date, right-censoring, changing origination mix, and recovery lag limit comparisons. The source lacks dated charge-off and cash-flow histories, so fixed-horizon default probabilities and realized yields are unsupported. The estimated loss proxy retains signed values and uncertainty about recovery composition. The original data-dictionary and redistribution restrictions continue to apply.

The associations are marginal and assume independent loans for nominal p-values and intervals. Repeated borrowers cannot be linked reliably and time, underwriting, and economic conditions may create dependence or confounding. Effect sizes, confidence intervals and funded dollars guide where to investigate, without establishing causal effects or policy performance.

Phase 6 is ready to start when authorized. The original chronological holdouts, September sensitivity and origination-feature rules carry forward. Phase 5 produced no holdout outcome rates or policy simulations.
