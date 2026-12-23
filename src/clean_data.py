"""Memory-efficient, deterministic cleaning pipeline for Lending Club issued loans.

Implements the approved 72-column schema (docs/cleaned_schema.md), frozen cohorts
(docs/cohort_definition.md), signed financial proxies (docs/kpi_definitions.md),
and manifest-last atomic publication (docs/internal/cleaning_pipeline_design.md).

Raw files in data/raw/ are strictly read-only. Never concatenates all chunks in RAM.

Usage:
  .venv\\Scripts\\python.exe src\\clean_data.py --chunk-size 50000
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import logging
import os
import re
import time
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import pandas as pd
import psutil
import pyarrow as pa
import pyarrow.parquet as pq

SCHEMA_VERSION = "1.0.0"
EXPECTED_RAW_SHA256 = "55c16f75120f897683f02e7aabcf080d0e4a20c4832feb1d592cfa941bd62a2d"
EXPECTED_RAW_SIZE_BYTES = 392_582_231

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_PATH = PROJECT_ROOT / "data" / "raw" / "accepted_2007_to_2018Q4.csv.gz"
DEFAULT_OUT_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_LOG_CSV = PROJECT_ROOT / "docs" / "cleaning_log.csv"

SELECTED_SOURCE_COLS: list[str] = [
    "id",
    "loan_amnt",
    "funded_amnt",
    "funded_amnt_inv",
    "term",
    "int_rate",
    "installment",
    "grade",
    "sub_grade",
    "emp_length",
    "home_ownership",
    "annual_inc",
    "verification_status",
    "issue_d",
    "loan_status",
    "purpose",
    "addr_state",
    "dti",
    "delinq_2yrs",
    "earliest_cr_line",
    "fico_range_low",
    "fico_range_high",
    "inq_last_6mths",
    "open_acc",
    "pub_rec",
    "revol_bal",
    "revol_util",
    "total_acc",
    "initial_list_status",
    "application_type",
    "out_prncp",
    "total_pymnt",
    "total_rec_prncp",
    "total_rec_int",
    "total_rec_late_fee",
    "recoveries",
    "collection_recovery_fee",
    "last_pymnt_d",
    "next_pymnt_d",
    "last_credit_pull_d",
]

# Explicit governance lists (docs/cleaning_rules.md & docs/feature_availability.md)
# Note: verification_status and application_type are core observed CSV fields
# absent from the older local LoanStats dictionary sheet; definitions remain unverified
# in that local mirror, so restrict causal/policy claims until confirmed.
ORIGINATION_POLICY_WHITELIST: frozenset[str] = frozenset({
    "loan_amnt",
    "funded_amnt",
    "term_months",
    "int_rate",
    "installment",
    "grade",
    "sub_grade",
    "emp_length_clean",
    "home_ownership",
    "annual_inc",
    "verification_status",
    "purpose",
    "addr_state",
    "dti",
    "delinq_2yrs",
    "earliest_cr_line",
    "fico_range_low",
    "fico_range_high",
    "inq_last_6mths",
    "open_acc",
    "pub_rec",
    "revol_bal",
    "revol_util",
    "total_acc",
    "initial_list_status",
    "application_type",
})

POST_ORIGINATION_LEAKAGE_BLACKLIST: frozenset[str] = frozenset({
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
})

OUTCOME_MAP: dict[str, str] = {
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

NON_LOAN_PATTERNS = (
    re.compile(r"^Total amount funded in policy code [12]:\s*\d+$"),
    re.compile(r"^Loans that do not meet the credit policy$"),
)
ASCII_ID_RE = re.compile(r"^[0-9]+$")

MONTH_MAP: dict[str, int] = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4,
    "May": 5, "Jun": 6, "Jul": 7, "Aug": 8,
    "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}
DATE_RE = re.compile(r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-(\d{4})$")

EMP_LENGTH_MAP: dict[str, int] = {
    "< 1 year": 0,
    "1 year": 1,
    "2 years": 2,
    "3 years": 3,
    "4 years": 4,
    "5 years": 5,
    "6 years": 6,
    "7 years": 7,
    "8 years": 8,
    "9 years": 9,
    "10+ years": 10,
}

# Fixed 72-column PyArrow schema matching docs/cleaned_schema.md
CLEANED_ARROW_SCHEMA = pa.schema([
    # 40 selected source columns
    pa.field("loan_id", pa.int64(), nullable=False),
    pa.field("loan_amnt", pa.decimal128(14, 2), nullable=False),
    pa.field("funded_amnt", pa.decimal128(14, 2), nullable=False),
    pa.field("funded_amnt_inv", pa.decimal128(14, 2), nullable=False),
    pa.field("term_raw", pa.string(), nullable=False),
    pa.field("int_rate", pa.decimal128(6, 2), nullable=False),
    pa.field("installment", pa.decimal128(12, 2), nullable=False),
    pa.field("grade", pa.string(), nullable=False),
    pa.field("sub_grade", pa.string(), nullable=False),
    pa.field("emp_length_raw", pa.string(), nullable=True),
    pa.field("home_ownership", pa.string(), nullable=False),
    pa.field("annual_inc", pa.decimal128(14, 2), nullable=True),
    pa.field("verification_status", pa.string(), nullable=False),
    pa.field("issue_date", pa.date32(), nullable=False),
    pa.field("loan_status_raw", pa.string(), nullable=False),
    pa.field("purpose", pa.string(), nullable=False),
    pa.field("addr_state", pa.string(), nullable=False),
    pa.field("dti", pa.decimal128(8, 2), nullable=True),
    pa.field("delinq_2yrs", pa.int16(), nullable=True),
    pa.field("earliest_cr_line", pa.date32(), nullable=True),
    pa.field("fico_range_low", pa.int16(), nullable=False),
    pa.field("fico_range_high", pa.int16(), nullable=False),
    pa.field("inq_last_6mths", pa.int16(), nullable=True),
    pa.field("open_acc", pa.int16(), nullable=True),
    pa.field("pub_rec", pa.int16(), nullable=True),
    pa.field("revol_bal", pa.decimal128(14, 2), nullable=False),
    pa.field("revol_util", pa.decimal128(8, 2), nullable=True),
    pa.field("total_acc", pa.int16(), nullable=True),
    pa.field("initial_list_status", pa.string(), nullable=False),
    pa.field("application_type", pa.string(), nullable=False),
    pa.field("out_prncp", pa.decimal128(14, 2), nullable=False),
    pa.field("total_pymnt", pa.decimal128(14, 2), nullable=False),
    pa.field("total_rec_prncp", pa.decimal128(14, 2), nullable=False),
    pa.field("total_rec_int", pa.decimal128(14, 2), nullable=False),
    pa.field("total_rec_late_fee", pa.decimal128(12, 2), nullable=False),
    pa.field("recoveries", pa.decimal128(14, 2), nullable=False),
    pa.field("collection_recovery_fee", pa.decimal128(14, 2), nullable=False),
    pa.field("last_pymnt_date", pa.date32(), nullable=True),
    pa.field("next_pymnt_date", pa.date32(), nullable=True),
    pa.field("last_credit_pull_date", pa.date32(), nullable=True),
    # 15 derived analytical, temporal, and band columns
    pa.field("issue_year", pa.int16(), nullable=False),
    pa.field("issue_month", pa.int8(), nullable=False),
    pa.field("issue_quarter", pa.int8(), nullable=False),
    pa.field("vintage", pa.string(), nullable=False),
    pa.field("term_months", pa.int8(), nullable=False),
    pa.field("income_band", pa.string(), nullable=False),
    pa.field("dti_band", pa.string(), nullable=False),
    pa.field("loan_size_band", pa.string(), nullable=False),
    pa.field("loan_to_income_ratio", pa.float64(), nullable=True),
    pa.field("lti_band", pa.string(), nullable=False),
    pa.field("emp_length_clean", pa.string(), nullable=False),
    pa.field("emp_length_years", pa.int8(), nullable=True),
    pa.field("fico_midpoint", pa.float32(), nullable=False),
    pa.field("credit_history_months", pa.int16(), nullable=True),
    pa.field("policy_feature_eligible", pa.bool_(), nullable=False),
    # 7 outcome & signed financial proxy columns
    pa.field("outcome_group", pa.string(), nullable=False),
    pa.field("is_resolved", pa.bool_(), nullable=False),
    pa.field("is_charged_off", pa.bool_(), nullable=True),
    pa.field("is_legacy_policy", pa.bool_(), nullable=False),
    pa.field("gross_principal_loss_proxy", pa.decimal128(14, 2), nullable=True),
    pa.field("net_recovery_amount", pa.decimal128(14, 2), nullable=True),
    pa.field("net_principal_loss_proxy", pa.decimal128(14, 2), nullable=True),
    # 10 data quality & cohort membership flags
    pa.field("flag_dti_negative", pa.bool_(), nullable=False),
    pa.field("flag_dti_eq_999", pa.bool_(), nullable=False),
    pa.field("flag_dti_gt_100", pa.bool_(), nullable=False),
    pa.field("flag_inc_zero", pa.bool_(), nullable=False),
    pa.field("flag_inc_gt_1m", pa.bool_(), nullable=False),
    pa.field("flag_lti_undefined", pa.bool_(), nullable=False),
    pa.field("flag_pull_before_issue", pa.bool_(), nullable=False),
    pa.field("is_mature_cohort", pa.bool_(), nullable=False),
    pa.field("cohort_split", pa.string(), nullable=False),
    pa.field("is_sept_buffer_eligible", pa.bool_(), nullable=False),
])

AUDIT_ARROW_SCHEMA = pa.schema([
    pa.field("source_line_number", pa.int64(), nullable=False),
    pa.field("chunk_index", pa.int32(), nullable=False),
    pa.field("raw_id_text", pa.string(), nullable=False),
    pa.field("classification", pa.string(), nullable=False),
])

DECIMAL_QUANT = Decimal("0.01")


def compute_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest using streamed 4 MiB reads."""
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_decimal(value: Any, *, field_name: str, allow_null: bool = True) -> Decimal | None:
    """Parse string/numeric into quantized Decimal(0.01). Raises ValueError on bad tokens."""
    if value is None:
        if allow_null:
            return None
        raise ValueError(f"Unexpected null in non-nullable field '{field_name}'")
    text = str(value).strip()
    if text == "":
        if allow_null:
            return None
        raise ValueError(f"Unexpected empty string in non-nullable field '{field_name}'")
    try:
        return Decimal(text).quantize(DECIMAL_QUANT, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal '{text}' in field '{field_name}'") from exc


def parse_int(value: Any, *, field_name: str, allow_null: bool = True) -> int | None:
    """Parse integer strings (including '.0' float-formatted ints) strictly."""
    if value is None:
        if allow_null:
            return None
        raise ValueError(f"Unexpected null in non-nullable field '{field_name}'")
    text = str(value).strip()
    if text == "":
        if allow_null:
            return None
        raise ValueError(f"Unexpected empty string in non-nullable field '{field_name}'")
    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid integer '{text}' in field '{field_name}'") from exc
    if dec != dec.to_integral_value():
        raise ValueError(f"Non-integral value '{text}' in integer field '{field_name}'")
    return int(dec)


def parse_mon_yyyy(value: Any, *, field_name: str, allow_null: bool = True) -> date | None:
    """Parse Mon-YYYY to first-of-month date (month-level precision only)."""
    if value is None:
        if allow_null:
            return None
        raise ValueError(f"Unexpected null date in '{field_name}'")
    text = str(value).strip()
    if text == "":
        if allow_null:
            return None
        raise ValueError(f"Unexpected empty date in '{field_name}'")
    m = DATE_RE.match(text)
    if not m:
        raise ValueError(f"Invalid Mon-YYYY date '{text}' in '{field_name}'")
    return date(int(m.group(2)), MONTH_MAP[m.group(1)], 1)


def classify_non_loan_row(raw_id_text: str) -> str:
    """Classify known footer/divider text rows; raise ValueError for unexpected anomalies."""
    text = raw_id_text.strip()
    if NON_LOAN_PATTERNS[0].match(text):
        return "quarterly_funding_summary"
    if NON_LOAN_PATTERNS[1].match(text):
        return "legacy_policy_divider"
    raise ValueError(f"Unexpected non-numeric ID row (not matching known patterns): {text[:80]!r}")


def assign_income_band(annual_inc: Decimal | None) -> str:
    if annual_inc is None or annual_inc <= 0:
        return "Zero / Missing"
    if annual_inc < 30_000:
        return "< $30k"
    if annual_inc < 50_000:
        return "$30k–$49.9k"
    if annual_inc < 75_000:
        return "$50k–$74.9k"
    if annual_inc < 100_000:
        return "$75k–$99.9k"
    if annual_inc < 150_000:
        return "$100k–$149.9k"
    return "$150k+"


def assign_dti_band(dti: Decimal | None) -> str:
    if dti is None or dti < 0:
        return "Negative / Missing"
    if dti >= 100:
        return ">= 100% / Anomaly (incl. 999)"
    if dti < 10:
        return "< 10%"
    if dti < 20:
        return "10%–19.9%"
    if dti < 30:
        return "20%–29.9%"
    if dti < 40:
        return "30%–39.9%"
    return "40%–99.9%"


def assign_loan_size_band(funded_amnt: Decimal) -> str:
    if funded_amnt < 5_000:
        return "< $5k"
    if funded_amnt < 10_000:
        return "$5k–$9.9k"
    if funded_amnt < 15_000:
        return "$10k–$14.9k"
    if funded_amnt < 25_000:
        return "$15k–$24.9k"
    return "$25k–$40k"


def assign_lti_band(lti: float | None) -> str:
    if lti is None:
        return "Undefined (inc <= 0 / NULL)"
    if lti < 0.10:
        return "< 0.10"
    if lti < 0.20:
        return "0.10–0.19"
    if lti < 0.30:
        return "0.20–0.29"
    if lti < 0.40:
        return "0.30–0.39"
    return "0.40+"


def assign_cohort(term_months: int, issue_dt: date) -> tuple[bool, str, bool]:
    """Return (is_mature_cohort, cohort_split, is_sept_buffer_eligible)."""
    yr = issue_dt.year
    if term_months == 36:
        if 2011 <= yr <= 2014:
            return True, "dev", True
        if yr == 2015:
            return True, "holdout", issue_dt <= date(2015, 9, 1)
        return False, "excluded", False
    if term_months == 60:
        if 2011 <= yr <= 2012:
            return True, "dev", True
        if yr == 2013:
            return True, "holdout", issue_dt <= date(2013, 9, 1)
        return False, "excluded", False
    raise ValueError(f"Unsupported term_months: {term_months}")


def transform_chunk(
    df_raw: pd.DataFrame,
    *,
    chunk_index: int,
    start_line_number: int,
    seen_ids: set[int],
) -> tuple[pa.Table, list[dict[str, Any]], dict[str, Any]]:
    """Transform a raw string chunk into an Arrow Table matching CLEANED_ARROW_SCHEMA."""
    missing_cols = set(SELECTED_SOURCE_COLS) - set(df_raw.columns)
    if missing_cols:
        raise ValueError(f"Chunk missing required source columns: {sorted(missing_cols)}")

    columns_out: dict[str, list[Any]] = {name: [] for name in CLEANED_ARROW_SCHEMA.names}
    audit_rows: list[dict[str, Any]] = []
    stats: dict[str, Any] = {
        "sum_loan_amnt": Decimal("0.00"),
        "sum_funded_amnt": Decimal("0.00"),
        "sum_out_prncp": Decimal("0.00"),
        "sum_co_gross_loss_proxy": Decimal("0.00"),
        "sum_co_recoveries": Decimal("0.00"),
        "sum_co_fee": Decimal("0.00"),
        "sum_co_net_loss_proxy": Decimal("0.00"),
        "co_neg_net_loss_count": 0,
        "lti_eligible_count": 0,
    }

    records = df_raw[SELECTED_SOURCE_COLS].to_dict(orient="records")
    for offset, rec in enumerate(records):
        src_line = start_line_number + offset
        raw_id = str(rec["id"]).strip()
        if not ASCII_ID_RE.match(raw_id):
            cls = classify_non_loan_row(raw_id)
            audit_rows.append({
                "source_line_number": src_line,
                "chunk_index": chunk_index,
                "raw_id_text": raw_id,
                "classification": cls,
            })
            continue

        loan_id = int(raw_id)
        if loan_id in seen_ids:
            raise ValueError(f"Duplicate loan_id detected across chunks: {loan_id} (line {src_line})")
        seen_ids.add(loan_id)

        loan_amnt = parse_decimal(rec["loan_amnt"], field_name="loan_amnt", allow_null=False)
        funded_amnt = parse_decimal(rec["funded_amnt"], field_name="funded_amnt", allow_null=False)
        funded_amnt_inv = parse_decimal(rec["funded_amnt_inv"], field_name="funded_amnt_inv", allow_null=False)
        int_rate = parse_decimal(rec["int_rate"], field_name="int_rate", allow_null=False)
        installment = parse_decimal(rec["installment"], field_name="installment", allow_null=False)
        annual_inc = parse_decimal(rec["annual_inc"], field_name="annual_inc", allow_null=True)
        dti = parse_decimal(rec["dti"], field_name="dti", allow_null=True)
        revol_bal = parse_decimal(rec["revol_bal"], field_name="revol_bal", allow_null=False)
        revol_util = parse_decimal(rec["revol_util"], field_name="revol_util", allow_null=True)
        out_prncp = parse_decimal(rec["out_prncp"], field_name="out_prncp", allow_null=False)
        total_pymnt = parse_decimal(rec["total_pymnt"], field_name="total_pymnt", allow_null=False)
        total_rec_prncp = parse_decimal(rec["total_rec_prncp"], field_name="total_rec_prncp", allow_null=False)
        total_rec_int = parse_decimal(rec["total_rec_int"], field_name="total_rec_int", allow_null=False)
        total_rec_late_fee = parse_decimal(rec["total_rec_late_fee"], field_name="total_rec_late_fee", allow_null=False)
        recoveries = parse_decimal(rec["recoveries"], field_name="recoveries", allow_null=False)
        collection_recovery_fee = parse_decimal(
            rec["collection_recovery_fee"], field_name="collection_recovery_fee", allow_null=False
        )

        assert loan_amnt is not None and funded_amnt is not None and funded_amnt_inv is not None
        assert int_rate is not None and installment is not None and revol_bal is not None
        assert out_prncp is not None and total_pymnt is not None and total_rec_prncp is not None
        assert total_rec_int is not None and total_rec_late_fee is not None
        assert recoveries is not None and collection_recovery_fee is not None

        term_raw = str(rec["term"]).strip()
        if term_raw == "36 months":
            term_months = 36
        elif term_raw == "60 months":
            term_months = 60
        else:
            raise ValueError(f"Unexpected term value {term_raw!r} (loan_id={loan_id})")

        grade = str(rec["grade"]).strip().upper()
        sub_grade = str(rec["sub_grade"]).strip().upper()
        emp_raw_s = str(rec["emp_length"]).strip()
        emp_length_raw = emp_raw_s if emp_raw_s != "" else None
        emp_length_clean = emp_length_raw if emp_length_raw is not None else "Unknown / Missing"
        emp_length_years = EMP_LENGTH_MAP.get(emp_length_raw) if emp_length_raw is not None else None
        home_ownership = str(rec["home_ownership"]).strip().upper()
        verification_status = str(rec["verification_status"]).strip()
        purpose = str(rec["purpose"]).strip().lower()
        addr_state = str(rec["addr_state"]).strip().upper()
        initial_list_status = str(rec["initial_list_status"]).strip().lower()
        application_type = str(rec["application_type"]).strip()

        loan_status_raw = str(rec["loan_status"]).strip()
        if loan_status_raw not in OUTCOME_MAP:
            raise ValueError(f"Unexpected loan_status {loan_status_raw!r} (loan_id={loan_id})")
        outcome_group = OUTCOME_MAP[loan_status_raw]
        is_resolved = loan_status_raw in ("Fully Paid", "Charged Off")
        is_charged_off: bool | None = (
            True if loan_status_raw == "Charged Off" else (False if loan_status_raw == "Fully Paid" else None)
        )
        is_legacy_policy = loan_status_raw.startswith("Does not meet the credit policy.")

        issue_dt = parse_mon_yyyy(rec["issue_d"], field_name="issue_d", allow_null=False)
        assert issue_dt is not None
        earliest_cr = parse_mon_yyyy(rec["earliest_cr_line"], field_name="earliest_cr_line", allow_null=True)
        last_pymnt_dt = parse_mon_yyyy(rec["last_pymnt_d"], field_name="last_pymnt_d", allow_null=True)
        next_pymnt_dt = parse_mon_yyyy(rec["next_pymnt_d"], field_name="next_pymnt_d", allow_null=True)
        last_pull_dt = parse_mon_yyyy(rec["last_credit_pull_d"], field_name="last_credit_pull_d", allow_null=True)

        fico_low = parse_int(rec["fico_range_low"], field_name="fico_range_low", allow_null=False)
        fico_high = parse_int(rec["fico_range_high"], field_name="fico_range_high", allow_null=False)
        assert fico_low is not None and fico_high is not None
        fico_midpoint = (fico_low + fico_high) / 2.0

        credit_hist_months = (
            (issue_dt.year - earliest_cr.year) * 12 + (issue_dt.month - earliest_cr.month)
            if earliest_cr is not None
            else None
        )

        # Signed financial proxies (Charged Off only; NEVER floor negative values)
        if loan_status_raw == "Charged Off":
            gross_loss_proxy: Decimal | None = (funded_amnt - total_rec_prncp).quantize(DECIMAL_QUANT)
            net_recovery: Decimal | None = (recoveries - collection_recovery_fee).quantize(DECIMAL_QUANT)
            net_loss_proxy: Decimal | None = (gross_loss_proxy - net_recovery).quantize(DECIMAL_QUANT)
            stats["sum_co_gross_loss_proxy"] += gross_loss_proxy
            stats["sum_co_recoveries"] += recoveries
            stats["sum_co_fee"] += collection_recovery_fee
            stats["sum_co_net_loss_proxy"] += net_loss_proxy
            if net_loss_proxy < Decimal("-0.01"):
                stats["co_neg_net_loss_count"] += 1
        else:
            gross_loss_proxy = None
            net_recovery = None
            net_loss_proxy = None

        # LTI (eligible only when annual_inc > 0)
        if annual_inc is not None and annual_inc > 0:
            lti: float | None = float(funded_amnt) / float(annual_inc)
            lti_undef = False
            stats["lti_eligible_count"] += 1
        else:
            lti = None
            lti_undef = True

        issue_year = issue_dt.year
        issue_month = issue_dt.month
        issue_quarter = ((issue_month - 1) // 3) + 1
        vintage = f"{issue_year}-Q{issue_quarter}"
        is_mature, cohort_split, is_sept_ok = assign_cohort(term_months, issue_dt)

        stats["sum_loan_amnt"] += loan_amnt
        stats["sum_funded_amnt"] += funded_amnt
        stats["sum_out_prncp"] += out_prncp

        row_values: dict[str, Any] = {
            "loan_id": loan_id,
            "loan_amnt": loan_amnt,
            "funded_amnt": funded_amnt,
            "funded_amnt_inv": funded_amnt_inv,
            "term_raw": term_raw,
            "int_rate": int_rate,
            "installment": installment,
            "grade": grade,
            "sub_grade": sub_grade,
            "emp_length_raw": emp_length_raw,
            "home_ownership": home_ownership,
            "annual_inc": annual_inc,
            "verification_status": verification_status,
            "issue_date": issue_dt,
            "loan_status_raw": loan_status_raw,
            "purpose": purpose,
            "addr_state": addr_state,
            "dti": dti,
            "delinq_2yrs": parse_int(rec["delinq_2yrs"], field_name="delinq_2yrs", allow_null=True),
            "earliest_cr_line": earliest_cr,
            "fico_range_low": fico_low,
            "fico_range_high": fico_high,
            "inq_last_6mths": parse_int(rec["inq_last_6mths"], field_name="inq_last_6mths", allow_null=True),
            "open_acc": parse_int(rec["open_acc"], field_name="open_acc", allow_null=True),
            "pub_rec": parse_int(rec["pub_rec"], field_name="pub_rec", allow_null=True),
            "revol_bal": revol_bal,
            "revol_util": revol_util,
            "total_acc": parse_int(rec["total_acc"], field_name="total_acc", allow_null=True),
            "initial_list_status": initial_list_status,
            "application_type": application_type,
            "out_prncp": out_prncp,
            "total_pymnt": total_pymnt,
            "total_rec_prncp": total_rec_prncp,
            "total_rec_int": total_rec_int,
            "total_rec_late_fee": total_rec_late_fee,
            "recoveries": recoveries,
            "collection_recovery_fee": collection_recovery_fee,
            "last_pymnt_date": last_pymnt_dt,
            "next_pymnt_date": next_pymnt_dt,
            "last_credit_pull_date": last_pull_dt,
            "issue_year": issue_year,
            "issue_month": issue_month,
            "issue_quarter": issue_quarter,
            "vintage": vintage,
            "term_months": term_months,
            "income_band": assign_income_band(annual_inc),
            "dti_band": assign_dti_band(dti),
            "loan_size_band": assign_loan_size_band(funded_amnt),
            "loan_to_income_ratio": lti,
            "lti_band": assign_lti_band(lti),
            "emp_length_clean": emp_length_clean,
            "emp_length_years": emp_length_years,
            "fico_midpoint": fico_midpoint,
            "credit_history_months": credit_hist_months,
            "policy_feature_eligible": True,
            "outcome_group": outcome_group,
            "is_resolved": is_resolved,
            "is_charged_off": is_charged_off,
            "is_legacy_policy": is_legacy_policy,
            "gross_principal_loss_proxy": gross_loss_proxy,
            "net_recovery_amount": net_recovery,
            "net_principal_loss_proxy": net_loss_proxy,
            "flag_dti_negative": bool(dti is not None and dti < 0),
            "flag_dti_eq_999": bool(dti is not None and dti == Decimal("999.00")),
            "flag_dti_gt_100": bool(dti is not None and dti > 100),
            "flag_inc_zero": bool(annual_inc is not None and annual_inc == 0),
            "flag_inc_gt_1m": bool(annual_inc is not None and annual_inc > 1_000_000),
            "flag_lti_undefined": lti_undef,
            "flag_pull_before_issue": bool(last_pull_dt is not None and last_pull_dt < issue_dt),
            "is_mature_cohort": is_mature,
            "cohort_split": cohort_split,
            "is_sept_buffer_eligible": is_sept_ok,
        }
        for col_name, val in row_values.items():
            columns_out[col_name].append(val)

    arrays = [
        pa.array(columns_out[field.name], type=field.type)
        for field in CLEANED_ARROW_SCHEMA
    ]
    table = pa.Table.from_arrays(arrays, schema=CLEANED_ARROW_SCHEMA)
    return table, audit_rows, stats


def publish_outputs_atomically(
    *,
    tmp_loans: Path,
    tmp_audit: Path,
    final_loans: Path,
    final_audit: Path,
    manifest_path: Path,
    manifest_payload: dict[str, Any],
) -> None:
    """Promote temp outputs safely using manifest-last publication.

    Removes any prior manifest before swapping Parquet files so an interrupted
    run can never leave an old success manifest pointing at new/partial data.
    """
    if manifest_path.exists():
        manifest_path.unlink()
    os.replace(tmp_loans, final_loans)
    os.replace(tmp_audit, final_audit)
    tmp_manifest = manifest_path.with_suffix(".json.tmp")
    try:
        with open(tmp_manifest, "w", encoding="utf-8") as fh:
            json.dump(manifest_payload, fh, indent=2)
        os.replace(tmp_manifest, manifest_path)
    except Exception:
        if tmp_manifest.exists():
            tmp_manifest.unlink()
        raise


def run_pipeline(
    *,
    raw_path: Path,
    out_dir: Path,
    log_csv_path: Path,
    chunk_size: int = 50_000,
    verify_sha256: bool = True,
) -> dict[str, Any]:
    """Execute full chunked cleaning pipeline with atomic manifest-last publication."""
    if chunk_size <= 0:
        raise ValueError(f"chunk_size must be positive, got {chunk_size}")
    if ORIGINATION_POLICY_WHITELIST & POST_ORIGINATION_LEAKAGE_BLACKLIST:
        raise RuntimeError("Leakage invariant violated: whitelist overlaps blacklist!")

    t0 = time.perf_counter()
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{uuid.uuid4().hex[:8]}"
    proc = psutil.Process(os.getpid())
    peak_rss_mb = proc.memory_info().rss / (1024 * 1024)

    out_dir.mkdir(parents=True, exist_ok=True)
    log_csv_path.parent.mkdir(parents=True, exist_ok=True)

    raw_size = raw_path.stat().st_size
    if verify_sha256:
        if raw_size != EXPECTED_RAW_SIZE_BYTES:
            raise ValueError(f"Raw size mismatch: got {raw_size}, expected {EXPECTED_RAW_SIZE_BYTES}")
        raw_sha = compute_sha256(raw_path)
        if raw_sha != EXPECTED_RAW_SHA256:
            raise ValueError(f"Raw SHA-256 mismatch: got {raw_sha}, expected {EXPECTED_RAW_SHA256}")
    else:
        raw_sha = compute_sha256(raw_path)

    final_loans = out_dir / "loans_cleaned.parquet"
    final_audit = out_dir / "audit_non_loan_rows.parquet"
    manifest_path = out_dir / "cleaning_run_manifest.json"
    tmp_loans = out_dir / f"loans_cleaned.parquet.tmp.{run_id}"
    tmp_audit = out_dir / f"audit_non_loan_rows.parquet.tmp.{run_id}"

    seen_ids: set[int] = set()
    all_audit_rows: list[dict[str, Any]] = []
    raw_records = 0
    cleaned_records = 0
    totals: dict[str, Any] = {
        "sum_loan_amnt": Decimal("0.00"),
        "sum_funded_amnt": Decimal("0.00"),
        "sum_out_prncp": Decimal("0.00"),
        "sum_co_gross_loss_proxy": Decimal("0.00"),
        "sum_co_recoveries": Decimal("0.00"),
        "sum_co_fee": Decimal("0.00"),
        "sum_co_net_loss_proxy": Decimal("0.00"),
        "co_neg_net_loss_count": 0,
        "lti_eligible_count": 0,
    }

    writer: pq.ParquetWriter | None = None
    next_line = 2
    try:
        reader = pd.read_csv(
            raw_path,
            compression="gzip",
            usecols=SELECTED_SOURCE_COLS,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8",
            chunksize=chunk_size,
        )
        writer = pq.ParquetWriter(tmp_loans, CLEANED_ARROW_SCHEMA, compression="snappy")

        for chunk_idx, df_chunk in enumerate(reader, start=1):
            n_in = len(df_chunk)
            raw_records += n_in
            table, audit_rows, stats = transform_chunk(
                df_chunk,
                chunk_index=chunk_idx,
                start_line_number=next_line,
                seen_ids=seen_ids,
            )
            next_line += n_in
            writer.write_table(table)
            cleaned_records += table.num_rows
            all_audit_rows.extend(audit_rows)

            for k, v in stats.items():
                totals[k] += v

            rss_now = proc.memory_info().rss / (1024 * 1024)
            peak_rss_mb = max(peak_rss_mb, rss_now)
            logging.info(
                "Chunk %d complete: raw=%d cleaned=%d quarantined=%d rss=%.1fMB",
                chunk_idx, raw_records, cleaned_records, len(all_audit_rows), rss_now,
            )

        writer.close()
        writer = None

        audit_table = pa.Table.from_pylist(all_audit_rows, schema=AUDIT_ARROW_SCHEMA)
        pq.write_table(audit_table, tmp_audit, compression="snappy")

        if cleaned_records + len(all_audit_rows) != raw_records:
            raise RuntimeError(
                f"Reconciliation failed: {cleaned_records} + {len(all_audit_rows)} != {raw_records}"
            )

        # Verify temp Parquet metadata row counts before promotion
        if pq.read_metadata(tmp_loans).num_rows != cleaned_records:
            raise RuntimeError("Temp loans Parquet row count mismatch")
        if pq.read_metadata(tmp_audit).num_rows != len(all_audit_rows):
            raise RuntimeError("Temp audit Parquet row count mismatch")

        loans_sha = compute_sha256(tmp_loans)
        audit_sha = compute_sha256(tmp_audit)
        duration_s = round(time.perf_counter() - t0, 2)
        completed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

        manifest: dict[str, Any] = {
            "run_id": run_id,
            "schema_version": SCHEMA_VERSION,
            "status": "SUCCESS",
            "started_at_utc": started_at,
            "completed_at_utc": completed_at,
            "duration_seconds": duration_s,
            "peak_rss_mb_approx": round(peak_rss_mb, 2),
            "chunk_size": chunk_size,
            "input": {
                "path": str(raw_path),
                "size_bytes": raw_size,
                "sha256": raw_sha,
            },
            "outputs": {
                "loans_cleaned": {"path": str(final_loans), "sha256": loans_sha, "rows": cleaned_records},
                "audit_non_loan_rows": {"path": str(final_audit), "sha256": audit_sha, "rows": len(all_audit_rows)},
            },
            "counts": {
                "raw_post_header_records": raw_records,
                "cleaned_loan_records": cleaned_records,
                "quarantined_non_loan_records": len(all_audit_rows),
                "duplicate_loan_ids": 0,
                "lti_eligible_records": totals["lti_eligible_count"],
                "co_neg_net_loss_count": totals["co_neg_net_loss_count"],
            },
            "financial_totals": {
                k: str(v) for k, v in totals.items() if k.startswith("sum_")
            },
            "column_count": len(CLEANED_ARROW_SCHEMA),
            "validation_status": "PENDING_FULL_VALIDATION",
        }

        publish_outputs_atomically(
            tmp_loans=tmp_loans,
            tmp_audit=tmp_audit,
            final_loans=final_loans,
            final_audit=final_audit,
            manifest_path=manifest_path,
            manifest_payload=manifest,
        )

        # Append run entry to docs/cleaning_log.csv
        log_exists = log_csv_path.exists()
        with open(log_csv_path, "a", encoding="utf-8", newline="") as lf:
            cw = csv.writer(lf)
            if not log_exists:
                cw.writerow([
                    "run_id", "completed_at_utc", "status", "raw_records",
                    "cleaned_records", "quarantined_records", "duration_seconds",
                    "peak_rss_mb_approx", "loans_sha256",
                ])
            cw.writerow([
                run_id, completed_at, "SUCCESS", raw_records,
                cleaned_records, len(all_audit_rows), duration_s,
                round(peak_rss_mb, 2), loans_sha,
            ])

        return manifest

    except Exception:
        if writer is not None:
            writer.close()
        for tmp_path in (tmp_loans, tmp_audit):
            if tmp_path.exists():
                tmp_path.unlink()
        raise


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Clean Lending Club raw gzipped CSV into Parquet.")
    parser.add_argument("--raw-path", type=Path, default=DEFAULT_RAW_PATH, help="Path to raw .csv.gz file.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output directory for Parquet & manifest.")
    parser.add_argument("--log-csv", type=Path, default=DEFAULT_LOG_CSV, help="Path to cleaning_log.csv.")
    parser.add_argument("--chunk-size", type=int, default=50_000, help="Rows per chunk (default: 50000).")
    parser.add_argument("--skip-sha-check", action="store_true", help="Skip pinned SHA-256 check (testing only).")
    return parser


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = build_arg_parser().parse_args()
    manifest = run_pipeline(
        raw_path=args.raw_path,
        out_dir=args.out_dir,
        log_csv_path=args.log_csv,
        chunk_size=args.chunk_size,
        verify_sha256=not args.skip_sha_check,
    )
    logging.info("Cleaning pipeline finished: run_id=%s cleaned=%d quarantined=%d",
                 manifest["run_id"],
                 manifest["counts"]["cleaned_loan_records"],
                 manifest["counts"]["quarantined_non_loan_records"])


if __name__ == "__main__":
    main()
