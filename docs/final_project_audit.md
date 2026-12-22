# Final project audit

## Blueprint coverage

Reviewed the full eight-page master blueprint against the implementation and original validation evidence. Phase 0 was workspace setup, followed by the nine blueprint phases below.

| Phase | Evidence and outcome |
| --- | --- |
| 1 · Source and feasibility | Source fingerprint, dictionary coverage, missing fields, 20 business questions and KPI feasibility recorded. Issued loans only and snapshot dating remain explicit. [Sign-off](phase1_signoff.md) |
| 2 · Cleaning | Chunked Python ETL, typed Parquet, 33 non-loan rows quarantined, exact precision, independent reconciliation and tests. [Sign-off](phase2_signoff.md) |
| 3 · Warehouse | PostgreSQL loan fact and six dimensions, 2,260,668 loans, integrity checks, seven secondary indexes and two governance views. [Sign-off](phase3_signoff.md) |
| 4 · SQL | Q01–Q18, four supporting outputs and independent reconciliations. Q07 improved from 84.415 s to 1.031 s in the same-session plan and preserved 95 ordered rows. [Sign-off](phase4_signoff.md) |
| 5 · Statistics | Fresh-kernel EDA and development notebooks, eight analytical figures, denominator and sample rules, effect sizes, confidence intervals and Holm adjustment. [Sign-off](phase5_signoff.md) |
| 6 · Policy | Q19 development and Q20 chronological holdout independently reconciled in Python and PostgreSQL. Policy freeze precedes Q20. Adverse drift and the September shortfall are reported. [Sign-off](phase6_signoff.md) |
| 7 · Dashboard | Actual PBIX reopened in Power BI Desktop. Four pages, 121 explicit DAX measures, 193 warehouse comparisons, 143 passing native checks, and four verified screenshots. [Sign-off](phase7_signoff.md) |
| 8 · Recommendations | Two-page PDF and Markdown memo. The recommendation to keep the policy in research reflects adverse holdout and opportunity-cost evidence. [Sign-off](phase8_signoff.md) |
| 9 · Portfolio | Repository overview, architecture diagram, data provenance, setup, safe release scope and Git plan. Resume bullets, LinkedIn description, interview guide and two-minute video completed. [Sign-off](phase9_signoff.md) |

## Business questions and scope

Verified one implementation and original execution receipt per question. Q01–Q18 ran against the read-only warehouse snapshot. Q19 and Q20 used separate frozen term-specific populations. Supporting exports disambiguate status, anomalies, subgrade and recovery. Sparse cells remain available locally for descriptive work.

| Question | Verified output or boundary |
| --- | --- |
| Q01 Portfolio KPIs | Counts, funded and outstanding USD, statuses and distinct snapshot charge-off and Default denominators. |
| Q02 Credit grade | Counts, rates and signed proxy by grade and subgrade. |
| Q03 Income bands | Approved origination income bands and eligible resolved denominators. |
| Q04 DTI | DTI bands plus separate anomaly counts. |
| Q05 Purpose | Term-based comparisons with small-category treatment. |
| Q06 Loan term | Separate 36- and 60-month eligible development counts and rates. |
| Q07 Geography | State pre-aggregation, term-weighted comparison and sparse-state flags. |
| Q08 Employment length | Term-specific comparisons with missing values visible. |
| Q09 Loan-to-income | Eligible LTI denominator and missing or nonpositive income exclusions. |
| Q10 Segment ranking | Minimum-size rules and ranking within term. |
| Q11 Monthly originations | 139 months with funded USD, weighted contractual pricing and rolling metrics. |
| Q12 Annual originations | Year-over-year funded growth and partial first year flagged. |
| Q13 Comparable vintages | Development outcomes within the approved term windows. Phase 4 masks holdout outcomes. |
| Q14 Loss concentration | Grade and subgrade Pareto using signed net principal loss proxy. |
| Q15 Recovery | Gross/net recovery accounting and three signed-loss sensitivity scenarios. |
| Q16 Contractual pricing | Grade/term comparisons of contractual rates and observed charge-offs. |
| Q17 Outstanding exposure | Snapshot principal balance by segment. |
| Q18 Combined risk | All 56 grade × DTI × term cells retained locally. The 39 cells with at least 250 loans qualify for the actionable ranking. |
| Q19 Development simulation | 36 reconciled decision-grain rows across the agreed policies and terms. |
| Q20 Chronological holdout | 16 reconciled decision-grain rows across full-year and September windows. No holdout retuning. |

SQL structure and sources are in the [Q01–Q18 plan](phase4_sql_analysis_plan.md), [Q01–Q18 implementations](../sql/queries/) and [Q19–Q20 implementations](../sql/policy/).

## Verification and deviations

- **75 tests passed in 91.08 seconds** in the complete local suite, including warehouse consistency tests. The constraint rollback test now copies the production constraint into a session-local table and confirms a valid insert is also rolled back when a subsequent invalid row fails. The previous probe attempted an insert against the live dimension. No baseline outcome, policy threshold or production row changed.
- Every pinned requirement matched the installed version, and `pip check` found no dependency conflicts. A separate copy assembled from the proposed Git candidates passed **29 synthetic tests** without local data or warehouse access. Full historical replay requires the original run/load identity and private validation artifacts. Refresh and validation code check these identities before processing outcomes. The final phase did not recreate the warehouse from scratch.
- Signed USD values, US separators, cohort denominators and the loss proxy definition were checked against the artifacts. The two memo formats passed all **58 source checks** after updating the combined-segment reference to the public SQL file. Rechecked the screenshot dimensions and captured a clean executive overview from the same verified report without editor selection handles. The PBIX checksum still matches its original sign-off.
- All five monitored raw, cleaned and manifest file fingerprints remained unchanged. A read-only PostgreSQL check matched the 2,260,668 loan count, $34,004,208,600.00 in funded principal, $2,728,895,582.55 in signed estimated net principal loss and two term rows. The original policy freeze verified successfully after the suite.
- The overview separates snapshot balance and signed loss, and shows term-specific development loss rates. The phase 7 borrower page uses aggregate segment drill-down. Borrower-level drill-through would require distributing restricted records. The policy evaluation uses retrospective snapshot outcomes and cannot reproduce a prospective, point-in-time backtest. Original missing event dates, right-censoring, recovery lag and selection bias remain.

## Data rights and release scope

The public Kaggle API returned **CC0: Public Domain**, version **3**, for Nathan George’s dataset. The original download URL now leads to a banking website. The current site terms do not establish what historical download conditions applied to the file. The original workbook mirror also provides no verified grant for redistributing the workbook here. The public scope is limited to the project's own code, documentation and reviewed analytical summaries. It does not rely on permission to mirror the lender's source data. [Kaggle dataset](https://www.kaggle.com/datasets/wordsforthewise/lending-club) · [Uploader's preprocessing provenance](https://github.com/nateGeorge/preprocess_lending_club_data) · [Current site terms](https://www.happen.com/legal/terms-of-use)

| Artifact | Release scope |
| --- | --- |
| Credentials, raw archive, dictionary workbook, processed Parquet, production manifests, environment and caches | Local only. `.env.example` has placeholders. |
| Q07 fixture and detailed CSVs | Local only where cells are sparse or include exact tail-level values. For example, the regional and outstanding exports contain one-loan cells. Reviewed portfolio, development and policy summaries can be staged. |
| Notebooks | Code and Markdown for public use. Prior executed copies are retained under ignored `notebooks/.local/`. Published figures use the reviewed aggregate captures. |
| PBIX and populated PBIP model | Local only. The verified PBIX has no borrower-level partitions or external connection credentials. Its embedded aggregate model and checks still contain a detailed snapshot. Keep the populated model, runtime DAX benchmark, reconciliation rows and Desktop-supplied base theme out of Git. The authored PBIR report definition, custom theme, builders and screenshots are included. |
| Executive memo, captions and video | Authored interpretation and reviewed aggregate displays. No source archive, borrower record or local credential is embedded. |

## Git staging plan, after explicit approval

The current repository has an unborn `main`, an empty index and no configured remote. A dry run with a temporary index found **236 candidate files**. The candidate scan checked credentials, file types, five notebooks, 28 aggregate/schema CSVs, 13 PNGs, the local PBIX package and 111 repository links. Confirm the candidate list before staging. Keep the two explicit reviews, first the dry run and then the staged tree. Avoid force-adding excluded files.

```powershell
git status --short --ignored
git ls-files --others --exclude-standard
git add --dry-run -- .gitattributes .gitignore .env.example README.md PROJECT_STATUS.md requirements.txt docs notebooks powerbi sql src tests

# Stage only after approval and review of the candidate list.
git add -- .gitattributes .gitignore .env.example README.md PROJECT_STATUS.md requirements.txt docs notebooks powerbi sql src tests
git diff --cached --name-status
git diff --cached --stat
git diff --cached --check
git ls-files --stage
```

After approval to commit, use `git commit -m "Publish loan and credit risk analytics portfolio"`. After separate approval to publish, create an empty private GitHub repo, add its chosen URL with `git remote add origin <approved-url>`, and use `git push -u origin main`. Verify the rendered README, linked media and GitHub file inventory before making the repository public. The private review lets you confirm the presentation and licensing scope before changing visibility. No remote, commit or push was created in Phase 9.

## Independent pre-publication check

After Phase 9 approval, reopened the original blueprint and checked all nine phases and 20 question receipts against the final inventory. Inspected both live Power BI windows for operations left incomplete by the interrupted Desktop session. The PBIX window showed the completed native result (**143 actual, 143 expected, Passed = True**), and Desktop reported no pending PBIX changes. The PBIP window showed the populated executive page with default slicers and no pending dialog. Desktop still flagged that window as changed. The on-disk PBIP and sign-off-matched PBIX agreed on all four page interaction rules and all 61 visual positions, types and checked data roles. No report save was needed or made. All four 2,388 × 1,492 screenshots decoded successfully.

Rechecked the two-page executive report, 58 cross-format numerical comparisons, and the walkthrough's full video and audio decode and English caption track. The public tree remains suitable for review without the raw or processed datasets. Follow the staged-diff and publication checks above before approving a remote push.
