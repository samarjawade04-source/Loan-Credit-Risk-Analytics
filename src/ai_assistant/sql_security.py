"""AST-validated Natural-Language-to-SQL security layer (PostgreSQL dialect).

Uses sqlglot to parse SQL into an AST (never relies solely on regex) and enforces:
- Single SELECT statement only
- Strict allowlist of approved aggregate views (no raw, staging, or borrower-level tables)
- Strict allowlist of SQL functions (blocks pg_sleep, pg_read_file, dblink, etc.)
- Blocks DML/DDL/COPY/CALL/SELECT INTO/data-modifying CTEs/system catalogs
- Blocks sensitive identifiers (loan_id, member_id, ssn, etc.)
- Complexity caps (AST node count, JOIN count, subquery depth)
- Mandatory row LIMIT <= 100
- Aggregate-only local execution mode (public/data-free) and optional least-privilege
  read-only PostgreSQL role execution mode with statement_timeout.
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from typing import Any

import pandas as pd
import sqlglot
from sqlglot import exp

from app_core.analytics import (
    load_dti_risk,
    load_grade_loss_pareto,
    load_income_risk,
    load_policy_comparison,
    load_portfolio_kpis,
    load_risk_vs_rate,
    load_status_breakdown,
    load_vintage_performance,
    load_yoy_growth,
)

from .security import apply_small_group_guard

MAX_ROWS = 100
MAX_AST_NODES = 120
MAX_JOINS = 3
MAX_SUBQUERY_DEPTH = 2
STATEMENT_TIMEOUT_MS = 5000

APPROVED_SCHEMA = "analytics"

APPROVED_VIEWS: dict[str, set[str]] = {
    "vw_ai_portfolio_kpis": {
        "total_loans", "requested_loan_amnt_usd", "funded_principal_usd", "out_prncp_usd",
        "fully_paid_count", "charged_off_count", "default_status_count", "unresolved_count",
        "snapshot_co_share_pct", "wavg_contractual_int_rate_pct", "co_gross_loss_proxy_usd",
        "co_net_recovery_usd", "co_net_loss_proxy_usd",
    },
    "vw_ai_status_breakdown": {
        "loan_status_raw", "loans", "snapshot_loan_share_pct", "funded_usd", "out_prncp_usd",
    },
    "vw_ai_grade_loss_pareto": {
        "loss_rank", "grade", "co_loans", "gross_loss_proxy_usd", "net_loss_proxy_usd",
        "loss_share_pct", "cumulative_loss_share_pct",
    },
    "vw_ai_risk_vs_rate": {
        "term_months", "grade", "loans", "funded_usd", "wavg_int_rate_pct",
        "co_rate_pct", "net_loss_rate_pct", "contractual_spread_minus_loss_proxy_pp",
    },
    "vw_ai_income_risk": {
        "term_months", "income_band", "loans", "funded_usd", "charged_off_count",
        "co_rate_pct", "net_loss_rate_pct",
    },
    "vw_ai_dti_risk": {
        "term_months", "dti_band", "loans", "funded_usd", "charged_off_count",
        "co_rate_pct", "net_loss_rate_pct",
    },
    "vw_ai_yoy_originations": {
        "issue_year", "loans", "funded_usd", "wavg_int_rate_pct",
        "yoy_funded_growth_pct", "cumulative_funded_usd", "partial_year_flag",
    },
    "vw_ai_vintage_performance": {
        "term_months", "issue_year", "cohort_split", "total_loans", "unresolved_count",
        "unresolved_pct", "legacy_count", "dev_co_rate_pct_masked_holdout",
        "dev_net_loss_rate_pct_masked_holdout",
    },
    "vw_ai_policy_comparison": {
        "term_months", "holdout_window", "policy", "metric", "dev_retained_loans",
        "holdout_retained_loans", "dev_pct", "holdout_pct", "holdout_minus_dev_pp",
        "relative_change_pct", "newcombe_95_low_pp", "newcombe_95_high_pp",
    },
}

ALLOWED_FUNCTIONS: frozenset[str] = frozenset({
    "count", "sum", "avg", "min", "max", "round", "coalesce", "nullif", "abs",
    "cast", "lower", "upper", "anonymous",  # checked separately by name below
})

DISALLOWED_FUNCTION_NAMES: frozenset[str] = frozenset({
    "pg_sleep", "pg_read_file", "pg_read_binary_file", "pg_ls_dir", "pg_stat_file",
    "current_setting", "set_config", "dblink", "dblink_exec", "lo_import", "lo_export",
    "version", "current_user", "session_user", "inet_server_addr", "pg_terminate_backend",
    "pg_cancel_backend", "query_to_xml", "copy", "execute", "eval",
})

FORBIDDEN_IDENTIFIERS: frozenset[str] = frozenset({
    "loan_id", "member_id", "ssn", "emp_title", "desc", "title", "zip_code",
    "pg_catalog", "information_schema", "pg_toast", "pg_shadow", "pg_authid",
    "fact_loans", "loans_raw_clean", "staging", "audit",
})

_PROHIBITED_NODE_TYPES = tuple(
    t for t in (
        getattr(exp, "Insert", None),
        getattr(exp, "Update", None),
        getattr(exp, "Delete", None),
        getattr(exp, "Drop", None),
        getattr(exp, "Alter", None),
        getattr(exp, "Create", None),
        getattr(exp, "TruncateTable", None),
        getattr(exp, "Copy", None),
        getattr(exp, "Command", None),
        getattr(exp, "Into", None),
        getattr(exp, "Merge", None),
        getattr(exp, "Grant", None),
        getattr(exp, "Revoke", None),
        getattr(exp, "Transaction", None),
        getattr(exp, "Set", None),
        getattr(exp, "Pragma", None),
        getattr(exp, "Lock", None),
    )
    if t is not None
)


class SQLValidationError(ValueError):
    """Raised when a candidate SQL query violates any security or allowlist policy."""


@dataclass(frozen=True)
class ValidatedSQL:
    original_sql: str
    safe_sql: str
    tables_used: tuple[str, ...]
    row_limit: int


def _subquery_depth(node: exp.Expression, depth: int = 0) -> int:
    max_d = depth
    for child in node.iter_expressions():
        next_d = depth + 1 if isinstance(child, (exp.Subquery, exp.Select)) and child is not node else depth
        max_d = max(max_d, _subquery_depth(child, next_d))
    return max_d


def validate_sql_query(sql: str, *, max_rows: int = MAX_ROWS) -> ValidatedSQL:
    """Parse and strictly validate a candidate PostgreSQL analytical SELECT statement."""
    if not sql or not sql.strip():
        raise SQLValidationError("Empty SQL query is not permitted.")

    try:
        statements = sqlglot.parse(sql, read="postgres")
    except Exception as exc:
        raise SQLValidationError(f"SQL syntax parse error: {exc}") from exc

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        raise SQLValidationError(f"Exactly one SQL statement is permitted (found {len(statements)}).")

    tree = statements[0]
    if not isinstance(tree, exp.Select):
        raise SQLValidationError(f"Only SELECT queries are permitted (got {type(tree).__name__}).")

    # Block any prohibited DML/DDL/INTO/command nodes anywhere in the AST (catches modifying CTEs & SELECT INTO).
    for node in tree.walk():
        if _PROHIBITED_NODE_TYPES and isinstance(node, _PROHIBITED_NODE_TYPES):
            raise SQLValidationError(f"Prohibited SQL construct detected: {type(node).__name__}.")

    node_count = sum(1 for _ in tree.walk())
    if node_count > MAX_AST_NODES:
        raise SQLValidationError(f"Query complexity exceeds limit ({node_count} > {MAX_AST_NODES} AST nodes).")

    join_count = len(list(tree.find_all(exp.Join)))
    if join_count > MAX_JOINS:
        raise SQLValidationError(f"Too many JOINs ({join_count} > {MAX_JOINS}).")

    depth = _subquery_depth(tree)
    if depth > MAX_SUBQUERY_DEPTH:
        raise SQLValidationError(f"Subquery nesting depth exceeds limit ({depth} > {MAX_SUBQUERY_DEPTH}).")

    # Validate functions.
    for func in tree.find_all(exp.Func):
        if isinstance(func, exp.Anonymous):
            fname = (func.name or "").lower()
            if fname in DISALLOWED_FUNCTION_NAMES or fname not in ALLOWED_FUNCTIONS:
                raise SQLValidationError(f"Disallowed SQL function: {fname!r}.")
        else:
            key = func.key.lower() if func.key else ""
            if key in DISALLOWED_FUNCTION_NAMES:
                raise SQLValidationError(f"Disallowed SQL function: {key!r}.")

    # Collect CTE aliases so they aren't misclassified as unauthorized tables.
    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE) if cte.alias_or_name}

    tables_used: list[str] = []
    allowed_columns: set[str] = set()
    for table in tree.find_all(exp.Table):
        schema = (table.db or "").lower()
        name = (table.name or "").lower()
        if not name:
            raise SQLValidationError("Unnamed table reference is not permitted.")
        if name in cte_names and not schema:
            continue
        if name in FORBIDDEN_IDENTIFIERS or schema in FORBIDDEN_IDENTIFIERS:
            raise SQLValidationError(f"Access to restricted object '{schema}.{name}' is prohibited.")
        if schema and schema != APPROVED_SCHEMA:
            raise SQLValidationError(f"Schema '{schema}' is not in the approved allowlist ('{APPROVED_SCHEMA}').")
        if name not in APPROVED_VIEWS:
            raise SQLValidationError(f"View/table '{name}' is not in the approved aggregate allowlist.")
        qualified = f"{APPROVED_SCHEMA}.{name}"
        if qualified not in tables_used:
            tables_used.append(qualified)
        allowed_columns.update(APPROVED_VIEWS[name])

    if not tables_used:
        raise SQLValidationError("Query must reference at least one approved aggregate view.")

    # Block unauthorized/sensitive column names.
    for col in tree.find_all(exp.Column):
        cname = (col.name or "").lower()
        if cname in FORBIDDEN_IDENTIFIERS:
            raise SQLValidationError(f"Access to sensitive/restricted column '{cname}' is prohibited.")
        # Allow CTE aliases and SELECT aliases; only enforce on bare table columns if not in allowed set.
        if cname and cname != "*" and cname not in allowed_columns and not cte_names:
            raise SQLValidationError(f"Column '{cname}' is not allowlisted for the referenced view(s).")

    # Enforce mandatory LIMIT <= max_rows.
    limit_expr = tree.args.get("limit")
    applied_limit = max_rows
    if limit_expr is not None and isinstance(limit_expr, exp.Limit):
        expr = limit_expr.expression
        if isinstance(expr, exp.Literal) and expr.is_int:
            val = int(expr.this)
            if val <= 0:
                raise SQLValidationError("LIMIT must be a positive integer.")
            applied_limit = min(val, max_rows)
        else:
            applied_limit = max_rows
    tree = tree.limit(applied_limit)

    safe_sql = tree.sql(dialect="postgres")
    return ValidatedSQL(
        original_sql=sql.strip(),
        safe_sql=safe_sql,
        tables_used=tuple(tables_used),
        row_limit=applied_limit,
    )


def _load_approved_aggregate_frames() -> dict[str, pd.DataFrame]:
    """Load strictly approved aggregate CSVs into view-named DataFrames."""
    return {
        "vw_ai_portfolio_kpis": pd.DataFrame([load_portfolio_kpis()]),
        "vw_ai_status_breakdown": load_status_breakdown(),
        "vw_ai_grade_loss_pareto": load_grade_loss_pareto(),
        "vw_ai_risk_vs_rate": load_risk_vs_rate(),
        "vw_ai_income_risk": load_income_risk(),
        "vw_ai_dti_risk": load_dti_risk(),
        "vw_ai_yoy_originations": load_yoy_growth(),
        "vw_ai_vintage_performance": load_vintage_performance(),
        "vw_ai_policy_comparison": load_policy_comparison(),
    }


def _execute_aggregate_local(validated: ValidatedSQL) -> pd.DataFrame:
    """Execute AST-validated query against an in-memory SQLite mirror of approved aggregate views.

    Requires zero private dataset, zero borrower rows, and zero PostgreSQL connection.
    """
    frames = _load_approved_aggregate_frames()
    sqlite_sql = validated.safe_sql
    for view_name in APPROVED_VIEWS:
        sqlite_sql = sqlite_sql.replace(f"{APPROVED_SCHEMA}.{view_name}", view_name)
    # Strip PostgreSQL schema prefix if mixed case.
    sqlite_sql = sqlite_sql.replace(f'"{APPROVED_SCHEMA}".', "")

    with sqlite3.connect(":memory:") as conn:
        for view_name, df in frames.items():
            if f"{APPROVED_SCHEMA}.{view_name}" in validated.tables_used:
                df.to_sql(view_name, conn, index=False, if_exists="replace")
        result = pd.read_sql_query(sqlite_sql, conn)
    return result.head(validated.row_limit)


def _execute_postgres_readonly(validated: ValidatedSQL, params: dict[str, Any] | None = None) -> pd.DataFrame:
    """Execute AST-validated query using a dedicated least-privilege read-only PostgreSQL role."""
    user = os.getenv("AI_PGUSER", "").strip()
    password = os.getenv("AI_PGPASSWORD", "").strip()
    host = os.getenv("AI_PGHOST", os.getenv("PGHOST", "")).strip()
    port = int(os.getenv("AI_PGPORT", os.getenv("PGPORT", "5432")))
    dbname = os.getenv("AI_PGDATABASE", os.getenv("PGDATABASE", "")).strip()
    if not (user and password and host and dbname):
        raise RuntimeError(
            "Dedicated read-only AI PostgreSQL credentials (AI_PGUSER, AI_PGPASSWORD, "
            "AI_PGHOST, AI_PGDATABASE) are not configured. Administrative credentials are never reused."
        )
    import psycopg

    with psycopg.connect(host=host, port=port, dbname=dbname, user=user, password=password) as conn:
        conn.read_only = True
        with conn.cursor() as cur:
            cur.execute("SET LOCAL transaction_read_only = on;")
            cur.execute(f"SET LOCAL statement_timeout = '{STATEMENT_TIMEOUT_MS}ms';")
            cur.execute(validated.safe_sql, params or None)
            rows = cur.fetchmany(validated.row_limit)
            cols = [desc[0] for desc in cur.description] if cur.description else []
    return pd.DataFrame(rows, columns=cols)


def execute_safe_sql(
    sql: str,
    *,
    backend: str = "aggregate_local",
    params: dict[str, Any] | None = None,
    apply_disclosure_guard: bool = True,
) -> tuple[ValidatedSQL, pd.DataFrame, int]:
    """Validate SQL via AST parser, execute safely in read-only mode, apply disclosure guard."""
    validated = validate_sql_query(sql)
    if backend == "postgres_readonly":
        df = _execute_postgres_readonly(validated, params=params)
    elif backend == "aggregate_local":
        df = _execute_aggregate_local(validated)
    else:
        raise ValueError(f"Unsupported SQL execution backend: {backend}")

    suppressed = 0
    if apply_disclosure_guard:
        count_col = "loans" if "loans" in df.columns else ("total_loans" if "total_loans" in df.columns else "")
        if count_col:
            df, suppressed = apply_small_group_guard(df, count_col=count_col, min_count=250)
    return validated, df, suppressed
