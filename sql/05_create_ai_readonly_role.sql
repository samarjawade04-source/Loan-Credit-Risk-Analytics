-- Least-privilege read-only PostgreSQL role & approved aggregate views for the AI assistant.
-- Review and execute manually as a PostgreSQL administrator only if enabling live DB mode.
-- Never reuse administrative or loader credentials for AI query execution.

-- 1. Create dedicated read-only login role (set a strong password outside version control).
-- CREATE ROLE ai_readonly_analyst LOGIN PASSWORD 'REPLACE_VIA_SECRET_MANAGER'
--     NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION;

-- 2. Restrict connection and query execution defaults at the role level.
-- ALTER ROLE ai_readonly_analyst SET default_transaction_read_only = on;
-- ALTER ROLE ai_readonly_analyst SET statement_timeout = '5000ms';
-- ALTER ROLE ai_readonly_analyst SET lock_timeout = '2000ms';
-- ALTER ROLE ai_readonly_analyst SET idle_in_transaction_session_timeout = '10000ms';

-- 3. Revoke broad access; grant USAGE only on analytics schema.
-- REVOKE ALL ON DATABASE loan_credit_risk FROM ai_readonly_analyst;
-- GRANT CONNECT ON DATABASE loan_credit_risk TO ai_readonly_analyst;
-- REVOKE ALL ON SCHEMA staging, audit, analytics FROM ai_readonly_analyst;
-- GRANT USAGE ON SCHEMA analytics TO ai_readonly_analyst;

-- 4. Grant SELECT strictly on approved aggregate views (NEVER on fact_loans or staging.*).
-- GRANT SELECT ON analytics.vw_ai_portfolio_kpis TO ai_readonly_analyst;
-- GRANT SELECT ON analytics.vw_ai_grade_loss_pareto TO ai_readonly_analyst;
-- GRANT SELECT ON analytics.vw_ai_risk_vs_rate TO ai_readonly_analyst;
-- GRANT SELECT ON analytics.vw_ai_income_risk TO ai_readonly_analyst;
-- GRANT SELECT ON analytics.vw_ai_dti_risk TO ai_readonly_analyst;
-- GRANT SELECT ON analytics.vw_ai_yoy_originations TO ai_readonly_analyst;
-- GRANT SELECT ON analytics.vw_ai_vintage_performance TO ai_readonly_analyst;
-- GRANT SELECT ON analytics.vw_ai_policy_comparison TO ai_readonly_analyst;
