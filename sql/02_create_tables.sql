-- Phase 3, Task 2: Staging, Audit, Dimension, and Fact Tables
-- Exact 72-column mapping verified against docs/source_to_target_mapping.csv
-- Preserves exact NUMERIC(14,2) precision and signed loss proxies (no >= 0 floor).

-- =============================================================================
-- 1. Staging Table (UNLOGGED bulk COPY target; exact 72 cleaned Parquet cols)
-- =============================================================================
CREATE UNLOGGED TABLE IF NOT EXISTS staging.loans_raw_clean (
    loan_id                     BIGINT          NOT NULL,
    loan_amnt                   NUMERIC(14,2)   NOT NULL,
    funded_amnt                 NUMERIC(14,2)   NOT NULL,
    funded_amnt_inv             NUMERIC(14,2)   NOT NULL,
    term_raw                    VARCHAR(16)     NOT NULL,
    int_rate                    NUMERIC(6,2)    NOT NULL,
    installment                 NUMERIC(12,2)   NOT NULL,
    grade                       CHAR(1)         NOT NULL,
    sub_grade                   CHAR(2)         NOT NULL,
    emp_length_raw              VARCHAR(16)     NULL,
    home_ownership              VARCHAR(16)     NOT NULL,
    annual_inc                  NUMERIC(14,2)   NULL,
    verification_status         VARCHAR(24)     NOT NULL,
    issue_date                  DATE            NOT NULL,
    loan_status_raw             VARCHAR(64)     NOT NULL,
    purpose                     VARCHAR(32)     NOT NULL,
    addr_state                  CHAR(2)         NOT NULL,
    dti                         NUMERIC(8,2)    NULL,
    delinq_2yrs                 SMALLINT        NULL,
    earliest_cr_line            DATE            NULL,
    fico_range_low              SMALLINT        NOT NULL,
    fico_range_high             SMALLINT        NOT NULL,
    inq_last_6mths              SMALLINT        NULL,
    open_acc                    SMALLINT        NULL,
    pub_rec                     SMALLINT        NULL,
    revol_bal                   NUMERIC(14,2)   NOT NULL,
    revol_util                  NUMERIC(8,2)    NULL,
    total_acc                   SMALLINT        NULL,
    initial_list_status         CHAR(1)         NOT NULL,
    application_type            VARCHAR(16)     NOT NULL,
    out_prncp                   NUMERIC(14,2)   NOT NULL,
    total_pymnt                 NUMERIC(14,2)   NOT NULL,
    total_rec_prncp             NUMERIC(14,2)   NOT NULL,
    total_rec_int               NUMERIC(14,2)   NOT NULL,
    total_rec_late_fee          NUMERIC(12,2)   NOT NULL,
    recoveries                  NUMERIC(14,2)   NOT NULL,
    collection_recovery_fee     NUMERIC(14,2)   NOT NULL,
    last_pymnt_date             DATE            NULL,
    next_pymnt_date             DATE            NULL,
    last_credit_pull_date       DATE            NULL,
    issue_year                  SMALLINT        NOT NULL,
    issue_month                 SMALLINT        NOT NULL,
    issue_quarter               SMALLINT        NOT NULL,
    vintage                     VARCHAR(7)      NOT NULL,
    term_months                 SMALLINT        NOT NULL,
    income_band                 VARCHAR(24)     NOT NULL,
    dti_band                    VARCHAR(32)     NOT NULL,
    loan_size_band              VARCHAR(20)     NOT NULL,
    loan_to_income_ratio        DOUBLE PRECISION NULL,
    lti_band                    VARCHAR(28)     NOT NULL,
    emp_length_clean            VARCHAR(24)     NOT NULL,
    emp_length_years            SMALLINT        NULL,
    fico_midpoint               REAL            NOT NULL,
    credit_history_months       SMALLINT        NULL,
    policy_feature_eligible     BOOLEAN         NOT NULL,
    outcome_group               VARCHAR(32)     NOT NULL,
    is_resolved                 BOOLEAN         NOT NULL,
    is_charged_off              BOOLEAN         NULL,
    is_legacy_policy            BOOLEAN         NOT NULL,
    gross_principal_loss_proxy  NUMERIC(14,2)   NULL,
    net_recovery_amount         NUMERIC(14,2)   NULL,
    net_principal_loss_proxy    NUMERIC(14,2)   NULL,
    flag_dti_negative           BOOLEAN         NOT NULL,
    flag_dti_eq_999             BOOLEAN         NOT NULL,
    flag_dti_gt_100             BOOLEAN         NOT NULL,
    flag_inc_zero               BOOLEAN         NOT NULL,
    flag_inc_gt_1m              BOOLEAN         NOT NULL,
    flag_lti_undefined          BOOLEAN         NOT NULL,
    flag_pull_before_issue      BOOLEAN         NOT NULL,
    is_mature_cohort            BOOLEAN         NOT NULL,
    cohort_split                VARCHAR(16)     NOT NULL,
    is_sept_buffer_eligible     BOOLEAN         NOT NULL
);

-- =============================================================================
-- 2. Audit Tables
-- =============================================================================
CREATE TABLE IF NOT EXISTS audit.non_loan_rows (
    source_line_number  BIGINT       PRIMARY KEY,
    chunk_index         INTEGER      NOT NULL,
    raw_id_text         TEXT         NOT NULL,
    classification      VARCHAR(64)  NOT NULL
);

CREATE TABLE IF NOT EXISTS audit.load_runs (
    load_run_id           UUID         PRIMARY KEY,
    cleaning_run_id       VARCHAR(64)  NOT NULL,
    loans_parquet_sha256  CHAR(64)     NOT NULL,
    rows_loaded           BIGINT       NOT NULL DEFAULT 0,
    status                VARCHAR(16)  NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    started_at            TIMESTAMPTZ  NOT NULL DEFAULT now(),
    completed_at          TIMESTAMPTZ  NULL,
    notes                 TEXT         NULL
);

-- =============================================================================
-- 3. Dimension Tables (Star Schema)
-- =============================================================================
CREATE TABLE IF NOT EXISTS analytics.dim_date (
    issue_date      DATE        PRIMARY KEY,
    issue_year      SMALLINT    NOT NULL CHECK (issue_year BETWEEN 2007 AND 2018),
    issue_month     SMALLINT    NOT NULL CHECK (issue_month BETWEEN 1 AND 12),
    issue_quarter   SMALLINT    NOT NULL CHECK (issue_quarter BETWEEN 1 AND 4),
    vintage         VARCHAR(7)  NOT NULL,
    CONSTRAINT chk_dim_date_first_of_month CHECK (EXTRACT(DAY FROM issue_date) = 1)
);

CREATE TABLE IF NOT EXISTS analytics.dim_grade (
    grade_key   SMALLINT    PRIMARY KEY,
    grade       CHAR(1)     NOT NULL CHECK (grade IN ('A','B','C','D','E','F','G')),
    sub_grade   CHAR(2)     NOT NULL UNIQUE CHECK (sub_grade ~ '^[A-G][1-5]$'),
    grade_rank  SMALLINT    NOT NULL UNIQUE CHECK (grade_rank BETWEEN 1 AND 35)
);

CREATE TABLE IF NOT EXISTS analytics.dim_status (
    status_key        SMALLINT     PRIMARY KEY,
    loan_status_raw   VARCHAR(64)  NOT NULL UNIQUE,
    outcome_group     VARCHAR(32)  NOT NULL,
    is_resolved       BOOLEAN      NOT NULL,
    is_charged_off    BOOLEAN      NULL,
    is_legacy_policy  BOOLEAN      NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics.dim_term (
    term_key     SMALLINT     PRIMARY KEY,
    term_raw     VARCHAR(16)  NOT NULL UNIQUE,
    term_months  SMALLINT     NOT NULL UNIQUE CHECK (term_months IN (36, 60))
);

CREATE TABLE IF NOT EXISTS analytics.dim_geography (
    state_key   SMALLINT  PRIMARY KEY,
    addr_state  CHAR(2)   NOT NULL UNIQUE CHECK (addr_state ~ '^[A-Z]{2}$')
);

CREATE TABLE IF NOT EXISTS analytics.dim_purpose (
    purpose_key  SMALLINT     PRIMARY KEY,
    purpose      VARCHAR(32)  NOT NULL UNIQUE
);

-- =============================================================================
-- 4. Fact Table (Grain: 1 row per unique issued loan)
-- =============================================================================
CREATE TABLE IF NOT EXISTS analytics.fact_loans (
    loan_id                     BIGINT           PRIMARY KEY CHECK (loan_id > 0),
    issue_date                  DATE             NOT NULL REFERENCES analytics.dim_date(issue_date),
    grade_key                   SMALLINT         NOT NULL REFERENCES analytics.dim_grade(grade_key),
    status_key                  SMALLINT         NOT NULL REFERENCES analytics.dim_status(status_key),
    term_key                    SMALLINT         NOT NULL REFERENCES analytics.dim_term(term_key),
    state_key                   SMALLINT         NOT NULL REFERENCES analytics.dim_geography(state_key),
    purpose_key                 SMALLINT         NOT NULL REFERENCES analytics.dim_purpose(purpose_key),

    -- Origination terms & borrower attributes
    loan_amnt                   NUMERIC(14,2)    NOT NULL CHECK (loan_amnt BETWEEN 500.00 AND 40000.00),
    funded_amnt                 NUMERIC(14,2)    NOT NULL CHECK (funded_amnt BETWEEN 500.00 AND 40000.00),
    funded_amnt_inv             NUMERIC(14,2)    NOT NULL CHECK (funded_amnt_inv >= 0 AND funded_amnt_inv <= 40000.00),
    int_rate                    NUMERIC(6,2)     NOT NULL CHECK (int_rate > 0 AND int_rate < 50),
    installment                 NUMERIC(12,2)    NOT NULL CHECK (installment > 0),
    emp_length_raw              VARCHAR(16)      NULL,
    home_ownership              VARCHAR(16)      NOT NULL,
    annual_inc                  NUMERIC(14,2)    NULL CHECK (annual_inc IS NULL OR annual_inc >= 0),
    verification_status         VARCHAR(24)      NOT NULL,
    dti                         NUMERIC(8,2)     NULL,
    delinq_2yrs                 SMALLINT         NULL,
    earliest_cr_line            DATE             NULL,
    fico_range_low              SMALLINT         NOT NULL CHECK (fico_range_low BETWEEN 300 AND 850),
    fico_range_high             SMALLINT         NOT NULL CHECK (fico_range_high >= fico_range_low),
    inq_last_6mths              SMALLINT         NULL,
    open_acc                    SMALLINT         NULL,
    pub_rec                     SMALLINT         NULL,
    revol_bal                   NUMERIC(14,2)    NOT NULL,
    revol_util                  NUMERIC(8,2)     NULL,
    total_acc                   SMALLINT         NULL,
    initial_list_status         CHAR(1)          NOT NULL,
    application_type            VARCHAR(16)      NOT NULL,

    -- Post-origination / outcome audit columns (STRICTLY excluded from policy whitelist view)
    out_prncp                   NUMERIC(14,2)    NOT NULL,
    total_pymnt                 NUMERIC(14,2)    NOT NULL,
    total_rec_prncp             NUMERIC(14,2)    NOT NULL,
    total_rec_int               NUMERIC(14,2)    NOT NULL,
    total_rec_late_fee          NUMERIC(12,2)    NOT NULL,
    recoveries                  NUMERIC(14,2)    NOT NULL,
    collection_recovery_fee     NUMERIC(14,2)    NOT NULL,
    last_pymnt_date             DATE             NULL,
    next_pymnt_date             DATE             NULL,
    last_credit_pull_date       DATE             NULL,

    -- Derived analytical bands & features
    income_band                 VARCHAR(24)      NOT NULL,
    dti_band                    VARCHAR(32)      NOT NULL,
    loan_size_band              VARCHAR(20)      NOT NULL,
    loan_to_income_ratio        DOUBLE PRECISION NULL,
    lti_band                    VARCHAR(28)      NOT NULL,
    emp_length_clean            VARCHAR(24)      NOT NULL,
    emp_length_years            SMALLINT         NULL,
    fico_midpoint               REAL             NOT NULL,
    credit_history_months       SMALLINT         NULL,
    policy_feature_eligible     BOOLEAN          NOT NULL,

    -- Signed financial proxies (Charged Off only; NEVER floored to zero)
    gross_principal_loss_proxy  NUMERIC(14,2)    NULL,
    net_recovery_amount         NUMERIC(14,2)    NULL,
    net_principal_loss_proxy    NUMERIC(14,2)    NULL,

    -- Data quality & frozen cohort membership flags
    flag_dti_negative           BOOLEAN          NOT NULL,
    flag_dti_eq_999             BOOLEAN          NOT NULL,
    flag_dti_gt_100             BOOLEAN          NOT NULL,
    flag_inc_zero               BOOLEAN          NOT NULL,
    flag_inc_gt_1m              BOOLEAN          NOT NULL,
    flag_lti_undefined          BOOLEAN          NOT NULL,
    flag_pull_before_issue      BOOLEAN          NOT NULL,
    is_mature_cohort            BOOLEAN          NOT NULL,
    cohort_split                VARCHAR(16)      NOT NULL CHECK (cohort_split IN ('dev', 'holdout', 'excluded')),
    is_sept_buffer_eligible     BOOLEAN          NOT NULL,

    CONSTRAINT chk_fact_issue_first_of_month CHECK (EXTRACT(DAY FROM issue_date) = 1)
);
