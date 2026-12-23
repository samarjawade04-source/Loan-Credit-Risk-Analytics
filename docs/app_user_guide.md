# Interactive Application User Guide

The **Loan & Credit Risk Analytics** Streamlit application provides an interactive interface over approved portfolio aggregates, verified Phase 2 model evaluation outputs, and a shared origination-feature inference engine.

## Execution Modes

| Mode | Data & Model Source | Intended Use |
| --- | --- | --- |
| **Public Synthetic Demo Mode** | Independently generated fictional dataset (`seed=202604`, 4,500 rows) and separate Logistic Regression pipeline. | Public hosting, Docker demos, and portfolio walkthroughs without private data or PostgreSQL. |
| **Historical Research Mode (Local)** | Trusted local frozen artifact at `data/ml/phase2-final/` validated via SHA-256 receipt checks. | Local research review only. Never deployed publicly or committed to Git. |

## Pages

1. **Portfolio Overview** — Verified aggregate LendingClub KPIs (2,260,668 loans, $34.00B funded principal, 11.88% snapshot charge-off share, $2.73B estimated net principal loss proxy), grade Pareto chart, loan status breakdown, term-filtered segment risk charts, annual originations, and comparable development vintages.
2. **Credit Risk Estimator** — Fictional preset profiles and 16 validated origination inputs producing calibrated classification probability, 20% flag result, risk band, and exact additive log-odds feature contributions.
3. **Interactive What-If Simulator** — Side-by-side Baseline vs. Modified scenario analysis reporting percentage-point change, relative change, threshold transition, and contribution deltas. Shows model sensitivity, not causal effects.
4. **Model Performance Dashboard** — Canonical 2015 retrospective comparison (`Training prevalence`, `Grade only`, `Logistic Regression`, `LightGBM`), decile calibration curves, confusion matrices at the 20% threshold, and published Phase 2 ROC/PR figures.
5. **Drift & Error Analysis** — Population Stability Index (PSI) across numeric, categorical, and score distributions with epsilon smoothing (`1e-6`) and missing-value buckets, plus aggregate FP/FN group metrics with small-group suppression (`n < 250` or class count `< 20`).

## Launch Locally

```powershell
# Using the dedicated Streamlit app environment (Python 3.13, Streamlit 1.69)
.\.venv-streamlit\Scripts\python.exe -m streamlit run src/app/streamlit_app.py
```

By default, the app opens in **Public Synthetic Demo Mode** unless `CREDIT_RISK_MODE=historical` is set in a local environment where `data/ml/phase2-final/` is present.

## Safeguards and Limitations

- All displayed financial values are formatted in USD.
- No individual historical borrower records or historical predictions are exposed.
- Predictions are historical resolved-loan charge-off classification estimates — not underwriting decisions, fixed-horizon PDs, fairness certifications, or regulatory adverse-action reasons.
