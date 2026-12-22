"""Execute approved Phase 3 Task 2 DDL scripts (01-03) and verify warehouse objects.

Does NOT load production data and does NOT execute deferred sql/04_create_indexes.sql.
Credentials are loaded strictly from local .env via src/db_config.py (never logged).
"""

from __future__ import annotations

import json
from pathlib import Path

from db_config import PROJECT_ROOT, connect

DDL_FILES = (
    "sql/01_create_schemas.sql",
    "sql/02_create_tables.sql",
    "sql/03_create_views.sql",
)


def main() -> None:
    with connect() as conn:
        with conn.cursor() as cur:
            for rel in DDL_FILES:
                sql_text = (PROJECT_ROOT / rel).read_text(encoding="utf-8")
                cur.execute(sql_text)
                print(f"EXECUTED: {rel}")
        conn.commit()

        with conn.cursor() as cur:
            cur.execute(
                "SELECT schema_name FROM information_schema.schemata "
                "WHERE schema_name IN ('staging', 'analytics', 'audit') ORDER BY 1"
            )
            schemas = [r[0] for r in cur.fetchall()]

            cur.execute(
                "SELECT table_schema, table_name, table_type FROM information_schema.tables "
                "WHERE table_schema IN ('staging', 'analytics', 'audit') ORDER BY 1, 3, 2"
            )
            tables = [{"schema": r[0], "name": r[1], "type": r[2]} for r in cur.fetchall()]

            cur.execute(
                "SELECT table_schema, table_name, COUNT(*) FROM information_schema.columns "
                "WHERE table_schema IN ('staging', 'analytics', 'audit') GROUP BY 1, 2 ORDER BY 1, 2"
            )
            col_counts = [{"table": f"{r[0]}.{r[1]}", "columns": r[2]} for r in cur.fetchall()]

            cur.execute(
                "SELECT connamespace::regnamespace::text, conrelid::regclass::text, contype, COUNT(*) "
                "FROM pg_constraint WHERE connamespace::regnamespace::text IN ('staging', 'analytics', 'audit') "
                "GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"
            )
            constraints = [
                {"schema": r[0], "table": r[1], "type": r[2], "count": r[3]}
                for r in cur.fetchall()
            ]

            cur.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'analytics' AND table_name = 'vw_policy_origination_features' "
                "AND column_name IN ("
                "'loan_status_raw','outcome_group','is_resolved','is_charged_off',"
                "'is_legacy_policy','out_prncp','total_pymnt','total_rec_prncp',"
                "'total_rec_int','total_rec_late_fee','recoveries',"
                "'collection_recovery_fee','last_pymnt_date','next_pymnt_date',"
                "'last_credit_pull_date','gross_principal_loss_proxy',"
                "'net_recovery_amount','net_principal_loss_proxy')"
            )
            leakage_cols = [r[0] for r in cur.fetchall()]

            print(json.dumps({
                "schemas": schemas,
                "tables_and_views": tables,
                "column_counts": col_counts,
                "constraints": constraints,
                "leakage_cols_in_policy_view": leakage_cols,
            }, indent=2))


if __name__ == "__main__":
    main()
