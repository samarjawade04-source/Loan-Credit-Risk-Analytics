# Comprehensive Interview Preparation — Loan & Credit Risk Analytics

*All claims, metrics, and architectural details below reflect strictly verified achievements. No model performance, deployment status, or causal claims are exaggerated.*

## 1. 30-Second Introduction
> "I built an end-to-end credit risk analytics platform on **2,260,668 LendingClub loans** representing **$34.00B in funded principal**. Starting from chunked Python validation and a PostgreSQL 19 star schema, I answered 20 analytical business questions, optimized a slow correlated query by **81.8×** (`84.4 s → 1.03 s`), built a 4-page Power BI dashboard verified with **143 native DAX checks**, trained leakage-controlled **Logistic Regression and LightGBM** models with a frozen 2014→2015 protocol, and wrapped everything into a **Streamlit** web app, **FastAPI** backend, and an **evidence-grounded AI Analytics Assistant** protected by PostgreSQL AST SQL validation (`sqlglot`)."

## 2. Two-Minute Technical Walkthrough
1. **Data & Warehouse:** Chunked PyArrow ingestion (`50k` rows/chunk) with SHA-256 verification, separate quarantine for 33 non-loan rows, exact `Decimal` USD math, and a PostgreSQL star schema (`fact_loans` + 6 dims + 2 governance views) validated with 6 live warehouse tests.
2. **SQL & Statistics:** Q01–Q18 portfolio analysis; replaced Q07 correlated scan with pre-aggregation (`84.415 s → 1.031 s`, 95 ordered rows identical). Wilson/Newcombe intervals, Cramér's V, rank-biserial effect sizes, and Holm correction.
3. **Policy & BI:** Selected grade A–E & DTI < 30% on development only; frozen before 2015 holdout. Four-page Power BI report separating portfolio snapshot, development, and holdout.
4. **Credit Risk ML (Phase 2):** Origination-only 36-month pipeline (train 2011–2013, tune Jan–Jun 2014, calibrate Jul–Sep 2014, select Oct–Dec 2014, evaluate 2015). Logistic Regression selected over LightGBM (validation AP uplift `0.00109 < 0.005` hurdle). 2015: **0.6787 ROC-AUC, 0.2545 AP, 0.12075 Brier**.
5. **App, API & AI (Phases 3–4):** Shared inference layer supporting **Public Synthetic Demo Mode** (zero private data) and **Historical Research Mode** (local SHA-256 frozen artifact). FastAPI (`/predict`, `/explain`, `/analytics/*`), Streamlit (6 pages, PSI drift, small-group suppression), and intent-based `sqlglot` AST-validated AI assistant (**49/49** security & evaluation tests passing).

## 3. Targeted Technical Q&A

### SQL & PostgreSQL
- **Q: How did you optimize Q07 from 84.4 s to 1.03 s?**  
  *A:* Replaced a correlated subquery scanning per-state aggregates with a CTE pre-aggregating at state level before joining term-level rollups. Verified identical output across all 95 ordered rows via `EXPLAIN (ANALYZE, BUFFERS)`.
- **Q: How did you prevent borrower-level access for the AI assistant?**  
  *A:* Dedicated `analytics.vw_ai_*` aggregate view allowlist, `sqlglot` AST validation rejecting `fact_loans`/`staging.*`/`pg_catalog`, `LIMIT <= 100`, `< 250` loan suppression, and a least-privilege read-only PostgreSQL role template (`sql/05_create_ai_readonly_role.sql`).

### Python & Data Engineering
- **Q: Why exact `Decimal` instead of `float64` for USD sums?**  
  *A:* Identified `155,711` sub-cent `collection_recovery_fee` rows causing `+$11.66` rounding drift and an exact `-$0.01` boundary difference (`85` exact Decimal vs `86` float64 rows below `-$0.01`).

### Machine Learning & Leakage
- **Q: Why did you choose Logistic Regression over LightGBM when LightGBM had slightly higher 2015 metrics (`0.6822` vs `0.6787` ROC-AUC)?**  
  *A:* We predeclared the selection rule on **Oct–Dec 2014 validation** before touching 2015 labels. LightGBM improved validation AP by only **0.00109**, below the frozen **0.005** complexity hurdle. Keeping Logistic Regression avoids post-hoc selection bias.
- **Q: Why can't this model claim fixed-horizon 12-month PD?**  
  *A:* LendingClub's public archive is a single inferred snapshot (Mar/Apr 2019) with no monthly payment tape or explicit default dates. It estimates conditional charge-off classification among mature resolved loans.
- **Q: Why did both models underpredict the 2015 charge-off rate (`13.15%` mean predicted vs `14.89%` observed)?**  
  *A:* Base-rate drift between 2014 calibration/training vintages and the 2015 cohort. This is a key reason the model remains in research rather than production.

### Policy Simulation & Right-Censoring
- **Q: Why exclude 2016–2018 vintages from lifetime charge-off comparisons?**  
  *A:* Severe right-censoring: **88.0%** of 2018 36-month and **90.0%** of 2018 60-month loans were still unresolved.
- **Q: Is issued-loan retention equal to applicant approval rate?**  
  *A:* No. Rejected applications are absent from the source dataset, so policy retention reflects only historically funded loans kept by the rule.

### FastAPI, Streamlit, Docker & AI Security
- **Q: Why did you create a separate `.venv-streamlit` and `requirements-app.txt`?**  
  *A:* Streamlit `1.69.0` requires `pyarrow<27`, while Phase 2's frozen receipt (`freeze.json`) pins `pyarrow==27.0.0` and hashes `constraints.txt`. Isolating the app environment preserves exact Phase 2 replay integrity.
- **Q: How do you stop an LLM from hallucinating financial numbers or executing destructive SQL?**  
  *A:* Separation of concerns: deterministic SQL/Python computes every metric, `sqlglot` AST parsing enforces read-only allowlisted views, and a numerical grounding validator checks every numeric token in LLM prose against verified facts — reverting to the deterministic summary on any mismatch or failure.
- **Q: Is the AI assistant unrestricted natural-language-to-SQL?**  
  *A:* No — and we state that explicitly. It uses **intent-based, AST-validated SQL templates** over 9 approved aggregate views for deterministic security and grounding.
