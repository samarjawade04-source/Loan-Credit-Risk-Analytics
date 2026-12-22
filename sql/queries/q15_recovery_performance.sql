-- Q15: Recovery Performance & Approved Recovery Sensitivity (KPI-10, Charged Off)
-- Reports gross/net recovery rates by grade plus capped-at-zero interpretive check.
-- Techniques: CTE, GREATEST() interpretive check, window SUM() OVER.

WITH co_by_grade AS (
    SELECT
        g.grade,
        COUNT(*)                                            AS co_loans,
        SUM(f.gross_principal_loss_proxy)                   AS gross_loss_proxy_usd,
        SUM(f.recoveries)                                   AS recoveries_usd,
        SUM(f.collection_recovery_fee)                      AS collection_recovery_fee_usd,
        SUM(f.net_recovery_amount)                          AS net_recovery_usd,
        SUM(f.net_principal_loss_proxy)                     AS net_loss_proxy_signed_usd,
        SUM(GREATEST(0, f.net_principal_loss_proxy))        AS net_loss_proxy_capped_zero_usd,
        COUNT(*) FILTER (WHERE f.net_principal_loss_proxy < -0.01) AS neg_lt_m001_cnt,
        COUNT(*) FILTER (WHERE f.net_principal_loss_proxy < 0)     AS neg_lt_0_cnt
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
    JOIN analytics.dim_status AS s ON f.status_key = s.status_key
    WHERE s.loan_status_raw = 'Charged Off'
    GROUP BY g.grade
)
SELECT
    grade,
    co_loans,
    gross_loss_proxy_usd,
    recoveries_usd,
    collection_recovery_fee_usd,
    net_recovery_usd,
    net_loss_proxy_signed_usd,
    net_loss_proxy_capped_zero_usd,
    ROUND(recoveries_usd * 100.0 / NULLIF(gross_loss_proxy_usd, 0), 4)            AS gross_recovery_rate_pct,
    ROUND(net_recovery_usd * 100.0 / NULLIF(gross_loss_proxy_usd, 0), 4)          AS net_recovery_rate_pct,
    ROUND(collection_recovery_fee_usd * 100.0 / NULLIF(recoveries_usd, 0), 4)     AS fee_drag_pct,
    ROUND(net_recovery_usd * 100.0 / NULLIF(SUM(net_recovery_usd) OVER (), 0), 4) AS share_of_net_recoveries_pct,
    neg_lt_m001_cnt,
    neg_lt_0_cnt
FROM co_by_grade
ORDER BY grade;
