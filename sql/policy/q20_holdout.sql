-- Q20 entry point. Run only through the verified freeze gate in src/run_phase6.py.
-- Only retain_all and the preselected policy are bound. No candidate selection occurs here.
WITH
cohorts AS (
    SELECT * FROM jsonb_to_recordset(%(cohorts)s::jsonb)
        AS c(term integer, holdout_start date, holdout_end date, sept_end date)
),
rules AS (
    SELECT * FROM jsonb_to_recordset(%(policies)s::jsonb)
        AS r(policy text, max_grade text, dti_below integer)
),
evaluation_scope AS (
    SELECT 'holdout'::text AS split
),
decisions AS MATERIALIZED (
    SELECT f.loan_id, c.term AS term_months, w.evaluation_window, r.policy,
        COALESCE(
            (r.max_grade IS NULL OR f.grade::text COLLATE "C" <= r.max_grade)
            AND (r.dti_below IS NULL OR (f.dti >= 0 AND f.dti < r.dti_below)),
            FALSE
        ) AS retained
    FROM analytics.vw_policy_origination_features AS f
    JOIN cohorts AS c ON c.term = f.term_months
    CROSS JOIN rules AS r
    CROSS JOIN LATERAL (
        VALUES ('full', TRUE),
               ('september', f.is_sept_buffer_eligible AND f.issue_date < c.sept_end)
    ) AS w(evaluation_window, include)
    WHERE f.cohort_split = 'holdout' AND f.is_mature_cohort
      AND f.issue_date >= c.holdout_start AND f.issue_date < c.holdout_end
      AND w.include
)
