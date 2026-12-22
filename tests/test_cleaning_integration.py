"""Isolated small-sample integration, reproducibility, and failure-safety tests.

All outputs are written strictly inside pytest tmp_path directories.
Never modifies data/raw/ or final production paths under data/processed/ or docs/.
"""

from __future__ import annotations

import csv
import gzip
import json
import os
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from clean_data import (  # noqa: E402
    AUDIT_ARROW_SCHEMA,
    CLEANED_ARROW_SCHEMA,
    DEFAULT_RAW_PATH,
    SELECTED_SOURCE_COLS,
    compute_sha256,
    run_pipeline,
)

# Synthetic fixture columns = exact 40 selected source columns
FIXTURE_COLS = SELECTED_SOURCE_COLS


def _make_row(loan_id: str, **overrides: str) -> dict[str, str]:
    row = {
        "id": loan_id,
        "loan_amnt": "10000.00",
        "funded_amnt": "10000.00",
        "funded_amnt_inv": "10000.00",
        "term": "36 months",
        "int_rate": "12.50",
        "installment": "334.54",
        "grade": "B",
        "sub_grade": "B3",
        "emp_length": "5 years",
        "home_ownership": "MORTGAGE",
        "annual_inc": "60000.00",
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
        "revol_bal": "5000.00",
        "revol_util": "35.20",
        "total_acc": "15",
        "initial_list_status": "w",
        "application_type": "Individual",
        "out_prncp": "0.00",
        "total_pymnt": "12000.00",
        "total_rec_prncp": "10000.00",
        "total_rec_int": "2000.00",
        "total_rec_late_fee": "0.00",
        "recoveries": "0.00",
        "collection_recovery_fee": "0.00",
        "last_pymnt_d": "Jan-2017",
        "next_pymnt_d": "",
        "last_credit_pull_d": "Mar-2019",
    }
    row.update(overrides)
    return row


def _write_gz_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with gzip.open(path, "wt", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIXTURE_COLS)
        writer.writeheader()
        writer.writerows(rows)


def _synthetic_fixture_rows() -> list[dict[str, str]]:
    """14 valid loans covering all 9 statuses, anomalies, & cohorts + 2 non-loan rows."""
    return [
        # 1: Fully Paid, 36m dev, pull before issue
        _make_row("1001", issue_d="Jan-2014", last_credit_pull_d="Dec-2013"),
        # 2: Charged Off, standard positive loss (gross=4000, net_rec=850, net_loss=3150), 36m holdout Sept-eligible
        _make_row(
            "1002",
            loan_status="Charged Off",
            term="36 months",
            issue_d="Sep-2015",
            funded_amnt="12000.00",
            loan_amnt="12000.00",
            total_rec_prncp="8000.00",
            recoveries="1000.00",
            collection_recovery_fee="150.00",
            annual_inc="30000.00",
            dti="9.99",
        ),
        # 3: Charged Off, NEGATIVE net loss proxy (gross=500, net_rec=700, net_loss=-200), 36m holdout NOT Sept-eligible
        _make_row(
            "1003",
            loan_status="Charged Off",
            term="36 months",
            issue_d="Oct-2015",
            funded_amnt="10000.00",
            total_rec_prncp="9500.00",
            recoveries="800.00",
            collection_recovery_fee="100.00",
            annual_inc="1500000.00",
            dti="999.0",
        ),
        # 4: Default, 60m dev
        _make_row(
            "1004",
            loan_status="Default",
            term="60 months",
            issue_d="Dec-2012",
            out_prncp="4500.50",
            dti="-1.0",
            annual_inc="0.00",
        ),
        # 5: Non-loan quarterly summary row
        _make_row("Total amount funded in policy code 1: 6417608175"),
        # 6: Current, 60m holdout Sept-eligible, missing annual_inc & emp_length
        _make_row(
            "1005",
            loan_status="Current",
            term="60 months",
            issue_d="Sep-2013",
            out_prncp="8250.25",
            annual_inc="",
            emp_length="",
            dti="100.00",
        ),
        # 7: In Grace Period, 60m holdout NOT Sept-eligible
        _make_row("1006", loan_status="In Grace Period", term="60 months", issue_d="Oct-2013", dti="40.00"),
        # 8: Late (16-30 days), 36m excluded (2016)
        _make_row("1007", loan_status="Late (16-30 days)", term="36 months", issue_d="Jan-2016", funded_amnt="4999.99", loan_amnt="4999.99"),
        # 9: Late (31-120 days), 60m excluded (2014)
        _make_row("1008", loan_status="Late (31-120 days)", term="60 months", issue_d="Jan-2014", funded_amnt="25000.00", loan_amnt="25000.00"),
        # 10: Legacy divider row
        _make_row("Loans that do not meet the credit policy"),
        # 11: Legacy policy Fully Paid (2010 excluded)
        _make_row(
            "1009",
            loan_status="Does not meet the credit policy. Status:Fully Paid",
            issue_d="Jun-2010",
            funded_amnt="5000.00",
            loan_amnt="5000.00",
            dti="",
        ),
        # 12: Legacy policy Charged Off (2010 excluded)
        _make_row(
            "1010",
            loan_status="Does not meet the credit policy. Status:Charged Off",
            issue_d="Jul-2010",
            funded_amnt="8000.00",
            loan_amnt="8000.00",
            total_rec_prncp="2000.00",
            recoveries="500.00",
            collection_recovery_fee="50.00",
        ),
    ]


def test_production_sha_check_remains_mandatory_by_default(tmp_path: Path) -> None:
    raw_gz = tmp_path / "sample.csv.gz"
    _write_gz_csv(raw_gz, _synthetic_fixture_rows())
    with pytest.raises(ValueError, match="Raw size mismatch"):
        run_pipeline(
            raw_path=raw_gz,
            out_dir=tmp_path / "out",
            log_csv_path=tmp_path / "cleaning_log.csv",
            chunk_size=5,
            # verify_sha256 defaults to True
        )


def test_synthetic_multichunk_integration_with_independent_expectations(tmp_path: Path) -> None:
    raw_gz = tmp_path / "synthetic_sample.csv.gz"
    out_dir = tmp_path / "out"
    log_csv = tmp_path / "cleaning_log.csv"
    _write_gz_csv(raw_gz, _synthetic_fixture_rows())

    manifest = run_pipeline(
        raw_path=raw_gz,
        out_dir=out_dir,
        log_csv_path=log_csv,
        chunk_size=4,  # 12 rows -> 3 chunks
        verify_sha256=False,
    )

    loans_path = out_dir / "loans_cleaned.parquet"
    audit_path = out_dir / "audit_non_loan_rows.parquet"
    manifest_path = out_dir / "cleaning_run_manifest.json"
    assert loans_path.exists() and audit_path.exists() and manifest_path.exists() and log_csv.exists()

    # No leftover temp files
    assert not list(out_dir.glob("*.tmp*"))

    # Manifest checks
    loaded_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert loaded_manifest == manifest
    assert loaded_manifest["status"] == "SUCCESS"
    assert loaded_manifest["column_count"] == 72
    assert loaded_manifest["input"]["sha256"] == compute_sha256(raw_gz)
    assert loaded_manifest["outputs"]["loans_cleaned"]["sha256"] == compute_sha256(loans_path)
    assert loaded_manifest["outputs"]["audit_non_loan_rows"]["sha256"] == compute_sha256(audit_path)

    # Reconciliation (12 raw = 10 loans + 2 quarantined)
    assert loaded_manifest["counts"]["raw_post_header_records"] == 12
    assert loaded_manifest["counts"]["cleaned_loan_records"] == 10
    assert loaded_manifest["counts"]["quarantined_non_loan_records"] == 2
    assert loaded_manifest["counts"]["duplicate_loan_ids"] == 0
    # 10 loans minus loan 1004 (annual_inc=0) and loan 1005 (annual_inc=NULL) = 8 eligible
    assert loaded_manifest["counts"]["lti_eligible_records"] == 8
    assert loaded_manifest["counts"]["co_neg_net_loss_count"] == 1

    # Hand-calculated financial totals (NOT derived via clean_data helpers)
    # loan_amnt: 10000*5 (1001,1003,1004,1005,1006) + 12000 + 4999.99 + 25000 + 5000 + 8000 = 104999.99
    expected_sum_loan_amnt = Decimal("104999.99")
    expected_sum_funded_amnt = Decimal("104999.99")
    expected_sum_out_prncp = Decimal("12750.75")  # 4500.50 + 8250.25
    # Charged Off only (1002 & 1003 — legacy 1010 excluded from CO proxies)
    expected_co_gross = Decimal("4500.00")   # 4000 + 500
    expected_co_rec = Decimal("1800.00")     # 1000 + 800
    expected_co_fee = Decimal("250.00")      # 150 + 100
    expected_co_net = Decimal("2950.00")     # 3150 + (-200)

    assert Decimal(loaded_manifest["financial_totals"]["sum_loan_amnt"]) == expected_sum_loan_amnt
    assert Decimal(loaded_manifest["financial_totals"]["sum_funded_amnt"]) == expected_sum_funded_amnt
    assert Decimal(loaded_manifest["financial_totals"]["sum_out_prncp"]) == expected_sum_out_prncp
    assert Decimal(loaded_manifest["financial_totals"]["sum_co_gross_loss_proxy"]) == expected_co_gross
    assert Decimal(loaded_manifest["financial_totals"]["sum_co_recoveries"]) == expected_co_rec
    assert Decimal(loaded_manifest["financial_totals"]["sum_co_fee"]) == expected_co_fee
    assert Decimal(loaded_manifest["financial_totals"]["sum_co_net_loss_proxy"]) == expected_co_net

    # Schema & Parquet readability checks across all row groups
    pf = pq.ParquetFile(loans_path)
    assert pf.metadata.num_rows == 10
    assert pf.metadata.num_row_groups == 3
    assert pf.schema_arrow == CLEANED_ARROW_SCHEMA
    for rg_idx in range(pf.metadata.num_row_groups):
        rg_tbl = pf.read_row_group(rg_idx)
        assert rg_tbl.schema == CLEANED_ARROW_SCHEMA

    audit_tbl = pq.read_table(audit_path)
    assert audit_tbl.schema == AUDIT_ARROW_SCHEMA
    assert audit_tbl.num_rows == 2
    assert [r["classification"] for r in audit_tbl.to_pylist()] == [
        "quarterly_funding_summary",
        "legacy_policy_divider",
    ]

    # Row-level checks against hand-calculated expectations
    tbl = pq.read_table(loans_path)
    assert tbl["loan_id"].null_count == 0
    assert len(pc.unique(tbl["loan_id"])) == 10
    by_id = {r["loan_id"]: r for r in tbl.to_pylist()}

    assert by_id[1001]["flag_pull_before_issue"] is True
    assert by_id[1001]["cohort_split"] == "dev"
    assert by_id[1002]["is_sept_buffer_eligible"] is True
    assert by_id[1002]["net_principal_loss_proxy"] == Decimal("3150.00")
    assert by_id[1002]["loan_to_income_ratio"] == pytest.approx(0.40)
    assert by_id[1002]["lti_band"] == "0.40+"
    assert by_id[1003]["is_sept_buffer_eligible"] is False
    assert by_id[1003]["net_principal_loss_proxy"] == Decimal("-200.00")
    assert by_id[1003]["flag_dti_eq_999"] is True
    assert by_id[1003]["flag_inc_gt_1m"] is True
    assert by_id[1004]["flag_dti_negative"] is True
    assert by_id[1004]["flag_inc_zero"] is True
    assert by_id[1004]["loan_to_income_ratio"] is None
    assert by_id[1005]["annual_inc"] is None
    assert by_id[1005]["emp_length_clean"] == "Unknown / Missing"
    assert by_id[1005]["flag_dti_gt_100"] is False  # dti == 100.00 is NOT > 100
    assert by_id[1005]["dti_band"] == ">= 100% / Anomaly (incl. 999)"
    assert by_id[1005]["is_sept_buffer_eligible"] is True
    assert by_id[1006]["is_sept_buffer_eligible"] is False
    assert by_id[1007]["loan_size_band"] == "< $5k"
    assert by_id[1008]["loan_size_band"] == "$25k–$40k"
    assert by_id[1009]["is_legacy_policy"] is True and by_id[1009]["is_charged_off"] is None
    assert by_id[1010]["is_legacy_policy"] is True and by_id[1010]["net_principal_loss_proxy"] is None

    # Verify PyArrow decimal128 comparison with Decimal("-0.01") (used in validate_data.py)
    co_tbl = tbl.filter(pc.equal(tbl["loan_status_raw"], "Charged Off"))
    neg_count = int(pc.sum(pc.less(co_tbl["net_principal_loss_proxy"], Decimal("-0.01"))).as_py())
    assert neg_count == 1

    # Cleaning log CSV verification
    with open(log_csv, "r", encoding="utf-8", newline="") as lf:
        log_rows = list(csv.DictReader(lf))
    assert len(log_rows) == 1
    assert log_rows[0]["run_id"] == loaded_manifest["run_id"]
    assert log_rows[0]["status"] == "SUCCESS"
    assert int(log_rows[0]["raw_records"]) == 12
    assert int(log_rows[0]["cleaned_records"]) == 10
    assert int(log_rows[0]["quarantined_records"]) == 2
    assert log_rows[0]["loans_sha256"] == loaded_manifest["outputs"]["loans_cleaned"]["sha256"]


def test_reproducibility_across_different_chunk_sizes(tmp_path: Path) -> None:
    raw_gz = tmp_path / "repro.csv.gz"
    _write_gz_csv(raw_gz, _synthetic_fixture_rows())

    m1 = run_pipeline(
        raw_path=raw_gz,
        out_dir=tmp_path / "run_c3",
        log_csv_path=tmp_path / "log_c3.csv",
        chunk_size=3,
        verify_sha256=False,
    )
    m2 = run_pipeline(
        raw_path=raw_gz,
        out_dir=tmp_path / "run_c7",
        log_csv_path=tmp_path / "log_c7.csv",
        chunk_size=7,
        verify_sha256=False,
    )

    assert m1["counts"] == m2["counts"]
    assert m1["financial_totals"] == m2["financial_totals"]

    t1 = pq.read_table(tmp_path / "run_c3" / "loans_cleaned.parquet").sort_by("loan_id")
    t2 = pq.read_table(tmp_path / "run_c7" / "loans_cleaned.parquet").sort_by("loan_id")
    assert t1.equals(t2)


def test_failure_safety_duplicate_id_and_invalid_row_cleanup(tmp_path: Path) -> None:
    # Duplicate ID across chunks
    dup_gz = tmp_path / "dup.csv.gz"
    rows = _synthetic_fixture_rows()
    rows.append(_make_row("1001"))
    _write_gz_csv(dup_gz, rows)
    out_dup = tmp_path / "out_dup"
    with pytest.raises(ValueError, match="Duplicate loan_id"):
        run_pipeline(raw_path=dup_gz, out_dir=out_dup, log_csv_path=tmp_path / "dup.csv", chunk_size=4, verify_sha256=False)
    assert not (out_dup / "cleaning_run_manifest.json").exists()
    assert not list(out_dup.glob("*.tmp*"))

    # Unexpected invalid row
    bad_gz = tmp_path / "bad.csv.gz"
    bad_rows = _synthetic_fixture_rows()
    bad_rows.append(_make_row("UNKNOWN_CORRUPT_FOOTER_LINE"))
    _write_gz_csv(bad_gz, bad_rows)
    out_bad = tmp_path / "out_bad"
    with pytest.raises(ValueError, match="Unexpected non-numeric ID"):
        run_pipeline(raw_path=bad_gz, out_dir=out_bad, log_csv_path=tmp_path / "bad.csv", chunk_size=4, verify_sha256=False)
    assert not (out_bad / "cleaning_run_manifest.json").exists()
    assert not list(out_bad.glob("*.tmp*"))


def test_failure_safety_during_write_and_publication_with_prior_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw_gz = tmp_path / "sample.csv.gz"
    out_dir = tmp_path / "out"
    log_csv = tmp_path / "cleaning_log.csv"
    _write_gz_csv(raw_gz, _synthetic_fixture_rows())

    # 1. Establish a successful baseline run
    good_manifest = run_pipeline(raw_path=raw_gz, out_dir=out_dir, log_csv_path=log_csv, chunk_size=5, verify_sha256=False)
    good_loans_sha = compute_sha256(out_dir / "loans_cleaned.parquet")

    # 2. Failure during temporary Parquet writing preserves prior successful outputs intact
    real_write_table = pq.ParquetWriter.write_table

    def fail_on_second_chunk(self: pq.ParquetWriter, table: object, row_group_size: int | None = None) -> None:
        if getattr(self, "_test_calls", 0) >= 1:
            raise OSError("Simulated write error")
        self._test_calls = 1  # type: ignore[attr-defined]
        real_write_table(self, table, row_group_size=row_group_size)

    monkeypatch.setattr(pq.ParquetWriter, "write_table", fail_on_second_chunk)
    with pytest.raises(OSError, match="Simulated write error"):
        run_pipeline(raw_path=raw_gz, out_dir=out_dir, log_csv_path=log_csv, chunk_size=5, verify_sha256=False)

    assert not list(out_dir.glob("*.tmp*"))
    assert compute_sha256(out_dir / "loans_cleaned.parquet") == good_loans_sha
    assert json.loads((out_dir / "cleaning_run_manifest.json").read_text(encoding="utf-8"))["run_id"] == good_manifest["run_id"]

    # Restore writer, now simulate failure during publication (after manifest unlink)
    monkeypatch.setattr(pq.ParquetWriter, "write_table", real_write_table)
    real_replace = os.replace
    call_count = {"n": 0}

    def fail_on_second_replace(src: str | os.PathLike[str], dst: str | os.PathLike[str]) -> None:
        call_count["n"] += 1
        if call_count["n"] == 2:
            raise OSError("Simulated publish error on audit file")
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", fail_on_second_replace)
    with pytest.raises(OSError, match="Simulated publish error"):
        run_pipeline(raw_path=raw_gz, out_dir=out_dir, log_csv_path=log_csv, chunk_size=5, verify_sha256=False)

    # Prior manifest MUST be removed so mixed/incomplete outputs cannot be accepted as SUCCESS
    assert not (out_dir / "cleaning_run_manifest.json").exists()
    assert not list(out_dir.glob("*.tmp*"))


@pytest.mark.skipif(not DEFAULT_RAW_PATH.exists(), reason="Raw dataset not present locally.")
def test_bounded_real_source_sample_integration(tmp_path: Path) -> None:
    """Process first 50,000 real source records into isolated tmp_path and reconcile independently."""
    sample_limit = 50_000
    sample_gz = tmp_path / "real_sample_50k.csv.gz"
    out_dir = tmp_path / "real_out"
    log_csv = tmp_path / "real_cleaning_log.csv"

    # Extract header + first 50,000 raw records only (never mutates raw file)
    with gzip.open(DEFAULT_RAW_PATH, "rt", encoding="utf-8", newline="") as src, gzip.open(
        sample_gz, "wt", encoding="utf-8", newline=""
    ) as dst:
        header = src.readline()
        dst.write(header)
        for idx, line in enumerate(src):
            if idx >= sample_limit:
                break
            dst.write(line)

    # Independently aggregate expectations directly from the temporary sample CSV
    ind_raw = 0
    ind_loans = 0
    ind_quarantined = 0
    ind_ids: set[int] = set()
    ind_status: dict[str, int] = {}
    ind_loan_amnt = Decimal("0.00")
    ind_funded_amnt = Decimal("0.00")
    ind_out_prncp = Decimal("0.00")
    ind_co_gross = Decimal("0.00")
    ind_co_rec = Decimal("0.00")
    ind_co_fee = Decimal("0.00")
    ind_co_net = Decimal("0.00")

    q = Decimal("0.01")
    with gzip.open(sample_gz, "rt", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            ind_raw += 1
            raw_id = row["id"].strip()
            if not raw_id.isdigit():
                ind_quarantined += 1
                continue
            ind_loans += 1
            ind_ids.add(int(raw_id))
            st = row["loan_status"].strip()
            ind_status[st] = ind_status.get(st, 0) + 1
            la = Decimal(row["loan_amnt"].strip()).quantize(q, rounding=ROUND_HALF_UP)
            fa = Decimal(row["funded_amnt"].strip()).quantize(q, rounding=ROUND_HALF_UP)
            op = Decimal(row["out_prncp"].strip()).quantize(q, rounding=ROUND_HALF_UP)
            ind_loan_amnt += la
            ind_funded_amnt += fa
            ind_out_prncp += op
            if st == "Charged Off":
                trp = Decimal(row["total_rec_prncp"].strip()).quantize(q, rounding=ROUND_HALF_UP)
                rec = Decimal(row["recoveries"].strip()).quantize(q, rounding=ROUND_HALF_UP)
                fee = Decimal(row["collection_recovery_fee"].strip()).quantize(q, rounding=ROUND_HALF_UP)
                gross = fa - trp
                net = gross - (rec - fee)
                ind_co_gross += gross
                ind_co_rec += rec
                ind_co_fee += fee
                ind_co_net += net

    assert ind_raw == sample_limit

    manifest = run_pipeline(
        raw_path=sample_gz,
        out_dir=out_dir,
        log_csv_path=log_csv,
        chunk_size=15_000,  # 50k -> 4 chunks (15k, 15k, 15k, 5k)
        verify_sha256=False,
    )

    assert manifest["status"] == "SUCCESS"
    assert manifest["counts"]["raw_post_header_records"] == ind_raw
    assert manifest["counts"]["cleaned_loan_records"] == ind_loans
    assert manifest["counts"]["quarantined_non_loan_records"] == ind_quarantined
    assert manifest["counts"]["cleaned_loan_records"] + manifest["counts"]["quarantined_non_loan_records"] == ind_raw
    assert len(ind_ids) == ind_loans

    assert Decimal(manifest["financial_totals"]["sum_loan_amnt"]) == ind_loan_amnt
    assert Decimal(manifest["financial_totals"]["sum_funded_amnt"]) == ind_funded_amnt
    assert Decimal(manifest["financial_totals"]["sum_out_prncp"]) == ind_out_prncp
    assert Decimal(manifest["financial_totals"]["sum_co_gross_loss_proxy"]) == ind_co_gross
    assert Decimal(manifest["financial_totals"]["sum_co_recoveries"]) == ind_co_rec
    assert Decimal(manifest["financial_totals"]["sum_co_fee"]) == ind_co_fee
    assert Decimal(manifest["financial_totals"]["sum_co_net_loss_proxy"]) == ind_co_net

    loans_path = out_dir / "loans_cleaned.parquet"
    audit_path = out_dir / "audit_non_loan_rows.parquet"
    pf = pq.ParquetFile(loans_path)
    assert pf.schema_arrow == CLEANED_ARROW_SCHEMA
    assert pf.metadata.num_rows == ind_loans
    assert pf.metadata.num_row_groups == 4
    assert pq.read_metadata(audit_path).num_rows == ind_quarantined

    id_col = pq.read_table(loans_path, columns=["loan_id"])["loan_id"]
    assert id_col.null_count == 0
    assert len(pc.unique(id_col)) == ind_loans

    st_col = pq.read_table(loans_path, columns=["loan_status_raw"])["loan_status_raw"]
    actual_status = {r["values"]: r["counts"] for r in pc.value_counts(st_col).to_pylist()}
    assert actual_status == ind_status

    assert manifest["outputs"]["loans_cleaned"]["sha256"] == compute_sha256(loans_path)
    assert manifest["outputs"]["audit_non_loan_rows"]["sha256"] == compute_sha256(audit_path)
    assert not list(out_dir.glob("*.tmp*"))
