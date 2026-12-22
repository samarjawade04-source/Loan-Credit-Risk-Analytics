-- Q18: Combined Risk Segmentation (grade x term x dti_band, Dev Cohorts Only)
-- Cells below 250 loans stay visible for description and receive no rank.
-- Techniques: CTE, DENSE_RANK(), FILTER, CASE guardrail.

WITH matrix AS (
    SELECT
        t.term_months,
        g.grade,
        f.dti_band,
        COUNT(*)                                                              AS loans,
        SUM(f.funded_amnt)                                                    AS funded_usd,
        ROUND(COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off') * 100.0
              / NULLIF(COUNT(*), 0), 4)                                       AS co_rate_pct,
        ROUND(COALESCE(SUM(f.net_principal_loss_proxy), 0) * 100.0
              / NULLIF(SUM(f.funded_amnt), 0), 4)                             AS net_loss_rate_pct
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_term AS t ON f.term_key = t.term_key
    JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
    JOIN analytics.dim_status AS s ON f.status_key = s.status_key
    WHERE f.cohort_split = 'dev'
      AND s.is_resolved = TRUE
      AND s.is_legacy_policy = FALSE
    GROUP BY t.term_months, g.grade, f.dti_band
), ranked AS (
    SELECT
        term_months,
        grade,
        dti_band,
        DENSE_RANK() OVER (PARTITION BY term_months ORDER BY net_loss_rate_pct DESC) AS term_loss_rank
    FROM matrix
    WHERE loans >= 250
)
SELECT
    m.term_months,
    m.grade,
    m.dti_band,
    m.loans,
    m.funded_usd,
    m.co_rate_pct,
    m.net_loss_rate_pct,
    m.loans < 250 AS low_sample_flag,
    r.term_loss_rank
FROM matrix AS m
LEFT JOIN ranked AS r USING (term_months, grade, dti_band)
ORDER BY term_months, grade,
         CASE m.dti_band
             WHEN 'Negative / Missing' THEN 1
             WHEN '< 10%' THEN 2
             WHEN '10%–19.9%' THEN 3
             WHEN '20%–29.9%' THEN 4
             WHEN '30%–39.9%' THEN 5
             WHEN '40%–99.9%' THEN 6
             WHEN '>= 100% / Anomaly (incl. 999)' THEN 7
             ELSE 99
         END;
