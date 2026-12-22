-- Q05: Risk by Loan Purpose (Development Cohorts Only — Holdout Frozen)
-- Flags small categories (n < 500) to avoid over-interpreting unstable rates.
-- Techniques: JOIN, derived subquery for term volume totals, CASE, FILTER.

SELECT
    t.term_months,
    p.purpose,
    COUNT(*)                                                                  AS loans,
    SUM(f.funded_amnt)                                                        AS funded_usd,
    ROUND(SUM(f.funded_amnt) * 100.0 / NULLIF(tot.term_funded, 0), 4)         AS volume_share_pct,
    COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off')                 AS charged_off_count,
    ROUND(COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off') * 100.0
          / NULLIF(COUNT(*), 0), 4)                                           AS co_rate_pct,
    ROUND(COALESCE(SUM(f.net_principal_loss_proxy), 0) * 100.0
          / NULLIF(SUM(f.funded_amnt), 0), 4)                                 AS net_loss_rate_pct,
    CASE WHEN COUNT(*) < 500 THEN TRUE ELSE FALSE END                         AS low_volume_flag
FROM analytics.fact_loans AS f
JOIN analytics.dim_term AS t ON f.term_key = t.term_key
JOIN analytics.dim_purpose AS p ON f.purpose_key = p.purpose_key
JOIN analytics.dim_status AS s ON f.status_key = s.status_key
JOIN (
    SELECT t2.term_months, SUM(f2.funded_amnt) AS term_funded
    FROM analytics.fact_loans AS f2
    JOIN analytics.dim_term AS t2 ON f2.term_key = t2.term_key
    JOIN analytics.dim_status AS s2 ON f2.status_key = s2.status_key
    WHERE f2.cohort_split = 'dev' AND s2.is_resolved = TRUE AND s2.is_legacy_policy = FALSE
    GROUP BY t2.term_months
) AS tot ON tot.term_months = t.term_months
WHERE f.cohort_split = 'dev'
  AND s.is_resolved = TRUE
  AND s.is_legacy_policy = FALSE
GROUP BY t.term_months, p.purpose, tot.term_funded
ORDER BY t.term_months, loans DESC, p.purpose;
