-- Q14: Loss Concentration / Pareto by Credit Grade (Descriptive Charged Off, KPI-12)
-- Preserves signed net_principal_loss_proxy (never floored).
-- Techniques: CTE, subquery, RANK(), cumulative SUM() OVER (Pareto).

WITH grade_loss AS (
    SELECT
        g.grade,
        COUNT(*)                                    AS co_loans,
        SUM(f.gross_principal_loss_proxy)           AS gross_loss_proxy_usd,
        SUM(f.net_principal_loss_proxy)             AS net_loss_proxy_usd
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
    JOIN analytics.dim_status AS s ON f.status_key = s.status_key
    WHERE s.loan_status_raw = 'Charged Off'
    GROUP BY g.grade
),
tot AS (
    SELECT SUM(net_loss_proxy_usd) AS total_net_loss FROM grade_loss
)
SELECT
    RANK() OVER (ORDER BY gl.net_loss_proxy_usd DESC)                             AS loss_rank,
    gl.grade,
    gl.co_loans,
    gl.gross_loss_proxy_usd,
    gl.net_loss_proxy_usd,
    ROUND(gl.net_loss_proxy_usd * 100.0 / NULLIF(tot.total_net_loss, 0), 4)       AS loss_share_pct,
    ROUND(SUM(gl.net_loss_proxy_usd) OVER (ORDER BY gl.net_loss_proxy_usd DESC, gl.grade ROWS UNBOUNDED PRECEDING) * 100.0
          / NULLIF(tot.total_net_loss, 0), 4)                                     AS cumulative_loss_share_pct
FROM grade_loss AS gl
CROSS JOIN tot
ORDER BY loss_rank, gl.grade;
