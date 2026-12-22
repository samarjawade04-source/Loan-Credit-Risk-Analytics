-- Q19 entry point. The runner appends policy_metrics.sql and binds the reviewed design.
-- Decisions are materialized using only the approved origination feature view.
WITH
cohorts AS (
    SELECT * FROM jsonb_to_recordset(%(cohorts)s::jsonb)
        AS c(term integer, dev_start date, holdout_start date)
),
rules AS (
    SELECT * FROM jsonb_to_recordset(%(policies)s::jsonb)
        AS r(policy text, max_grade text, dti_below integer)
),
evaluation_scope AS (
    SELECT 'dev'::text AS split
),
decisions AS MATERIALIZED (
    SELECT f.loan_id, c.term AS term_months, 'full'::text AS evaluation_window, r.policy,
        COALESCE(
            (r.max_grade IS NULL OR f.grade::text COLLATE "C" <= r.max_grade)
            AND (r.dti_below IS NULL OR (f.dti >= 0 AND f.dti < r.dti_below)),
            FALSE
        ) AS retained
    FROM analytics.vw_policy_origination_features AS f
    JOIN cohorts AS c ON c.term = f.term_months
    CROSS JOIN rules AS r
    WHERE f.cohort_split = 'dev' AND f.is_mature_cohort
      AND f.issue_date >= c.dev_start AND f.issue_date < c.holdout_start
)
