# Advanced Edition Phase 2 sign-off

**PASS for retrospective research.** The pipeline completed from the pinned production Parquet, with read-only PostgreSQL reconciliation and a frozen evaluation protocol. Previous project outputs, Phase 1 improvements and local-only publication boundaries remain in place.

## Evidence

- Verified **157,993** training loans and **162,570** validation loans, totaling **320,563** eligible 36-month development loans. The corresponding charge-offs were **19,780** and **22,315**. Verified **283,026** distinct eligible loans and **42,132** charge-offs in 2015 against both Q20 and the warehouse. It is a previously examined evaluation period.
- Froze the model files, protocol, selected calibrators, thresholds and package versions before loading the 2015 data. Verified freeze SHA-256 `2e46b23539fe88dec3267bef7f5a8b39b93ad947b2fef4804df8e454774936f6`. The local development and evaluation receipts record the stage timestamps.
- Selected Logistic Regression on October–December 2014 under the predeclared complexity hurdle. Its 2015 ROC-AUC was **0.6787**, AP **0.2545**, and Brier **0.12075**. LightGBM reached **0.6822**, **0.2582**, and **0.12037** respectively. Grade-only AP was **0.2306** and constant-prevalence AP **0.1489**. Model selection remained frozen.
- Logistic's frozen cutoff recalled **31.49%** of observed charge-offs and retained **83.54%** of historical eligible issued loans and **85.60%** of their funded USD. Its mean probability was **13.15%**, below the **14.89%** observed share. The report provides confusion counts, sensitivity and diagnostic segment results.
- Verified TreeSHAP additivity and suppressed small dependence bins. Prepared mean absolute and directional summaries from 1,500 sampled development loans and explanations for three independently generated fictional cases. The leading features were lender grade, income and lower FICO.

## Validation and release

| Check | Result |
| --- | --- |
| Pinned Windows dependencies | `pip check` passed. |
| Full local suite | **84 passed in 109.93 s**, including the eight new ML tests and all real-data and warehouse tests. |
| Data-free workflow execution | **48 passed** across both workflow commands in an isolated Windows copy. The bounded real-source sample was deselected by design. No hosted workflow outcome is claimed. |
| Publication | Candidate outputs are an allowlisted aggregate summary and four charts. Individual examples and dot-level explanations use fictional inputs. Reviewed 269 candidate files and verified 170 unchanged earlier fingerprints, 69 links and anchors, and image decoding for all four charts. Historical models, detailed training receipts, and borrower-level inputs and scores stay in ignored local storage. |

**Deliverables.** `config/ml_phase2.json`, `src/ml/`, `src/run_ml.py`, `requirements-ml.txt`, `tests/test_advanced_ml.py`, [model comparison](../ml_model_comparison.md), [methodology and reproduction](../ml_methodology.md), [model card](../ml_model_card.md), [dataset card](../ml_dataset_card.md), [feature and leakage documentation](../ml_features.md), [public results](../ml_results/summary.json) and the [execution checklist](advanced_phase2_progress.md).

Estimates are conditional on originally issued, mature and resolved loans in one inferred snapshot. Outcomes were not reconstructed point in time. The results do not establish fixed-horizon PD, an underwriting decision rule, fairness, business savings or deployment performance. Linux and macOS runs and GitHub-hosted CI remain unverified. [Project limitations](../limitations.md) · [Third-party notices](../../THIRD_PARTY_NOTICES.md)
