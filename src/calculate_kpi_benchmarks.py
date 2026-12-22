"""Independent KPI benchmark, portfolio, cohort, and recovery sensitivity generator.

Reads data/processed/loans_cleaned.parquet strictly read-only in bounded batches
using exact Decimal arithmetic (ROUND_HALF_UP). Verifies pinned dataset identity
and SHA-256 before computation.

Produces aggregate-only cross-platform benchmark fixtures (zero borrower-level data):
  - docs/kpi_benchmarks.csv
  - docs/kpi_benchmarks.json
  - docs/portfolio_reconciliation.csv
  - docs/cohort_reconciliation.csv

Usage:
  .venv\\Scripts\\python.exe src\\calculate_kpi_benchmarks.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import psutil
import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOANS_PATH = PROJECT_ROOT / "data" / "processed" / "loans_cleaned.parquet"
MANIFEST_PATH = PROJECT_ROOT / "data" / "processed" / "cleaning_run_manifest.json"
DOCS_DIR = PROJECT_ROOT / "docs"

PINNED_RUN_ID = "20261222T133151Z_97aedc5e"
PINNED_SCHEMA_VERSION = "1.0.0"
PINNED_ROWS = 2_260_668
PINNED_COLS = 72
PINNED_LOANS_SHA256 = "893ea220dab653e0f0c318e6c1fcc1a35a234dcc0cbd939a493aa84188ec9d79"
KPI_DEFINITIONS_VERSION = "1.0.0"

QUANT_2 = Decimal("0.01")
QUANT_4 = Decimal("0.0001")
QUANT_6 = Decimal("0.000001")


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


def safe_div(numerator: Decimal, denominator: Decimal, quant: Decimal = QUANT_6) -> Decimal | None:
    """Exact Decimal division returning None on zero denominator."""
    if denominator == 0:
        return None
    return (numerator / denominator).quantize(quant, rounding=ROUND_HALF_UP)


def verify_pinned_dataset() -> dict[str, Any]:
    if not LOANS_PATH.exists():
        raise FileNotFoundError(f"Missing cleaned Parquet: {LOANS_PATH}")
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"Missing manifest: {MANIFEST_PATH}")
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if manifest.get("run_id") != PINNED_RUN_ID:
        raise ValueError(f"Run ID mismatch: {manifest.get('run_id')} != {PINNED_RUN_ID}")
    if manifest.get("schema_version") != PINNED_SCHEMA_VERSION:
        raise ValueError(f"Schema version mismatch: {manifest.get('schema_version')}")
    actual_sha = compute_sha256(LOANS_PATH)
    if actual_sha != PINNED_LOANS_SHA256:
        raise ValueError(f"SHA-256 mismatch: {actual_sha} != {PINNED_LOANS_SHA256}")
    pf = pq.ParquetFile(LOANS_PATH)
    if pf.metadata.num_rows != PINNED_ROWS or len(pf.schema_arrow) != PINNED_COLS:
        raise ValueError(f"Shape mismatch: rows={pf.metadata.num_rows}, cols={len(pf.schema_arrow)}")
    return {
        "run_id": PINNED_RUN_ID,
        "schema_version": PINNED_SCHEMA_VERSION,
        "kpi_definitions_version": KPI_DEFINITIONS_VERSION,
        "cleaned_rows": PINNED_ROWS,
        "cleaned_columns": PINNED_COLS,
        "loans_parquet_sha256": actual_sha,
    }


def compute_benchmarks(batch_size: int = 100_000) -> dict[str, Any]:
    t0 = time.perf_counter()
    proc = psutil.Process(os.getpid())
    identity = verify_pinned_dataset()

    pf = pq.ParquetFile(LOANS_PATH)
    read_cols = [
        "loan_status_raw",
        "grade",
        "term_months",
        "cohort_split",
        "is_sept_buffer_eligible",
        "is_resolved",
        "is_legacy_policy",
        "loan_amnt",
        "funded_amnt",
        "out_prncp",
        "total_rec_prncp",
        "int_rate",
        "recoveries",
        "collection_recovery_fee",
        "gross_principal_loss_proxy",
        "net_recovery_amount",
        "net_principal_loss_proxy",
    ]

    # Portfolio accumulators (exact Decimal)
    total_loans = 0
    sum_loan_amnt = Decimal("0.00")
    sum_funded_amnt = Decimal("0.00")
    sum_out_prncp = Decimal("0.00")
    sum_total_rec_prncp = Decimal("0.00")
    sum_recoveries_all = Decimal("0.00")
    sum_fee_all = Decimal("0.00")
    sum_int_rate_x_funded = Decimal("0.00")

    # Standard Charged Off accumulators
    co_count = 0
    co_gross_loss = Decimal("0.00")
    co_recoveries = Decimal("0.00")
    co_fee = Decimal("0.00")
    co_net_recovery = Decimal("0.00")
    co_net_loss_signed = Decimal("0.00")
    co_net_loss_capped_zero = Decimal("0.00")
    co_neg_net_loss_lt_m001 = 0
    co_neg_net_loss_any = 0

    # Loss concentration by credit grade (descriptive portfolio Charged Off only)
    grade_co_net_loss: dict[str, Decimal] = {}
    grade_funded: dict[str, Decimal] = {}

    # Status buckets
    status_counts: dict[str, int] = {}
    status_funded: dict[str, Decimal] = {}
    status_out_prncp: dict[str, Decimal] = {}

    # Cohort buckets: key = f"{term}m_{split}"
    def _empty_cohort() -> dict[str, Any]:
        return {
            "total_chronological": 0,
            "fully_paid": 0,
            "charged_off": 0,
            "resolved_total": 0,
            "unresolved_total": 0,
            "default_status": 0,
            "legacy_excluded": 0,
            "final_eligible": 0,
            "sept_buffer_eligible": 0,
            "sept_buffer_resolved": 0,
            "eligible_funded_amnt": Decimal("0.00"),
            "dev_co_net_loss_signed": Decimal("0.00"),
        }

    cohorts: dict[str, dict[str, Any]] = {
        "36m_dev": _empty_cohort(),
        "36m_holdout": _empty_cohort(),
        "60m_dev": _empty_cohort(),
        "60m_holdout": _empty_cohort(),
        "excluded": _empty_cohort(),
    }

    peak_rss_mb = proc.memory_info().rss / (1024 * 1024)

    for batch in pf.iter_batches(batch_size=batch_size, columns=read_cols):
        cols = {name: batch.column(i).to_pylist() for i, name in enumerate(read_cols)}
        n = batch.num_rows
        for i in range(n):
            total_loans += 1
            st = cols["loan_status_raw"][i]
            gr = cols["grade"][i]
            term = cols["term_months"][i]
            split = cols["cohort_split"][i]
            sept_ok = cols["is_sept_buffer_eligible"][i]
            is_res = cols["is_resolved"][i]
            is_leg = cols["is_legacy_policy"][i]

            la = cols["loan_amnt"][i]
            fa = cols["funded_amnt"][i]
            op = cols["out_prncp"][i]
            trp = cols["total_rec_prncp"][i]
            ir = cols["int_rate"][i]
            rec = cols["recoveries"][i]
            fee = cols["collection_recovery_fee"][i]

            sum_loan_amnt += la
            sum_funded_amnt += fa
            sum_out_prncp += op
            sum_total_rec_prncp += trp
            sum_recoveries_all += rec
            sum_fee_all += fee
            sum_int_rate_x_funded += ir * fa

            status_counts[st] = status_counts.get(st, 0) + 1
            status_funded[st] = status_funded.get(st, Decimal("0.00")) + fa
            status_out_prncp[st] = status_out_prncp.get(st, Decimal("0.00")) + op
            grade_funded[gr] = grade_funded.get(gr, Decimal("0.00")) + fa

            if st == "Charged Off":
                gl = cols["gross_principal_loss_proxy"][i]
                nr = cols["net_recovery_amount"][i]
                nl = cols["net_principal_loss_proxy"][i]
                co_count += 1
                co_gross_loss += gl
                co_recoveries += rec
                co_fee += fee
                co_net_recovery += nr
                co_net_loss_signed += nl
                if nl > 0:
                    co_net_loss_capped_zero += nl
                if nl < 0:
                    co_neg_net_loss_any += 1
                if nl < Decimal("-0.01"):
                    co_neg_net_loss_lt_m001 += 1
                grade_co_net_loss[gr] = grade_co_net_loss.get(gr, Decimal("0.00")) + nl

            ckey = "excluded" if split == "excluded" else f"{term}m_{split}"
            cb = cohorts[ckey]
            cb["total_chronological"] += 1
            if sept_ok:
                cb["sept_buffer_eligible"] += 1
                if is_res:
                    cb["sept_buffer_resolved"] += 1
            if is_leg:
                cb["legacy_excluded"] += 1
            elif st == "Fully Paid":
                cb["fully_paid"] += 1
                cb["resolved_total"] += 1
                cb["final_eligible"] += 1
                cb["eligible_funded_amnt"] += fa
            elif st == "Charged Off":
                cb["charged_off"] += 1
                cb["resolved_total"] += 1
                cb["final_eligible"] += 1
                cb["eligible_funded_amnt"] += fa
                # Store net loss ONLY for dev cohorts (holdout outcomes stay frozen)
                if split == "dev":
                    cb["dev_co_net_loss_signed"] += cols["net_principal_loss_proxy"][i]
            else:
                cb["unresolved_total"] += 1
                if st == "Default":
                    cb["default_status"] += 1

        peak_rss_mb = max(peak_rss_mb, proc.memory_info().rss / (1024 * 1024))

    # Portfolio population reconciliation
    fp_cnt = status_counts.get("Fully Paid", 0)
    resolved_cnt = fp_cnt + co_count
    default_cnt = status_counts.get("Default", 0)
    current_cnt = status_counts.get("Current", 0)
    grace_cnt = status_counts.get("In Grace Period", 0)
    late_16_30_cnt = status_counts.get("Late (16-30 days)", 0)
    late_31_120_cnt = status_counts.get("Late (31-120 days)", 0)
    late_total_cnt = late_16_30_cnt + late_31_120_cnt
    legacy_fp_cnt = status_counts.get("Does not meet the credit policy. Status:Fully Paid", 0)
    legacy_co_cnt = status_counts.get("Does not meet the credit policy. Status:Charged Off", 0)
    legacy_total_cnt = legacy_fp_cnt + legacy_co_cnt
    unresolved_cnt = current_cnt + grace_cnt + late_total_cnt + default_cnt

    assert resolved_cnt + unresolved_cnt + legacy_total_cnt == total_loans

    # Derived KPI ratios (exact Decimal)
    kpi_05a_pct = safe_div(Decimal(co_count) * Decimal(100), Decimal(total_loans), QUANT_4)
    kpi_06_pct = safe_div(Decimal(default_cnt) * Decimal(100), Decimal(total_loans), QUANT_6)
    kpi_11_wavg_rate = safe_div(sum_int_rate_x_funded, sum_funded_amnt, QUANT_4)
    kpi_10_gross_rec_pct = safe_div(co_recoveries * Decimal(100), co_gross_loss, QUANT_4)
    kpi_10_net_rec_pct = safe_div(co_net_recovery * Decimal(100), co_gross_loss, QUANT_4)

    # Development-cohort-only rates (HOLD OUTCOMES STRICTLY FROZEN)
    d36 = cohorts["36m_dev"]
    d60 = cohorts["60m_dev"]
    kpi_05b_36m_dev_pct = safe_div(Decimal(d36["charged_off"]) * Decimal(100), Decimal(d36["resolved_total"]), QUANT_4)
    kpi_05b_60m_dev_pct = safe_div(Decimal(d60["charged_off"]) * Decimal(100), Decimal(d60["resolved_total"]), QUANT_4)
    kpi_09_36m_dev_pct = safe_div(d36["dev_co_net_loss_signed"] * Decimal(100), d36["eligible_funded_amnt"], QUANT_4)
    kpi_09_60m_dev_pct = safe_div(d60["dev_co_net_loss_signed"] * Decimal(100), d60["eligible_funded_amnt"], QUANT_4)

    # Grade loss concentration (descriptive portfolio Charged Off share)
    grade_pareto: dict[str, dict[str, str]] = {}
    for g in sorted(grade_funded):
        g_loss = grade_co_net_loss.get(g, Decimal("0.00"))
        g_share = safe_div(g_loss * Decimal(100), co_net_loss_signed, QUANT_4)
        g_vol_share = safe_div(grade_funded[g] * Decimal(100), sum_funded_amnt, QUANT_4)
        grade_pareto[g] = {
            "co_net_loss_proxy": str(g_loss),
            "loss_share_pct": str(g_share) if g_share is not None else "",
            "funded_volume_share_pct": str(g_vol_share) if g_vol_share is not None else "",
        }

    # Build 19-KPI catalog (16 feasible + 3 unsupported)
    common_round = "DECIMAL(14,2) ROUND_HALF_UP for currency; exact Decimal division rounded ROUND_HALF_UP for ratios"
    kpis: list[dict[str, Any]] = [
        {
            "kpi_id": "KPI-01",
            "kpi_name": "Total Distinct Loans",
            "status": "COMPUTED",
            "feasibility": "Supported",
            "scope": "portfolio_all_valid_loans",
            "formula": "COUNT(DISTINCT loan_id)",
            "eligible_population": "All valid numeric-ID loans (excl. 33 quarantined rows)",
            "numerator": str(total_loans),
            "denominator": "",
            "actual_value": str(total_loans),
            "unit": "count",
            "exclusion_count": 33,
            "missing_value_treatment": "0 nulls; 0 duplicates",
            "precision_rule": "exact integer",
            "cross_platform_tolerance": "exact (0)",
            "limitations": "Issued loans only; excludes rejected applications.",
        },
        {
            "kpi_id": "KPI-02",
            "kpi_name": "Requested Loan Amount",
            "status": "COMPUTED",
            "feasibility": "Supported",
            "scope": "portfolio_all_valid_loans",
            "formula": "SUM(loan_amnt)",
            "eligible_population": "All valid loans",
            "numerator": str(sum_loan_amnt),
            "denominator": "",
            "actual_value": str(sum_loan_amnt),
            "unit": "USD",
            "exclusion_count": 33,
            "missing_value_treatment": "0 nulls",
            "precision_rule": common_round,
            "cross_platform_tolerance": "exact ($0.00)",
            "limitations": "Differs from funded_amnt on 2,065 older loans ($11,907,325.00).",
        },
        {
            "kpi_id": "KPI-03",
            "kpi_name": "Originated / Funded Principal",
            "status": "COMPUTED",
            "feasibility": "Supported",
            "scope": "portfolio_all_valid_loans",
            "formula": "SUM(funded_amnt)",
            "eligible_population": "All valid loans",
            "numerator": str(sum_funded_amnt),
            "denominator": "",
            "actual_value": str(sum_funded_amnt),
            "unit": "USD",
            "exclusion_count": 33,
            "missing_value_treatment": "0 nulls",
            "precision_rule": common_round,
            "cross_platform_tolerance": "exact ($0.00)",
            "limitations": "Includes legacy policy loans in portfolio-wide descriptive total.",
        },
        {
            "kpi_id": "KPI-04",
            "kpi_name": "Outstanding Principal",
            "status": "COMPUTED",
            "feasibility": "Supported",
            "scope": "portfolio_all_valid_loans",
            "formula": "SUM(out_prncp)",
            "eligible_population": "All valid loans",
            "numerator": str(sum_out_prncp),
            "denominator": "",
            "actual_value": str(sum_out_prncp),
            "unit": "USD",
            "exclusion_count": 33,
            "missing_value_treatment": "0 nulls",
            "precision_rule": common_round,
            "cross_platform_tolerance": "exact ($0.00)",
            "limitations": "Static snapshot balance (inferred ~Mar/Apr 2019).",
        },
        {
            "kpi_id": "KPI-05a",
            "kpi_name": "Snapshot Charge-Off Share (Portfolio-Wide)",
            "status": "COMPUTED",
            "feasibility": "Supported",
            "scope": "portfolio_all_valid_loans",
            "formula": "COUNT(loan_status_raw = 'Charged Off') / COUNT(DISTINCT loan_id) * 100",
            "eligible_population": "All valid loans (descriptive snapshot)",
            "numerator": str(co_count),
            "denominator": str(total_loans),
            "actual_value": str(kpi_05a_pct),
            "unit": "pct",
            "exclusion_count": 33,
            "missing_value_treatment": "NULL on zero denominator",
            "precision_rule": "4 decimal places ROUND_HALF_UP (%)",
            "cross_platform_tolerance": "±0.0001 pct pts",
            "limitations": "Descriptive snapshot share mixing mature & immature/unresolved loans; NOT a fixed-horizon PD.",
        },
        {
            "kpi_id": "KPI-05b",
            "kpi_name": "Resolved-Cohort Charge-Off Rate (Dev Cohorts Only)",
            "status": "COMPUTED",
            "feasibility": "Supported with limitations",
            "scope": "dev_cohorts_only_holdout_frozen",
            "formula": "COUNT(Charged Off) / COUNT(Fully Paid OR Charged Off) * 100",
            "eligible_population": "Mature dev cohorts by term (36m: 2011-2014; 60m: 2011-2012); holdout frozen",
            "numerator": f"36m_dev={d36['charged_off']};60m_dev={d60['charged_off']}",
            "denominator": f"36m_dev={d36['resolved_total']};60m_dev={d60['resolved_total']}",
            "actual_value": f"36m_dev={kpi_05b_36m_dev_pct};60m_dev={kpi_05b_60m_dev_pct}",
            "unit": "pct",
            "exclusion_count": total_loans - d36["resolved_total"] - d60["resolved_total"],
            "missing_value_treatment": "NULL on zero denominator; unresolved & legacy excluded",
            "precision_rule": "4 decimal places ROUND_HALF_UP (%)",
            "cross_platform_tolerance": "±0.0001 pct pts",
            "limitations": "Lifetime snapshot rate (not fixed-horizon PD). Holdout charge-off rates intentionally withheld per freeze rule.",
        },
        {
            "kpi_id": "KPI-06",
            "kpi_name": "Default Status Rate (Snapshot)",
            "status": "COMPUTED",
            "feasibility": "Supported",
            "scope": "portfolio_all_valid_loans",
            "formula": "COUNT(loan_status_raw = 'Default') / COUNT(DISTINCT loan_id) * 100",
            "eligible_population": "All valid loans",
            "numerator": str(default_cnt),
            "denominator": str(total_loans),
            "actual_value": str(kpi_06_pct),
            "unit": "pct",
            "exclusion_count": 33,
            "missing_value_treatment": "NULL on zero denominator",
            "precision_rule": "6 decimal places ROUND_HALF_UP (%)",
            "cross_platform_tolerance": "±0.000001 pct pts",
            "limitations": "Transitional snapshot status kept strictly separate from Charged Off.",
        },
        {
            "kpi_id": "KPI-07",
            "kpi_name": "Gross Principal Loss Proxy (Signed)",
            "status": "COMPUTED",
            "feasibility": "Supported with limitations",
            "scope": "standard_charged_off",
            "formula": "SUM(funded_amnt - total_rec_prncp) WHERE loan_status_raw = 'Charged Off'",
            "eligible_population": "Standard Charged Off loans (n=268,559; excludes legacy)",
            "numerator": str(co_gross_loss),
            "denominator": "",
            "actual_value": str(co_gross_loss),
            "unit": "USD",
            "exclusion_count": total_loans - co_count,
            "missing_value_treatment": "NULL for non-CO loans; signed values preserved",
            "precision_rule": common_round,
            "cross_platform_tolerance": "exact ($0.00)",
            "limitations": "Derived proxy; no explicit charged_off_principal column exists.",
        },
        {
            "kpi_id": "KPI-08",
            "kpi_name": "Estimated Net Principal Loss Proxy (Signed)",
            "status": "COMPUTED",
            "feasibility": "Supported with limitations",
            "scope": "standard_charged_off",
            "formula": "SUM((funded_amnt - total_rec_prncp) - (recoveries - collection_recovery_fee)) WHERE Charged Off",
            "eligible_population": "Standard Charged Off loans (n=268,559; excludes legacy)",
            "numerator": str(co_net_loss_signed),
            "denominator": "",
            "actual_value": str(co_net_loss_signed),
            "unit": "USD",
            "exclusion_count": total_loans - co_count,
            "missing_value_treatment": "NULL for non-CO loans; signed values preserved (never floored)",
            "precision_rule": common_round,
            "cross_platform_tolerance": "exact ($0.00)",
            "limitations": "85 CO loans < -$0.01 (signed). Recovery composition unverified. +$11.66 ROUND_HALF_UP delta vs unrounded raw fee sum.",
        },
        {
            "kpi_id": "KPI-09",
            "kpi_name": "Net Principal Loss Rate Proxy (Dev Cohorts Only)",
            "status": "COMPUTED",
            "feasibility": "Supported with limitations",
            "scope": "dev_cohorts_only_holdout_frozen",
            "formula": "SUM(net_principal_loss_proxy WHERE CO) / SUM(funded_amnt WHERE FP OR CO) * 100",
            "eligible_population": "Mature dev cohorts by term (36m: 2011-2014; 60m: 2011-2012); holdout frozen",
            "numerator": f"36m_dev={d36['dev_co_net_loss_signed']};60m_dev={d60['dev_co_net_loss_signed']}",
            "denominator": f"36m_dev={d36['eligible_funded_amnt']};60m_dev={d60['eligible_funded_amnt']}",
            "actual_value": f"36m_dev={kpi_09_36m_dev_pct};60m_dev={kpi_09_60m_dev_pct}",
            "unit": "pct",
            "exclusion_count": total_loans - d36["resolved_total"] - d60["resolved_total"],
            "missing_value_treatment": "NULL on zero denominator",
            "precision_rule": "4 decimal places ROUND_HALF_UP (%)",
            "cross_platform_tolerance": "±0.0001 pct pts",
            "limitations": "Inherits KPI-08 proxy and recovery-lag caveats. Holdout loss rates intentionally withheld per freeze rule.",
        },
        {
            "kpi_id": "KPI-10",
            "kpi_name": "Recovery Rate (Gross & Net)",
            "status": "COMPUTED",
            "feasibility": "Supported with limitations",
            "scope": "standard_charged_off",
            "formula": "gross=SUM(recoveries)/SUM(gross_loss)*100; net=SUM(recoveries-fee)/SUM(gross_loss)*100",
            "eligible_population": "Standard Charged Off loans (n=268,559)",
            "numerator": f"gross={co_recoveries};net={co_net_recovery}",
            "denominator": str(co_gross_loss),
            "actual_value": f"gross={kpi_10_gross_rec_pct};net={kpi_10_net_rec_pct}",
            "unit": "pct",
            "exclusion_count": total_loans - co_count,
            "missing_value_treatment": "NULL on zero denominator",
            "precision_rule": "4 decimal places ROUND_HALF_UP (%)",
            "cross_platform_tolerance": "±0.0001 pct pts",
            "limitations": "Recovery composition (principal vs interest/fees/settlements) unverified; newer charge-offs have shorter collection windows.",
        },
        {
            "kpi_id": "KPI-11",
            "kpi_name": "Funded-Amount-Weighted Average Interest Rate",
            "status": "COMPUTED",
            "feasibility": "Supported",
            "scope": "portfolio_all_valid_loans",
            "formula": "SUM(int_rate * funded_amnt) / SUM(funded_amnt)",
            "eligible_population": "All valid loans",
            "numerator": str(sum_int_rate_x_funded.quantize(QUANT_2, rounding=ROUND_HALF_UP)),
            "denominator": str(sum_funded_amnt),
            "actual_value": str(kpi_11_wavg_rate),
            "unit": "pct",
            "exclusion_count": 33,
            "missing_value_treatment": "NULL on zero denominator",
            "precision_rule": "4 decimal places ROUND_HALF_UP (%)",
            "cross_platform_tolerance": "±0.0001 pct pts",
            "limitations": "Contractual origination pricing only — NOT realized investor revenue or yield.",
        },
        {
            "kpi_id": "KPI-12",
            "kpi_name": "Loss Concentration / Pareto Share (by Grade)",
            "status": "COMPUTED",
            "feasibility": "Supported with limitations",
            "scope": "descriptive_charged_off_by_grade",
            "formula": "Segment SUM(net_principal_loss_proxy) / Total CO SUM(net_principal_loss_proxy) * 100",
            "eligible_population": "Standard Charged Off loans grouped by credit grade A-G",
            "numerator": "segmented_by_grade",
            "denominator": str(co_net_loss_signed),
            "actual_value": ";".join(f"{g}={grade_pareto[g]['loss_share_pct']}" for g in sorted(grade_pareto)),
            "unit": "pct",
            "exclusion_count": total_loans - co_count,
            "missing_value_treatment": "NULL on zero denominator",
            "precision_rule": "4 decimal places ROUND_HALF_UP (%)",
            "cross_platform_tolerance": "±0.0001 pct pts per grade",
            "limitations": "Inherits KPI-08 proxy caveat; descriptive only (not a holdout policy metric).",
        },
        {
            "kpi_id": "KPI-13",
            "kpi_name": "Policy Simulation: Retained Loan Count & Funded Volume",
            "status": "DEFERRED_TO_POLICY_SIMULATION",
            "feasibility": "Supported with limitations",
            "scope": "mature_cohorts_pending_policy_rule",
            "formula": "COUNT(DISTINCT loan_id), SUM(funded_amnt) WHERE passes_rule = TRUE",
            "eligible_population": "Mature cohorts excl. legacy (awaiting approved policy rules)",
            "numerator": "",
            "denominator": "",
            "actual_value": "",
            "unit": "count / USD",
            "exclusion_count": 0,
            "missing_value_treatment": "N/A until policy rules defined",
            "precision_rule": "exact integer / exact USD",
            "cross_platform_tolerance": "exact",
            "limitations": "No lending policy rule evaluated in Phase 2 Task 6. Issued loans only.",
        },
        {
            "kpi_id": "KPI-14",
            "kpi_name": "Policy Simulation: Historical Losses Excluded",
            "status": "DEFERRED_TO_POLICY_SIMULATION",
            "feasibility": "Supported with limitations",
            "scope": "mature_cohorts_pending_policy_rule",
            "formula": "SUM(net_principal_loss_proxy) WHERE passes_rule = FALSE AND Charged Off",
            "eligible_population": "Mature cohorts excl. legacy (awaiting approved policy rules)",
            "numerator": "",
            "denominator": "",
            "actual_value": "",
            "unit": "USD",
            "exclusion_count": 0,
            "missing_value_treatment": "N/A until policy rules defined",
            "precision_rule": common_round,
            "cross_platform_tolerance": "exact ($0.00)",
            "limitations": "Retrospective counterfactual only — NOT guaranteed future savings.",
        },
        {
            "kpi_id": "KPI-15",
            "kpi_name": "Policy Simulation: Good Loans Excluded",
            "status": "DEFERRED_TO_POLICY_SIMULATION",
            "feasibility": "Supported with limitations",
            "scope": "mature_cohorts_pending_policy_rule",
            "formula": "COUNT(DISTINCT loan_id), SUM(funded_amnt) WHERE passes_rule = FALSE AND Fully Paid",
            "eligible_population": "Mature cohorts excl. legacy (awaiting approved policy rules)",
            "numerator": "",
            "denominator": "",
            "actual_value": "",
            "unit": "count / USD",
            "exclusion_count": 0,
            "missing_value_treatment": "N/A until policy rules defined",
            "precision_rule": "exact integer / exact USD",
            "cross_platform_tolerance": "exact",
            "limitations": "Issued-loan opportunity cost only.",
        },
        {
            "kpi_id": "KPI-16",
            "kpi_name": "Fixed-Horizon Default Rate (12m / 24m PD)",
            "status": "UNSUPPORTED",
            "feasibility": "Unsupported",
            "scope": "out_of_scope",
            "formula": "Event-dated default within fixed horizon H",
            "eligible_population": "Not feasible",
            "numerator": "",
            "denominator": "",
            "actual_value": "",
            "unit": "pct",
            "exclusion_count": 0,
            "missing_value_treatment": "No fabricated value",
            "precision_rule": "N/A",
            "cross_platform_tolerance": "N/A",
            "limitations": "Missing default_date, chargeoff_date, and monthly status history.",
        },
        {
            "kpi_id": "KPI-17",
            "kpi_name": "Realized Investor IRR / ROI",
            "status": "UNSUPPORTED",
            "feasibility": "Unsupported",
            "scope": "out_of_scope",
            "formula": "Time-weighted cash-flow XIRR",
            "eligible_population": "Not feasible",
            "numerator": "",
            "denominator": "",
            "actual_value": "",
            "unit": "pct",
            "exclusion_count": 0,
            "missing_value_treatment": "No fabricated value",
            "precision_rule": "N/A",
            "cross_platform_tolerance": "N/A",
            "limitations": "Missing dated monthly cash-flow history and servicing/tax adjustments.",
        },
        {
            "kpi_id": "KPI-18",
            "kpi_name": "Total Applicant Approval Rate",
            "status": "UNSUPPORTED",
            "feasibility": "Unsupported",
            "scope": "out_of_scope",
            "formula": "Issued / (Issued + Rejected)",
            "eligible_population": "Not feasible",
            "numerator": "",
            "denominator": "",
            "actual_value": "",
            "unit": "pct",
            "exclusion_count": 0,
            "missing_value_treatment": "No fabricated value",
            "precision_rule": "N/A",
            "cross_platform_tolerance": "N/A",
            "limitations": "Rejected applications dataset excluded from scope.",
        },
    ]

    # Recovery sensitivity (only the 3 approved views in docs/kpi_definitions.md)
    recovery_sensitivity = [
        {
            "scenario": "net_recovery_credit_baseline",
            "label": "Baseline — Net Recovery Credit (signed)",
            "formula": "SUM((funded_amnt - total_rec_prncp) - (recoveries - collection_recovery_fee)) WHERE Charged Off",
            "eligible_population": co_count,
            "aggregate_loss_proxy_usd": str(co_net_loss_signed),
            "delta_vs_baseline_usd": "0.00",
            "interpretation": "Primary approved proxy. Preserves 85 rows < -$0.01 (signed); fee subtracted once.",
        },
        {
            "scenario": "gross_principal_loss_0pct_recovery",
            "label": "Alternative — Gross Principal Loss Proxy (0% recovery credit)",
            "formula": "SUM(funded_amnt - total_rec_prncp) WHERE Charged Off",
            "eligible_population": co_count,
            "aggregate_loss_proxy_usd": str(co_gross_loss),
            "delta_vs_baseline_usd": str(co_gross_loss - co_net_loss_signed),
            "interpretation": "Conservative upper-bound principal loss assuming zero net post-charge-off recovery.",
        },
        {
            "scenario": "capped_at_zero_interpretive_check",
            "label": "Interpretive Check — Capped-at-Zero Net Loss Proxy",
            "formula": "SUM(MAX(0, net_principal_loss_proxy)) WHERE Charged Off",
            "eligible_population": co_count,
            "aggregate_loss_proxy_usd": str(co_net_loss_capped_zero),
            "delta_vs_baseline_usd": str(co_net_loss_capped_zero - co_net_loss_signed),
            "interpretation": "Interpretive check only; floors negative rows to $0.00 without replacing signed baseline.",
        },
    ]

    # Portfolio reconciliation rows
    portfolio_rows: list[dict[str, Any]] = [
        ("all_issued_loans", "All valid issued loans", total_loans, sum_funded_amnt, sum_out_prncp, "Complete valid portfolio"),
        ("standard_fully_paid", "Fully Paid", fp_cnt, status_funded["Fully Paid"], status_out_prncp["Fully Paid"], "Resolved good"),
        ("standard_charged_off", "Charged Off", co_count, status_funded["Charged Off"], status_out_prncp["Charged Off"], "Resolved charged off"),
        ("standard_resolved_total", "Fully Paid + Charged Off", resolved_cnt, status_funded["Fully Paid"] + status_funded["Charged Off"], Decimal("0.00"), "Primary resolved denominator"),
        ("current", "Current", current_cnt, status_funded["Current"], status_out_prncp["Current"], "Unresolved active (NOT success)"),
        ("in_grace_period", "In Grace Period", grace_cnt, status_funded["In Grace Period"], status_out_prncp["In Grace Period"], "Unresolved delinquent"),
        ("late_16_30", "Late (16-30 days)", late_16_30_cnt, status_funded["Late (16-30 days)"], status_out_prncp["Late (16-30 days)"], "Unresolved delinquent"),
        ("late_31_120", "Late (31-120 days)", late_31_120_cnt, status_funded["Late (31-120 days)"], status_out_prncp["Late (31-120 days)"], "Unresolved delinquent"),
        ("late_total", "Late (16-120 days total)", late_total_cnt, status_funded["Late (16-30 days)"] + status_funded["Late (31-120 days)"], status_out_prncp["Late (16-30 days)"] + status_out_prncp["Late (31-120 days)"], "Unresolved delinquent subtotal"),
        ("default_status", "Default", default_cnt, status_funded["Default"], status_out_prncp["Default"], "Unresolved default status (separate from Charged Off)"),
        ("unresolved_total", "Current + Grace + Late + Default", unresolved_cnt, status_funded["Current"] + status_funded["In Grace Period"] + status_funded["Late (16-30 days)"] + status_funded["Late (31-120 days)"] + status_funded["Default"], status_out_prncp["Current"] + status_out_prncp["In Grace Period"] + status_out_prncp["Late (16-30 days)"] + status_out_prncp["Late (31-120 days)"] + status_out_prncp["Default"], "Total unresolved exposure"),
        ("legacy_policy_fp", "Does not meet the credit policy. Status:Fully Paid", legacy_fp_cnt, status_funded["Does not meet the credit policy. Status:Fully Paid"], Decimal("0.00"), "Legacy policy excluded from primary cohorts"),
        ("legacy_policy_co", "Does not meet the credit policy. Status:Charged Off", legacy_co_cnt, status_funded["Does not meet the credit policy. Status:Charged Off"], Decimal("0.00"), "Legacy policy excluded from primary cohorts"),
        ("legacy_policy_total", "Legacy policy total", legacy_total_cnt, status_funded["Does not meet the credit policy. Status:Fully Paid"] + status_funded["Does not meet the credit policy. Status:Charged Off"], Decimal("0.00"), "Descriptive portfolio only"),
    ]

    cohort_rows_out: list[dict[str, Any]] = []
    for ckey in ("36m_dev", "36m_holdout", "60m_dev", "60m_holdout", "excluded"):
        cb = cohorts[ckey]
        cohort_rows_out.append({
            "cohort_key": ckey,
            "total_chronological": cb["total_chronological"],
            "standard_resolved": cb["resolved_total"],
            "standard_fully_paid": cb["fully_paid"],
            "standard_charged_off": cb["charged_off"],
            "unresolved_count": cb["unresolved_total"],
            "default_status_count": cb["default_status"],
            "legacy_excluded_count": cb["legacy_excluded"],
            "final_eligible_count": cb["final_eligible"],
            "sept_buffer_eligible_count": cb["sept_buffer_eligible"],
            "sept_buffer_resolved_count": cb["sept_buffer_resolved"],
            "eligible_funded_principal_usd": str(cb["eligible_funded_amnt"]),
        })

    # Verify complete cohort reconciliation without double counting
    assert sum(r["total_chronological"] for r in cohort_rows_out) == total_loans

    elapsed_s = round(time.perf_counter() - t0, 2)
    payload: dict[str, Any] = {
        "dataset_identity": identity,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "execution": {
            "duration_seconds": elapsed_s,
            "peak_rss_mb_approx": round(peak_rss_mb, 2),
            "batch_size": batch_size,
        },
        "portfolio_financial_totals": {
            "loan_amnt": str(sum_loan_amnt),
            "funded_amnt": str(sum_funded_amnt),
            "out_prncp": str(sum_out_prncp),
            "total_rec_prncp": str(sum_total_rec_prncp),
            "recoveries_all_loans": str(sum_recoveries_all),
            "collection_recovery_fee_all_loans": str(sum_fee_all),
        },
        "charged_off_financial_totals": {
            "loan_count": co_count,
            "gross_principal_loss_proxy": str(co_gross_loss),
            "recoveries": str(co_recoveries),
            "collection_recovery_fee": str(co_fee),
            "net_recovery_amount": str(co_net_recovery),
            "net_principal_loss_proxy_signed": str(co_net_loss_signed),
            "net_principal_loss_proxy_capped_zero": str(co_net_loss_capped_zero),
            "neg_net_loss_lt_0_count": co_neg_net_loss_any,
            "neg_net_loss_lt_m001_count": co_neg_net_loss_lt_m001,
        },
        "grade_loss_concentration_descriptive": grade_pareto,
        "recovery_sensitivity": recovery_sensitivity,
        "kpis": kpis,
        "portfolio_reconciliation": [
            {
                "group_key": g,
                "label": lbl,
                "loan_count": cnt,
                "share_of_all_loans_pct": str(safe_div(Decimal(cnt) * Decimal(100), Decimal(total_loans), QUANT_4)),
                "funded_principal_usd": str(fa),
                "out_prncp_usd": str(op),
                "notes": note,
            }
            for g, lbl, cnt, fa, op, note in portfolio_rows
        ],
        "cohort_reconciliation": cohort_rows_out,
    }
    return payload


def write_outputs(payload: dict[str, Any]) -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    # 1. JSON
    (DOCS_DIR / "kpi_benchmarks.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # 2. kpi_benchmarks.csv
    kpi_cols = [
        "kpi_id", "kpi_name", "status", "feasibility", "scope", "formula",
        "eligible_population", "numerator", "denominator", "actual_value",
        "unit", "exclusion_count", "missing_value_treatment",
        "precision_rule", "cross_platform_tolerance", "limitations",
    ]
    with open(DOCS_DIR / "kpi_benchmarks.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=kpi_cols)
        w.writeheader()
        w.writerows(payload["kpis"])

    # 3. portfolio_reconciliation.csv
    port_cols = [
        "group_key", "label", "loan_count", "share_of_all_loans_pct",
        "funded_principal_usd", "out_prncp_usd", "notes",
    ]
    with open(DOCS_DIR / "portfolio_reconciliation.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=port_cols)
        w.writeheader()
        w.writerows(payload["portfolio_reconciliation"])

    # 4. cohort_reconciliation.csv
    coh_cols = [
        "cohort_key", "total_chronological", "standard_resolved",
        "standard_fully_paid", "standard_charged_off", "unresolved_count",
        "default_status_count", "legacy_excluded_count", "final_eligible_count",
        "sept_buffer_eligible_count", "sept_buffer_resolved_count",
        "eligible_funded_principal_usd",
    ]
    with open(DOCS_DIR / "cohort_reconciliation.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=coh_cols)
        w.writeheader()
        w.writerows(payload["cohort_reconciliation"])


def main() -> None:
    payload = compute_benchmarks()
    write_outputs(payload)
    print(json.dumps({
        "status": "SUCCESS",
        "run_id": payload["dataset_identity"]["run_id"],
        "duration_seconds": payload["execution"]["duration_seconds"],
        "peak_rss_mb_approx": payload["execution"]["peak_rss_mb_approx"],
        "outputs": [
            "docs/kpi_benchmarks.json",
            "docs/kpi_benchmarks.csv",
            "docs/portfolio_reconciliation.csv",
            "docs/cohort_reconciliation.csv",
        ],
    }, indent=2))


if __name__ == "__main__":
    main()
