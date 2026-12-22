-- Phase 3, Task 3 (deferred until AFTER bulk load): Secondary indexes
-- Authored in Task 2 for review; execute ONLY after loading analytics.fact_loans.

CREATE INDEX IF NOT EXISTS idx_fact_loans_issue_date
    ON analytics.fact_loans (issue_date);

CREATE INDEX IF NOT EXISTS idx_fact_loans_cohort_term
    ON analytics.fact_loans (term_key, cohort_split, is_mature_cohort);

CREATE INDEX IF NOT EXISTS idx_fact_loans_status
    ON analytics.fact_loans (status_key);

CREATE INDEX IF NOT EXISTS idx_fact_loans_grade
    ON analytics.fact_loans (grade_key);

CREATE INDEX IF NOT EXISTS idx_fact_loans_purpose
    ON analytics.fact_loans (purpose_key);

CREATE INDEX IF NOT EXISTS idx_fact_loans_state
    ON analytics.fact_loans (state_key);

CREATE INDEX IF NOT EXISTS idx_fact_loans_co_partial
    ON analytics.fact_loans (grade_key, issue_date)
    WHERE gross_principal_loss_proxy IS NOT NULL;
