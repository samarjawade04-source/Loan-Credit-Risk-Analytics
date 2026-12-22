-- Phase 3, Task 2: Governance & Analytical Views
-- Strictly enforces origination-time whitelist vs post-origination leakage blacklist.

-- 1. Origination-time policy simulation feature view
-- Exposes loan_id (PK), issue_date (split key ONLY — never predictor), cohort flags,
-- and the 26 approved origination-time whitelist features. Zero blacklisted columns.
CREATE OR REPLACE VIEW analytics.vw_policy_origination_features AS
SELECT
    f.loan_id,
    f.issue_date,
    f.cohort_split,
    f.is_mature_cohort,
    f.is_sept_buffer_eligible,
    -- 26 approved origination-time whitelist features
    f.loan_amnt,
    f.funded_amnt,
    t.term_months,
    f.int_rate,
    f.installment,
    g.grade,
    g.sub_grade,
    f.emp_length_clean,
    f.home_ownership,
    f.annual_inc,
    f.verification_status,
    p.purpose,
    geo.addr_state,
    f.dti,
    f.delinq_2yrs,
    f.earliest_cr_line,
    f.fico_range_low,
    f.fico_range_high,
    f.inq_last_6mths,
    f.open_acc,
    f.pub_rec,
    f.revol_bal,
    f.revol_util,
    f.total_acc,
    f.initial_list_status,
    f.application_type
FROM analytics.fact_loans AS f
JOIN analytics.dim_term AS t ON f.term_key = t.term_key
JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
JOIN analytics.dim_purpose AS p ON f.purpose_key = p.purpose_key
JOIN analytics.dim_geography AS geo ON f.state_key = geo.state_key;

-- 2. Mature resolved cohort view (excludes unresolved & legacy policy loans)
CREATE OR REPLACE VIEW analytics.vw_mature_resolved_cohorts AS
SELECT
    f.*,
    d.issue_year,
    d.issue_month,
    d.issue_quarter,
    d.vintage,
    t.term_months,
    t.term_raw,
    g.grade,
    g.sub_grade,
    s.loan_status_raw,
    s.outcome_group,
    s.is_resolved,
    s.is_charged_off,
    s.is_legacy_policy,
    p.purpose,
    geo.addr_state
FROM analytics.fact_loans AS f
JOIN analytics.dim_date AS d ON f.issue_date = d.issue_date
JOIN analytics.dim_term AS t ON f.term_key = t.term_key
JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
JOIN analytics.dim_status AS s ON f.status_key = s.status_key
JOIN analytics.dim_purpose AS p ON f.purpose_key = p.purpose_key
JOIN analytics.dim_geography AS geo ON f.state_key = geo.state_key
WHERE f.is_mature_cohort = TRUE
  AND s.is_resolved = TRUE
  AND s.is_legacy_policy = FALSE;
