# Phase 8 sign-off — Executive memo

**PASS.** The two-page executive memo meets the master blueprint's Phase 8 criteria on page 6. It presents the lending decision, portfolio context, verified findings, the frozen policy and chronological holdout, and three prioritized actions. Each action states its evidence, business implication, trade-off and limitation. [PDF](../insights_memo.pdf) · [Markdown](../insights_memo.md)

## Phase 7 prerequisite

- Matched the standalone PBIX's SHA-256 to the signed-off export. Verified package integrity, the embedded data model, four page definitions, English-US report locale and the absence of an external Connections part. The embedded DAX query matches the workspace query after decoding Desktop's UTF-16 serialization. All four linked PNGs passed decoding and measured 2,388 × 1,492.
- Reviewed the recorded Desktop refresh and reopen, the native result of 143 out of 143 DAX checks, and the observed navigation, slicers, cross-filtering and holdout isolation. The PBIX checksum binds that evidence to the delivered artifact. Phase 8 reused the recorded runtime test and independently checked the local artifacts, including `powerbi/runtime_benchmarks.dax`. [Phase 7 sign-off](phase7_signoff.md)

## Evidence verified

| Memo coverage | Verification source |
| --- | --- |
| Issued count, funded and outstanding principal, charge-off and Default status, issuance period and annual growth | Approved KPI benchmarks and Q01, Q11, Q12. Independently recomputed the status shares and year-over-year growth. Confirmed that unresolved loans account for most 2018 originations in both terms using Q13. |
| Grades C–E loss concentration and recovery sensitivity | Q14 grade sums reconciled to the exact Q01 signed proxy and standard charge-off count. Independently recomputed the concentration and matched the Q15 no-recovery scenario to the gross proxy. |
| Grade association, adjusted intervals and combined risk segment | Phase 5 effect sizes and adjusted grade contrasts. Checked the ordering of the categorical effects in each term and verified Q18 ranking, sample sizes and the descriptive-only threshold. |
| Term-specific policy results, excluded Fully Paid loans, signed loss proxy and adverse holdout outcomes | Verified the policy freeze digest, windows and development selection floors. Used Q19 and Q20 for exact counts, rates and USD. Independently recalculated charge-off, funded retention and exclusion shares from their denominators. Checked the 36-month drift and interval and the 60-month through-September sensitivity. |

The quantitative audit passed **58 source-to-memo checks in both formats**. Every numerical token matched between the Markdown and extracted PDF body, and all 14 evidence links resolve from `docs/`. Both rendered PDF pages were reviewed at 150% scale for legibility, table alignment, page breaks and clipped content. Financial checks used Decimal arithmetic and preserved exact signed cents before display rounding.

## Decision and limitations

The memo recommends keeping the frozen rule in research, reviewing the largest sources of historical signed loss, and adding maturity and recovery controls. The 36-month holdout deterioration and the 60-month September retention shortfall are material to that recommendation. The proposed actions remain subject to fresh data and validation. The historical sample covers issued loans from one lender and retains the inferred observation date, residual censoring and recovery-lag limitations. The report makes no causal, approval-rate, guaranteed-savings, fixed-horizon default, realized ROI or audited-loss claim.

No new outcome analyses or production changes were needed. Phase 9 has not started.
