"""Synthetic unit tests for src/clean_data.py covering all approved edge cases."""

from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from clean_data import (  # noqa: E402
    AUDIT_ARROW_SCHEMA,
    CLEANED_ARROW_SCHEMA,
    ORIGINATION_POLICY_WHITELIST,
    OUTCOME_MAP,
    POST_ORIGINATION_LEAKAGE_BLACKLIST,
    SELECTED_SOURCE_COLS,
    assign_cohort,
    assign_dti_band,
    assign_income_band,
    assign_loan_size_band,
    assign_lti_band,
    classify_non_loan_row,
    parse_decimal,
    parse_int,
    parse_mon_yyyy,
    publish_outputs_atomically,
    transform_chunk,
)


def _base_row(**overrides: str) -> dict[str, str]:
    row = {
        "id": "1001",
        "loan_amnt": "10000",
        "funded_amnt": "10000",
        "funded_amnt_inv": "10000",
        "term": "36 months",
        "int_rate": "12.50",
        "installment": "334.54",
        "grade": "B",
        "sub_grade": "B3",
        "emp_length": "5 years",
        "home_ownership": "MORTGAGE",
        "annual_inc": "60000",
        "verification_status": "Verified",
        "issue_d": "Jan-2014",
        "loan_status": "Fully Paid",
        "purpose": "debt_consolidation",
        "addr_state": "CA",
        "dti": "18.50",
        "delinq_2yrs": "0",
        "earliest_cr_line": "Jan-2004",
        "fico_range_low": "700",
        "fico_range_high": "704",
        "inq_last_6mths": "1",
        "open_acc": "8",
        "pub_rec": "0",
        "revol_bal": "5000",
        "revol_util": "35.2",
        "total_acc": "15",
        "initial_list_status": "w",
        "application_type": "Individual",
        "out_prncp": "0",
        "total_pymnt": "12000",
        "total_rec_prncp": "10000",
        "total_rec_int": "2000",
        "total_rec_late_fee": "0",
        "recoveries": "0",
        "collection_recovery_fee": "0",
        "last_pymnt_d": "Jan-2017",
        "next_pymnt_d": "",
        "last_credit_pull_d": "Mar-2019",
    }
    row.update(overrides)
    return row


def test_valid_loan_and_schema_consistency() -> None:
    df = pd.DataFrame([_base_row()], columns=SELECTED_SOURCE_COLS)
    tbl, audit, _ = transform_chunk(df, chunk_index=1, start_line_number=2, seen_ids=set())
    assert tbl.num_rows == 1
    assert len(audit) == 0
    assert tbl.schema == CLEANED_ARROW_SCHEMA
    assert len(tbl.schema) == 72


def test_verified_non_loan_row_patterns() -> None:
    assert classify_non_loan_row("Total amount funded in policy code 1: 6417608175") == "quarterly_funding_summary"
    assert classify_non_loan_row("Total amount funded in policy code 2: 0") == "quarterly_funding_summary"
    assert classify_non_loan_row("Loans that do not meet the credit policy") == "legacy_policy_divider"


def test_unexpected_malformed_non_loan_row_raises() -> None:
    with pytest.raises(ValueError, match="Unexpected non-numeric ID"):
        classify_non_loan_row("CORRUPT_HEADER_LINE")


def test_duplicate_id_across_chunks_raises() -> None:
    seen: set[int] = set()
    df = pd.DataFrame([_base_row(id="42")], columns=SELECTED_SOURCE_COLS)
    transform_chunk(df, chunk_index=1, start_line_number=2, seen_ids=seen)
    with pytest.raises(ValueError, match="Duplicate loan_id"):
        transform_chunk(df, chunk_index=2, start_line_number=50002, seen_ids=seen)


def test_invalid_numeric_raises() -> None:
    with pytest.raises(ValueError, match="Invalid decimal"):
        parse_decimal("not_a_number", field_name="loan_amnt", allow_null=False)


def test_invalid_and_missing_dates() -> None:
    assert parse_mon_yyyy("Jun-2007", field_name="issue_d", allow_null=False) == date(2007, 6, 1)
    assert parse_mon_yyyy("", field_name="last_pymnt_d", allow_null=True) is None
    with pytest.raises(ValueError, match="Invalid Mon-YYYY"):
        parse_mon_yyyy("2015-01-01", field_name="issue_d", allow_null=False)


def test_all_nine_loan_statuses_and_nullable_outcomes() -> None:
    rows = [_base_row(id=str(i), loan_status=st) for i, st in enumerate(OUTCOME_MAP.keys(), start=1)]
    df = pd.DataFrame(rows, columns=SELECTED_SOURCE_COLS)
    tbl, _, _ = transform_chunk(df, chunk_index=1, start_line_number=2, seen_ids=set())
    d = {r["loan_status_raw"]: r for r in tbl.to_pylist()}
    assert d["Fully Paid"]["is_charged_off"] is False
    assert d["Charged Off"]["is_charged_off"] is True
    for st in ("Current", "Default", "In Grace Period", "Late (16-30 days)", "Late (31-120 days)"):
        assert d[st]["is_resolved"] is False
        assert d[st]["is_charged_off"] is None
    for st in ("Does not meet the credit policy. Status:Fully Paid", "Does not meet the credit policy. Status:Charged Off"):
        assert d[st]["is_legacy_policy"] is True
        assert d[st]["is_charged_off"] is None


def test_dti_anomalies_flagged_and_preserved() -> None:
    rows = [
        _base_row(id="1", dti="-1.0"),
        _base_row(id="2", dti="999.0"),
        _base_row(id="3", dti="120.5"),
    ]
    tbl, _, _ = transform_chunk(pd.DataFrame(rows), chunk_index=1, start_line_number=2, seen_ids=set())
    out = tbl.to_pylist()
    assert out[0]["flag_dti_negative"] is True and out[0]["dti_band"] == "Negative / Missing"
    assert out[1]["flag_dti_eq_999"] is True and out[1]["flag_dti_gt_100"] is True
    assert out[2]["flag_dti_gt_100"] is True and out[2]["dti"] == Decimal("120.50")


def test_zero_and_missing_annual_inc_and_lti_eligibility() -> None:
    rows = [
        _base_row(id="1", annual_inc="0"),
        _base_row(id="2", annual_inc=""),
        _base_row(id="3", annual_inc="50000", funded_amnt="10000"),
    ]
    tbl, _, stats = transform_chunk(pd.DataFrame(rows), chunk_index=1, start_line_number=2, seen_ids=set())
    out = tbl.to_pylist()
    assert out[0]["flag_inc_zero"] is True and out[0]["loan_to_income_ratio"] is None and out[0]["flag_lti_undefined"] is True
    assert out[1]["annual_inc"] is None and out[1]["loan_to_income_ratio"] is None
    assert out[2]["loan_to_income_ratio"] == pytest.approx(0.20)
    assert stats["lti_eligible_count"] == 1


def test_band_boundaries() -> None:
    assert assign_income_band(Decimal("0")) == "Zero / Missing"
    assert assign_income_band(Decimal("29999.99")) == "< $30k"
    assert assign_income_band(Decimal("30000")) == "$30k–$49.9k"
    assert assign_income_band(Decimal("150000")) == "$150k+"
    assert assign_dti_band(Decimal("9.99")) == "< 10%"
    assert assign_dti_band(Decimal("10.00")) == "10%–19.9%"
    assert assign_dti_band(Decimal("100.00")) == ">= 100% / Anomaly (incl. 999)"
    assert assign_loan_size_band(Decimal("4999.99")) == "< $5k"
    assert assign_loan_size_band(Decimal("5000")) == "$5k–$9.9k"
    assert assign_loan_size_band(Decimal("25000")) == "$25k–$40k"
    assert assign_lti_band(None) == "Undefined (inc <= 0 / NULL)"
    assert assign_lti_band(0.099) == "< 0.10"
    assert assign_lti_band(0.40) == "0.40+"


def test_negative_net_loss_proxy_preserved() -> None:
    row = _base_row(
        id="9",
        loan_status="Charged Off",
        funded_amnt="10000.00",
        total_rec_prncp="9500.00",
        recoveries="800.00",
        collection_recovery_fee="100.00",
    )
    tbl, _, stats = transform_chunk(pd.DataFrame([row]), chunk_index=1, start_line_number=2, seen_ids=set())
    rec = tbl.to_pylist()[0]
    assert rec["gross_principal_loss_proxy"] == Decimal("500.00")
    assert rec["net_recovery_amount"] == Decimal("700.00")
    assert rec["net_principal_loss_proxy"] == Decimal("-200.00")
    assert stats["co_neg_net_loss_count"] == 1


def test_financial_rounding_half_up() -> None:
    assert parse_decimal("10.005", field_name="x", allow_null=False) == Decimal("10.01")


def test_cohort_boundaries_and_holdout_separation() -> None:
    assert assign_cohort(36, date(2014, 12, 1)) == (True, "dev", True)
    assert assign_cohort(36, date(2015, 9, 1)) == (True, "holdout", True)
    assert assign_cohort(36, date(2015, 10, 1)) == (True, "holdout", False)
    assert assign_cohort(36, date(2016, 1, 1)) == (False, "excluded", False)
    assert assign_cohort(60, date(2012, 12, 1)) == (True, "dev", True)
    assert assign_cohort(60, date(2013, 9, 1)) == (True, "holdout", True)
    assert assign_cohort(60, date(2013, 10, 1)) == (True, "holdout", False)
    assert assign_cohort(60, date(2014, 1, 1)) == (False, "excluded", False)


def test_feature_leakage_prevention() -> None:
    overlap = ORIGINATION_POLICY_WHITELIST & POST_ORIGINATION_LEAKAGE_BLACKLIST
    assert overlap == frozenset()


def test_failed_run_removes_stale_manifest(tmp_path: Path) -> None:
    final_loans = tmp_path / "loans_cleaned.parquet"
    final_audit = tmp_path / "audit_non_loan_rows.parquet"
    manifest_path = tmp_path / "cleaning_run_manifest.json"
    manifest_path.write_text(json.dumps({"status": "SUCCESS", "run_id": "old"}), encoding="utf-8")
    tmp_loans = tmp_path / "loans.tmp"
    tmp_loans.write_bytes(b"new_data")
    missing_audit = tmp_path / "does_not_exist.tmp"
    with pytest.raises(FileNotFoundError):
        publish_outputs_atomically(
            tmp_loans=tmp_loans,
            tmp_audit=missing_audit,
            final_loans=final_loans,
            final_audit=final_audit,
            manifest_path=manifest_path,
            manifest_payload={"status": "SUCCESS", "run_id": "new"},
        )
    assert not manifest_path.exists()


def test_deterministic_transformation() -> None:
    df = pd.DataFrame([_base_row(id="1"), _base_row(id="2", loan_status="Charged Off", recoveries="100", collection_recovery_fee="15")])
    t1, a1, s1 = transform_chunk(df, chunk_index=1, start_line_number=2, seen_ids=set())
    t2, a2, s2 = transform_chunk(df, chunk_index=1, start_line_number=2, seen_ids=set())
    assert t1.equals(t2)
    assert a1 == a2
    assert s1 == s2


def test_quarantine_metadata_in_transform_chunk() -> None:
    rows = [
        _base_row(id="101"),
        _base_row(id="Total amount funded in policy code 1: 6417608175"),
        _base_row(id="Loans that do not meet the credit policy"),
        _base_row(id="102"),
    ]
    tbl, audit, _ = transform_chunk(
        pd.DataFrame(rows, columns=SELECTED_SOURCE_COLS),
        chunk_index=3,
        start_line_number=500,
        seen_ids=set(),
    )
    assert tbl.num_rows == 2
    assert [r["loan_id"] for r in tbl.to_pylist()] == [101, 102]
    assert audit == [
        {
            "source_line_number": 501,
            "chunk_index": 3,
            "raw_id_text": "Total amount funded in policy code 1: 6417608175",
            "classification": "quarterly_funding_summary",
        },
        {
            "source_line_number": 502,
            "chunk_index": 3,
            "raw_id_text": "Loans that do not meet the credit policy",
            "classification": "legacy_policy_divider",
        },
    ]
    audit_tbl = pa.Table.from_pylist(audit, schema=AUDIT_ARROW_SCHEMA)
    assert audit_tbl.schema == AUDIT_ARROW_SCHEMA


def test_unexpected_loan_status_term_and_missing_columns_raise() -> None:
    with pytest.raises(ValueError, match="Unexpected loan_status"):
        transform_chunk(pd.DataFrame([_base_row(loan_status="Unknown Status")]), chunk_index=1, start_line_number=2, seen_ids=set())
    with pytest.raises(ValueError, match="Unexpected term value"):
        transform_chunk(pd.DataFrame([_base_row(term="48 months")]), chunk_index=1, start_line_number=2, seen_ids=set())
    df_missing = pd.DataFrame([_base_row()]).drop(columns=["funded_amnt"])
    with pytest.raises(ValueError, match="missing required source columns"):
        transform_chunk(df_missing, chunk_index=1, start_line_number=2, seen_ids=set())


def test_parse_int_and_decimal_null_and_invalid_edge_cases() -> None:
    assert parse_decimal(None, field_name="dti", allow_null=True) is None
    assert parse_decimal("", field_name="dti", allow_null=True) is None
    assert parse_decimal("10.004", field_name="x", allow_null=False) == Decimal("10.00")
    assert parse_decimal("-10.005", field_name="x", allow_null=False) == Decimal("-10.01")
    with pytest.raises(ValueError, match="Unexpected null"):
        parse_decimal(None, field_name="loan_amnt", allow_null=False)
    with pytest.raises(ValueError, match="Unexpected empty string"):
        parse_decimal("   ", field_name="loan_amnt", allow_null=False)

    assert parse_int("12.0", field_name="open_acc", allow_null=True) == 12
    assert parse_int("", field_name="open_acc", allow_null=True) is None
    assert parse_int(None, field_name="open_acc", allow_null=True) is None
    with pytest.raises(ValueError, match="Unexpected null"):
        parse_int(None, field_name="fico_range_low", allow_null=False)
    with pytest.raises(ValueError, match="Unexpected empty string"):
        parse_int("", field_name="fico_range_low", allow_null=False)
    with pytest.raises(ValueError, match="Invalid integer"):
        parse_int("abc", field_name="open_acc", allow_null=True)
    with pytest.raises(ValueError, match="Non-integral value"):
        parse_int("12.5", field_name="open_acc", allow_null=True)


def test_date_precision_pull_before_issue_and_credit_history_months() -> None:
    with pytest.raises(ValueError, match="Unexpected empty date"):
        parse_mon_yyyy("", field_name="issue_d", allow_null=False)
    with pytest.raises(ValueError, match="Unexpected null date"):
        parse_mon_yyyy(None, field_name="issue_d", allow_null=False)
    with pytest.raises(ValueError, match="Invalid Mon-YYYY"):
        parse_mon_yyyy("Foo-2015", field_name="issue_d", allow_null=False)

    rows = [
        _base_row(id="1", issue_d="Jun-2014", earliest_cr_line="Jun-2004", last_credit_pull_d="May-2014"),
        _base_row(id="2", issue_d="Jun-2014", earliest_cr_line="", last_credit_pull_d="Jun-2014"),
    ]
    tbl, _, _ = transform_chunk(pd.DataFrame(rows, columns=SELECTED_SOURCE_COLS), chunk_index=1, start_line_number=2, seen_ids=set())
    out = tbl.to_pylist()
    assert out[0]["issue_date"] == date(2014, 6, 1) and out[0]["issue_date"].day == 1
    assert out[0]["issue_year"] == 2014 and out[0]["issue_month"] == 6 and out[0]["issue_quarter"] == 2
    assert out[0]["vintage"] == "2014-Q2"
    assert out[0]["credit_history_months"] == 120
    assert out[0]["flag_pull_before_issue"] is True
    assert out[1]["earliest_cr_line"] is None and out[1]["credit_history_months"] is None
    assert out[1]["flag_pull_before_issue"] is False


def test_extreme_income_and_missing_values_not_zeroed() -> None:
    rows = [
        _base_row(id="1", annual_inc="1000000.00"),
        _base_row(id="2", annual_inc="1000000.01"),
        _base_row(id="3", annual_inc="110000000.00"),
        _base_row(
            id="4",
            annual_inc="",
            dti="",
            revol_util="",
            delinq_2yrs="",
            inq_last_6mths="",
            open_acc="",
            pub_rec="",
            total_acc="",
            emp_length="",
            loan_status="Current",
        ),
    ]
    tbl, _, _ = transform_chunk(pd.DataFrame(rows, columns=SELECTED_SOURCE_COLS), chunk_index=1, start_line_number=2, seen_ids=set())
    out = tbl.to_pylist()
    assert out[0]["flag_inc_gt_1m"] is False
    assert out[1]["flag_inc_gt_1m"] is True
    assert out[2]["flag_inc_gt_1m"] is True and out[2]["annual_inc"] == Decimal("110000000.00")
    missing = out[3]
    for nullable_col in (
        "annual_inc", "dti", "revol_util", "delinq_2yrs", "inq_last_6mths",
        "open_acc", "pub_rec", "total_acc", "emp_length_raw", "emp_length_years",
        "loan_to_income_ratio", "is_charged_off",
        "gross_principal_loss_proxy", "net_recovery_amount", "net_principal_loss_proxy",
    ):
        assert missing[nullable_col] is None, f"Expected None for {nullable_col}"
    assert missing["emp_length_clean"] == "Unknown / Missing"
    assert missing["dti_band"] == "Negative / Missing"
    assert missing["income_band"] == "Zero / Missing"
    assert missing["lti_band"] == "Undefined (inc <= 0 / NULL)"
    assert missing["flag_inc_zero"] is False
    assert missing["flag_lti_undefined"] is True
    assert missing["flag_dti_negative"] is False
    assert missing["flag_dti_eq_999"] is False
    assert missing["flag_dti_gt_100"] is False


def test_all_analytical_band_boundaries_complete() -> None:
    # Income bands
    for val, expected in [
        (None, "Zero / Missing"),
        (Decimal("-5.00"), "Zero / Missing"),
        (Decimal("0.00"), "Zero / Missing"),
        (Decimal("29999.99"), "< $30k"),
        (Decimal("30000.00"), "$30k–$49.9k"),
        (Decimal("49999.99"), "$30k–$49.9k"),
        (Decimal("50000.00"), "$50k–$74.9k"),
        (Decimal("74999.99"), "$50k–$74.9k"),
        (Decimal("75000.00"), "$75k–$99.9k"),
        (Decimal("99999.99"), "$75k–$99.9k"),
        (Decimal("100000.00"), "$100k–$149.9k"),
        (Decimal("149999.99"), "$100k–$149.9k"),
        (Decimal("150000.00"), "$150k+"),
    ]:
        assert assign_income_band(val) == expected, f"income={val}"

    # DTI bands
    for val, expected in [
        (None, "Negative / Missing"),
        (Decimal("-1.00"), "Negative / Missing"),
        (Decimal("0.00"), "< 10%"),
        (Decimal("9.99"), "< 10%"),
        (Decimal("10.00"), "10%–19.9%"),
        (Decimal("19.99"), "10%–19.9%"),
        (Decimal("20.00"), "20%–29.9%"),
        (Decimal("29.99"), "20%–29.9%"),
        (Decimal("30.00"), "30%–39.9%"),
        (Decimal("39.99"), "30%–39.9%"),
        (Decimal("40.00"), "40%–99.9%"),
        (Decimal("99.99"), "40%–99.9%"),
        (Decimal("100.00"), ">= 100% / Anomaly (incl. 999)"),
        (Decimal("999.00"), ">= 100% / Anomaly (incl. 999)"),
    ]:
        assert assign_dti_band(val) == expected, f"dti={val}"

    # Loan size bands
    for val, expected in [
        (Decimal("500.00"), "< $5k"),
        (Decimal("4999.99"), "< $5k"),
        (Decimal("5000.00"), "$5k–$9.9k"),
        (Decimal("9999.99"), "$5k–$9.9k"),
        (Decimal("10000.00"), "$10k–$14.9k"),
        (Decimal("14999.99"), "$10k–$14.9k"),
        (Decimal("15000.00"), "$15k–$24.9k"),
        (Decimal("24999.99"), "$15k–$24.9k"),
        (Decimal("25000.00"), "$25k–$40k"),
        (Decimal("40000.00"), "$25k–$40k"),
    ]:
        assert assign_loan_size_band(val) == expected, f"loan_size={val}"

    # LTI bands
    for val, expected in [
        (None, "Undefined (inc <= 0 / NULL)"),
        (0.0999, "< 0.10"),
        (0.10, "0.10–0.19"),
        (0.1999, "0.10–0.19"),
        (0.20, "0.20–0.29"),
        (0.2999, "0.20–0.29"),
        (0.30, "0.30–0.39"),
        (0.3999, "0.30–0.39"),
        (0.40, "0.40+"),
        (1.50, "0.40+"),
    ]:
        assert assign_lti_band(val) == expected, f"lti={val}"


def test_all_outcome_group_mappings_and_proxy_nullability() -> None:
    expected_groups = {
        "Fully Paid": "resolved_good",
        "Charged Off": "resolved_charged_off",
        "Default": "unresolved_default_status",
        "Current": "unresolved_active",
        "In Grace Period": "unresolved_delinquent",
        "Late (16-30 days)": "unresolved_delinquent",
        "Late (31-120 days)": "unresolved_delinquent",
        "Does not meet the credit policy. Status:Fully Paid": "legacy_policy_fully_paid",
        "Does not meet the credit policy. Status:Charged Off": "legacy_policy_charged_off",
    }
    assert OUTCOME_MAP == expected_groups
    rows = [_base_row(id=str(i), loan_status=st) for i, st in enumerate(expected_groups, start=1)]
    tbl, _, _ = transform_chunk(pd.DataFrame(rows, columns=SELECTED_SOURCE_COLS), chunk_index=1, start_line_number=2, seen_ids=set())
    for rec in tbl.to_pylist():
        st = rec["loan_status_raw"]
        assert rec["outcome_group"] == expected_groups[st]
        if st == "Charged Off":
            assert rec["gross_principal_loss_proxy"] is not None
            assert rec["net_recovery_amount"] is not None
            assert rec["net_principal_loss_proxy"] is not None
        else:
            assert rec["gross_principal_loss_proxy"] is None
            assert rec["net_recovery_amount"] is None
            assert rec["net_principal_loss_proxy"] is None


def test_negative_net_loss_threshold_and_extended_cohort_boundaries() -> None:
    # Net loss of -0.01 is NOT counted as < -0.01; -0.02 IS counted
    rows = [
        _base_row(id="1", loan_status="Charged Off", funded_amnt="1000.00", total_rec_prncp="1000.00", recoveries="0.01", collection_recovery_fee="0.00"),
        _base_row(id="2", loan_status="Charged Off", funded_amnt="1000.00", total_rec_prncp="1000.00", recoveries="0.02", collection_recovery_fee="0.00"),
    ]
    tbl, _, stats = transform_chunk(pd.DataFrame(rows, columns=SELECTED_SOURCE_COLS), chunk_index=1, start_line_number=2, seen_ids=set())
    out = tbl.to_pylist()
    assert out[0]["net_principal_loss_proxy"] == Decimal("-0.01")
    assert out[1]["net_principal_loss_proxy"] == Decimal("-0.02")
    assert stats["co_neg_net_loss_count"] == 1

    # Extended cohort boundaries including invalid term
    assert assign_cohort(36, date(2010, 12, 1)) == (False, "excluded", False)
    assert assign_cohort(36, date(2011, 1, 1)) == (True, "dev", True)
    assert assign_cohort(36, date(2015, 1, 1)) == (True, "holdout", True)
    assert assign_cohort(36, date(2015, 12, 1)) == (True, "holdout", False)
    assert assign_cohort(60, date(2010, 12, 1)) == (False, "excluded", False)
    assert assign_cohort(60, date(2011, 1, 1)) == (True, "dev", True)
    assert assign_cohort(60, date(2013, 1, 1)) == (True, "holdout", True)
    assert assign_cohort(60, date(2013, 12, 1)) == (True, "holdout", False)
    with pytest.raises(ValueError, match="Unsupported term_months"):
        assign_cohort(48, date(2014, 1, 1))


def test_required_leakage_columns_blacklisted() -> None:
    must_be_blacklisted = {
        "loan_status_raw",
        "outcome_group",
        "is_resolved",
        "is_charged_off",
        "is_legacy_policy",
        "out_prncp",
        "total_pymnt",
        "total_rec_prncp",
        "total_rec_int",
        "total_rec_late_fee",
        "recoveries",
        "collection_recovery_fee",
        "last_pymnt_date",
        "next_pymnt_date",
        "last_credit_pull_date",
        "gross_principal_loss_proxy",
        "net_recovery_amount",
        "net_principal_loss_proxy",
    }
    assert must_be_blacklisted.issubset(POST_ORIGINATION_LEAKAGE_BLACKLIST)
    assert ORIGINATION_POLICY_WHITELIST.isdisjoint(must_be_blacklisted)
    assert "loan_id" not in ORIGINATION_POLICY_WHITELIST
    assert "issue_date" not in ORIGINATION_POLICY_WHITELIST


def test_publish_failure_during_manifest_write_leaves_no_success_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    final_loans = tmp_path / "loans_cleaned.parquet"
    final_audit = tmp_path / "audit_non_loan_rows.parquet"
    manifest_path = tmp_path / "cleaning_run_manifest.json"
    manifest_path.write_text(json.dumps({"status": "SUCCESS", "run_id": "old"}), encoding="utf-8")
    tmp_loans = tmp_path / "loans.tmp"
    tmp_audit = tmp_path / "audit.tmp"
    tmp_loans.write_bytes(b"new_loans")
    tmp_audit.write_bytes(b"new_audit")

    def boom(*_args: object, **_kwargs: object) -> None:
        raise OSError("Simulated disk full during manifest write")

    monkeypatch.setattr(json, "dump", boom)
    with pytest.raises(OSError, match="Simulated disk full"):
        publish_outputs_atomically(
            tmp_loans=tmp_loans,
            tmp_audit=tmp_audit,
            final_loans=final_loans,
            final_audit=final_audit,
            manifest_path=manifest_path,
            manifest_payload={"status": "SUCCESS", "run_id": "new"},
        )
    assert not manifest_path.exists()
    assert not manifest_path.with_suffix(".json.tmp").exists()
    assert not tmp_loans.exists()
    assert not tmp_audit.exists()


@pytest.mark.parametrize("unicode_id", ["١٢٣", "²", "１００１"])
def test_non_ascii_unicode_digit_id_rejected(unicode_id: str) -> None:
    df = pd.DataFrame([_base_row(id=unicode_id)], columns=SELECTED_SOURCE_COLS)
    with pytest.raises(ValueError, match="Unexpected non-numeric ID"):
        transform_chunk(df, chunk_index=1, start_line_number=2, seen_ids=set())
