# AI Analytics Assistant Usage Guide

Open the **AI Analytics Assistant** page from the Streamlit sidebar (or call the `/analytics/*` FastAPI endpoints).

- **Supported topics:** Loan grade charge-off rates, estimated net principal loss Pareto, DTI & income risk gradients, vintage trends, annual funded originations, frozen policy dev-vs-holdout performance, Logistic Regression vs. LightGBM selection rationale, portfolio overview KPIs, and analytical limitations.
- **Transparency:** Every answer shows the active provider label, execution mode (`aggregate_local` or `postgres_readonly`), generated & AST-validated SQL (where applicable), source artifact references, metric definitions, and limitations.
- **Executive Summary:** Click **Generate Summary** to compile and download a verified Markdown portfolio report.
- **Plain-Language Model Explanations:** Open **Credit Risk Estimator** and expand **Plain-Language AI Explanation** to inspect a grounded narrative built strictly from actual Logistic Regression log-odds contributions.
- **API Endpoints:** `GET /analytics/capabilities`, `POST /analytics/ask`, `POST /analytics/summary`, and `POST /analytics/explain`.
