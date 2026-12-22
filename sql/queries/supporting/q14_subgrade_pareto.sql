-- Q14 companion: Signed net principal loss proxy Pareto across sub-grades.
-- Ties share a rank and use sub-grade order for the cumulative window.
WITH subgrade_loss AS (
    SELECT
        g.grade,
        g.sub_grade,
        COUNT(*) AS co_loans,
        SUM(f.gross_principal_loss_proxy) AS gross_loss_proxy_usd,
        SUM(f.net_principal_loss_proxy) AS net_loss_proxy_usd
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
    JOIN analytics.dim_status AS s ON f.status_key = s.status_key
    WHERE s.loan_status_raw = 'Charged Off'
    GROUP BY g.grade, g.sub_grade
)
SELECT
    RANK() OVER (ORDER BY net_loss_proxy_usd DESC) AS loss_rank,
    grade,
    sub_grade,
    co_loans,
    gross_loss_proxy_usd,
    net_loss_proxy_usd,
    ROUND(net_loss_proxy_usd * 100.0 / NULLIF(SUM(net_loss_proxy_usd) OVER (), 0), 4)
        AS loss_share_pct,
    ROUND(SUM(net_loss_proxy_usd) OVER (
              ORDER BY net_loss_proxy_usd DESC, sub_grade ROWS UNBOUNDED PRECEDING
          ) * 100.0 / NULLIF(SUM(net_loss_proxy_usd) OVER (), 0), 4)
        AS cumulative_loss_share_pct
FROM subgrade_loss
ORDER BY loss_rank, sub_grade;
