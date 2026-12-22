-- Append to the Q19 or Q20 cohort-specific decision CTE.
-- Outcome values enter only after origination decisions are materialized.
, scoped_outcomes AS MATERIALIZED (
    SELECT loan_id, term_months, funded_amnt, is_charged_off,
           gross_principal_loss_proxy, net_principal_loss_proxy
    FROM analytics.vw_mature_resolved_cohorts
    WHERE cohort_split = (SELECT split FROM evaluation_scope)
      AND loan_status_raw IN ('Fully Paid', 'Charged Off')
), rollup AS (
    SELECT d.term_months, d.evaluation_window, d.policy, d.retained,
        COUNT(*) AS loans,
        SUM(o.funded_amnt) AS funded_usd,
        COUNT(*) FILTER (WHERE o.is_charged_off) AS charged_off,
        SUM(o.funded_amnt) FILTER (WHERE o.is_charged_off) AS charged_off_funded_usd,
        SUM(o.funded_amnt) FILTER (WHERE NOT o.is_charged_off) AS fully_paid_funded_usd,
        SUM(o.gross_principal_loss_proxy) FILTER (WHERE o.is_charged_off) AS gross_loss_proxy_usd,
        SUM(o.net_principal_loss_proxy) FILTER (WHERE o.is_charged_off) AS net_loss_proxy_usd,
        SUM(GREATEST(o.net_principal_loss_proxy, 0.00)) FILTER (WHERE o.is_charged_off) AS capped_loss_proxy_usd,
        COUNT(*) FILTER (WHERE o.is_charged_off AND o.net_principal_loss_proxy < 0) AS negative_proxy_count
    FROM decisions AS d
    JOIN scoped_outcomes AS o ON o.loan_id = d.loan_id AND o.term_months = d.term_months
    GROUP BY d.term_months, d.evaluation_window, d.policy, d.retained
), evaluation_keys AS (
    SELECT DISTINCT term_months, evaluation_window, policy FROM rollup
)
SELECT k.term_months, k.evaluation_window, k.policy,
    CASE WHEN b.retained THEN 'retained' ELSE 'excluded' END AS decision,
    COALESCE(r.loans, 0) AS loans,
    COALESCE(r.funded_usd, 0.00) AS funded_usd,
    COALESCE(r.charged_off, 0) AS charged_off,
    COALESCE(r.charged_off_funded_usd, 0.00) AS charged_off_funded_usd,
    COALESCE(r.fully_paid_funded_usd, 0.00) AS fully_paid_funded_usd,
    COALESCE(r.gross_loss_proxy_usd, 0.00) AS gross_loss_proxy_usd,
    COALESCE(r.net_loss_proxy_usd, 0.00) AS net_loss_proxy_usd,
    COALESCE(r.capped_loss_proxy_usd, 0.00) AS capped_loss_proxy_usd,
    COALESCE(r.negative_proxy_count, 0) AS negative_proxy_count
FROM evaluation_keys AS k
CROSS JOIN (VALUES (TRUE), (FALSE)) AS b(retained)
LEFT JOIN rollup AS r ON (r.term_months, r.evaluation_window, r.policy, r.retained) =
                        (k.term_months, k.evaluation_window, k.policy, b.retained)
ORDER BY k.term_months, k.evaluation_window, k.policy, decision;
