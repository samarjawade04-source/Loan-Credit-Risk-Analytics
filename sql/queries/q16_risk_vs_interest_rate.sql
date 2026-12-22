-- Q16: Risk vs. Contractual Interest Rate (Development Cohorts Only — Holdout Frozen)
-- Contractual int_rate is origination pricing only — NOT realized investor yield/IRR.
-- Techniques: CTE, weighted average, conditional aggregation (FILTER).

WITH grade_term AS (
    SELECT
        t.term_months,
        g.grade,
        COUNT(*)                                                                  AS loans,
        SUM(f.funded_amnt)                                                        AS funded_usd,
        ROUND(SUM(f.int_rate * f.funded_amnt) / NULLIF(SUM(f.funded_amnt), 0), 4) AS wavg_int_rate_pct,
        ROUND(COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off') * 100.0
              / NULLIF(COUNT(*), 0), 4)                                           AS co_rate_pct,
        ROUND(COALESCE(SUM(f.net_principal_loss_proxy), 0) * 100.0
              / NULLIF(SUM(f.funded_amnt), 0), 4)                                 AS net_loss_rate_pct
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_term AS t ON f.term_key = t.term_key
    JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
    JOIN analytics.dim_status AS s ON f.status_key = s.status_key
    WHERE f.cohort_split = 'dev'
      AND s.is_resolved = TRUE
      AND s.is_legacy_policy = FALSE
    GROUP BY t.term_months, g.grade
)
SELECT
    term_months,
    grade,
    loans,
    funded_usd,
    wavg_int_rate_pct,
    co_rate_pct,
    net_loss_rate_pct,
    ROUND(wavg_int_rate_pct - net_loss_rate_pct, 4) AS contractual_spread_minus_loss_proxy_pp
FROM grade_term
ORDER BY term_months, grade;
