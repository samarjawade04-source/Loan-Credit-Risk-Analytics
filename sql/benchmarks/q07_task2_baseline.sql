-- Q07: Regional Risk by State (Development Cohorts Only — Holdout Frozen)
-- Flags small jurisdictions (n < 200) due to high sampling variance.
-- Techniques: JOIN, correlated/scalar baseline subquery, CASE, FILTER.

SELECT
    t.term_months,
    geo.addr_state,
    COUNT(*)                                                                  AS loans,
    SUM(f.funded_amnt)                                                        AS funded_usd,
    COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off')                 AS charged_off_count,
    ROUND(COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off') * 100.0
          / NULLIF(COUNT(*), 0), 4)                                           AS co_rate_pct,
    ROUND(
        (COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off') * 100.0 / NULLIF(COUNT(*), 0))
        - (SELECT COUNT(*) FILTER (WHERE s2.loan_status_raw = 'Charged Off') * 100.0 / NULLIF(COUNT(*), 0)
           FROM analytics.fact_loans AS f2
           JOIN analytics.dim_term AS t2 ON f2.term_key = t2.term_key
           JOIN analytics.dim_status AS s2 ON f2.status_key = s2.status_key
           WHERE f2.cohort_split = 'dev' AND s2.is_resolved = TRUE AND s2.is_legacy_policy = FALSE
             AND t2.term_months = t.term_months),
        4
    )                                                                         AS delta_vs_term_avg_pp,
    CASE WHEN COUNT(*) < 200 THEN TRUE ELSE FALSE END                         AS low_sample_flag
FROM analytics.fact_loans AS f
JOIN analytics.dim_term AS t ON f.term_key = t.term_key
JOIN analytics.dim_geography AS geo ON f.state_key = geo.state_key
JOIN analytics.dim_status AS s ON f.status_key = s.status_key
WHERE f.cohort_split = 'dev'
  AND s.is_resolved = TRUE
  AND s.is_legacy_policy = FALSE
GROUP BY t.term_months, geo.addr_state
ORDER BY t.term_months, co_rate_pct DESC, geo.addr_state;
