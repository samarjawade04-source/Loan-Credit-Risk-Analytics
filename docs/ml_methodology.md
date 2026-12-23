# Credit risk modeling methodology

The models estimate the probability that an eligible, historically issued and resolved 36-month loan was recorded as Charged Off in the available snapshot. The research question is whether multivariable models improve on the lender's origination grade and whether the same probabilities remain useful in the following vintage.

## Eligibility and temporal protocol

Use the pinned cleaned Parquet and the approved mature cohort rules. Fully Paid is 0 and Charged Off is 1. Separate Default, unresolved, legacy and other terms are excluded. The source loader projects only the requested period. Loan IDs support duplicate and cohort checks without entering the feature matrix. The command can reconcile eligible and distinct counts and charge-off totals independently using read-only PostgreSQL governance views. [Dataset card](ml_dataset_card.md) · [Feature dictionary and leakage controls](ml_features.md)

| Stage | Origination period | Permitted use |
| --- | --- | --- |
| Training | 2011–2013 | Fit preprocessing, grade likelihoods, training prevalence and model weights. |
| Tuning | Jan–Jun 2014 | Pick hyperparameters and early-stop LightGBM. |
| Calibration fit | Jul–Sep 2014 | Fit sigmoid and isotonic maps for each primary model. |
| Selection | Oct–Dec 2014 | Choose the mapping, flag threshold, quantile-derived score bands and preferred model. |
| Retrospective evaluation | 2015 | Score the frozen model and report calibration, discrimination and classification trade-offs. Also report the Jan–Sep maturity sensitivity. |

The 2015 period was previously examined for the original policy project. The run freezes its own decisions before loading 2015 outcomes. Validation-window scores are decision evidence and may benefit from selection on those observations. Since the outcome dates and point-in-time resolution histories are unavailable, even the training outcomes may have been learned later than the date when a production score would have been required.

## Estimation and criteria

- **Baselines.** Predict the training prevalence for every loan, or estimate the training rate separately by grade. Missing or unseen grades use the training prevalence.
- **Preprocessing.** Fit median imputers, scaling, and one-hot levels on 2011–2013. Missing categorical values use a sentinel. Training categories occurring fewer than 25 times are pooled. Unseen categories produce an all-zero block. Both primary models receive the same transformed columns. Negative and above-100 DTI and nonpositive income are treated as missing. Exact integer cents remain separate for funded-retention calculations.
- **Logistic.** Compare three regularization strengths and one balanced-weight candidate. Choose by tuning AP, then lower tuning Brier. Odds-ratio contrasts for numeric predictors correspond to a training standard deviation. Category contrasts use the first represented level. The coefficients are penalized, conditional associations. [scikit-learn Logistic Regression](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html)
- **LightGBM.** Compare three leaf and minimum-leaf-size configurations, early-stopping with January–June binary log loss. Rank candidates using tuning AP and Brier. Keep natural prevalence for boosting because the project targets probability quality and the training data has a substantial minority class. Use CPU, four threads and fixed seeds. [LightGBM classifier API](https://lightgbm.readthedocs.io/en/stable/pythonapi/lightgbm.LGBMClassifier.html)
- **Calibration.** Fit both calibration candidates only in July–September. Compare identity, sigmoid and isotonic Brier in October–December and choose the earliest in that order within 0.0001 of the minimum. Use rank metrics on the resulting probabilities, so stepwise ties may change measured discrimination.
- **Flag cutoff.** Choose the most precise grid cutoff that recalls at least 30% of observed charge-offs in the selection slice. Break ties by specificity and the higher cutoff. If no cutoff meets the floor, choose maximum recall and disclose the miss. The flag is a research diagnostic. Funded and count retention are shares of historically issued eligible loans below the cutoff.
- **Preferred model.** Use LightGBM only if it improves selection AP by at least 0.005 and increases Brier by at most 0.0005 compared with logistic. Otherwise prefer the simpler logistic specification. The cutoffs express a predeclared complexity trade-off and carry no financial cost assumptions.

## Metrics and explainability

Average precision (AP) is the noninterpolated precision–recall summary, weighted by increases in recall. KS is the maximum TPR minus FPR. Brier is mean squared probability error. Compare ROC-AUC, AP, KS, Brier, log loss and threshold metrics on identical populations. Stratified case-level bootstrap intervals use 200 seeded resamples with paired draws across models. These are conditional on class counts and the observed vintage. They do not represent refit uncertainty, time-clustered uncertainty or uncertainty about future drift. Subgroup metrics require at least 250 observations and at least 20 in each class. Report group-specific error counts and vintage quarters for diagnostic purposes.

Use native LightGBM TreeSHAP in raw log odds, aggregating one-hot contributions back to source fields. Verify additivity against the model margin. Global rankings use at most 1,500 sampled development loans. Aggregate dependence bins require at least 30 records. Individual examples and summary dots are generated independently from fictional inputs. Correlated predictors can share attribution, and model associations cannot establish causality or supply regulatory reasons. [TreeSHAP implementation notes](https://github.com/lightgbm-org/LightGBM/blob/main/docs/Features.rst)

## Reproduce locally

Use the repository's Python 3.13 virtual environment. The pinned cleaned Parquet and original production manifest must already exist. Add `--warehouse` for read-only reconciliation against the validated PostgreSQL warehouse. Omit it for an offline Parquet replay. Pick a new run name to retrain.

```sh
python -m pip install -r requirements-dev.txt -r requirements-ml.txt
python -m pip check
python -B src/run_ml.py train --run my-phase2 --warehouse
python -B src/run_ml.py evaluate --run my-phase2 --warehouse
python -B src/run_ml.py explain --run my-phase2
python -B -m pytest -p no:cacheprovider -q tests/test_advanced_ml.py
```

The freeze binds configuration, code, dependency constraints, package versions, dataset identity, selected model, calibrators, thresholds and band edges to the trusted local model artifact. Evaluation validates the freeze before projecting 2015 labels. Completed stages are saved separately under ignored `data/ml/<run>/` and can be resumed by running the next stage. The Python scoring interface is `ml.artifacts.load_frozen` and `ModelBundle.predict` with an input table containing exactly the named predictor columns. Load only artifacts created in a trusted local environment. The score and flag are returned in memory.
