# Model card

| Item | Description |
| --- | --- |
| Preferred model | L2 Logistic Regression, `C=0.3`, no class weighting, with sigmoid calibration. |
| Challenger | LightGBM with 31 leaves, 400 minimum records per leaf, 140 rounds and sigmoid calibration. |
| Intended use | Retrospective research, controlled benchmarking and portfolio demonstrations using aggregate or fictional results. |
| Input | 16 validated origination-time predictors, including the lender's historical grade. See the [feature contract](ml_features.md). |
| Output | Estimated snapshot charge-off probability conditional on an eligible resolved historically issued loan, plus a descriptive flag with a frozen 20% cutoff. |
| Evidence | Logistic ROC-AUC 0.6787, AP 0.2545 and Brier 0.12075 on 283,026 eligible 2015 records. 2015 was previously examined for the original policy evaluation. |

The training period was 2011–2013. Disjoint 2014 slices governed tuning, calibration and selection. Logistic satisfied the predeclared complexity rule and remained preferred after seeing 2015. LightGBM scored slightly better on discrimination and Brier in that retrospective cohort. Both probabilities were low on average relative to realized cohort prevalence. [Model comparison](ml_model_comparison.md)

The source contains only issued loans. Exclusion of unresolved loans, inferred snapshot date, censoring, vintage drift and lender-grade dependence limit interpretation. The project does not support production underwriting, applicant screening, adverse-action reasons, fairness certification, causal financial claims or fixed-horizon PD.

The frozen bundle and real-data analysis artifacts remain local. The stable inference interface accepts only the approved predictor table and returns probabilities and flags. Load only trusted local bundles. For any future operational use, a point-in-time and out-of-distribution validation design, separate model-risk review and governance would be necessary. [Implementation and reproduction](ml_methodology.md)
