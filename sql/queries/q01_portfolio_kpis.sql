-- Q01: Overall Portfolio KPIs (USD, exact NUMERIC(14,2) ROUND_HALF_UP)
-- Scope: All valid issued loans (n = 2,260,668); CO proxies on standard Charged Off only.
-- Techniques: JOIN, conditional aggregation (FILTER), CASE, NULLIF zero-denominator guard.
-- Note: KPI-05a is descriptive snapshot share (NOT PD); int_rate != yield; proxies != audited loss.

SELECT
    COUNT(*)                                                                  AS total_loans,
    SUM(f.loan_amnt)                                                          AS requested_loan_amnt_usd,
    SUM(f.funded_amnt)                                                        AS funded_principal_usd,
    SUM(f.out_prncp)                                                          AS out_prncp_usd,
    SUM(f.total_rec_prncp)                                                    AS total_rec_prncp_usd,
    SUM(f.recoveries)                                                         AS recoveries_all_usd,
    SUM(f.collection_recovery_fee)                                            AS collection_recovery_fee_all_usd,
    COUNT(*) FILTER (WHERE s.loan_status_raw = 'Fully Paid')                  AS fully_paid_count,
    COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off')                 AS charged_off_count,
    COUNT(*) FILTER (WHERE s.loan_status_raw = 'Default')                     AS default_status_count,
    COUNT(*) FILTER (WHERE s.is_resolved = FALSE AND s.is_legacy_policy = FALSE) AS unresolved_count,
    COUNT(*) FILTER (WHERE s.is_legacy_policy = TRUE)                         AS legacy_policy_count,
    ROUND(COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off') * 100.0
          / NULLIF(COUNT(*), 0), 4)                                           AS snapshot_co_share_pct,
    ROUND(COUNT(*) FILTER (WHERE s.loan_status_raw = 'Default') * 100.0
          / NULLIF(COUNT(*), 0), 6)                                           AS default_status_rate_pct,
    ROUND(SUM(f.int_rate * f.funded_amnt)
          / NULLIF(SUM(f.funded_amnt), 0), 4)                                 AS wavg_contractual_int_rate_pct,
    SUM(f.gross_principal_loss_proxy) FILTER (WHERE s.loan_status_raw = 'Charged Off') AS co_gross_loss_proxy_usd,
    SUM(f.recoveries) FILTER (WHERE s.loan_status_raw = 'Charged Off')        AS co_recoveries_usd,
    SUM(f.collection_recovery_fee) FILTER (WHERE s.loan_status_raw = 'Charged Off') AS co_fee_usd,
    SUM(f.net_recovery_amount) FILTER (WHERE s.loan_status_raw = 'Charged Off') AS co_net_recovery_usd,
    SUM(f.net_principal_loss_proxy) FILTER (WHERE s.loan_status_raw = 'Charged Off') AS co_net_loss_proxy_usd,
    COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off' AND f.net_principal_loss_proxy < -0.01) AS co_neg_lt_m001_cnt,
    COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off' AND f.net_principal_loss_proxy < 0)     AS co_neg_lt_0_cnt
FROM analytics.fact_loans AS f
JOIN analytics.dim_status AS s ON f.status_key = s.status_key;
