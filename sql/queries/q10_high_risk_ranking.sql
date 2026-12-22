-- Q10: High-Risk Segment Ranking (Development Cohorts Only — Holdout Frozen)
-- Ranks grade x purpose segments with n >= 500 per term track.
-- Techniques: CTE, window ranking (RANK, DENSE_RANK), FILTER.

WITH seg AS (
    SELECT
        t.term_months,
        g.grade,
        p.purpose,
        COUNT(*)                                                              AS loans,
        SUM(f.funded_amnt)                                                    AS funded_usd,
        ROUND(COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off') * 100.0
              / NULLIF(COUNT(*), 0), 4)                                       AS co_rate_pct,
        ROUND(COALESCE(SUM(f.net_principal_loss_proxy), 0) * 100.0
              / NULLIF(SUM(f.funded_amnt), 0), 4)                             AS net_loss_rate_pct
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_term AS t ON f.term_key = t.term_key
    JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
    JOIN analytics.dim_purpose AS p ON f.purpose_key = p.purpose_key
    JOIN analytics.dim_status AS s ON f.status_key = s.status_key
    WHERE f.cohort_split = 'dev'
      AND s.is_resolved = TRUE
      AND s.is_legacy_policy = FALSE
    GROUP BY t.term_months, g.grade, p.purpose
    HAVING COUNT(*) >= 500
)
SELECT
    term_months,
    RANK() OVER (PARTITION BY term_months ORDER BY net_loss_rate_pct DESC, grade, purpose)       AS loss_rank,
    DENSE_RANK() OVER (PARTITION BY term_months ORDER BY net_loss_rate_pct DESC)                 AS loss_dense_rank,
    grade,
    purpose,
    loans,
    funded_usd,
    co_rate_pct,
    net_loss_rate_pct
FROM seg
ORDER BY term_months, loss_rank, grade, purpose;
