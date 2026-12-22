-- Q15 companion: Approved portfolio sensitivity scenarios on standard Charged Off loans.
-- The signed baseline remains the primary estimate. The zero floor is an interpretive check.
WITH portfolio AS (
    SELECT
        COUNT(*) AS eligible_population,
        SUM(f.net_principal_loss_proxy) AS signed_loss_usd,
        SUM(f.gross_principal_loss_proxy) AS gross_loss_usd,
        SUM(GREATEST(0, f.net_principal_loss_proxy)) AS capped_loss_usd
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_status AS s ON f.status_key = s.status_key
    WHERE s.loan_status_raw = 'Charged Off'
)
SELECT
    v.scenario,
    p.eligible_population,
    v.aggregate_loss_proxy_usd,
    v.aggregate_loss_proxy_usd - p.signed_loss_usd AS delta_vs_baseline_usd
FROM portfolio AS p
CROSS JOIN LATERAL (
    VALUES
        (1, 'net_recovery_credit_baseline', p.signed_loss_usd),
        (2, 'gross_principal_loss_0pct_recovery', p.gross_loss_usd),
        (3, 'capped_at_zero_interpretive_check', p.capped_loss_usd)
) AS v(sort_order, scenario, aggregate_loss_proxy_usd)
ORDER BY v.sort_order;
