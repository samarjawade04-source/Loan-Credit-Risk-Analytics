# Loan & Credit Risk Analytics

**Python · PostgreSQL · SQL · SciPy · Power BI · DAX**

**[Live Demo (Streamlit Community Cloud)](https://samar-credit-risk-analytics.streamlit.app/)** · [Executive memo (PDF)](docs/insights_memo.pdf) · [Method and results (Markdown)](docs/insights_memo.md) · [Final audit](docs/final_advanced_project_audit.md)

Where did historical lending losses concentrate, and what issued-loan volume would a tighter rule have retained? This project follows **2,260,668 LendingClub loans** from source validation to a four-page Power BI dashboard, a retrospective policy evaluation, an interactive Streamlit/FastAPI platform, and an evidence-grounded AI analytics assistant.

![Power BI executive overview with issued-loan KPIs, funded principal by month, and loss concentration by grade](powerbi/screenshots/Executive%20overview.png)

## What the analysis found

| Finding | Why it matters |
| --- | --- |
| **$34.00B funded and $9.51B outstanding** | Outstanding principal is the balance in the inferred March/April 2019 snapshot. Standard charge-offs were **11.88% of issued loans**. The separate Default status accounted for **40 loans**. |
| **Grades C–E represented 70.55% of the $2.73B signed estimated net principal loss proxy** | Prioritize these grades for dollar-weighted loss reviews. Grade had the strongest tested categorical association with charge-off in both development terms. |
| **The frozen rule showed mixed holdout behavior** | For eligible 36-month loans, the retain-all baseline charge-off share was **13.13%** in development and **14.89%** in the chronological holdout. Among loans retained by the rule, it was **12.66%** and **14.01%**, respectively, an increase of **1.36 percentage points** using unrounded rates. In the 60-month January–September sensitivity, loan and funded retention both rounded to **79.64%**, below the **80%** development floors. Keep the rule in research pending fresh validation. |

Sources and denominators are in the [executive memo](docs/insights_memo.md), [KPI catalog](docs/kpi_definitions.md) and [chronological evaluation](docs/internal/phase6_signoff.md).

## Architecture and methodology

```mermaid
flowchart LR
    RAW["Local LendingClub archive"] --> CLEAN["Python · chunked validation and cleaning"]
    CLEAN --> PARQUET["Typed Parquet · loan grain"]
    PARQUET --> DB["PostgreSQL · loan fact and six dimensions"]
    DB --> SQL["Q01–Q18 · portfolio and risk analysis"]
    PARQUET --> EDA["Python · EDA and statistical tests"]
    SQL --> EDA
    DB --> POLICY["Q19 development · freeze · Q20 holdout"]
    PARQUET --> POLICY
    SQL --> BI["Power BI · aggregate Import model and DAX"]
    POLICY --> BI
    EDA --> MEMO["Executive memo"]
    BI --> MEMO
```

- **Cleaning and modeling.** Chunked ingestion, explicit Arrow schema, deterministic checks, a separate quarantine, exact decimal USD and a PostgreSQL star schema with constraints and indexes. Validated counts and financial sums independently. [Warehouse design](docs/warehouse_schema_design.md)
- **SQL and statistics.** Answered all 20 planned business questions. Replaced Q07's correlated scan with pre-aggregation and CTEs. The same-session plan measured **84.415 s to 1.031 s**, with all **95 ordered rows** equal. Used Wilson and Newcombe intervals, effect sizes, sample rules and Holm adjustment. [SQL plan](docs/internal/phase4_sql_analysis_plan.md) · [Statistical analysis](docs/internal/phase5_signoff.md)
- **Policy and dashboard.** The grade A–E, origination DTI below 30% rule was selected and frozen using development data, then evaluated on separate chronological holdouts. The four-page report distinguishes the portfolio snapshot, development scenarios and locked holdout. The final reopened PBIX passed **143 native DAX checks**. [Policy evaluation](docs/internal/phase6_signoff.md) · [Dashboard verification](docs/internal/phase7_signoff.md)

## Power BI pages

| Page | What to look for |
| --- | --- |
| [Executive overview](powerbi/screenshots/Executive%20overview.png) | Portfolio KPIs, monthly funded principal, outstanding balances and loss concentration. |
| [Borrower & segment risk](powerbi/screenshots/Borrower%20%26%20segment%20risk.png) | Grade, DTI, income, purpose and geography. Combined cells below 250 loans are descriptive. |
| [Portfolio & vintage performance](powerbi/screenshots/Portfolio%20%26%20vintage%20performance.png) | Originations, comparable term-specific vintages and recovery accounting. |
| [Lending policy simulator](powerbi/screenshots/Lending%20policy%20simulator.png) | Development scenarios, locked holdout, retained funding, excluded Fully Paid loans and downside sensitivity. |

[Walkthrough](docs/portfolio_materials.md#two-minute-walkthrough) · [Resume and interview materials](docs/portfolio_materials.md)

## Advanced Edition · Credit risk modeling

An origination-only model compared training prevalence, grade, Logistic Regression and LightGBM on eligible 36-month loans. Training used 2011–2013, model decisions used 2014, and 2015 served as a previously examined retrospective evaluation period.

Logistic Regression was selected on validation and achieved **0.6787 ROC-AUC** and **0.2545 average precision** on **283,026** eligible 2015 loans, including **42,132** observed charge-offs. LightGBM reached **0.6822 ROC-AUC** and **0.2582 AP**, with a small retrospective advantage. Both models understated the observed 2015 charge-off share. [Model comparison](docs/ml_model_comparison.md) · [Methodology and commands](docs/ml_methodology.md) · [Model card](docs/ml_model_card.md)

## Advanced Edition · Interactive App, API & Containers

A recruiter-facing **Streamlit** web app and **FastAPI** backend share a unified inference engine (`src/app_core/`) with two strictly separated modes: **Public Synthetic Demo Mode** (independently generated fictional dataset & model, zero private data or database required) and **Historical Research Mode** (local-only, SHA-256-verified frozen Phase 2 model).

- **Streamlit pages:** Portfolio Overview, Credit Risk Estimator, Interactive What-If Simulator, Model Performance Dashboard, and Drift & Error Analysis (numeric/categorical/score PSI with epsilon smoothing + small-group suppression).
- **FastAPI endpoints:** `GET /health`, `GET /model-info`, `GET /metrics`, `POST /predict`, and `POST /explain` with strict Pydantic validation (`extra="forbid"`), 64 KB request-size limit, and OpenAPI docs at `/docs`.
- **Guides:** [App user guide](docs/app_user_guide.md) · [API documentation](docs/api_documentation.md) · [Inference architecture](docs/ml_inference_guide.md) · [Docker setup](docs/docker_guide.md) · [Public deployment](docs/deployment_guide.md)

## Advanced Edition · AI Analytics Assistant (Phase 4)

A secure, evidence-grounded **AI Analytics Assistant** is integrated into both Streamlit (**AI Analytics Assistant** page + **Plain-Language AI Explanation** in the Risk Estimator) and FastAPI (`GET /analytics/capabilities`, `POST /analytics/ask`, `POST /analytics/summary`, `POST /analytics/explain`).

- **Zero-cost offline default:** Runs with `OfflineDeterministicProvider` (`AI_PROVIDER=offline`) and requires no API key or database in public mode (`aggregate_local`). Optional env-based `OpenAICompatibleProvider` supports graceful fallback on errors, timeouts, malformed outputs, or ungrounded numbers.
- **AST-enforced SQL security:** Uses `sqlglot` (PostgreSQL dialect) with a strict allowlist of 9 aggregate `analytics.vw_ai_*` views, function allowlist, complexity caps, `LIMIT <= 100`, small-group suppression (`< 250` loans), and prompt-injection guards.
- **Guides:** [AI architecture](docs/ai_architecture.md) · [Approved schema](docs/ai_approved_schema.md) · [SQL security & threat model](docs/ai_sql_security.md) · [Provider setup](docs/ai_provider_setup.md) · [Evaluation results](docs/ai_evaluation.md) · [Assistant usage](docs/ai_assistant_guide.md)

### Application screenshots

| Portfolio Overview | Credit Risk Estimator & Plain-Language Explanation | AI Analytics Assistant (AST-Validated SQL) |
| --- | --- | --- |
| ![Streamlit Portfolio Overview](docs/app_screenshots/01_portfolio_overview.png) | ![Credit Risk Estimator](docs/app_screenshots/12_risk_estimator_plain_explanation.png) | ![AI Analytics Assistant](docs/app_screenshots/08_ai_assistant_sql_table.png) |

### Verification & Release Status

| Area | Status | Evidence |
| --- | --- | --- |
| Original analytics, PostgreSQL 19 warehouse & Power BI | **Verified** | 2,260,668 loans, Q07 `84.415 s → 1.031 s`, 143 DAX checks, `6/6` live PostgreSQL tests |
| Phase 1–2 ML modeling & freeze | **Verified** | Freeze `2e46b23539fe88de...`, Logistic `0.6787` ROC-AUC / `0.2545` AP / `0.12075` Brier |
| Phase 3–4 Streamlit, FastAPI & AI security | **Verified (Local)** | `49/49` AI/SQL security tests, `130 passed / 6 skipped` sandbox suite (+ `6/6` live DB), 0 secret hits across 263 files |
| Live Streamlit Cloud demo (`samar-credit-risk-analytics.streamlit.app`) | **Verified** | All 6 pages passed unauthenticated (`stException = 0`), synthetic-only & offline AI mode confirmed |
| Docker runtime & optional live external LLM | **Pending** | Docker Desktop daemon stopped; no `AI_API_KEY` configured |
| GitHub Actions CI | **Fixed / Re-running** | `regression` (`ubuntu`, `windows`) **PASSED**; `phase3-app` split into cross-platform steps (no `&&`) |

[Final Advanced Edition audit](docs/final_advanced_project_audit.md) · [Interview preparation guide](docs/interview_preparation.md) · [Portfolio materials](docs/portfolio_materials.md)

```powershell
# Run automated Phase 3 checks (data-free except optional local freeze check)
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_phase3_app.py -q

# Start FastAPI locally (synthetic demo mode)
$env:CREDIT_RISK_MODE="synthetic"; $env:PYTHONPATH="src"
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000

# Start Streamlit locally (separate app venv for Streamlit 1.69 / pyarrow<27 compatibility)
.\.venv-streamlit\Scripts\python.exe -m streamlit run src/app/streamlit_app.py

# Run both services in Docker (public synthetic mode only)
docker compose up --build
```

## Reproduce the work

### Public demo

Start on GitHub with the [four dashboard previews](#power-bi-pages) and the [executive memo](docs/insights_memo.pdf). You can review both in your browser without installing anything. The public release includes the report layout and screenshots. The populated Power BI model and borrower data stay local.

To try the cleaner on 24 fictional loans and two non-loan rows, follow the [synthetic demo](examples/synthetic/README.md).

### Code-only smoke test

Clone the repository or choose **Code → Download ZIP** on GitHub and extract it. Install Python **3.13** and open a terminal in the folder containing `README.md`. The smoke test uses synthetic fixtures and requires no dataset, PostgreSQL or Power BI. The verified project used Python **3.13.7**.

**Windows (PowerShell)**

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints.txt pandas pyarrow psutil pytest
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_cleaning_unit.py -q
```

Check that `python --version` shows 3.13 before creating the environment. If it shows a different version, put Python 3.13 first on your PATH and reopen PowerShell. Use a short project folder path on Windows to avoid installation errors in deeply nested folders.

**Linux and macOS (terminal)**

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -c constraints.txt pandas pyarrow psutil pytest
.venv/bin/python -m pip check
.venv/bin/python -B -m pytest -p no:cacheprovider tests/test_cleaning_unit.py -q
```

Expect **29 passing tests**.

### Local data and warehouse

Use the same virtual environment and install the full analysis dependencies. `requirements.txt` lists direct runtime packages. Both it and `requirements-dev.txt`, which adds pytest, use the pinned versions in `constraints.txt`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```sh
.venv/bin/python -m pip install -r requirements.txt
```

For the remaining commands, use `.\.venv\Scripts\python.exe` in place of `python` on Windows, or use `.venv/bin/python` on Linux and macOS.

For local development, run `python -m pip install -r requirements-dev.txt` and `python -m pip check`. The complete `python -B -m pytest` suite uses local evidence and warehouse fixtures. The [GitHub Actions workflow](.github/workflows/regression.yml) runs the data-free subset.

1. Obtain the approved `accepted_2007_to_2018Q4.csv.gz` from the [Kaggle dataset listing](https://www.kaggle.com/datasets/wordsforthewise/lending-club) and place it in `data/raw/`. The cleaner checks the approved SHA-256. The companion workbook is only needed for dictionary profiling. [Dataset manifest and provenance](docs/dataset_manifest.md)
2. Run the cleaner in a fresh local copy, then validate the resulting Parquet files. Keep the source, processed data and detailed outputs local.

```sh
python -B src/clean_data.py --chunk-size 50000
python -B src/validate_data.py
```

For the warehouse, use an empty local PostgreSQL database named `loan_credit_risk` with a role that can create schemas. The validated run used PostgreSQL 19. Copy `.env.example` to `.env`, then fill in your local connection settings. Keep `.env` private. The warehouse loader requires the pinned, signed-off Parquet files. A fresh cleaning run creates its own run ID, so use the original files and receipts for an exact replay. [Warehouse verification](docs/internal/phase3_signoff.md)

```sh
python -B src/apply_ddl.py
python -B src/load_warehouse.py
python -B src/run_sql_analyses.py
```

If you already have the validated warehouse, use only the SQL runner above to regenerate Q01–Q18 aggregate exports. The historical Q07 before/after comparison also requires the local pre-optimization fixture. [SQL verification](docs/internal/phase4_signoff.md)

### Replay the signed-off evaluation and dashboard

Exact replay requires the original Parquet files and manifest, the registered warehouse load, local analysis exports, and the frozen policy and reconciliation receipts. Use a separate local copy to preserve signed-off outputs. Run `verify` successfully before the development and holdout stages. [EDA prerequisites](docs/internal/phase5_signoff.md) · [Policy prerequisites](docs/internal/phase6_signoff.md)

```sh
python -B src/run_phase5_notebooks.py
python -B src/run_phase6.py verify
python -B src/run_phase6.py development
python -B src/run_phase6.py holdout
python -B src/run_phase6_notebook.py
```

### Open and refresh the Power BI dashboard

Use Power BI Desktop on Windows and the complete local PBIP source, including the Desktop-supplied base theme. Build the model and report and generate the benchmark query in PowerShell. [Power BI Desktop setup](https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop) · [Dashboard prerequisites](docs/internal/phase7_signoff.md)

```powershell
.\.venv\Scripts\python.exe -B src/build_powerbi_model.py
.\.venv\Scripts\python.exe -B src/build_powerbi_report.py
.\src\validate_powerbi_desktop.ps1 -EmitDax powerbi/runtime_benchmarks.dax
```

Open `powerbi/CreditRisk.pbip`, refresh in Desktop, and run `powerbi/runtime_benchmarks.dax` in DAX Query View. Expect **143 passes** for the validated snapshot. The model builder reads from PostgreSQL. Desktop Refresh reloads the embedded aggregates. Keep the completed PBIX and populated model local.

## Limits and publication scope

The source covers issued loans from one U.S. lender. The observation date is inferred and recent loans are right-censored. Recoveries lag and their composition is uncertain. The signed USD loss measure is an estimated principal loss proxy. The chronological holdout cannot estimate applicant approval rates, causal effects, fixed-horizon default probabilities, realized ROI or future savings. [Detailed limitations](docs/limitations.md)

The Kaggle v3 listing declares CC0. The historical lender download terms could not be recovered. The portfolio release uses original code, reviewed coarse aggregates and authored analytical summaries. Raw files, the source workbook, borrower-level data, detailed exports and the populated dashboard model stay local. [Publication audit and staging plan](docs/internal/final_project_audit.md)

Original project code is available under the [MIT license](LICENSE). See [third-party notices and exclusions](THIRD_PARTY_NOTICES.md) for dataset and material rights.
