"""Independent read-only raw-to-clean reconciliation script (Phase 2 Task 5).

Does NOT import any transformation function from src/clean_data.py.
Outputs aggregate JSON only — zero borrower-level records exposed.

Usage:
  .venv\\Scripts\\python.exe src\\independent_reconcile.py
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import re
import time
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import psutil
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "data" / "raw" / "accepted_2007_to_2018Q4.csv.gz"
LOANS_PATH = ROOT / "data" / "processed" / "loans_cleaned.parquet"
AUDIT_PATH = ROOT / "data" / "processed" / "audit_non_loan_rows.parquet"
MANIFEST_PATH = ROOT / "data" / "processed" / "cleaning_run_manifest.json"

Q = Decimal("0.01")
ASCII_ID_RE = re.compile(r"^[0-9]+$")
NON_LOAN_RE_1 = re.compile(r"^Total amount funded in policy code [12]:\s*\d+$")
NON_LOAN_RE_2 = re.compile(r"^Loans that do not meet the credit policy$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


def main() -> None:
    t0 = time.perf_counter()
    proc = psutil.Process(os.getpid())

    raw_size = RAW_PATH.stat().st_size
    raw_sha = sha256_file(RAW_PATH)
    loans_size = LOANS_PATH.stat().st_size
    loans_sha = sha256_file(LOANS_PATH)
    audit_size = AUDIT_PATH.stat().st_size
    audit_sha = sha256_file(AUDIT_PATH)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    # 1. Stream raw CSV independently
    raw_post_header = 0
    raw_ids_status: dict[int, str] = {}
    dup_raw_ids = 0
    quarantined_raw: list[tuple[int, str]] = []
    unexpected_non_loan = 0

    raw_sums = {
        "loan_amnt": Decimal("0"),
        "funded_amnt": Decimal("0"),
        "out_prncp": Decimal("0"),
        "total_rec_prncp": Decimal("0"),
        "recoveries": Decimal("0"),
        "collection_recovery_fee": Decimal("0"),
    }
    co_raw_gross = Decimal("0")
    co_raw_rec = Decimal("0")
    co_raw_fee = Decimal("0")
    co_rnd_gross = Decimal("0")
    co_rnd_rec = Decimal("0")
    co_rnd_fee = Decimal("0")
    co_rnd_net_rec = Decimal("0")
    co_rnd_net_loss = Decimal("0")
    co_count = 0
    co_sub_cent_fee = 0
    co_sub_cent_rec = 0
    co_raw_neg_lt_m001 = 0
    co_rnd_neg_lt_m001 = 0
    co_raw_eq_m001 = 0
    co_neg_float_lt_m001 = 0
    lti_eligible_raw = 0
    status_counts_raw: dict[str, int] = {}

    with gzip.open(RAW_PATH, "rt", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for line_no, row in enumerate(reader, start=2):
            raw_post_header += 1
            raw_id = row["id"].strip()
            if not ASCII_ID_RE.match(raw_id):
                if NON_LOAN_RE_1.match(raw_id) or NON_LOAN_RE_2.match(raw_id):
                    quarantined_raw.append((line_no, raw_id))
                else:
                    unexpected_non_loan += 1
                continue

            lid = int(raw_id)
            st = row["loan_status"].strip()
            if lid in raw_ids_status:
                dup_raw_ids += 1
            raw_ids_status[lid] = st
            status_counts_raw[st] = status_counts_raw.get(st, 0) + 1

            ai_s = row["annual_inc"].strip()
            if ai_s != "" and Decimal(ai_s) > 0:
                lti_eligible_raw += 1

            la = Decimal(row["loan_amnt"].strip())
            fa = Decimal(row["funded_amnt"].strip())
            op = Decimal(row["out_prncp"].strip())
            trp = Decimal(row["total_rec_prncp"].strip())
            rec = Decimal(row["recoveries"].strip())
            fee = Decimal(row["collection_recovery_fee"].strip())

            raw_sums["loan_amnt"] += la
            raw_sums["funded_amnt"] += fa
            raw_sums["out_prncp"] += op
            raw_sums["total_rec_prncp"] += trp
            raw_sums["recoveries"] += rec
            raw_sums["collection_recovery_fee"] += fee

            if st == "Charged Off":
                co_count += 1
                r_fa = fa.quantize(Q, rounding=ROUND_HALF_UP)
                r_trp = trp.quantize(Q, rounding=ROUND_HALF_UP)
                r_rec = rec.quantize(Q, rounding=ROUND_HALF_UP)
                r_fee = fee.quantize(Q, rounding=ROUND_HALF_UP)
                if fee != r_fee:
                    co_sub_cent_fee += 1
                if rec != r_rec:
                    co_sub_cent_rec += 1
                g_raw = fa - trp
                n_raw = g_raw - (rec - fee)
                g_rnd = r_fa - r_trp
                nr_rnd = r_rec - r_fee
                n_rnd = g_rnd - nr_rnd

                co_raw_gross += g_raw
                co_raw_rec += rec
                co_raw_fee += fee
                co_rnd_gross += g_rnd
                co_rnd_rec += r_rec
                co_rnd_fee += r_fee
                co_rnd_net_rec += nr_rnd
                co_rnd_net_loss += n_rnd

                if n_raw < Decimal("-0.01"):
                    co_raw_neg_lt_m001 += 1
                elif n_raw == Decimal("-0.01"):
                    co_raw_eq_m001 += 1
                if n_rnd < Decimal("-0.01"):
                    co_rnd_neg_lt_m001 += 1
                # Compare float64 artifact hypothesis
                n_flt = (float(fa) - float(trp)) - (float(rec) - float(fee))
                if n_flt < -0.01:
                    co_neg_float_lt_m001 += 1

    # 2. Stream cleaned Parquet IDs & loan_status_raw for exact record-level membership match
    pf = pq.ParquetFile(LOANS_PATH)
    clean_count = 0
    clean_dup = 0
    clean_missing_in_raw = 0
    clean_status_mismatch = 0
    seen_clean: set[int] = set()
    for batch in pf.iter_batches(batch_size=100_000, columns=["loan_id", "loan_status_raw"]):
        ids = batch.column(0).to_pylist()
        sts = batch.column(1).to_pylist()
        for lid, st in zip(ids, sts):
            clean_count += 1
            if lid in seen_clean:
                clean_dup += 1
            seen_clean.add(lid)
            raw_st = raw_ids_status.get(lid)
            if raw_st is None:
                clean_missing_in_raw += 1
            elif raw_st != st:
                clean_status_mismatch += 1

    raw_missing_in_clean = len(raw_ids_status) - len(seen_clean) + clean_missing_in_raw

    # 3. Verify quarantine Parquet exact line & text match
    apf = pq.ParquetFile(AUDIT_PATH)
    audit_rows = apf.read().to_pylist()
    audit_pairs = [(r["source_line_number"], r["raw_id_text"]) for r in audit_rows]
    quarantine_exact_match = (audit_pairs == quarantined_raw)
    quarantine_class_counts: dict[str, int] = {}
    for r in audit_rows:
        quarantine_class_counts[r["classification"]] = quarantine_class_counts.get(r["classification"], 0) + 1

    peak_rss_mb = round(proc.memory_info().rss / (1024 * 1024), 2)
    elapsed_s = round(time.perf_counter() - t0, 2)

    out = {
        "elapsed_seconds": elapsed_s,
        "rss_end_mb": peak_rss_mb,
        "integrity": {
            "raw_size_bytes": raw_size,
            "raw_sha256": raw_sha,
            "loans_size_bytes": loans_size,
            "loans_sha256": loans_sha,
            "loans_columns": len(pf.schema_arrow),
            "loans_row_groups": pf.metadata.num_row_groups,
            "audit_size_bytes": audit_size,
            "audit_sha256": audit_sha,
            "audit_columns": len(apf.schema_arrow),
            "audit_rows": apf.metadata.num_rows,
            "manifest_run_id": manifest["run_id"],
            "manifest_schema_version": manifest["schema_version"],
            "manifest_status": manifest["status"],
        },
        "reconciliation": {
            "raw_post_header": raw_post_header,
            "raw_unique_ids": len(raw_ids_status),
            "raw_dup_ids": dup_raw_ids,
            "raw_quarantined": len(quarantined_raw),
            "unexpected_non_loan": unexpected_non_loan,
            "clean_count": clean_count,
            "clean_dup_ids": clean_dup,
            "clean_missing_in_raw": clean_missing_in_raw,
            "raw_missing_in_clean": raw_missing_in_clean,
            "clean_status_mismatch": clean_status_mismatch,
            "quarantine_exact_match": quarantine_exact_match,
            "quarantine_class_counts": quarantine_class_counts,
            "lti_eligible_raw": lti_eligible_raw,
            "status_counts_raw": status_counts_raw,
        },
        "financial_precision": {
            "portfolio_raw_unrounded_sums": {k: str(v) for k, v in raw_sums.items()},
            "co_count": co_count,
            "co_sub_cent_fee_rows": co_sub_cent_fee,
            "co_sub_cent_rec_rows": co_sub_cent_rec,
            "co_raw_gross": str(co_raw_gross),
            "co_raw_rec": str(co_raw_rec),
            "co_raw_fee": str(co_raw_fee),
            "co_rnd_gross": str(co_rnd_gross),
            "co_rnd_rec": str(co_rnd_rec),
            "co_rnd_fee": str(co_rnd_fee),
            "co_rnd_net_rec": str(co_rnd_net_rec),
            "co_rnd_net_loss": str(co_rnd_net_loss),
            "co_fee_rounding_delta": str(co_rnd_fee - co_raw_fee),
            "co_rec_rounding_delta": str(co_rnd_rec - co_raw_rec),
            "co_raw_neg_lt_m001": co_raw_neg_lt_m001,
            "co_raw_eq_m001": co_raw_eq_m001,
            "co_rnd_neg_lt_m001": co_rnd_neg_lt_m001,
            "co_neg_float_lt_m001": co_neg_float_lt_m001,
        },
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
