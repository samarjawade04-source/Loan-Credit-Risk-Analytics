# Credit risk model comparison

**Research selection: Logistic Regression.** It improved 2015 average precision from **0.2306** for grade alone to **0.2545**. LightGBM reached **0.2582**, with a modest paired advantage in the retrospectively evaluated sample. Logistic remains the validation-selected model. The boosting AP lift in October–December 2014 was **0.00109**, below the predeclared **0.005** complexity hurdle. Both models understated the 2015 charge-off share.

## Cohorts and training

| Use | Eligible loans | Charged off | Share |
| --- | ---: | ---: | ---: |
| 2011–2013 training | 157,993 | 19,780 | 12.52% |
| Jan–Jun 2014 tuning | 71,955 | 9,515 | 13.22% |
| Jul–Sep 2014 calibration fit | 40,595 | 5,533 | 13.63% |
| Oct–Dec 2014 selection | 50,020 | 7,267 | 14.53% |
| 2015 retrospective evaluation | 283,026 | 42,132 | 14.89% |

The final fit used unweighted logistic with `C=0.3`. LightGBM used 31 leaves, minimum 400 records per leaf, 0.05 learning rate and 140 boosting rounds. The preferred model and both sigmoid calibration mappings were fixed before the 2015 read. The comparison uses observed resolved-loan charge-off, with no fixed default horizon.

## 2015 evaluation

| Model | ROC-AUC | AP | KS | Brier | Log loss | Precision | Recall | F1 | Specificity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Training prevalence | 0.5000 | 0.1489 | 0.0000 | 0.1273 | 0.4232 | 14.89% | 100.00% | 0.2591 | 0.00% |
| Grade only | 0.6675 | 0.2306 | 0.2616 | 0.1219 | 0.4006 | 28.26% | 29.36% | 0.2880 | 86.97% |
| Logistic Regression | 0.6787 | 0.2545 | 0.2622 | 0.1208 | 0.3974 | 28.47% | 31.49% | 0.2991 | 86.16% |
| LightGBM | 0.6822 | 0.2582 | 0.2633 | 0.1204 | 0.3952 | 28.30% | 34.15% | 0.3095 | 84.87% |

AP is noninterpolated average precision. Logistic's 95% bootstrap intervals were **0.6760–0.6816** for ROC-AUC, **0.2517–0.2576** for AP and **0.12057–0.12093** for Brier. LightGBM's paired AP difference was **+0.00365** (95% interval **+0.00190 to +0.00527**) and paired Brier difference was **−0.00038** (95% interval **−0.00047 to −0.00028**). The intervals apply to this sample and fitted models. The observed advantage does not validate switching the model after looking at the final period. Restricting 2015 to the September maturity window (194,357 loans) gave AP of **0.2535** for logistic and **0.2567** for LightGBM.

![Retrospective ROC and precision–recall curves](ml_results/discrimination.png)

## Calibration, thresholds and errors

Sigmoid calibration reduced Brier on the selection slice from **0.11844 to 0.11834** for logistic and **0.11821 to 0.11806** for LightGBM. On 2015, Brier improved from **0.12092 to 0.12075** and **0.12065 to 0.12037**, respectively. Mean predicted charge-off shares of **13.15%** and **13.22%** trailed the observed **14.89%**. In logistic's highest frozen score band, **27.83%** was predicted and **31.21%** observed (24,586 loans).

| Model | Frozen cutoff | True positives | False positives | False negatives | True negatives | Loan retention | Funded retention |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Training prevalence | 12.5% | 42,132 | 240,894 | 0 | 0 | 0.00% | 0.00% |
| Grade only | 20.0% | 12,368 | 31,392 | 29,764 | 209,502 | 84.54% | 85.09% |
| Logistic Regression | 20.0% | 13,269 | 33,331 | 28,863 | 207,563 | 83.54% | 85.60% |
| LightGBM | 20.0% | 14,387 | 36,455 | 27,745 | 204,439 | 82.04% | 83.43% |

A positive flag anticipates an observed charge-off. At the selected logistic cutoff, flagged loans included **33,331 Fully Paid loans** and logistic missed **28,863 charge-offs**. A 15% cutoff would have increased recall to **56.31%**, reduced precision to **24.07%**, and reduced loan retention to **65.18%** in the same retrospective sample. At 25%, recall would have fallen to **13.57%** and loan retention risen to **93.79%**. The frozen 20% cutoff leaves **$3,102,446,725.00** in retained historical issued funding. These are descriptive scenarios with no claims about applicant approval, savings or profitability.

Within grade D (32,711 loans), logistic recall was **65.03%** and specificity **42.94%**. For income under $30,000 (21,030 loans), recall was **63.56%**, versus **8.35%** in the $100,000–$149,999 band (38,033 loans). From 2015 Q1 (56,568 loans) to Q4 (88,669), recall fell from **33.51% to 29.30%**. Grade G (245) and the zero/missing income band (2) were suppressed. Composition, cutoffs and model fit contribute to group differences. These slices do not establish fairness or the cause of any disparity.

![Observed and predicted charge-off shares by score band](ml_results/calibration.png)

## Model associations

In logistic, grade D versus grade A had a conditional odds ratio of **2.23**. One training-standard-deviation increase in DTI had odds ratio **1.13**, and the corresponding income contrast was **0.73**. These are effects on fitted odds under the chosen specification as modeled, without causal interpretation.

On 1,500 sampled development loans, the leading LightGBM features by mean absolute TreeSHAP were **grade (0.290)**, **income (0.246)** and **lower FICO endpoint (0.120)** in raw log odds. Sampled grade A had mean contribution **−0.514**, compared with **+0.482** for grade D. DTI above 20% through 30% contributed **+0.102** on average, versus **−0.117** at DTI of at most 10%. The display and fictional examples distinguish raw tree contributions from calibrated probability. [Aggregate dependence](ml_results/shap_dependence.png) · [Machine-readable results and fictional examples](ml_results/summary.json)

![Aggregate LightGBM SHAP importance and independently generated fictional examples](ml_results/shap_summary.png)

[Methodology and reproduction](ml_methodology.md) · [Model card](ml_model_card.md) · [Dataset card](ml_dataset_card.md)
