-- Q11: Monthly Origination Trends (Volume & Pricing Only — No Outcomes Exposed)
-- Covers all 139 contiguous months (2007-06 to 2018-12).
-- Techniques: JOIN, LAG() MoM growth, rolling 3-month AVG() window function.

WITH monthly AS (
    SELECT
        d.issue_date,
        d.vintage,
        COUNT(*)                                                                  AS loans,
        SUM(f.funded_amnt)                                                        AS funded_usd,
        ROUND(SUM(f.int_rate * f.funded_amnt) / NULLIF(SUM(f.funded_amnt), 0), 4) AS wavg_int_rate_pct
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_date AS d ON f.issue_date = d.issue_date
    GROUP BY d.issue_date, d.vintage
)
SELECT
    issue_date,
    vintage,
    loans,
    funded_usd,
    wavg_int_rate_pct,
    ROUND((funded_usd - LAG(funded_usd) OVER (ORDER BY issue_date)) * 100.0
          / NULLIF(LAG(funded_usd) OVER (ORDER BY issue_date), 0), 2)             AS mom_funded_growth_pct,
    ROUND(AVG(funded_usd) OVER (ORDER BY issue_date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2)
                                                                                  AS rolling_3m_avg_funded_usd
FROM monthly
ORDER BY issue_date;
