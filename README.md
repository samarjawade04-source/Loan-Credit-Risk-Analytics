# Loan & Credit Risk Analytics

**Python · PostgreSQL · SQL · SciPy · Power BI · DAX**

Where did historical lending losses concentrate, and what issued-loan volume would a tighter rule have retained? This project follows **2,260,668 LendingClub loans** from source validation to a four-page Power BI dashboard and a retrospective policy evaluation. [Executive memo (PDF)](docs/insights_memo.pdf) · [Method and results (Markdown)](docs/insights_memo.md) · [Final audit](docs/final_project_audit.md)

![Power BI executive overview with issued-loan KPIs, funded principal by month, and loss concentration by grade](powerbi/screenshots/Executive%20overview.png)

## What the analysis found

| Finding | Why it matters |
| --- | --- |
| **$34.00B funded and $9.51B outstanding** | Outstanding principal is the balance in the inferred March/April 2019 snapshot. Standard charge-offs were **11.88% of issued loans**. The separate Default status accounted for **40 loans**. |
| **Grades C–E represented 70.55% of the $2.73B signed estimated net principal loss proxy** | Prioritize these grades for dollar-weighted loss reviews. Grade had the strongest tested categorical association with charge-off in both development terms. |
| **The frozen rule showed mixed holdout behavior** | The 36-month retained charge-off share increased **1.36 percentage points** versus development. In the 60-month January–September sensitivity, both loan and funded retention rounded to **79.64%**, below the **80%** development floors. Keep the rule in research pending fresh validation. |

Sources and denominators are in the [executive memo](docs/insights_memo.md), [KPI catalog](docs/kpi_definitions.md) and [chronological evaluation](docs/phase6_signoff.md).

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
- **SQL and statistics.** Answered all 20 planned business questions. Replaced Q07's correlated scan with pre-aggregation and CTEs. The same-session plan measured **84.415 s to 1.031 s**, with all **95 ordered rows** equal. Used Wilson and Newcombe intervals, effect sizes, sample rules and Holm adjustment. [SQL plan](docs/phase4_sql_analysis_plan.md) · [Statistical analysis](docs/phase5_signoff.md)
- **Policy and dashboard.** The grade A–E, origination DTI below 30% rule was selected and frozen using development data, then evaluated on separate chronological holdouts. The four-page report distinguishes the portfolio snapshot, development scenarios and locked holdout. The final reopened PBIX passed **143 native DAX checks**. [Policy evaluation](docs/phase6_signoff.md) · [Dashboard verification](docs/phase7_signoff.md)

## Power BI pages

| Page | What to look for |
| --- | --- |
| [Executive overview](powerbi/screenshots/Executive%20overview.png) | Portfolio KPIs, monthly funded principal, outstanding balances and loss concentration. |
| [Borrower & segment risk](powerbi/screenshots/Borrower%20%26%20segment%20risk.png) | Grade, DTI, income, purpose and geography. Combined cells below 250 loans are descriptive. |
| [Portfolio & vintage performance](powerbi/screenshots/Portfolio%20%26%20vintage%20performance.png) | Originations, comparable term-specific vintages and recovery accounting. |
| [Lending policy simulator](powerbi/screenshots/Lending%20policy%20simulator.png) | Development scenarios, locked holdout, retained funding, excluded Fully Paid loans and downside sensitivity. |

[Walkthrough](docs/portfolio_materials.md#two-minute-walkthrough) · [Resume and interview materials](docs/portfolio_materials.md)

## Reproduce the work

### Code-only smoke test

Run from the repository root in PowerShell. The verified environment used Python **3.13.7**. The synthetic suite needs no dataset or database.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests/test_cleaning_unit.py -q
```

### Local data and warehouse

Acquire `accepted_2007_to_2018Q4.csv.gz` yourself from the [Kaggle dataset listing](https://www.kaggle.com/datasets/wordsforthewise/lending-club). Use `data/raw/` and verify the approved SHA-256 with `Get-FileHash`. The companion workbook is needed only for dictionary profiling. Use the filenames, checksums and provenance in the [dataset manifest](docs/dataset_manifest.md). For a new local run, configure `.env` from [.env.example](.env.example) and point it at an **empty** PostgreSQL database using a local role with schema creation rights. The validated run used PostgreSQL 19. The loader creates the deferred indexes after a successful full load.

```powershell
.\.venv\Scripts\python.exe -B src/clean_data.py --chunk-size 50000
.\.venv\Scripts\python.exe -B src/validate_data.py
.\.venv\Scripts\python.exe -B src/apply_ddl.py
.\.venv\Scripts\python.exe -B src/load_warehouse.py
.\.venv\Scripts\python.exe -B src/run_sql_analyses.py
```

Keep all regenerated data and detailed outputs local. The SQL runner produces the current Q01–Q18 results. The exact historical Q07 before/after comparison also uses the local pre-optimization fixture. The new cleaning run has its own run ID. Components that verify the exact historical run require the original signed-off evidence.

### Replay the signed-off evaluation and dashboard

These commands require the original validated Parquet, manifest and registered warehouse load, plus the frozen policy and reconciliation receipts. They check the identities before running. The curated GitHub tree by itself cannot reproduce the original sealed run. Review the [Phase 5](docs/phase5_signoff.md), [Phase 6](docs/phase6_signoff.md) and [Phase 7](docs/phase7_signoff.md) records for the exact local prerequisites.

```powershell
.\.venv\Scripts\python.exe -B src/run_phase5_notebooks.py
.\.venv\Scripts\python.exe -B src/run_phase6.py verify
.\.venv\Scripts\python.exe -B src/run_phase6.py development
.\.venv\Scripts\python.exe -B src/run_phase6.py holdout
.\.venv\Scripts\python.exe -B src/run_phase6_notebook.py
.\.venv\Scripts\python.exe -B src/build_powerbi_model.py
.\.venv\Scripts\python.exe -B src/build_powerbi_report.py
.\src\validate_powerbi_desktop.ps1 -EmitDax powerbi/runtime_benchmarks.dax
```

### Open and refresh the Power BI dashboard

Use the local PBIP source directory, which includes the Desktop-supplied base theme. Open `powerbi/CreditRisk.pbip` after both builders complete. Refresh in Desktop and run the generated benchmark query in DAX Query View. Expect **143 passes** for the validated snapshot. Desktop Refresh reloads embedded aggregates. The Python builder performs the read-only warehouse extraction. The completed PBIX and populated model stay local. GitHub includes the authored report definition and preview images.

## Limits and publication scope

The source covers issued loans from one U.S. lender. The observation date is inferred and recent loans are right-censored. Recoveries lag and their composition is uncertain. The signed USD loss measure is an estimated principal loss proxy. The chronological holdout cannot estimate applicant approval rates, causal effects, fixed-horizon default probabilities, realized ROI or future savings. [Detailed limitations](docs/limitations.md)

The Kaggle v3 listing declares CC0. The historical lender download terms could not be recovered. The portfolio release uses original code, reviewed coarse aggregates and authored analytical summaries. Raw files, the source workbook, borrower-level data, detailed exports and the populated dashboard model stay local. [Publication audit and staging plan](docs/final_project_audit.md)
