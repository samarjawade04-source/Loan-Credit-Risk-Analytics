# Phase 6 sign-off — Historical simulation and chronological holdout

**Decision — PASS.** Q19 and Q20 ran as retrospective evaluations of historical issued loans. Both engines agreed on every eligible count and on signed USD amounts to the cent. The frozen rule is an analytical scenario for later reporting.

## Design and freeze

The retain-all baseline accepts every eligible historical loan into the analysis. Eligible loans belong to the approved term-specific window, are mature, are non-legacy and are resolved as standard Fully Paid or Charged Off. The 36-month development window is 2011–2014 with a 2015 holdout. The 60-month development window is 2011–2012 with a 2013 holdout. The September sensitivity limits each holdout year to January–September and reapplies the same eligibility criteria.

The development grid compared grade caps C, D, E and F, DTI below 20% and 30%, and two grade-plus-DTI combinations. These cutoffs use the lender's ordinal grades and existing DTI band edges. Phase 5 identified grade as the strongest categorical association and showed that volume and sample size matter. The selection maximized the smaller of the two development reductions in signed net loss proxy rate, with at least 80% of eligible loans and 80% of eligible funded principal retained in **each** development term. Ties use fewer conditions, then greater minimum funded retention, then policy ID. The 80% floors are research constraints. [Design and metrics](../phase6_policy_design.json)

**Frozen rule — grades A–E and origination DTI at least 0% and below 30%.** Missing or negative DTI and DTI of 30% or higher fail the condition. Grade and DTI are the only rule inputs. Term and issue date define cohorts. The rule cannot use outcome, payment or recovery variables. Within each engine, the decision comes from the approved origination-only inputs and the outcomes are used for evaluation.

Development reconciliation ended at **2026-12-22 15:24:35.773794 UTC**. The rule, whitelist, cohorts, methods, scripts and development evidence were bound at **15:24:57.330081 UTC**. Q20 verified the lock at **15:25:12.059339 UTC** and evaluated only retain-all and the selected rule. The first freeze and holdout reconciliation records are preserved on replay.

SHA-256  
`3e98f1a3e8b01a301f1508d95a38216efbb014933907b3fad68a11401be10e88`

[Freeze record](../phase6_results/policy_freeze.json) · [Q19 receipt](../phase6_results/q19_reconciliation.json) · [Q20 receipt](../phase6_results/q20_reconciliation.json)

## Q19 and Q20 results

Funded retention uses eligible funded USD for the same term and window. Charge-off shares use baseline or retained loan counts as applicable. The signed loss rate uses the same population's funded principal as denominator. The change columns compare the retained group to retain-all within the same window.

| Population | Eligible → retained loans | Retained funded (USD) | Funded retention | Baseline → retained charge-offs | Baseline → retained charge-off share | Baseline → retained signed loss rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 36m development | 320,563 → 299,379 | $3,716,577,025.00 | 93.89% | 42,095 → 37,892 | 13.13% → 12.66% | 6.48% → 6.20% |
| 60m development | 17,517 → 14,751 | $271,666,675.00 | 81.07% | 4,539 → 3,582 | 25.91% → 24.28% | 16.85% → 15.53% |
| 36m full holdout | 283,026 → 251,519 | $3,271,990,800.00 | 90.28% | 42,132 → 35,250 | 14.89% → 14.01% | 7.56% → 7.12% |
| 60m full holdout | 34,382 → 27,928 | $576,421,750.00 | 81.13% | 8,646 → 6,465 | 25.15% → 23.15% | 15.45% → 13.90% |
| 36m September holdout | 194,357 → 172,688 | $2,251,359,250.00 | 90.17% | 28,994 → 24,276 | 14.92% → 14.06% | 7.53% → 7.08% |
| 60m September holdout | 22,503 → 17,922 | $380,032,725.00 | 79.64% | 5,672 → 4,100 | 25.21% → 22.88% | 15.43% → 13.63% |

KPI-13 is retained count and funding in the table above. KPI-14 is excluded signed estimated net principal loss. KPI-15 is excluded Fully Paid count and funding. The table below reports the historical funding and loss trade-off using the same eligible populations.

| Population | Excluded loans | Excluded funding (USD) | Excluded charge-offs | Excluded signed loss proxy (USD) | Excluded Fully Paid loans / funding (USD) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 36m development | 21,184 | $241,755,875.00 | 4,203 | $25,833,283.14 | 16,981 / $193,655,600.00 |
| 60m development | 2,766 | $63,437,300.00 | 957 | $14,298,198.54 | 1,809 / $41,364,950.00 |
| 36m full holdout | 31,507 | $352,310,000.00 | 6,882 | $41,001,210.97 | 24,625 / $277,337,450.00 |
| 60m full holdout | 6,454 | $134,095,675.00 | 2,181 | $29,648,070.04 | 4,273 / $88,340,025.00 |
| 36m September holdout | 21,669 | $245,489,375.00 | 4,718 | $28,587,940.74 | 16,951 / $193,268,300.00 |
| 60m September holdout | 4,581 | $97,171,300.00 | 1,572 | $21,821,803.07 | 3,009 / $63,624,675.00 |

The full holdouts excluded **14.96% and 27.01%** of their baseline signed loss proxies and **10.22% and 16.60%** of baseline Fully Paid loans for 36 and 60 months, respectively. Q19 also illustrates why a single-term choice would differ. The grade C cap retained 84.06% of funded volume at 36 months and 39.86% at 60 months, so it failed the shared floor despite reductions in signed loss rates. Raising the development floors to 85% or 90% selects grades A–F with DTI below 30%, which was evaluated only in development. [Q19 candidates](../phase6_results/q19_development_policies.csv) · [Floor sensitivity](../phase6_results/q19_retention_sensitivity.csv)

## Stability and sensitivity

| Full holdout versus development, frozen rule | 36 months | 60 months |
| --- | ---: | ---: |
| Charge-off share change, percentage points | +1.3580 pp | −1.1343 pp |
| Charge-off share relative change | +10.73% | −4.67% |
| Pointwise 95% Newcombe interval for the charge-off share change | +1.1775 to +1.5386 pp | −1.9882 to −0.2870 pp |
| Signed loss rate change, percentage points | +0.9166 pp | −1.6291 pp |
| Signed loss rate relative change | +14.77% | −10.49% |
| Loan retention change, percentage points | −4.5238 pp | −2.9811 pp |
| Funded retention change, percentage points | −3.6133 pp | +0.0577 pp |

The rule reduced charge-off share within each full holdout by **0.8714 pp** and **1.9981 pp**, respectively, yet the retained 36-month population deteriorated on both charge-off share and signed loss rate from development to holdout. The 60-month full holdout retained **81.23%** of eligible loans. Its September sensitivity retained **79.64%** of loans and **79.64%** of funded principal, below both development selection floors. The September comparisons still favored the retained group on observed charge-off share by **0.8602 pp** at 36 months and **2.3286 pp** at 60 months. The overlapping full and September windows are sensitivity views. They are not independent evaluations.

Recovery treatment is separate from the locked thresholds. On full-holdout exclusions, zero recovery credit raises the gross proxy to **$46,014,219.98** (36m) and **$33,714,289.20** (60m). Capping negative net values gives **$41,001,210.97** and **$29,656,121.60**, respectively. The primary result retains the signs. [Detailed baseline, Wilson intervals and USD sensitivities](../phase6_results/q20_holdout_policies.csv) · [Absolute and relative differences](../phase6_results/q20_development_holdout_comparison.csv)

## Verification and limitations

- Q19 reconciled **36** aggregate rows from PostgreSQL and Parquet and matched the approved Phase 4 baseline counts, funded totals and signed loss proxy. Q20 reconciled **16** aggregate rows with zero count differences and **$0.00** financial difference. PostgreSQL transactions were read-only. The source Parquet, raw file and quarantine fingerprints match their approved records.
- Preflight verified the 26 approved live view features, predictor parity with their origination sources, distinct loan grain, term/date separation, structural counts and September flags. The locked evaluation tests independently recompute holdout counts and exact USD totals using calendar dates. A tampered freeze is rejected before either outcome reader runs.
- **34 tests passed in 22.42 seconds** across policy evaluation, Phase 5, Phase 4 SQL, KPI and production cleaning validation. A fresh Python 3.13.7 kernel executed the notebook in 3.09 seconds with zero errors, three inspected charts and a 219 MiB peak working set. Six CSVs contain aggregate results only. [Notebook execution record](../phase6_results/notebook_execution.json)
- The single historical lender, issued-loans-only selection, inferred March/April 2019 snapshot, right-censoring and recovery lag limit interpretation. The sample cannot show what would have occurred for rejected applicants or when outcomes became available at each historical decision date. Wilson and Newcombe intervals are nominal under independent-loan assumptions. They do not estimate the uncertainty of potential financial effects, and the overlapping retain-all versus retained comparisons are descriptive. Loss proxies retain exact signed cents under the approved precision policy. Recovery composition and historical redistribution terms remain unverified.

[Executed policy notebook](../../notebooks/04_policy_backtesting.ipynb) · [Aggregate results and Power BI-ready CSVs](../phase6_results) · [Reproduction commands](../../README.md#replay-the-signed-off-evaluation-and-dashboard)
