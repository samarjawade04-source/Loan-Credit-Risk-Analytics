-- Q07: Regional Risk by State (Development Cohorts Only — Holdout Frozen)
-- Pre-aggregate state counts once, then roll up the term baseline from those counts.
WITH state_counts AS (
    SELECT
        t.term_months,
        geo.addr_state,
        COUNT(*) AS loans,
        SUM(f.funded_amnt) AS funded_usd,
        COUNT(*) FILTER (WHERE s.loan_status_raw = 'Charged Off') AS charged_off_count
    FROM analytics.fact_loans AS f
    JOIN analytics.dim_term AS t ON f.term_key = t.term_key
    JOIN analytics.dim_geography AS geo ON f.state_key = geo.state_key
    JOIN analytics.dim_status AS s ON f.status_key = s.status_key
    WHERE f.cohort_split = 'dev'
      AND s.is_resolved = TRUE
      AND s.is_legacy_policy = FALSE
    GROUP BY t.term_months, geo.addr_state
), term_rates AS (
    SELECT
        term_months,
        SUM(charged_off_count) * 100.0 / NULLIF(SUM(loans), 0) AS co_rate_pct
    FROM state_counts
    GROUP BY term_months
)
SELECT
    sc.term_months,
    sc.addr_state,
    sc.loans,
    sc.funded_usd,
    sc.charged_off_count,
    ROUND(sc.charged_off_count * 100.0 / NULLIF(sc.loans, 0), 4) AS co_rate_pct,
    ROUND(sc.charged_off_count * 100.0 / NULLIF(sc.loans, 0) - tr.co_rate_pct, 4)
        AS delta_vs_term_avg_pp,
    sc.loans < 200 AS low_sample_flag
FROM state_counts AS sc
JOIN term_rates AS tr ON tr.term_months = sc.term_months
ORDER BY sc.term_months, co_rate_pct DESC, sc.addr_state;
