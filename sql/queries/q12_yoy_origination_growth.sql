-- Q12: Year-over-Year Origination Growth (2007-2018; 2007 is partial year Jun-Dec)
-- Techniques: CTE, LAG(), cumulative running total SUM() OVER.

WITH annual AS (
    SELECT
        d.issue_year,
        COUNT(*)                                                                  AS loans,
        SUM(f.funded_amnt)                                                        AS funded_usd,
        ROUND(SUM(f.int_rate * f.funded_amnt) / NULLIF(SUM(f.funded_amnt), 0), 4) AS wavg_int_rate_pct
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_date AS d ON f.issue_date = d.issue_date
    GROUP BY d.issue_year
)
SELECT
    issue_year,
    loans,
    funded_usd,
    wavg_int_rate_pct,
    ROUND((funded_usd - LAG(funded_usd) OVER (ORDER BY issue_year)) * 100.0
          / NULLIF(LAG(funded_usd) OVER (ORDER BY issue_year), 0), 2)             AS yoy_funded_growth_pct,
    SUM(funded_usd) OVER (ORDER BY issue_year ROWS UNBOUNDED PRECEDING)           AS cumulative_funded_usd,
    CASE WHEN issue_year = 2007 THEN TRUE ELSE FALSE END                          AS partial_year_flag
FROM annual
ORDER BY issue_year;
