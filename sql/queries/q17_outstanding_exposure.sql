-- Q17: Outstanding Principal Exposure by Segment (KPI-04 Snapshot Balance Only)
-- Outstanding principal is NOT automatically equivalent to expected loss.
-- Techniques: JOIN, CASE grouping, window SUM() OVER share.

SELECT
    CASE
        WHEN s.loan_status_raw = 'Current' THEN 'Current'
        WHEN s.loan_status_raw = 'In Grace Period' THEN 'In Grace Period'
        WHEN s.loan_status_raw IN ('Late (16-30 days)', 'Late (31-120 days)') THEN 'Late (16-120 days)'
        WHEN s.loan_status_raw = 'Default' THEN 'Default'
        ELSE 'Other'
    END                                                                           AS exposure_bucket,
    t.term_months,
    g.grade,
    COUNT(*)                                                                      AS loans,
    SUM(f.out_prncp)                                                              AS out_prncp_usd,
    ROUND(SUM(f.out_prncp) * 100.0 / NULLIF(SUM(SUM(f.out_prncp)) OVER (), 0), 4) AS share_of_total_exposure_pct
FROM analytics.fact_loans AS f
JOIN analytics.dim_status AS s ON f.status_key = s.status_key
JOIN analytics.dim_term AS t ON f.term_key = t.term_key
JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
WHERE f.out_prncp > 0
GROUP BY exposure_bucket, t.term_months, g.grade
ORDER BY t.term_months, exposure_bucket, g.grade;
