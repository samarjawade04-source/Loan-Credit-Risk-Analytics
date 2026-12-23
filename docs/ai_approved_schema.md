# Approved AI Analytics Schema (Allowlist)

The AI assistant may query **only** the following pre-aggregated views under the `analytics` schema. Access to `fact_loans`, `staging.*`, `audit.*`, `pg_catalog`, `information_schema`, and any borrower-level identifier (`loan_id`, `member_id`, `ssn`, etc.) is unconditionally blocked by AST validation.

| View | Approved Columns | Backing Canonical Output |
| --- | --- | --- |
| `analytics.vw_ai_portfolio_kpis` | `total_loans`, `requested_loan_amnt_usd`, `funded_principal_usd`, `out_prncp_usd`, `fully_paid_count`, `charged_off_count`, `default_status_count`, `unresolved_count`, `snapshot_co_share_pct`, `wavg_contractual_int_rate_pct`, `co_gross_loss_proxy_usd`, `co_net_recovery_usd`, `co_net_loss_proxy_usd` | `docs/sql_results/q01_portfolio_kpis.csv` |
| `analytics.vw_ai_status_breakdown` | `loan_status_raw`, `loans`, `snapshot_loan_share_pct`, `funded_usd`, `out_prncp_usd` | `docs/sql_results/q01_status_breakdown.csv` |
| `analytics.vw_ai_grade_loss_pareto` | `loss_rank`, `grade`, `co_loans`, `gross_loss_proxy_usd`, `net_loss_proxy_usd`, `loss_share_pct`, `cumulative_loss_share_pct` | `docs/sql_results/q14_loss_concentration_pareto.csv` |
| `analytics.vw_ai_risk_vs_rate` | `term_months`, `grade`, `loans`, `funded_usd`, `wavg_int_rate_pct`, `co_rate_pct`, `net_loss_rate_pct`, `contractual_spread_minus_loss_proxy_pp` | `docs/sql_results/q16_risk_vs_interest_rate.csv` |
| `analytics.vw_ai_income_risk` | `term_months`, `income_band`, `loans`, `funded_usd`, `charged_off_count`, `co_rate_pct`, `net_loss_rate_pct` | `docs/sql_results/q03_risk_by_income_band.csv` |
| `analytics.vw_ai_dti_risk` | `term_months`, `dti_band`, `loans`, `funded_usd`, `charged_off_count`, `co_rate_pct`, `net_loss_rate_pct` | `docs/sql_results/q04_risk_by_dti_band.csv` |
| `analytics.vw_ai_yoy_originations` | `issue_year`, `loans`, `funded_usd`, `wavg_int_rate_pct`, `yoy_funded_growth_pct`, `cumulative_funded_usd`, `partial_year_flag` | `docs/sql_results/q12_yoy_origination_growth.csv` |
| `analytics.vw_ai_vintage_performance` | `term_months`, `issue_year`, `cohort_split`, `total_loans`, `unresolved_count`, `unresolved_pct`, `legacy_count`, `dev_co_rate_pct_masked_holdout`, `dev_net_loss_rate_pct_masked_holdout` | `docs/sql_results/q13_comparable_vintage_performance.csv` |
| `analytics.vw_ai_policy_comparison` | `term_months`, `holdout_window`, `policy`, `metric`, `dev_retained_loans`, `holdout_retained_loans`, `dev_pct`, `holdout_pct`, `holdout_minus_dev_pp`, `relative_change_pct`, `newcombe_95_low_pp`, `newcombe_95_high_pp` | `docs/phase6_results/q20_development_holdout_comparison.csv` |

In public/Docker/Cloud mode (`AI_SQL_BACKEND=aggregate_local`), queries run against an in-memory read-only SQLite mirror of these exact approved aggregate CSVs — no private PostgreSQL access is required.
