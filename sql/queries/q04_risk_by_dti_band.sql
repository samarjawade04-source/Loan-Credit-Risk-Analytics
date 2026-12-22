-- Q04: Risk by DTI Band (Development Cohorts Only — Holdout Frozen)
-- Preserves negative, missing, >= 100%, and 999.0 DTI anomalies explicitly.
-- Techniques: JOIN, CASE ordering, conditional aggregation (FILTER).

SELECT
    t.term_months,
    f.dti_band,
    COUNT(*)                                                                  AS loans,
    SUM(f.funded_amnt)                                                        AS funded_usd,
    COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off')                 AS charged_off_count,
    COUNT(*) FILTER (WHERE f.flag_dti_negative = TRUE)                        AS dti_neg_cnt,
    COUNT(*) FILTER (WHERE f.flag_dti_eq_999 = TRUE)                          AS dti_999_cnt,
    COUNT(*) FILTER (WHERE f.flag_dti_gt_100 = TRUE)                          AS dti_gt_100_cnt,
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
GROUP BY t.term_months, f.dti_band
ORDER BY t.term_months,
         CASE f.dti_band
             WHEN 'Negative / Missing' THEN 1
             WHEN '< 10%' THEN 2
             WHEN '10%–19.9%' THEN 3
             WHEN '20%–29.9%' THEN 4
             WHEN '30%–39.9%' THEN 5
             WHEN '40%–99.9%' THEN 6
             WHEN '>= 100% / Anomaly (incl. 999)' THEN 7
             ELSE 99
         END;
