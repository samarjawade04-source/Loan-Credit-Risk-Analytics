-- Q06: Risk by Loan Term (Portfolio Mix + Dev Cohort Risk — Holdout Frozen)
-- Techniques: Multiple CTEs joined on term_months, FILTER.

WITH portfolio_mix AS (
    SELECT
        t.term_months,
        COUNT(*)                  AS portfolio_loans,
        SUM(f.funded_amnt)        AS portfolio_funded_usd,
        SUM(f.out_prncp)          AS portfolio_out_prncp_usd,
        ROUND(SUM(f.int_rate * f.funded_amnt) / NULLIF(SUM(f.funded_amnt), 0), 4) AS portfolio_wavg_int_rate_pct
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_term AS t ON f.term_key = t.term_key
    GROUP BY t.term_months
),
dev_risk AS (
    SELECT
        t.term_months,
        COUNT(*)                                                              AS dev_resolved_loans,
        SUM(f.funded_amnt)                                                    AS dev_funded_usd,
        COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off')             AS dev_co_count,
        SUM(f.net_principal_loss_proxy) FILTER (WHERE s.loan_status_raw = 'Charged Off') AS dev_net_loss_proxy_usd,
        ROUND(COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off') * 100.0
              / NULLIF(COUNT(*), 0), 4)                                       AS dev_co_rate_pct,
        ROUND(COALESCE(SUM(f.net_principal_loss_proxy), 0) * 100.0
              / NULLIF(SUM(f.funded_amnt), 0), 4)                             AS dev_net_loss_rate_pct
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_term AS t ON f.term_key = t.term_key
    JOIN analytics.dim_status AS s ON f.status_key = s.status_key
    WHERE f.cohort_split = 'dev'
      AND s.is_resolved = TRUE
      AND s.is_legacy_policy = FALSE
    GROUP BY t.term_months
)
SELECT
    p.term_months,
    p.portfolio_loans,
    p.portfolio_funded_usd,
    p.portfolio_out_prncp_usd,
    p.portfolio_wavg_int_rate_pct,
    d.dev_resolved_loans,
    d.dev_funded_usd,
    d.dev_co_count,
    d.dev_net_loss_proxy_usd,
    d.dev_co_rate_pct,
    d.dev_net_loss_rate_pct
FROM portfolio_mix AS p
JOIN dev_risk AS d ON p.term_months = d.term_months
ORDER BY p.term_months;
