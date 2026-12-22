-- Q02: Risk by Credit Grade & Sub-Grade (Development Cohorts Only — Holdout Frozen)
-- Scope: 36m_dev (2011-2014) and 60m_dev (2011-2012), resolved & non-legacy.
-- Techniques: CTE, JOIN, conditional aggregation (FILTER), NULLIF.

WITH dev_loans AS (
    SELECT
        g.grade,
        g.sub_grade,
        g.grade_rank,
        t.term_months,
        f.funded_amnt,
        f.int_rate,
        s.loan_status_raw,
        f.net_principal_loss_proxy
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
    JOIN analytics.dim_term AS t ON f.term_key = t.term_key
    JOIN analytics.dim_status AS s ON f.status_key = s.status_key
    WHERE f.cohort_split = 'dev'
      AND s.is_resolved = TRUE
      AND s.is_legacy_policy = FALSE
)
SELECT
    term_months,
    grade,
    sub_grade,
    COUNT(*)                                                                AS loans,
    SUM(funded_amnt)                                                        AS funded_usd,
    COUNT(*) FILTER (WHERE loan_status_raw = 'Charged Off')                 AS charged_off_count,
    ROUND(COUNT(*) FILTER (WHERE loan_status_raw = 'Charged Off') * 100.0
          / NULLIF(COUNT(*), 0), 4)                                         AS co_rate_pct,
    ROUND(COALESCE(SUM(net_principal_loss_proxy), 0) * 100.0
          / NULLIF(SUM(funded_amnt), 0), 4)                                 AS net_loss_rate_pct,
    ROUND(SUM(int_rate * funded_amnt) / NULLIF(SUM(funded_amnt), 0), 4)     AS wavg_int_rate_pct
FROM dev_loans
GROUP BY term_months, grade, sub_grade, grade_rank
ORDER BY term_months, grade_rank;
