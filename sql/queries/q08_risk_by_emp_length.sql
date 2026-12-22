-- Q08: Risk by Employment Length (Development Cohorts Only — Holdout Frozen)
-- Explicitly retains NULL emp_length mapped as 'Unknown / Missing'.
-- Techniques: JOIN, CASE ordinal sorting, FILTER.

SELECT
    t.term_months,
    f.emp_length_clean,
    COUNT(*)                                                                  AS loans,
    SUM(f.funded_amnt)                                                        AS funded_usd,
    COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off')                 AS charged_off_count,
    ROUND(COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off') * 100.0
          / NULLIF(COUNT(*), 0), 4)                                           AS co_rate_pct,
    ROUND(COALESCE(SUM(f.net_principal_loss_proxy), 0) * 100.0
          / NULLIF(SUM(f.funded_amnt), 0), 4)                                 AS net_loss_rate_pct
FROM analytics.fact_loans AS f
JOIN analytics.dim_term AS t ON f.term_key = t.term_key
JOIN analytics.dim_status AS s ON f.status_key = s.status_key
WHERE f.cohort_split = 'dev'
  AND s.is_resolved = TRUE
  AND s.is_legacy_policy = FALSE
GROUP BY t.term_months, f.emp_length_clean
ORDER BY t.term_months,
         CASE f.emp_length_clean
             WHEN '< 1 year' THEN 0
             WHEN '1 year' THEN 1
             WHEN '2 years' THEN 2
             WHEN '3 years' THEN 3
             WHEN '4 years' THEN 4
             WHEN '5 years' THEN 5
             WHEN '6 years' THEN 6
             WHEN '7 years' THEN 7
             WHEN '8 years' THEN 8
             WHEN '9 years' THEN 9
             WHEN '10+ years' THEN 10
             WHEN 'Unknown / Missing' THEN 98
             ELSE 99
         END;
