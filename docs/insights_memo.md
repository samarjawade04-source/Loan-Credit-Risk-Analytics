# Lending portfolio risk and policy trade-offs

**Executive memo · LendingClub historical issued loans · USD**

Keep the grades A–E and origination DTI below 30% rule in research. Use the portfolio results to prioritize loss reviews and build term-specific monitoring. The frozen rule identified groups with lower observed charge-off shares within both holdout years, but 36-month performance deteriorated relative to development and the 60-month maturity sensitivity missed both retention floors.

## Portfolio findings

- **$34.00B funded across 2,260,668 loans issued from June 2007 through December 2018.** Outstanding principal was **$9.51B** at the inferred March/April 2019 snapshot. Standard Charged Off accounted for **11.88%** of all issued loans. Default was a separate status with **40 loans (0.001769%)**. Issuance reached **$7.94B in 2018**, up **20.52%** from 2017. Most 2018 loans were unresolved at the snapshot, which limits vintage comparisons. [KPI benchmarks](kpi_benchmarks.csv) · [Issuance by year](sql_results/q12_yoy_origination_growth.csv)
- **Grades C–E accounted for 70.55% of the $2.73B signed estimated net principal loss proxy.** The denominator is the total signed proxy on 268,559 standard charge-offs. Removing net recovery credit raises it to **$3.00B**. Use this sensitivity when interpreting historical loss estimates. [Loss Pareto](sql_results/q14_loss_concentration_pareto.csv) · [Recovery sensitivity](sql_results/q15_recovery_scenarios.csv)
- **Grade differentiated risk within each development term.** It had the largest tested categorical association with charge-off (Cramér’s V **0.172** at 36 months and **0.159** at 60 months). Grade F’s observed charge-off share exceeded grade A’s by **22.83 pp** and **27.11 pp**, respectively. The multiplicity-adjusted intervals were **+20.93 to +24.80 pp** and **+22.37 to +30.86 pp**. Grade incorporates prior underwriting judgments, which limits causal interpretation. [Association tests](phase5_results/development_associations.csv) · [Grade contrasts](phase5_results/development_grade_contrasts.csv)

## Frozen policy evaluation

The retain-all baseline includes all eligible mature, non-legacy Fully Paid or Charged Off loans in each window. The rule retains grades A–E with origination debt-to-income ratio (DTI) at least 0% and below 30%. Funded retention divides retained funded principal by eligible funded principal. Charge-off shares use the relevant eligible or retained loan count.

| Term and cohort | Eligible → retained loans | Funded retention | Charge-off share, baseline → retained |
| --- | ---: | ---: | ---: |
| 36 months · development 2011–2014 | 320,563 → 299,379 | 93.89% | 13.13% → 12.66% |
| 36 months · holdout 2015 | 283,026 → 251,519 | 90.28% | 14.89% → 14.01% |
| 60 months · development 2011–2012 | 17,517 → 14,751 | 81.07% | 25.91% → 24.28% |
| 60 months · holdout 2013 | 34,382 → 27,928 | 81.13% | 25.15% → 23.15% |

[Development scenarios](phase6_results/q19_development_policies.csv) · [Chronological holdout](phase6_results/q20_holdout_policies.csv)

<!-- pagebreak -->

## Holdout downside and opportunity cost

- The **36-month retained charge-off share rose by 1.36 pp** from development to full-year holdout (pointwise 95% interval **+1.18 to +1.54 pp**). The retained signed loss proxy rose from **6.20% to 7.12% of retained funding**. The January–September 60-month holdout retained **17,922 of 22,503 eligible loans**. Both loan and funded retention rounded to **79.64%**, below the **80%** floors used in development. The September window overlaps the full holdout. [Holdout comparison](phase6_results/q20_development_holdout_comparison.csv) · [Maturity sensitivity](phase6_results/q20_holdout_policies.csv)

| Full holdout | Fully Paid loans excluded | Their funded principal (USD) | Signed loss proxy associated with exclusions (USD) |
| --- | ---: | ---: | ---: |
| 36 months | 24,625 (10.22%) | $277,337,450.00 | $41,001,210.97 (14.96%) |
| 60 months | 4,273 (16.60%) | $88,340,025.00 | $29,648,070.04 (27.01%) |

The Fully Paid percentage uses all eligible Fully Paid loans in the same term and window. The loss proxy percentage uses total baseline signed loss proxy in that term and window. Excluded funding is historical volume. Excluded loss proxy is a historical accounting estimate. [Policy evaluation](internal/phase6_signoff.md)

## Recommended actions, in priority order

1. **Require fresh validation before changing eligibility.** *Credit Risk · High impact · Medium feasibility · High decision risk.* Use the adverse 36-month drift and 60-month sensitivity to define a term-specific research gate. Obtain recent application, decision and dated outcome data, set tolerance and retention criteria in advance, and validate on a fresh chronological sample. This delays deployment and uses analyst capacity. The issued-loan holdout cannot validate applicant approvals, causal effects or future savings.
2. **Start loss reviews with grades C–E and use grade × DTI to assess risk intensity.** *Portfolio Risk · High impact · High feasibility · Moderate risk.* Review funded volume and signed loss rates together. For example, grade F with DTI of 20%–29.9% had the highest ranked loss rate in both development terms, with 882 and 545 eligible loans, respectively. Moving review time to these segments can deprioritize smaller exposures. Keep cells below 250 loans descriptive. The results cannot justify automatic exclusions. [Combined segment query](../sql/queries/q18_combined_risk_segmentation.sql)
3. **Add maturity and recovery controls to portfolio reviews.** *Portfolio Reporting and Servicing · Medium impact · High feasibility · Low decision risk.* Report recent vintages as exposure with unresolved share, compare outcomes by term for mature vintages, and show the signed proxy beside its no-recovery sensitivity. This adds a recurring reconciliation step and slows outcome reporting for newer vintages. Recovery timing and composition remain uncertain until dated cash flows and recovery categories are available.

## Interpretation limits

One historical U.S. lender and issued loans only. The observation date is inferred. Right-censoring and recovery lag remain even with mature-cohort filters. The analysis is a retrospective chronological evaluation using snapshot outcomes. Event dates and cash flows are insufficient for fixed-horizon default probabilities, realized ROI or audited losses. Statistical intervals assume independent loans. [Definitions and limits](limitations.md) · [Power BI validation](internal/phase7_signoff.md)
