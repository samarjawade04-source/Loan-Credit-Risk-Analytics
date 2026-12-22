-- Q03: Risk by Income Band (Development Cohorts Only — Holdout Frozen)
-- Preserves Zero / Missing and flags extreme incomes (> $1M) for sensitivity.
-- Techniques: JOIN, CASE ordering, conditional aggregation (FILTER).

SELECT
    t.term_months,
    f.income_band,
    COUNT(*)                                                                  AS loans,
    SUM(f.funded_amnt)                                                        AS funded_usd,
    COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off')                 AS charged_off_count,
    COUNT(*) FILTER (WHERE f.flag_inc_gt_1m = TRUE)                           AS inc_gt_1m_cnt,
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
GROUP BY t.term_months, f.income_band
ORDER BY t.term_months,
         CASE f.income_band
             WHEN 'Zero / Missing' THEN 1
             WHEN '< $30k' THEN 2
             WHEN '$30k–$49.9k' THEN 3
             WHEN '$50k–$74.9k' THEN 4
             WHEN '$75k–$99.9k' THEN 5
             WHEN '$100k–$149.9k' THEN 6
             WHEN '$150k+' THEN 7
             ELSE 99
         END;
