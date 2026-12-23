"""Run the original and optimized Q07 plans against the same read-only snapshot."""

from __future__ import annotations

import csv
import json

from psycopg import IsolationLevel

from db_config import PROJECT_ROOT, connect
from run_sql_analyses import _cell_str


BASELINE = PROJECT_ROOT / "sql/benchmarks/q07_task2_baseline.sql"
OPTIMIZED = PROJECT_ROOT / "sql/queries/q07_regional_risk.sql"
EXPECTED = PROJECT_ROOT / "tests/fixtures/q07_task2_baseline.csv"
REPORT = PROJECT_ROOT / "docs/internal/phase4_q07_benchmark.json"


def main() -> None:
    with EXPECTED.open(encoding="utf-8", newline="") as handle:
        expected = list(csv.reader(handle))

    plans = {}
    with connect() as conn:
        conn.read_only = True
        conn.isolation_level = IsolationLevel.REPEATABLE_READ
        with conn.cursor() as cur:
            cur.execute("SET LOCAL statement_timeout = '180s'")
            cur.execute("SET LOCAL lock_timeout = '5s'")
            for key, path in (("before", BASELINE), ("after", OPTIMIZED)):
                sql = path.read_text(encoding="utf-8")
                cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)\n{sql}")
                plan = cur.fetchone()[0][0]
                plans[key] = plan
                print(f"{key}: {plan['Execution Time']:.3f} ms", flush=True)

            cur.execute(OPTIMIZED.read_text(encoding="utf-8"))
            columns = [column.name for column in cur.description]
            actual = [columns, *[[_cell_str(value) for value in row] for row in cur]]
            if len(actual) != 96 or actual != expected:
                raise ValueError("Optimized Q07 differs from the 95-row ordered Task 2 baseline")

    report = {"ordered_rows_matched": len(actual) - 1, **plans}
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
