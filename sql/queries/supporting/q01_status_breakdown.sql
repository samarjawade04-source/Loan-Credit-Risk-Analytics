-- Q01 companion: Exact snapshot status breakdown for the full issued portfolio.
SELECT
    s.loan_status_raw,
    COUNT(*) AS loans,
    ROUND(COUNT(*) * 100.0 / NULLIF(SUM(COUNT(*)) OVER (), 0), 4) AS snapshot_loan_share_pct,
    SUM(f.loan_amnt) AS requested_usd,
    SUM(f.funded_amnt) AS funded_usd,
    SUM(f.out_prncp) AS out_prncp_usd
FROM analytics.fact_loans AS f
JOIN analytics.dim_status AS s ON f.status_key = s.status_key
GROUP BY s.loan_status_raw
ORDER BY s.loan_status_raw;
