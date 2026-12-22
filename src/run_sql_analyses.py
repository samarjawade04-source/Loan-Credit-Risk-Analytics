"""Reproducible read-only runner for Phase 4 analyses and supporting tables.

Executes Q01–Q18 and their approved supporting SQL against one warehouse
snapshot, exports aggregate-only CSVs, and records representative query plans.

Q19 & Q20 are strictly reserved for Phase 6 (holdout frozen).
Zero credentials or borrower-level records are exposed.
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Any

from psycopg import IsolationLevel

from db_config import PROJECT_ROOT, connect

QUERIES_DIR = PROJECT_ROOT / "sql" / "queries"
RESULTS_DIR = PROJECT_ROOT / "docs" / "sql_results"
SUMMARY_JSON = PROJECT_ROOT / "docs" / "sql_execution_summary.json"

EXPLAIN_TARGETS = {"q01", "q02", "q07", "q10", "q11", "q14", "q17", "q18"}
SUPPORTING_QUERIES = (
    "q01_status_breakdown.sql",
    "q04_dti_anomalies.sql",
    "q14_subgrade_pareto.sql",
    "q15_recovery_scenarios.sql",
)


def _cell_str(v: Any) -> str:
    if v is None:
        return ""
    return str(v)


def main() -> None:
    sql_files = sorted(QUERIES_DIR.glob("q*.sql"))
    if [path.name.split("_", 1)[0] for path in sql_files] != [f"q{i:02d}" for i in range(1, 19)]:
        raise ValueError("Expected exactly one canonical SQL file for each of Q01–Q18")
    supporting_files = [QUERIES_DIR / "supporting" / name for name in SUPPORTING_QUERIES]

    summary_rows: list[dict[str, Any]] = []
    explain_results: dict[str, dict[str, Any]] = {}
    exports: dict[Path, tuple[list[str], list[tuple[Any, ...]]]] = {}

    with connect() as conn:
        conn.read_only = True
        conn.isolation_level = IsolationLevel.REPEATABLE_READ
        with conn.cursor() as cur:
            cur.execute("SET LOCAL statement_timeout = '120s'")
            cur.execute("SET LOCAL lock_timeout = '5s'")
            for path in [*sql_files, *supporting_files]:
                qid = path.name[:3]
                sql_text = path.read_text(encoding="utf-8")
                t0 = time.perf_counter()
                cur.execute(sql_text)
                cols = [d.name for d in cur.description]
                rows = cur.fetchall()
                elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
                if {"id", "loan_id"} & set(cols):
                    raise ValueError(f"Borrower identifiers in {path.name}")

                out_csv = RESULTS_DIR / f"{path.stem}.csv"
                exports[out_csv] = (cols, rows)
                summary_rows.append({
                    "query_id": qid.upper(),
                    "sql_file": path.relative_to(PROJECT_ROOT).as_posix(),
                    "output_csv": out_csv.relative_to(PROJECT_ROOT).as_posix(),
                    "row_count": len(rows),
                    "column_count": len(cols),
                    "elapsed_ms": elapsed_ms,
                })
                print(f"{path.stem}: rows={len(rows)} cols={len(cols)} elapsed_ms={elapsed_ms}", flush=True)

                if path.parent == QUERIES_DIR and qid in EXPLAIN_TARGETS:
                    cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)\n{sql_text}")
                    plan_lines = [r[0] for r in cur.fetchall()]
                    explain_results[qid.upper()] = {
                        "top_node": plan_lines[0],
                        "planning_time": next((l for l in plan_lines if l.startswith("Planning Time:")), ""),
                        "execution_time": next((l for l in plan_lines if l.startswith("Execution Time:")), ""),
                    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    for path, (columns, rows) in exports.items():
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(columns)
            writer.writerows([_cell_str(value) for value in row] for row in rows)

    canonical_rows = summary_rows[:len(sql_files)]
    supporting_rows = summary_rows[len(sql_files):]

    payload = {
        "queries_executed": len(canonical_rows),
        "total_elapsed_ms": round(sum(r["elapsed_ms"] for r in canonical_rows), 2),
        "queries": canonical_rows,
        "supporting_queries_executed": len(supporting_rows),
        "supporting_elapsed_ms": round(sum(r["elapsed_ms"] for r in supporting_rows), 2),
        "supporting_queries": supporting_rows,
        "explain_analyze": explain_results,
    }
    SUMMARY_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"TOTAL: {len(canonical_rows)} canonical and {len(supporting_rows)} supporting queries")


if __name__ == "__main__":
    main()
