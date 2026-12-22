-- Q13: Comparable Vintage Performance (Holdout Outcomes Strictly Masked)
-- Outcome rates shown ONLY for 'dev' cohorts. 'holdout' & 'excluded' show structural counts & unresolved % only.
-- Techniques: JOIN, CASE masking, conditional aggregation (FILTER).

SELECT
    t.term_months,
    d.issue_year,
    f.cohort_split,
    COUNT(*)                                                                      AS total_loans,
    COUNT(*) FILTER (WHERE s.is_resolved = FALSE AND s.is_legacy_policy = FALSE)  AS unresolved_count,
    ROUND(COUNT(*) FILTER (WHERE s.is_resolved = FALSE AND s.is_legacy_policy = FALSE) * 100.0
          / NULLIF(COUNT(*), 0), 4)                                               AS unresolved_pct,
    COUNT(*) FILTER (WHERE s.is_legacy_policy = TRUE)                             AS legacy_count,
    CASE WHEN f.cohort_split = 'dev'
         THEN ROUND(COUNT(*) FILTER (WHERE f.cohort_split = 'dev' AND s.loan_status_raw = 'Charged Off') * 100.0
                    / NULLIF(COUNT(*) FILTER (WHERE f.cohort_split = 'dev'
                                             AND s.is_resolved AND NOT s.is_legacy_policy), 0), 4)
         ELSE NULL
    END                                                                           AS dev_co_rate_pct_masked_holdout,
    CASE WHEN f.cohort_split = 'dev'
         THEN ROUND(COALESCE(SUM(f.net_principal_loss_proxy)
                            FILTER (WHERE f.cohort_split = 'dev' AND s.loan_status_raw = 'Charged Off'), 0) * 100.0
                    / NULLIF(SUM(f.funded_amnt) FILTER (WHERE f.cohort_split = 'dev'
                                                      AND s.is_resolved AND NOT s.is_legacy_policy), 0), 4)
         ELSE NULL
    END                                                                           AS dev_net_loss_rate_pct_masked_holdout
FROM analytics.fact_loans AS f
JOIN analytics.dim_term AS t ON f.term_key = t.term_key
JOIN analytics.dim_date AS d ON f.issue_date = d.issue_date
JOIN analytics.dim_status AS s ON f.status_key = s.status_key
GROUP BY t.term_months, d.issue_year, f.cohort_split
ORDER BY t.term_months, d.issue_year, f.cohort_split;
