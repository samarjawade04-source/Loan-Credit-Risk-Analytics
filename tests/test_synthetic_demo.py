"""The public teaching dataset and its documented demo use the real cleaner."""

import gzip
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]


def test_public_dataset_reproduces_and_cleans(tmp_path):
    raw = tmp_path / "loans.csv.gz"
    out = tmp_path / "processed"
    subprocess.run(
        [sys.executable, "-B", str(ROOT / "src/generate_synthetic_loans.py"), "--output", str(raw)],
        cwd=tmp_path,
        check=True,
    )
    assert gzip.decompress(raw.read_bytes()) == (ROOT / "examples/synthetic/loans.csv").read_bytes()
    subprocess.run(
        [
            sys.executable, "-B", str(ROOT / "src/clean_data.py"),
            "--raw-path", str(raw), "--out-dir", str(out), "--log-csv", str(tmp_path / "cleaning.csv"),
            "--chunk-size", "8", "--skip-sha-check",
        ],
        cwd=tmp_path,
        check=True,
    )
    manifest = json.loads((out / "cleaning_run_manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["cleaned_loan_records"] == 24
    assert manifest["counts"]["quarantined_non_loan_records"] == 2
    records = pq.read_table(out / "loans_cleaned.parquet").to_pylist()
    assert {str(row["loan_id"]) for row in records} == {str(990_000_000 + n) for n in range(24)}
    assert any(row["annual_inc"] is None for row in records)
    assert any(row["flag_dti_eq_999"] for row in records)
    assert any(row["net_principal_loss_proxy"] == Decimal("-225.00") for row in records)
