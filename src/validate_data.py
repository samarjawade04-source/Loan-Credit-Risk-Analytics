"""Read-only full-dataset validation checks for cleaned Lending Club Parquet outputs.

Validates data/processed/loans_cleaned.parquet, audit_non_loan_rows.parquet, and
cleaning_run_manifest.json against approved DECIMAL(14,2) ROUND_HALF_UP expectations
independently verified from the raw source CSV, using bounded columnar/batch reads.

Usage:
  .venv\\Scripts\\python.exe src\\validate_data.py
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import pyarrow.compute as pc
import pyarrow.parquet as pq

from clean_data import (
    AUDIT_ARROW_SCHEMA,
    CLEANED_ARROW_SCHEMA,
    DEFAULT_OUT_DIR,
    EXPECTED_RAW_SHA256,
    EXPECTED_RAW_SIZE_BYTES,
    ORIGINATION_POLICY_WHITELIST,
    OUTCOME_MAP,
    POST_ORIGINATION_LEAKAGE_BLACKLIST,
    SCHEMA_VERSION,
    compute_sha256,
)

# Verified Phase 1 structural expectations
EXPECTED_RAW_RECORDS = 2_260_701
EXPECTED_CLEANED_RECORDS = 2_260_668
EXPECTED_QUARANTINED_RECORDS = 33
EXPECTED_LTI_ELIGIBLE = 2_258_997
EXPECTED_LEGACY_POLICY = 2_749
EXPECTED_ROW_GROUPS = 46

EXPECTED_QUARANTINE_CLASSES: dict[str, int] = {
    "quarterly_funding_summary": 32,
    "legacy_policy_divider": 1,
}

EXPECTED_STATUS_COUNTS: dict[str, int] = {
    "Fully Paid": 1_076_751,
    "Current": 878_317,
    "Charged Off": 268_559,
    "Late (31-120 days)": 21_467,
    "In Grace Period": 8_436,
    "Late (16-30 days)": 4_349,
    "Does not meet the credit policy. Status:Fully Paid": 1_988,
    "Does not meet the credit policy. Status:Charged Off": 761,
    "Default": 40,
}

# Approved DECIMAL(14,2) ROUND_HALF_UP expectations (independently verified from raw CSV)
EXPECTED_PORTFOLIO_SUMS: dict[str, Decimal] = {
    "loan_amnt": Decimal("34016115925.00"),
    "funded_amnt": Decimal("34004208600.00"),
    "out_prncp": Decimal("9510384856.44"),
    "total_rec_prncp": Decimal("21489393643.58"),
    "recoveries": Decimal("325262956.86"),
    "collection_recovery_fee": Decimal("54216630.84"),
}

EXPECTED_CO_SUMS: dict[str, Decimal] = {
    "gross_principal_loss_proxy": Decimal("2999584427.15"),
    "recoveries": Decimal("324810542.55"),
    "collection_recovery_fee": Decimal("54121697.95"),
    "net_recovery_amount": Decimal("270688844.60"),
    "net_principal_loss_proxy": Decimal("2728895582.55"),
}

# Historical Phase 1 unrounded/float64 benchmarks preserved for traceability
HISTORICAL_PHASE1_UNROUNDED: dict[str, str] = {
    "portfolio_collection_recovery_fee_raw_sum": "54216619.196082183405735550",
    "co_collection_recovery_fee_raw_sum": "54121686.288082061206533746",
    "co_recoveries_raw_sum": "324810542.54536313085114",
    "co_fee_rounding_delta_round_half_up": "11.661917938793466254",
    "co_neg_net_loss_count_float64_artifact": "86",
}

EXPECTED_NEG_NET_LOSS_COUNT_DECIMAL = 85

EXPECTED_FLAGS: dict[str, int] = {
    "flag_dti_negative": 2,
    "flag_dti_eq_999": 135,
    "flag_dti_gt_100": 2_561,
    "flag_inc_zero": 1_667,
    "flag_inc_gt_1m": 583,
    "flag_lti_undefined": 1_671,
    "flag_pull_before_issue": 2_255,
}

ALLOWED_INCOME_BANDS: frozenset[str] = frozenset({
    "Zero / Missing", "< $30k", "$30k–$49.9k", "$50k–$74.9k",
    "$75k–$99.9k", "$100k–$149.9k", "$150k+",
})
ALLOWED_DTI_BANDS: frozenset[str] = frozenset({
    "Negative / Missing", "< 10%", "10%–19.9%", "20%–29.9%",
    "30%–39.9%", "40%–99.9%", ">= 100% / Anomaly (incl. 999)",
})
ALLOWED_LOAN_SIZE_BANDS: frozenset[str] = frozenset({
    "< $5k", "$5k–$9.9k", "$10k–$14.9k", "$15k–$24.9k", "$25k–$40k",
})
ALLOWED_LTI_BANDS: frozenset[str] = frozenset({
    "Undefined (inc <= 0 / NULL)", "< 0.10", "0.10–0.19",
    "0.20–0.29", "0.30–0.39", "0.40+",
})

EXPECTED_COHORTS: dict[str, int] = {
    "36m_dev": 320_563,
    "36m_holdout": 283_173,
    "36m_holdout_resolved": 283_026,
    "36m_sept_holdout": 194_363,
    "60m_dev": 17_517,
    "60m_holdout": 34_392,
    "60m_holdout_resolved": 34_382,
    "60m_sept_holdout": 22_503,
    "excluded": 1_605_023,
}


def validate_integrity_and_manifest(out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    """Verify artifacts exist, manifest status/schema/hashes match actual files."""
    loans_path = out_dir / "loans_cleaned.parquet"
    audit_path = out_dir / "audit_non_loan_rows.parquet"
    manifest_path = out_dir / "cleaning_run_manifest.json"
    for p in (loans_path, audit_path, manifest_path):
        if not p.exists():
            raise FileNotFoundError(f"Missing processed artifact: {p}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("status") != "SUCCESS":
        raise AssertionError(f"Manifest status is not SUCCESS: {manifest.get('status')}")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise AssertionError(f"Schema version mismatch: {manifest.get('schema_version')}")
    if manifest["input"]["size_bytes"] != EXPECTED_RAW_SIZE_BYTES:
        raise AssertionError("Manifest input size does not match pinned raw size")
    if manifest["input"]["sha256"] != EXPECTED_RAW_SHA256:
        raise AssertionError("Manifest input SHA-256 does not match pinned raw SHA-256")

    loans_sha = compute_sha256(loans_path)
    audit_sha = compute_sha256(audit_path)
    if loans_sha != manifest["outputs"]["loans_cleaned"]["sha256"]:
        raise AssertionError("loans_cleaned.parquet SHA-256 does not match manifest")
    if audit_sha != manifest["outputs"]["audit_non_loan_rows"]["sha256"]:
        raise AssertionError("audit_non_loan_rows.parquet SHA-256 does not match manifest")

    if list(out_dir.glob("*.tmp*")):
        raise AssertionError("Unexpected temporary files remain in output directory")

    return {
        "run_id": manifest["run_id"],
        "loans_sha256": loans_sha,
        "loans_size_bytes": loans_path.stat().st_size,
        "audit_sha256": audit_sha,
        "audit_size_bytes": audit_path.stat().st_size,
    }


def validate_schemas_and_counts(out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    """Verify exact 72-column & 4-column Arrow schemas, nullability, and row counts."""
    loans_path = out_dir / "loans_cleaned.parquet"
    audit_path = out_dir / "audit_non_loan_rows.parquet"
    pf = pq.ParquetFile(loans_path)
    apf = pq.ParquetFile(audit_path)

    if pf.schema_arrow.names != CLEANED_ARROW_SCHEMA.names:
        raise AssertionError("Column names/order do not match CLEANED_ARROW_SCHEMA")
    for field in CLEANED_ARROW_SCHEMA:
        actual = pf.schema_arrow.field(field.name)
        if actual.type != field.type:
            raise AssertionError(f"Type mismatch on {field.name}: {actual.type} != {field.type}")
        if actual.nullable != field.nullable:
            raise AssertionError(f"Nullability mismatch on {field.name}: {actual.nullable} != {field.nullable}")

    if apf.schema_arrow.names != AUDIT_ARROW_SCHEMA.names:
        raise AssertionError("Quarantine column names/order mismatch")
    for field in AUDIT_ARROW_SCHEMA:
        actual = apf.schema_arrow.field(field.name)
        if actual.type != field.type or actual.nullable != field.nullable:
            raise AssertionError(f"Quarantine schema mismatch on {field.name}")

    n_loans = pf.metadata.num_rows
    n_audit = apf.metadata.num_rows
    if n_loans != EXPECTED_CLEANED_RECORDS:
        raise AssertionError(f"Cleaned rows {n_loans} != {EXPECTED_CLEANED_RECORDS}")
    if n_audit != EXPECTED_QUARANTINED_RECORDS:
        raise AssertionError(f"Quarantined rows {n_audit} != {EXPECTED_QUARANTINED_RECORDS}")
    if n_loans + n_audit != EXPECTED_RAW_RECORDS:
        raise AssertionError(f"Total rows {n_loans + n_audit} != {EXPECTED_RAW_RECORDS}")

    audit_tbl = apf.read()
    vc = pc.value_counts(audit_tbl["classification"]).to_pylist()
    actual_q = {r["values"]: r["counts"] for r in vc}
    if actual_q != EXPECTED_QUARANTINE_CLASSES:
        raise AssertionError(f"Quarantine classes mismatch: {actual_q}")

    return {
        "cleaned_rows": n_loans,
        "quarantined_rows": n_audit,
        "row_groups": pf.metadata.num_row_groups,
        "columns": len(pf.schema_arrow),
        "quarantine_classes": actual_q,
    }


def validate_ids_and_outcomes(out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    """Verify unique non-null loan_ids, all 9 statuses, legacy flags, and nullable is_charged_off."""
    loans_path = out_dir / "loans_cleaned.parquet"
    id_tbl = pq.read_table(loans_path, columns=["loan_id"])
    id_col = id_tbl["loan_id"]
    if id_col.null_count != 0:
        raise AssertionError(f"loan_id has {id_col.null_count} nulls")
    if len(pc.unique(id_col)) != EXPECTED_CLEANED_RECORDS:
        raise AssertionError("Duplicate loan_id values detected")

    out_tbl = pq.read_table(
        loans_path,
        columns=["loan_status_raw", "outcome_group", "is_resolved", "is_charged_off", "is_legacy_policy"],
    )
    vc = pc.value_counts(out_tbl["loan_status_raw"]).to_pylist()
    actual_status = {r["values"]: r["counts"] for r in vc}
    if actual_status != EXPECTED_STATUS_COUNTS:
        raise AssertionError(f"Status counts mismatch: {actual_status}")
    for st in actual_status:
        if st not in OUTCOME_MAP:
            raise AssertionError(f"Unmapped loan_status: {st}")

    # Verify nullable is_charged_off strictly matches approved rule
    co_rows = pc.equal(out_tbl["loan_status_raw"], "Charged Off")
    fp_rows = pc.equal(out_tbl["loan_status_raw"], "Fully Paid")
    other_rows = pc.invert(pc.or_(co_rows, fp_rows))

    co_true = int(pc.sum(pc.equal(out_tbl["is_charged_off"].filter(co_rows), True)).as_py())
    fp_false = int(pc.sum(pc.equal(out_tbl["is_charged_off"].filter(fp_rows), False)).as_py())
    other_nulls = out_tbl["is_charged_off"].filter(other_rows).null_count
    if co_true != EXPECTED_STATUS_COUNTS["Charged Off"]:
        raise AssertionError(f"is_charged_off TRUE count {co_true} mismatch")
    if fp_false != EXPECTED_STATUS_COUNTS["Fully Paid"]:
        raise AssertionError(f"is_charged_off FALSE count {fp_false} mismatch")
    if other_nulls != int(pc.sum(other_rows).as_py()):
        raise AssertionError("Unresolved/legacy loans have non-null is_charged_off")

    legacy_count = int(pc.sum(out_tbl["is_legacy_policy"]).as_py())
    if legacy_count != EXPECTED_LEGACY_POLICY:
        raise AssertionError(f"is_legacy_policy count {legacy_count} != {EXPECTED_LEGACY_POLICY}")

    return {
        "unique_loan_ids": EXPECTED_CLEANED_RECORDS,
        "status_counts": actual_status,
        "legacy_policy_count": legacy_count,
    }


def validate_quality_dates_and_bands(out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    """Verify DQ flags, LTI eligibility, amount bounds, month-level dates, and band domains."""
    loans_path = out_dir / "loans_cleaned.parquet"
    flag_cols = list(EXPECTED_FLAGS.keys())
    flag_tbl = pq.read_table(loans_path, columns=flag_cols + ["loan_to_income_ratio", "emp_length_raw", "emp_length_clean"])

    actual_flags: dict[str, int] = {}
    for col, exp_count in EXPECTED_FLAGS.items():
        actual_count = int(pc.sum(flag_tbl[col]).as_py())
        actual_flags[col] = actual_count
        if actual_count != exp_count:
            raise AssertionError(f"Flag {col}: got {actual_count}, expected {exp_count}")

    lti_non_null = EXPECTED_CLEANED_RECORDS - flag_tbl["loan_to_income_ratio"].null_count
    if lti_non_null != EXPECTED_LTI_ELIGIBLE:
        raise AssertionError(f"LTI eligible {lti_non_null} != {EXPECTED_LTI_ELIGIBLE}")

    emp_raw_nulls = flag_tbl["emp_length_raw"].null_count
    emp_unk = int(pc.sum(pc.equal(flag_tbl["emp_length_clean"], "Unknown / Missing")).as_py())
    if emp_raw_nulls != 146_907 or emp_unk != 146_907:
        raise AssertionError(f"emp_length missing mismatch: raw_nulls={emp_raw_nulls}, unknown={emp_unk}")

    # Amounts & month-level date precision
    meta_tbl = pq.read_table(loans_path, columns=["loan_amnt", "funded_amnt", "issue_date"])
    if Decimal(str(pc.min(meta_tbl["loan_amnt"]).as_py())) < Decimal("500.00"):
        raise AssertionError("loan_amnt below $500")
    if Decimal(str(pc.max(meta_tbl["loan_amnt"]).as_py())) > Decimal("40000.00"):
        raise AssertionError("loan_amnt above $40,000")
    if Decimal(str(pc.min(meta_tbl["funded_amnt"]).as_py())) < Decimal("500.00"):
        raise AssertionError("funded_amnt below $500")
    if Decimal(str(pc.max(meta_tbl["funded_amnt"]).as_py())) > Decimal("40000.00"):
        raise AssertionError("funded_amnt above $40,000")

    min_issue = pc.min(meta_tbl["issue_date"]).as_py()
    max_issue = pc.max(meta_tbl["issue_date"]).as_py()
    if str(min_issue) != "2007-06-01" or str(max_issue) != "2018-12-01":
        raise AssertionError(f"Unexpected issue_date range: {min_issue}..{max_issue}")
    non_first_day = int(pc.sum(pc.not_equal(pc.day(meta_tbl["issue_date"]), 1)).as_py())
    if non_first_day != 0:
        raise AssertionError(f"issue_date has {non_first_day} non-first-of-month values")

    # Band domain checks
    band_tbl = pq.read_table(loans_path, columns=["income_band", "dti_band", "loan_size_band", "lti_band"])
    for col, allowed in [
        ("income_band", ALLOWED_INCOME_BANDS),
        ("dti_band", ALLOWED_DTI_BANDS),
        ("loan_size_band", ALLOWED_LOAN_SIZE_BANDS),
        ("lti_band", ALLOWED_LTI_BANDS),
    ]:
        actual = set(pc.unique(band_tbl[col]).to_pylist())
        if actual != allowed:
            raise AssertionError(f"Unexpected band values in {col}: {sorted(actual ^ allowed)}")

    return {
        "flags": actual_flags,
        "lti_eligible": lti_non_null,
        "emp_length_missing": emp_raw_nulls,
        "issue_date_range": f"{min_issue}..{max_issue}",
    }


def validate_financials(out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    """Verify exact Decimal portfolio & Charged Off proxy totals and record-level formulas."""
    loans_path = out_dir / "loans_cleaned.parquet"
    fin_tbl = pq.read_table(
        loans_path,
        columns=[
            "loan_status_raw", "loan_amnt", "funded_amnt", "out_prncp",
            "total_rec_prncp", "recoveries", "collection_recovery_fee",
            "gross_principal_loss_proxy", "net_recovery_amount", "net_principal_loss_proxy",
        ],
    )

    actual_portfolio: dict[str, str] = {}
    for col, exp_val in EXPECTED_PORTFOLIO_SUMS.items():
        actual_sum = Decimal(str(pc.sum(fin_tbl[col]).as_py()))
        actual_portfolio[col] = str(actual_sum)
        if actual_sum != exp_val:
            raise AssertionError(f"Portfolio sum mismatch on {col}: got {actual_sum}, expected {exp_val}")

    co_mask = pc.equal(fin_tbl["loan_status_raw"], "Charged Off")
    non_co_mask = pc.invert(co_mask)
    co_tbl = fin_tbl.filter(co_mask)

    # Non-Charged-Off proxy columns must be strictly NULL
    for pcol in ("gross_principal_loss_proxy", "net_recovery_amount", "net_principal_loss_proxy"):
        filtered = fin_tbl[pcol].filter(non_co_mask)
        non_null_other = len(filtered) - filtered.null_count
        if non_null_other != 0:
            raise AssertionError(f"Non-CO rows have {non_null_other} non-null values in {pcol}")

    actual_co: dict[str, str] = {}
    for col, exp_val in EXPECTED_CO_SUMS.items():
        actual_sum = Decimal(str(pc.sum(co_tbl[col]).as_py()))
        actual_co[col] = str(actual_sum)
        if actual_sum != exp_val:
            raise AssertionError(f"CO sum mismatch on {col}: got {actual_sum}, expected {exp_val}")

    # Record-level formula checks on all 268,559 Charged Off rows (exact Decimal)
    gross_check = pc.subtract(co_tbl["funded_amnt"], co_tbl["total_rec_prncp"])
    net_rec_check = pc.subtract(co_tbl["recoveries"], co_tbl["collection_recovery_fee"])
    net_loss_check = pc.subtract(gross_check, net_rec_check)
    if int(pc.sum(pc.not_equal(co_tbl["gross_principal_loss_proxy"], gross_check)).as_py()) != 0:
        raise AssertionError("Record-level gross_principal_loss_proxy formula mismatch")
    if int(pc.sum(pc.not_equal(co_tbl["net_recovery_amount"], net_rec_check)).as_py()) != 0:
        raise AssertionError("Record-level net_recovery_amount formula mismatch")
    if int(pc.sum(pc.not_equal(co_tbl["net_principal_loss_proxy"], net_loss_check)).as_py()) != 0:
        raise AssertionError("Record-level net_principal_loss_proxy formula mismatch")

    neg_count = int(pc.sum(pc.less(co_tbl["net_principal_loss_proxy"], Decimal("-0.01"))).as_py())
    if neg_count != EXPECTED_NEG_NET_LOSS_COUNT_DECIMAL:
        raise AssertionError(f"Negative net_loss_proxy (< -0.01) count {neg_count} != {EXPECTED_NEG_NET_LOSS_COUNT_DECIMAL}")

    return {
        "portfolio_sums": actual_portfolio,
        "charged_off_sums": actual_co,
        "neg_net_loss_count_decimal": neg_count,
    }


def validate_cohorts_and_leakage(out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    """Verify frozen cohort counts, zero overlap, September buffer, and leakage governance."""
    loans_path = out_dir / "loans_cleaned.parquet"
    coh_tbl = pq.read_table(
        loans_path,
        columns=["term_months", "cohort_split", "is_mature_cohort", "is_sept_buffer_eligible", "is_resolved", "is_legacy_policy"],
    )
    t36 = pc.equal(coh_tbl["term_months"], 36)
    t60 = pc.equal(coh_tbl["term_months"], 60)
    is_dev = pc.equal(coh_tbl["cohort_split"], "dev")
    is_hold = pc.equal(coh_tbl["cohort_split"], "holdout")

    if int(pc.sum(pc.and_(is_dev, is_hold)).as_py()) != 0:
        raise AssertionError("Development/holdout overlap detected")

    # Zero legacy policy loans in mature cohorts
    if int(pc.sum(pc.and_(coh_tbl["is_mature_cohort"], coh_tbl["is_legacy_policy"])).as_py()) != 0:
        raise AssertionError("Legacy policy loans found inside mature cohorts")

    actual_cohorts = {
        "36m_dev": int(pc.sum(pc.and_(t36, is_dev)).as_py()),
        "36m_holdout": int(pc.sum(pc.and_(t36, is_hold)).as_py()),
        "36m_holdout_resolved": int(pc.sum(pc.and_(pc.and_(t36, is_hold), coh_tbl["is_resolved"])).as_py()),
        "36m_sept_holdout": int(pc.sum(pc.and_(pc.and_(t36, is_hold), coh_tbl["is_sept_buffer_eligible"])).as_py()),
        "60m_dev": int(pc.sum(pc.and_(t60, is_dev)).as_py()),
        "60m_holdout": int(pc.sum(pc.and_(t60, is_hold)).as_py()),
        "60m_holdout_resolved": int(pc.sum(pc.and_(pc.and_(t60, is_hold), coh_tbl["is_resolved"])).as_py()),
        "60m_sept_holdout": int(pc.sum(pc.and_(pc.and_(t60, is_hold), coh_tbl["is_sept_buffer_eligible"])).as_py()),
        "excluded": int(pc.sum(pc.equal(coh_tbl["cohort_split"], "excluded")).as_py()),
    }
    if actual_cohorts != EXPECTED_COHORTS:
        raise AssertionError(f"Cohort splits mismatch: {actual_cohorts} vs {EXPECTED_COHORTS}")

    if ORIGINATION_POLICY_WHITELIST & POST_ORIGINATION_LEAKAGE_BLACKLIST:
        raise AssertionError("Policy whitelist overlaps post-origination leakage blacklist")
    if "loan_id" in ORIGINATION_POLICY_WHITELIST or "issue_date" in ORIGINATION_POLICY_WHITELIST:
        raise AssertionError("Identifier or split key must not appear in policy whitelist")

    return {"cohorts": actual_cohorts, "whitelist_size": len(ORIGINATION_POLICY_WHITELIST), "blacklist_size": len(POST_ORIGINATION_LEAKAGE_BLACKLIST)}


def validate_processed_outputs(out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    """Run all full-dataset assertions and return a structured summary dict."""
    integrity = validate_integrity_and_manifest(out_dir)
    schema_counts = validate_schemas_and_counts(out_dir)
    ids_outcomes = validate_ids_and_outcomes(out_dir)
    dq_bands = validate_quality_dates_and_bands(out_dir)
    financials = validate_financials(out_dir)
    cohorts_leakage = validate_cohorts_and_leakage(out_dir)

    return {
        "status": "PASS",
        "integrity": integrity,
        "schema_and_counts": schema_counts,
        "cleaned_rows": schema_counts["cleaned_rows"],
        "quarantined_rows": schema_counts["quarantined_rows"],
        "lti_eligible": dq_bands["lti_eligible"],
        "neg_net_loss_count": financials["neg_net_loss_count_decimal"],
        "ids_and_outcomes": ids_outcomes,
        "quality_and_bands": dq_bands,
        "financials": financials,
        "cohorts_and_leakage": cohorts_leakage,
    }


def main() -> None:
    try:
        summary = validate_processed_outputs()
        print(json.dumps(summary, indent=2))
    except Exception as exc:
        print(f"VALIDATION FAILED: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
