-- Q04 companion: Flag counts in mature, resolved, non-legacy development cohorts.
-- Flags can overlap: the 999 sentinel also satisfies DTI > 100.
SELECT
    t.term_months,
    COUNT(*) AS loans,
    COUNT(*) FILTER (WHERE f.dti IS NULL) AS dti_missing_cnt,
    COUNT(*) FILTER (WHERE f.flag_dti_negative) AS dti_neg_cnt,
    COUNT(*) FILTER (WHERE f.flag_dti_eq_999) AS dti_999_cnt,
    COUNT(*) FILTER (WHERE f.flag_dti_gt_100) AS dti_gt_100_cnt,
    COUNT(*) FILTER (WHERE f.dti = 100) AS dti_eq_100_cnt
FROM analytics.fact_loans AS f
JOIN analytics.dim_term AS t ON f.term_key = t.term_key
JOIN analytics.dim_status AS s ON f.status_key = s.status_key
WHERE f.cohort_split = 'dev'
  AND s.is_resolved = TRUE
  AND s.is_legacy_policy = FALSE
GROUP BY t.term_months
ORDER BY t.term_months;
