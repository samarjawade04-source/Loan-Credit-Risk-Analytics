# Public Deployment Guide (Streamlit Community Cloud)

The interactive web application is prepared for free public hosting on **Streamlit Community Cloud** using **Public Synthetic Demo Mode** exclusively.

## Prerequisites Included in Repository

- Entrypoint: `src/app/streamlit_app.py`
- Dependency manifest: `src/app/requirements.txt` (auto-discovered by Streamlit Community Cloud without modifying root `requirements.txt` or frozen Phase 2 `constraints.txt`; mirrors `requirements-app.txt` with `streamlit==1.69.0`, `pyarrow>=20,<27`, and `sqlglot==30.41.0`)
- Theme and server configuration: `.streamlit/config.toml`
- Approved aggregate outputs only: `docs/sql_results/` (allowlisted CSVs), `docs/ml_results/summary.json`, `docs/phase5_results/`, `docs/phase6_results/`
- Independent synthetic model built deterministically in memory — requires no `.joblib` upload, no raw data, and no PostgreSQL connection.

## Exact Steps to Deploy

1. Review and commit only the approved public files to your GitHub repository (do **not** commit `.env`, `data/`, `*.joblib`, `powerbi/CreditRisk.SemanticModel/`, or `*.pbix`).
2. Sign in to [share.streamlit.io](https://share.streamlit.io/) with your GitHub account.
3. Click **New app** and select:
   - **Repository:** your pushed `Loan-Credit-Risk-Analytics` repository
   - **Branch:** `main`
   - **Main file path:** `src/app/streamlit_app.py`
   - **Python version:** `3.13`
4. Open **Advanced settings → Secrets / Environment variables** and set:
   ```toml
   CREDIT_RISK_MODE = "synthetic"
   ```
5. Click **Deploy**. Streamlit Community Cloud installs `requirements-app.txt` and starts the app in Public Synthetic Demo Mode.

## Verification Checklist After Deploy

- Banner reads **Public Synthetic Demo Mode** (no Historical Research Mode toggle visible).
- Portfolio Overview displays 2,260,668 loans and $34.00B funded principal from approved aggregates.
- Credit Risk Estimator and What-If Simulator update probabilities and log-odds contributions using fictional profiles.
- Drift & Error Analysis displays synthetic PSI and small-group suppression notices.
