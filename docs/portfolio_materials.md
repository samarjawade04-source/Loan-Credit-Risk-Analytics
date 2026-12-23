# Portfolio and interview materials

## Resume bullets

- Built a chunked Python and PyArrow ETL pipeline and PostgreSQL star schema for 2,260,668 historical LendingClub loans, reconciling $34.00B in funded principal to exact USD cents across source, warehouse and KPI outputs.
- Optimized a PostgreSQL regional-risk query with CTEs and pre-aggregation, reducing same-session execution time from 84.415 s to 1.031 s while preserving all 95 ordered result rows. Delivered SQL analyses for 20 credit-risk business questions.
- Built a four-page Power BI dashboard with 121 explicit DAX measures and 143 passing native benchmark checks. Evaluated a frozen grade and DTI rule on chronological holdouts and reported both retention trade-offs and adverse performance drift.
- Trained leakage-controlled 36-month credit risk models (Logistic Regression vs. LightGBM) under a frozen 2011–2014 → 2015 evaluation protocol; selected Logistic Regression (**0.6787 ROC-AUC, 0.2545 AP, 0.12075 Brier**) when LightGBM fell below the predeclared validation AP hurdle (`0.00109 < 0.005`).
- Shipped a recruiter-facing **Streamlit** web app (6 pages), **FastAPI** backend (`/predict`, `/explain`, `/analytics/*`), Docker configs, and an **evidence-grounded AI Analytics Assistant** protected by `sqlglot` PostgreSQL AST SQL validation, small-group suppression, and numerical grounding checks (**49/49** AI/SQL security tests; **145/145** total checks passing locally with live PostgreSQL).

## LinkedIn project description

I analyzed 2.26 million historical LendingClub issued loans using Python, PostgreSQL, SQL, SciPy, scikit-learn, LightGBM, Power BI, FastAPI, and Streamlit. The Advanced Edition adds a leakage-controlled credit risk modeling pipeline, interactive What-If & PSI drift dashboards, REST inference API, Docker packaging, and a zero-cost offline AI Analytics Assistant protected by PostgreSQL AST SQL validation (`sqlglot`). Live public demo: https://samar-credit-risk-analytics.streamlit.app/ · See the [comprehensive interview guide](interview_preparation.md) and [final audit](final_advanced_project_audit.md).

## Interview questions and answers

**How did you optimize Q07 and verify equivalence?**  
The correlated aggregate was repeatedly scanning the fact data. I pre-aggregated by term and geography, then calculated the term baseline from summed charge-off numerators and loan-count denominators. I compared `EXPLAIN (ANALYZE, BUFFERS)` under comparable conditions and checked every value and sort position across the 95 output rows. The optimized execution was 1.031 s, down from 84.415 s in the same session.

**How did you clean 2.26 million rows on a laptop?**  
I streamed the compressed source in bounded batches, fixed the PyArrow schema, validated unique loan identifiers, and quarantined the 33 non-loan footer records. Financial values use fixed decimals with a documented rounding policy. The writer publishes the run manifest after the outputs succeed, and integrity checks bind the files to the validation run.

**Why use a PostgreSQL star schema?**  
The fact table is one row per issued loan. Six dimensions standardize issue date, borrower attributes, grade, purpose, geography and term. Foreign keys and checks enforce the joins and supported categories. Governance views separate origination-time features from the mature resolved outcome cohort. Indexes support term, vintage and charge-off analysis.

**How did you distinguish statistical significance from practical importance?**  
I used chi-square for categorical associations after checking counts and expected frequencies, and a tie-corrected Mann–Whitney U test for numeric comparisons. I reported Cramér’s V or rank-biserial effects alongside Holm-adjusted results and intervals. Grade differentiated the outcomes more than funded amount. Ranking required at least 250 loans per combined cell, so a high rate in a sparse cell stayed descriptive.

**What stopped the holdout from influencing rule selection?**  
The selection used only eligible development loans and origination grade and DTI. Both terms had development loan and funded retention floors, and the objective prioritized improvement in signed loss proxy rates across both terms. I sealed the selected rule, inputs and cohort definitions before reading the holdout outcomes. In Power BI, development candidates and the locked holdout have separate filter contexts.

**What evidence would make you hesitate to deploy the rule?**  
The retained 36-month charge-off share rose 1.36 percentage points from development to chronological holdout. Both 60-month September retention measures rounded to 79.64%, below the 80% development floors. Full holdout exclusions included 24,625 Fully Paid 36-month loans and 4,273 Fully Paid 60-month loans. I would obtain fresh application and dated outcome data and define evaluation gates before changing underwriting.

**How do the DAX measures keep denominators correct?**  
Each population comes from its own aggregate fact and filters propagate one way from dimensions. I use explicit numerator and denominator measures with `DIVIDE`. Snapshot charge-off share uses all issued loans. Cohort charge-off share uses the eligible resolved population in scope. The loss proxy rate uses the funded principal for that same population. Native queries reconciled filtered and unfiltered measures to the SQL and Python benchmarks.

**What can the data support, and where would you stop?**  
It supports historical issued-loan exposure, observed outcomes and estimated loss and recovery proxies. Rejected applications are absent, the observation date is inferred, and censoring and collection lag affect results. Without dated outcomes and cash flows, I would avoid fixed-horizon default probabilities, realized ROI and causal or guaranteed savings claims.

## Two-minute walkthrough

The [captioned walkthrough](credit_risk_walkthrough.mp4) uses the verified Desktop captures. The on-screen narration is available below.

| Time | Screen | Narration |
| --- | --- | --- |
| 0:00–0:24 | Executive overview | I analyzed 2.26 million LendingClub issued loans to see where portfolio losses concentrated and what trading off risk against historical retention might look like. The portfolio funded $34.00 billion. The charge-off share shown here uses all issued loans at the inferred snapshot. |
| 0:24–0:48 | Borrower & segment risk | Python streamed and cleaned the records into typed Parquet, then loaded a PostgreSQL star schema. I rewrote the regional-risk query with pre-aggregation. It dropped from 84.415 to 1.031 seconds under the same benchmark conditions, with all 95 ordered rows preserved. |
| 0:48–1:12 | Portfolio & vintage performance | Grades C through E contributed 70.55% of the signed net principal loss proxy. I separated comparable development vintages by term, kept recovery assumptions visible, and used effect sizes and intervals to judge whether statistical differences mattered. |
| 1:12–1:36 | Lending policy simulator | I selected and froze a grade A through E and DTI below 30% rule on development data. In chronological holdout, the retained 36-month charge-off share rose 1.36 percentage points versus development. Both 60-month September retention measures were 79.64%. |
| 1:36–2:00 | Decision and limitations | I recommend targeted loss review and fresh validation before changing eligibility. The dashboard separates scenarios from the locked holdout and makes Fully Paid exclusions visible. These are retrospective estimates from historical issued loans, so they cannot establish applicant approval rates or guaranteed savings. |

[Warehouse sign-off](internal/phase3_signoff.md) · [SQL verification](internal/phase4_signoff.md) · [Statistical verification](internal/phase5_signoff.md) · [Policy results](internal/phase6_signoff.md) · [Power BI verification](internal/phase7_signoff.md)
