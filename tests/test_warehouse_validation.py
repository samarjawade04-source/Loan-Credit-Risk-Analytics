"""Read-only automated tests for PostgreSQL warehouse validation (Phase 3 Task 4)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from db_config import connect  # noqa: E402
from validate_warehouse import (  # noqa: E402
    validate_constraints_and_fks,
    validate_financials_statuses_cohorts,
    validate_id_membership,
    validate_indexes_and_explain,
    validate_rerun_protection_and_rollback,
    validate_views,
)


def _db_reachable() -> bool:
    try:
        with connect():
            return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_reachable(), reason="PostgreSQL not reachable in current environment.")


def test_exact_id_membership_and_uniqueness() -> None:
    with connect() as conn, conn.cursor() as cur:
        res = validate_id_membership(cur)
        assert res["missing_in_db"] == 0
        assert res["extra_in_db"] == 0
        assert res["duplicates"] == 0
        assert res["nulls"] == 0


def test_constraints_and_foreign_key_integrity() -> None:
    with connect() as conn, conn.cursor() as cur:
        res = validate_constraints_and_fks(cur)
        assert all(v == 0 for v in res["fk_orphans"].values())


def test_financials_statuses_and_cohorts_match_benchmarks() -> None:
    with connect() as conn, conn.cursor() as cur:
        res = validate_financials_statuses_cohorts(cur)
        assert res["portfolio_sums_exact_match"] is True
        assert res["charged_off_sums_exact_match"] is True
        assert res["neg_lt_m001"] == 85
        assert res["neg_lt_0"] == 86
        assert res["non_co_non_null_proxies"] == 0


def test_governance_views_and_leakage_protection() -> None:
    with connect() as conn, conn.cursor() as cur:
        res = validate_views(cur)
        assert res["policy_view_cols"] == 31
        assert res["leaked_cols"] == []
        assert res["mature_resolved_rows"] == 655_488


def test_indexes_and_explain_plans() -> None:
    with connect() as conn, conn.cursor() as cur:
        res = validate_indexes_and_explain(cur)
        assert len(res["indexes_present"]) == 7
        assert len(res["explain_highlights"]) == 3


def test_rerun_protection_and_rollback_safety() -> None:
    with connect() as conn:
        res = validate_rerun_protection_and_rollback(conn)
        assert res["rerun_protection_blocked"] is True
        assert res["rollback_safety_ok"] is True
        assert res["fact_rows_after"] == 2_260_668
