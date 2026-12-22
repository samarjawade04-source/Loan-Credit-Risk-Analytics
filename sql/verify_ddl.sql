-- Read-only validation query for Phase 3, Task 2 DDL verification

SELECT schema_name
FROM information_schema.schemata
WHERE schema_name IN ('staging', 'analytics', 'audit')
ORDER BY schema_name;

SELECT table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_schema IN ('staging', 'analytics', 'audit')
ORDER BY table_schema, table_type, table_name;

SELECT table_schema, table_name, COUNT(*) AS column_count
FROM information_schema.columns
WHERE table_schema IN ('staging', 'analytics', 'audit')
GROUP BY table_schema, table_name
ORDER BY table_schema, table_name;

SELECT connamespace::regnamespace AS schema_name,
       conrelid::regclass AS table_name,
       contype,
       COUNT(*) AS constraint_count
FROM pg_constraint
WHERE connamespace::regnamespace::text IN ('staging', 'analytics', 'audit')
GROUP BY connamespace, conrelid, contype
ORDER BY 1, 2, 3;

-- Verify governance view excludes all 18 blacklisted leakage columns
SELECT column_name
FROM information_schema.columns
WHERE table_schema = 'analytics'
  AND table_name = 'vw_policy_origination_features'
  AND column_name IN (
      'loan_status_raw', 'outcome_group', 'is_resolved', 'is_charged_off',
      'is_legacy_policy', 'out_prncp', 'total_pymnt', 'total_rec_prncp',
      'total_rec_int', 'total_rec_late_fee', 'recoveries',
      'collection_recovery_fee', 'last_pymnt_date', 'next_pymnt_date',
      'last_credit_pull_date', 'gross_principal_loss_proxy',
      'net_recovery_amount', 'net_principal_loss_proxy'
  );
