"""Independent full-dataset validation tests for cleaned Lending Club Parquet outputs.

Strictly read-only against data/processed/ and data/raw/.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from clean_data import DEFAULT_OUT_DIR  # noqa: E402
from validate_data import (  # noqa: E402
    EXPECTED_CLEANED_RECORDS,
    EXPECTED_COHORTS,
    EXPECTED_CO_SUMS,
    EXPECTED_LTI_ELIGIBLE,
    EXPECTED_NEG_NET_LOSS_COUNT_DECIMAL,
    EXPECTED_PORTFOLIO_SUMS,
    EXPECTED_QUARANTINED_RECORDS,
    EXPECTED_STATUS_COUNTS,
    validate_cohorts_and_leakage,
    validate_financials,
    validate_ids_and_outcomes,
    validate_integrity_and_manifest,
    validate_quality_dates_and_bands,
    validate_schemas_and_counts,
)

pytestmark = pytest.mark.skipif(
    not (DEFAULT_OUT_DIR / "loans_cleaned.parquet").exists(),
    reason="Full cleaned Parquet dataset has not been generated yet.",
)


def test_production_integrity_and_manifest_hashes() -> None:
    res = validate_integrity_and_manifest(DEFAULT_OUT_DIR)
    assert res["run_id"] == "20261222T133151Z_97aedc5e"
    assert res["loans_size_bytes"] == 150_406_716
    assert res["loans_sha256"] == "893ea220dab653e0f0c318e6c1fcc1a35a234dcc0cbd939a493aa84188ec9d79"
    assert res["audit_size_bytes"] == 2_346
    assert res["audit_sha256"] == "3f1d3aafeafb262cf0aca3379d3a0cb036e99fbd0323006b5a6de424172857d0"


def test_arrow_schema_row_groups_and_quarantine_counts() -> None:
    res = validate_schemas_and_counts(DEFAULT_OUT_DIR)
    assert res["columns"] == 72
    assert res["row_groups"] == 46
    assert res["cleaned_rows"] == EXPECTED_CLEANED_RECORDS
    assert res["quarantined_rows"] == EXPECTED_QUARANTINED_RECORDS
    assert res["quarantine_classes"] == {"quarterly_funding_summary": 32, "legacy_policy_divider": 1}


def test_loan_id_uniqueness_statuses_and_nullable_outcomes() -> None:
    res = validate_ids_and_outcomes(DEFAULT_OUT_DIR)
    assert res["unique_loan_ids"] == EXPECTED_CLEANED_RECORDS
    assert res["status_counts"] == EXPECTED_STATUS_COUNTS
    assert res["legacy_policy_count"] == 2_749


def test_dq_flags_lti_dates_and_analytical_bands() -> None:
    res = validate_quality_dates_and_bands(DEFAULT_OUT_DIR)
    assert res["lti_eligible"] == EXPECTED_LTI_ELIGIBLE
    assert res["emp_length_missing"] == 146_907
    assert res["issue_date_range"] == "2007-06-01..2018-12-01"
    assert res["flags"] == {
        "flag_dti_negative": 2,
        "flag_dti_eq_999": 135,
        "flag_dti_gt_100": 2_561,
        "flag_inc_zero": 1_667,
        "flag_inc_gt_1m": 583,
        "flag_lti_undefined": 1_671,
        "flag_pull_before_issue": 2_255,
    }


def test_exact_decimal_financials_and_signed_proxies() -> None:
    res = validate_financials(DEFAULT_OUT_DIR)
    for k, exp in EXPECTED_PORTFOLIO_SUMS.items():
        assert res["portfolio_sums"][k] == str(exp)
    for k, exp in EXPECTED_CO_SUMS.items():
        assert res["charged_off_sums"][k] == str(exp)
    assert res["neg_net_loss_count_decimal"] == EXPECTED_NEG_NET_LOSS_COUNT_DECIMAL


def test_frozen_cohorts_sept_buffer_and_leakage_governance() -> None:
    res = validate_cohorts_and_leakage(DEFAULT_OUT_DIR)
    assert res["cohorts"] == EXPECTED_COHORTS
    assert res["whitelist_size"] == 26
    assert res["blacklist_size"] == 18
