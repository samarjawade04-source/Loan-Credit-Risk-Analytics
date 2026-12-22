"""Memory-efficient raw dataset profiling for Lending Club accepted_2007_to_2018Q4.csv.gz.

Strictly read-only on data/raw/. Never loads the full wide CSV into memory.
Produces:
  - docs/column_profile.csv
  - docs/profiling_metrics.json (aggregate-only statistics, no borrower PII)

Usage:
  .venv\\Scripts\\python.exe src\\profile_raw_data.py
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import re
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import openpyxl
import psutil

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_CSV_GZ = PROJECT_ROOT / "data" / "raw" / "accepted_2007_to_2018Q4.csv.gz"
RAW_DICT_XLSX = PROJECT_ROOT / "data" / "raw" / "LCDataDictionary.xlsx"
OUT_COLUMN_PROFILE = PROJECT_ROOT / "docs" / "column_profile.csv"
OUT_METRICS_JSON = PROJECT_ROOT / "docs" / "profiling_metrics.json"

DISTINCT_CAP = 50_000
DATE_RE = re.compile(r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-(\d{4})$")
NUM_RE = re.compile(r"^-?\d+(\.\d+)?([eE][+-]?\d+)?$")

DATE_COLS = {
    "issue_d",
    "earliest_cr_line",
    "last_pymnt_d",
    "next_pymnt_d",
    "last_credit_pull_d",
    "sec_app_earliest_cr_line",
    "hardship_start_date",
    "hardship_end_date",
    "payment_plan_start_date",
    "debt_settlement_flag_date",
    "settlement_date",
}

CORE_CAT_COLS = [
    "term",
    "loan_status",
    "grade",
    "sub_grade",
    "emp_length",
    "purpose",
    "addr_state",
    "home_ownership",
    "verification_status",
]

CORE_NUM_COLS = [
    "loan_amnt",
    "funded_amnt",
    "funded_amnt_inv",
    "int_rate",
    "installment",
    "annual_inc",
    "dti",
    "total_rec_prncp",
    "out_prncp",
    "out_prncp_inv",
    "recoveries",
    "collection_recovery_fee",
    "total_pymnt",
    "total_rec_int",
    "total_rec_late_fee",
]

MONTH_MAP = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4,
    "May": 5, "Jun": 6, "Jul": 7, "Aug": 8,
    "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}


def parse_mon_yyyy(val: str) -> int | None:
    """Return YYYYMM integer for valid Mon-YYYY string, else None."""
    m = DATE_RE.match(val)
    if not m:
        return None
    return int(m.group(2)) * 100 + MONTH_MAP[m.group(1)]


def load_dictionary_keys(xlsx_path: Path) -> tuple[dict[str, str], dict[str, str]]:
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    loan_stats: dict[str, str] = {}
    browse_notes: dict[str, str] = {}
    for sheet_name, target in [("LoanStats", loan_stats), ("browseNotes", browse_notes)]:
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i == 0 or not row or row[0] is None:
                continue
            k = str(row[0]).strip()
            v = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
            if k:
                target[k] = v
    wb.close()
    return loan_stats, browse_notes


def summarize_array(arr: np.ndarray) -> dict[str, Any]:
    if arr.size == 0:
        return {"count": 0}
    return {
        "count": int(arr.size),
        "min": round(float(np.min(arr)), 4),
        "p01": round(float(np.percentile(arr, 1)), 4),
        "p05": round(float(np.percentile(arr, 5)), 4),
        "p25": round(float(np.percentile(arr, 25)), 4),
        "p50": round(float(np.percentile(arr, 50)), 4),
        "p75": round(float(np.percentile(arr, 75)), 4),
        "p95": round(float(np.percentile(arr, 95)), 4),
        "p99": round(float(np.percentile(arr, 99)), 4),
        "max": round(float(np.max(arr)), 4),
        "mean": round(float(np.mean(arr)), 4),
        "std": round(float(np.std(arr)), 4),
        "sum": round(float(np.sum(arr)), 2),
        "negative_count": int(np.sum(arr < 0)),
        "zero_count": int(np.sum(arr == 0)),
    }


def main() -> None:
    t0 = time.perf_counter()
    proc = psutil.Process(os.getpid())
    peak_rss_mb = proc.memory_info().rss / (1024 * 1024)

    loan_stats_dict, browse_notes_dict = load_dictionary_keys(RAW_DICT_XLSX)

    with gzip.open(RAW_CSV_GZ, "rt", encoding="utf-8", errors="strict", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        n_cols = len(header)
        col_idx = {c: i for i, c in enumerate(header)}

        # Structural tracking
        total_post_header = 0
        blank_rows = 0
        malformed_rows = 0
        non_numeric_id_records: list[dict[str, Any]] = []
        valid_id_rows = 0
        seen_ids: dict[str, bytes] = {}
        duplicate_id_count = 0
        exact_duplicate_rows = 0
        conflicting_duplicate_ids = 0

        # Per-column profiling counters
        non_null = [0] * n_cols
        missing = [0] * n_cols
        num_ok = [0] * n_cols
        num_fail = [0] * n_cols
        date_ok = [0] * n_cols
        date_fail = [0] * n_cols
        distinct_sets: list[set[str] | None] = [set() for _ in range(n_cols)]
        distinct_capped = [False] * n_cols
        sample_non_null: list[str] = [""] * n_cols

        # Core categorical counters
        cat_counters = {c: Counter() for c in CORE_CAT_COLS}

        # Numeric lists for exact summaries (array of floats)
        # Pre-allocate 2,260,668 float64 per core num col? Use dynamic Python list -> numpy or pre-sized arrays (18 MB each, ~270 MB total).
        max_rows_est = 2_270_000
        num_arrays = {c: np.empty(max_rows_est, dtype=np.float64) for c in CORE_NUM_COLS}
        num_counts = {c: 0 for c in CORE_NUM_COLS}
        num_missing = {c: 0 for c in CORE_NUM_COLS}

        # Row-aligned financial/temporal tracking using pre-allocated arrays (tiny ~18 MB each)
        id_valid_n = 0
        al_issue_ym = np.full(max_rows_est, -1, dtype=np.int32)
        al_last_pymnt_ym = np.full(max_rows_est, -1, dtype=np.int32)
        al_next_pymnt_ym = np.full(max_rows_est, -1, dtype=np.int32)
        al_last_pull_ym = np.full(max_rows_est, -1, dtype=np.int32)

        # Cross-tabs & date stats
        status_by_year: dict[str, Counter[str]] = defaultdict(Counter)
        status_by_term: dict[str, Counter[str]] = defaultdict(Counter)
        issue_d_counts: Counter[int] = Counter()
        last_pymnt_d_counts: Counter[int] = Counter()
        next_pymnt_d_counts: Counter[int] = Counter()
        last_pull_d_counts: Counter[int] = Counter()

        # Financial reconciliation counters & sums by loan_status
        fin_cols = [
            "loan_amnt", "funded_amnt", "funded_amnt_inv", "total_rec_prncp",
            "out_prncp", "out_prncp_inv", "recoveries", "collection_recovery_fee",
            "total_pymnt", "total_rec_int", "total_rec_late_fee",
        ]
        fin_by_status: dict[str, dict[str, float]] = defaultdict(lambda: {c: 0.0 for c in fin_cols})
        fin_count_by_status: Counter[str] = Counter()

        rec_gt_funded_001 = 0
        rec_gt_funded_001_excess = 0.0
        rec_gt_funded_100 = 0
        out_gt_funded_001 = 0
        out_gt_funded_001_excess = 0.0
        fee_gt_rec_001 = 0
        fee_gt_rec_001_excess = 0.0
        loan_ne_funded = 0
        loan_ne_funded_diff_sum = 0.0
        funded_ne_inv_001 = 0
        funded_ne_inv_diff_sum = 0.0

        # Accounting identity residuals stored for exact percentiles
        id_a_res = np.full(max_rows_est, np.nan, dtype=np.float64)
        id_b_res = np.full(max_rows_est, np.nan, dtype=np.float64)
        id_b_by_status: dict[str, list[float]] = defaultdict(list)

        # Date sequence inconsistency counts
        lp_before_issue = 0
        lcp_before_issue = 0
        np_before_issue = 0
        np_before_lp = 0

        # Fast index lookups
        idx_id = col_idx["id"]
        idx_status = col_idx["loan_status"]
        idx_term = col_idx["term"]
        idx_issue = col_idx["issue_d"]
        idx_lp = col_idx["last_pymnt_d"]
        idx_np = col_idx["next_pymnt_d"]
        idx_lcp = col_idx["last_credit_pull_d"]

        fin_idx = {c: col_idx[c] for c in fin_cols}
        core_num_idx = {c: col_idx[c] for c in CORE_NUM_COLS}
        core_cat_idx = {c: col_idx[c] for c in CORE_CAT_COLS}
        date_col_indices = {col_idx[c] for c in DATE_COLS if c in col_idx}

        for row_num, row in enumerate(reader, start=2):
            total_post_header += 1
            if total_post_header % 250_000 == 0:
                rss = proc.memory_info().rss / (1024 * 1024)
                if rss > peak_rss_mb:
                    peak_rss_mb = rss

            if len(row) == 0 or (len(row) == 1 and row[0].strip() == ""):
                blank_rows += 1
                continue
            if len(row) != n_cols:
                malformed_rows += 1
                continue

            raw_id = row[idx_id].strip()
            if not raw_id.isdigit():
                # Record non-numeric footer/summary line classification (no borrower PII)
                non_empty_count = sum(1 for x in row if x.strip() != "")
                non_numeric_id_records.append({
                    "line_number": row_num,
                    "id_text": raw_id[:120],
                    "non_empty_cols": non_empty_count,
                })
                continue

            # Valid numeric-ID row
            row_hash = hashlib.md5("\x1f".join(row).encode("utf-8")).digest()
            prev_hash = seen_ids.get(raw_id)
            if prev_hash is not None:
                duplicate_id_count += 1
                if prev_hash == row_hash:
                    exact_duplicate_rows += 1
                else:
                    conflicting_duplicate_ids += 1
            else:
                seen_ids[raw_id] = row_hash

            r_idx = valid_id_rows
            valid_id_rows += 1

            # Column-level scan
            for i in range(n_cols):
                v = row[i]
                if v == "" or v == "nan" or v == "NaN":
                    missing[i] += 1
                    continue
                non_null[i] += 1
                if not sample_non_null[i]:
                    sample_non_null[i] = v[:40]
                if not distinct_capped[i]:
                    s = distinct_sets[i]
                    assert s is not None
                    s.add(v)
                    if len(s) >= DISTINCT_CAP:
                        distinct_capped[i] = True
                        distinct_sets[i] = None
                if NUM_RE.match(v):
                    num_ok[i] += 1
                else:
                    num_fail[i] += 1
                if i in date_col_indices:
                    if DATE_RE.match(v):
                        date_ok[i] += 1
                    else:
                        date_fail[i] += 1

            # Core categoricals
            status = row[idx_status].strip() or "<MISSING>"
            term = row[idx_term].strip() or "<MISSING>"
            for c, ci in core_cat_idx.items():
                val = row[ci].strip()
                cat_counters[c][val if val else "<MISSING>"] += 1

            # Core numerics
            for c, ci in core_num_idx.items():
                val = row[ci].strip()
                if val == "":
                    num_missing[c] += 1
                    continue
                try:
                    fv = float(val)
                    pos = num_counts[c]
                    num_arrays[c][pos] = fv
                    num_counts[c] = pos + 1
                except ValueError:
                    num_missing[c] += 1

            # Dates
            iym = parse_mon_yyyy(row[idx_issue].strip())
            lpym = parse_mon_yyyy(row[idx_lp].strip())
            npym = parse_mon_yyyy(row[idx_np].strip())
            lcpym = parse_mon_yyyy(row[idx_lcp].strip())

            if iym is not None:
                al_issue_ym[r_idx] = iym
                issue_d_counts[iym] += 1
                yr = str(iym // 100)
            else:
                yr = "<MISSING/INVALID>"
            status_by_year[yr][status] += 1
            status_by_term[term][status] += 1

            if lpym is not None:
                al_last_pymnt_ym[r_idx] = lpym
                last_pymnt_d_counts[lpym] += 1
            if npym is not None:
                al_next_pymnt_ym[r_idx] = npym
                next_pymnt_d_counts[npym] += 1
            if lcpym is not None:
                al_last_pull_ym[r_idx] = lcpym
                last_pull_d_counts[lcpym] += 1

            if iym is not None and lpym is not None and lpym < iym:
                lp_before_issue += 1
            if iym is not None and lcpym is not None and lcpym < iym:
                lcp_before_issue += 1
            if iym is not None and npym is not None and npym < iym:
                np_before_issue += 1
            if lpym is not None and npym is not None and npym < lpym:
                np_before_lp += 1

            # Financial reconciliation
            fvals: dict[str, float] = {}
            all_fin_present = True
            for fc, fci in fin_idx.items():
                raw = row[fci].strip()
                if raw == "":
                    all_fin_present = False
                    continue
                try:
                    fv = float(raw)
                    fvals[fc] = fv
                    fin_by_status[status][fc] += fv
                except ValueError:
                    all_fin_present = False
            fin_count_by_status[status] += 1

            la = fvals.get("loan_amnt")
            fa = fvals.get("funded_amnt")
            fai = fvals.get("funded_amnt_inv")
            trp = fvals.get("total_rec_prncp")
            op = fvals.get("out_prncp")
            rec = fvals.get("recoveries")
            fee = fvals.get("collection_recovery_fee")
            tp = fvals.get("total_pymnt")
            tri = fvals.get("total_rec_int")
            trlf = fvals.get("total_rec_late_fee")

            if la is not None and fa is not None and abs(la - fa) > 0.01:
                loan_ne_funded += 1
                loan_ne_funded_diff_sum += (la - fa)
            if fa is not None and fai is not None and abs(fa - fai) > 0.01:
                funded_ne_inv_001 += 1
                funded_ne_inv_diff_sum += (fa - fai)
            if trp is not None and fa is not None:
                if trp - fa > 0.01:
                    rec_gt_funded_001 += 1
                    rec_gt_funded_001_excess += (trp - fa)
                if trp - fa > 1.00:
                    rec_gt_funded_100 += 1
            if op is not None and fa is not None and op - fa > 0.01:
                out_gt_funded_001 += 1
                out_gt_funded_001_excess += (op - fa)
            if fee is not None and rec is not None and fee - rec > 0.01:
                fee_gt_rec_001 += 1
                fee_gt_rec_001_excess += (fee - rec)

            if all(x is not None for x in (tp, trp, tri, trlf, rec)):
                id_a_res[r_idx] = tp - (trp + tri + trlf + rec)  # type: ignore[operator]
            if all(x is not None for x in (fa, trp, op)):
                b_val = fa - (trp + op)  # type: ignore[operator]
                id_b_res[r_idx] = b_val
                if status in ("Fully Paid", "Charged Off", "Current", "Default", "Does not meet the credit policy. Status:Fully Paid", "Does not meet the credit policy. Status:Charged Off"):
                    if len(id_b_by_status[status]) < 2_500_000:
                        id_b_by_status[status].append(b_val)

            id_valid_n = valid_id_rows

    rss_final = proc.memory_info().rss / (1024 * 1024)
    if rss_final > peak_rss_mb:
        peak_rss_mb = rss_final

    # Write docs/column_profile.csv
    constant_cols: list[str] = []
    all_missing_cols: list[str] = []
    with open(OUT_COLUMN_PROFILE, "w", encoding="utf-8", newline="") as cf:
        writer = csv.writer(cf)
        writer.writerow([
            "col_index",
            "column_name",
            "inferred_type",
            "non_null_count",
            "missing_count",
            "missing_pct",
            "distinct_count",
            "distinct_is_capped",
            "numeric_parse_failures",
            "date_parse_failures",
            "is_constant",
            "is_all_missing",
            "dict_coverage",
        ])
        for i, col in enumerate(header):
            nn = non_null[i]
            ms = missing[i]
            mpct = round((ms / valid_id_rows) * 100, 4) if valid_id_rows else 0.0
            dcount = len(distinct_sets[i]) if not distinct_capped[i] and distinct_sets[i] is not None else DISTINCT_CAP
            d_label = f">={DISTINCT_CAP}" if distinct_capped[i] else str(dcount)
            is_all_miss = nn == 0
            is_const = (not distinct_capped[i]) and (dcount == 1) and (nn > 0)
            if is_all_miss:
                all_missing_cols.append(col)
                inf_type = "all_null"
            elif i in date_col_indices and date_ok[i] > 0 and date_fail[i] == 0:
                inf_type = "date_mon_yyyy"
            elif i in date_col_indices and date_ok[i] > 0:
                inf_type = "date_mon_yyyy_mixed"
            elif num_ok[i] > 0 and num_fail[i] == 0:
                inf_type = "numeric"
            elif num_ok[i] > 0 and num_ok[i] / nn >= 0.95:
                inf_type = "numeric_mixed"
            else:
                inf_type = "string_or_categorical"
            if is_const:
                constant_cols.append(col)

            in_ls = col in loan_stats_dict
            in_bn = col in browse_notes_dict
            if in_ls:
                dcov = "LoanStats"
            elif in_bn:
                dcov = "browseNotes_only"
            else:
                dcov = "undocumented"

            writer.writerow([
                i + 1,
                col,
                inf_type,
                nn,
                ms,
                mpct,
                d_label,
                distinct_capped[i],
                num_fail[i] if inf_type.startswith("numeric") else "n/a",
                date_fail[i] if i in date_col_indices else "n/a",
                is_const,
                is_all_miss,
                dcov,
            ])

    # Numeric summaries
    num_summaries = {}
    for c in CORE_NUM_COLS:
        arr = num_arrays[c][: num_counts[c]]
        s = summarize_array(arr)
        s["missing_count"] = num_missing[c]
        num_summaries[c] = s

    # Accounting identity summaries
    id_a_clean = id_a_res[:id_valid_n]
    id_a_clean = id_a_clean[~np.isnan(id_a_clean)]
    id_b_clean = id_b_res[:id_valid_n]
    id_b_clean = id_b_clean[~np.isnan(id_b_clean)]

    id_b_status_summary = {}
    for st, vals in id_b_by_status.items():
        arr = np.array(vals, dtype=np.float64)
        id_b_status_summary[st] = {
            "count": int(arr.size),
            "min": round(float(np.min(arr)), 2),
            "p05": round(float(np.percentile(arr, 5)), 2),
            "p50": round(float(np.percentile(arr, 50)), 2),
            "p95": round(float(np.percentile(arr, 95)), 2),
            "max": round(float(np.max(arr)), 2),
            "mean": round(float(np.mean(arr)), 2),
            "sum": round(float(np.sum(arr)), 2),
            "abs_gt_001": int(np.sum(np.abs(arr) > 0.01)),
            "abs_gt_100": int(np.sum(np.abs(arr) > 1.00)),
        }

    elapsed = round(time.perf_counter() - t0, 2)

    def fmt_ym_range(counter: Counter[int]) -> dict[str, Any]:
        if not counter:
            return {"min": None, "max": None, "top_5_latest": []}
        top_latest = sorted(counter.items(), key=lambda x: x[0], reverse=True)[:5]
        return {
            "min_yyyymm": min(counter.keys()),
            "max_yyyymm": max(counter.keys()),
            "distinct_months": len(counter),
            "top_5_latest": [{"yyyymm": k, "count": v} for k, v in top_latest],
        }

    metrics = {
        "run_timestamp_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "elapsed_seconds": elapsed,
        "peak_rss_mb_approx": round(peak_rss_mb, 2),
        "structural": {
            "column_count": n_cols,
            "total_post_header_records": total_post_header,
            "blank_rows": blank_rows,
            "malformed_wrong_col_rows": malformed_rows,
            "non_numeric_id_rows": len(non_numeric_id_records),
            "non_numeric_id_samples": non_numeric_id_records,
            "valid_numeric_id_rows": valid_id_rows,
            "unique_numeric_ids": len(seen_ids),
            "duplicate_id_count": duplicate_id_count,
            "exact_duplicate_rows": exact_duplicate_rows,
            "conflicting_duplicate_ids": conflicting_duplicate_ids,
        },
        "column_overview": {
            "constant_columns": constant_cols,
            "all_missing_columns": all_missing_cols,
            "dict_coverage_counts": {
                "LoanStats": sum(1 for c in header if c in loan_stats_dict),
                "browseNotes_only": sum(1 for c in header if c not in loan_stats_dict and c in browse_notes_dict),
                "undocumented": sum(1 for c in header if c not in loan_stats_dict and c not in browse_notes_dict),
            },
        },
        "core_categoricals": {c: dict(cat_counters[c].most_common()) for c in CORE_CAT_COLS},
        "core_numerics": num_summaries,
        "temporal_audit": {
            "issue_d": fmt_ym_range(issue_d_counts),
            "last_pymnt_d": fmt_ym_range(last_pymnt_d_counts),
            "next_pymnt_d": fmt_ym_range(next_pymnt_d_counts),
            "last_credit_pull_d": fmt_ym_range(last_pull_d_counts),
            "inconsistencies": {
                "last_pymnt_d_before_issue_d": lp_before_issue,
                "last_credit_pull_d_before_issue_d": lcp_before_issue,
                "next_pymnt_d_before_issue_d": np_before_issue,
                "next_pymnt_d_before_last_pymnt_d": np_before_lp,
            },
            "status_by_year": {yr: dict(cnt.most_common()) for yr, cnt in sorted(status_by_year.items())},
            "status_by_term": {t: dict(cnt.most_common()) for t, cnt in sorted(status_by_term.items())},
        },
        "financial_reconciliation": {
            "totals_by_status": {
                st: {
                    "row_count": int(fin_count_by_status[st]),
                    **{k: round(v, 2) for k, v in vals.items()},
                }
                for st, vals in sorted(fin_by_status.items())
            },
            "discrepancies": {
                "loan_amnt_ne_funded_amnt_gt_001_count": loan_ne_funded,
                "loan_amnt_ne_funded_amnt_diff_sum": round(loan_ne_funded_diff_sum, 2),
                "funded_amnt_ne_inv_gt_001_count": funded_ne_inv_001,
                "funded_amnt_ne_inv_diff_sum": round(funded_ne_inv_diff_sum, 2),
                "total_rec_prncp_gt_funded_amnt_001_count": rec_gt_funded_001,
                "total_rec_prncp_gt_funded_amnt_001_excess_sum": round(rec_gt_funded_001_excess, 2),
                "total_rec_prncp_gt_funded_amnt_100_count": rec_gt_funded_100,
                "out_prncp_gt_funded_amnt_001_count": out_gt_funded_001,
                "out_prncp_gt_funded_amnt_001_excess_sum": round(out_gt_funded_001_excess, 2),
                "collection_recovery_fee_gt_recoveries_001_count": fee_gt_rec_001,
                "collection_recovery_fee_gt_recoveries_001_excess_sum": round(fee_gt_rec_001_excess, 2),
            },
            "identity_A_total_pymnt_minus_components": {
                "count": int(id_a_clean.size),
                "min": round(float(np.min(id_a_clean)), 4),
                "p05": round(float(np.percentile(id_a_clean, 5)), 4),
                "p50": round(float(np.percentile(id_a_clean, 50)), 4),
                "p95": round(float(np.percentile(id_a_clean, 95)), 4),
                "max": round(float(np.max(id_a_clean)), 4),
                "mean": round(float(np.mean(id_a_clean)), 4),
                "abs_gt_001": int(np.sum(np.abs(id_a_clean) > 0.01)),
                "abs_gt_100": int(np.sum(np.abs(id_a_clean) > 1.00)),
            },
            "identity_B_funded_minus_rec_prncp_plus_out_prncp": {
                "overall": {
                    "count": int(id_b_clean.size),
                    "min": round(float(np.min(id_b_clean)), 2),
                    "p05": round(float(np.percentile(id_b_clean, 5)), 2),
                    "p50": round(float(np.percentile(id_b_clean, 50)), 2),
                    "p95": round(float(np.percentile(id_b_clean, 95)), 2),
                    "max": round(float(np.max(id_b_clean)), 2),
                    "mean": round(float(np.mean(id_b_clean)), 2),
                    "sum": round(float(np.sum(id_b_clean)), 2),
                    "abs_gt_001": int(np.sum(np.abs(id_b_clean) > 0.01)),
                    "abs_gt_100": int(np.sum(np.abs(id_b_clean) > 1.00)),
                },
                "by_status": id_b_status_summary,
            },
        },
    }

    with open(OUT_METRICS_JSON, "w", encoding="utf-8") as jf:
        json.dump(metrics, jf, indent=2)

    print(f"DONE in {elapsed}s | peak RSS ~{peak_rss_mb:.1f} MB")
    print(f"Wrote: {OUT_COLUMN_PROFILE}")
    print(f"Wrote: {OUT_METRICS_JSON}")


if __name__ == "__main__":
    main()
