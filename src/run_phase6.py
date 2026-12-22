"""Reconcile Q19 on development, freeze once, and run Q20 on the approved holdout."""

from __future__ import annotations

import argparse
import csv
import json
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import psycopg
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds
from psycopg.rows import dict_row

from calculate_kpi_benchmarks import LOANS_PATH, verify_pinned_dataset
from db_config import PROJECT_ROOT, connect
from phase6_metrics import KEYS, METRICS, ZERO, choose_policy, read_grain, stability, summarize, validate_grain


DESIGN = PROJECT_ROOT / "docs/phase6_policy_design.json"
RESULTS = PROJECT_ROOT / "docs/phase6_results"
FREEZE = RESULTS / "policy_freeze.json"
DIGEST = RESULTS / "policy_freeze.sha256"
SQL = PROJECT_ROOT / "sql/policy"
DEV_GRAIN = RESULTS / "q19_development_aggregates.csv"
DEV_RECEIPT = RESULTS / "q19_reconciliation.json"
FEATURE_META = ("loan_id", "issue_date", "cohort_split", "is_mature_cohort", "is_sept_buffer_eligible")
STRUCTURAL_COLUMNS = ("term_months", "issue_date", "cohort_split", "is_mature_cohort", "is_sept_buffer_eligible")
VALID_GRADES = pa.array(list("ABCDEFG"))
METHOD_FILES = (
    DESIGN, SQL / "q19_development.sql", SQL / "q20_holdout.sql", SQL / "policy_metrics.sql",
    Path(__file__), Path(__file__).with_name("phase6_metrics.py"),
    PROJECT_ROOT / "docs/cohort_definition.md", PROJECT_ROOT / "docs/kpi_definitions.md",
    PROJECT_ROOT / "docs/cleaning_rules.md", PROJECT_ROOT / "sql/03_create_views.sql",
)


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def json_bytes(data):
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8")


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def export(path, rows):
    temp = path.with_suffix(".csv.tmp")
    with temp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def write_json(path, data):
    temp = path.with_suffix(".json.tmp")
    temp.write_bytes(json_bytes(data))
    temp.replace(path)


def design_config():
    design = json.loads(DESIGN.read_bytes())
    if design["predictors"] != ["grade", "dti"] or not set(design["predictors"]) <= set(design["approved_view_features"]):
        raise ValueError("Policy inputs do not match the approved origination rules")
    windows = [(c["term"], c["dev_start"], c["holdout_start"], c["holdout_end"], c["sept_end"])
               for c in design["cohorts"]]
    if windows != [(36, "2011-01-01", "2015-01-01", "2016-01-01", "2015-10-01"),
                   (60, "2011-01-01", "2013-01-01", "2014-01-01", "2013-10-01")]:
        raise ValueError("The dates depart from the signed-off chronological windows")
    policies = design["policies"]
    if policies[0] != {"policy": "retain_all", "max_grade": None, "dti_below": None}:
        raise ValueError("Policy baseline must retain all eligible loans")
    if len({p["policy"] for p in policies}) != len(policies) or any(
        set(p) != {"policy", "max_grade", "dti_below"}
        or p["max_grade"] not in (None, *"ABCDEFG") or p["dti_below"] not in (None, 20, 30)
        for p in policies
    ):
        raise ValueError("Invalid policy configuration")
    return design


def structural_evidence(catalog, design):
    """Verify both split assignments using only dates, term and flags."""
    permitted_splits = ds.field("cohort_split").isin(["dev", "holdout"])
    counts = Counter()
    cohorts = {c["term"]: c for c in design["cohorts"]}
    for batch in catalog.to_batches(columns=list(STRUCTURAL_COLUMNS), filter=permitted_splits,
                                    batch_size=50_000, use_threads=False):
        for (term, issue_date, split, mature, sept), n in Counter(
                zip(*(column.to_pylist() for column in batch.columns))).items():
            cohort = cohorts[term]
            start = date.fromisoformat(cohort["dev_start"])
            boundary = date.fromisoformat(cohort["holdout_start"])
            end = date.fromisoformat(cohort["holdout_end"])
            sept_end = date.fromisoformat(cohort["sept_end"])
            expected = "dev" if start <= issue_date < boundary else "holdout" if boundary <= issue_date < end else None
            if split != expected or not mature or sept != (start <= issue_date < sept_end):
                raise ValueError("Parquet cohort separation or maturity flag disagrees with the approved dates")
            counts[term, split, "full"] += n
            if split == "holdout" and sept:
                counts[term, split, "september"] += n
    for c in design["cohorts"]:
        for split, window, key in (("dev", "full", "dev_issued"), ("holdout", "full", "holdout_issued"),
                                   ("holdout", "september", "sept_issued")):
            if counts[c["term"], split, window] != c[key]:
                raise ValueError("Parquet chronology disagrees with the approved structural cohort counts")
    return counts


def warehouse_preflight(cur, design, identity, evidence):
    cur.execute("SELECT current_setting('transaction_read_only') AS read_only")
    if cur.fetchone()["read_only"] != "on":
        raise ValueError("Read-only PostgreSQL session is required")
    cur.execute("""
        SELECT cleaning_run_id, loans_parquet_sha256, rows_loaded FROM audit.load_runs
        WHERE load_run_id = %s::uuid AND status = 'SUCCESS'
    """, (design["warehouse_load_run"],))
    loaded = cur.fetchone()
    if not loaded or (loaded["cleaning_run_id"], loaded["loans_parquet_sha256"], loaded["rows_loaded"]) != (
        identity["run_id"], identity["loans_parquet_sha256"], identity["cleaned_rows"]
    ):
        raise ValueError("The warehouse load does not match the pinned Parquet")
    cur.execute("""
        SELECT column_name FROM information_schema.columns
        WHERE table_schema = 'analytics' AND table_name = 'vw_policy_origination_features'
        ORDER BY ordinal_position
    """)
    if [row["column_name"] for row in cur] != [*FEATURE_META, *design["approved_view_features"]]:
        raise ValueError("Live policy feature view departs from the approved whitelist")
    # Compare predictor values with their canonical origination sources and verify
    # one structural feature row per loan without reading any outcome columns.
    cur.execute("""
        SELECT v.term_months, v.cohort_split, v.is_sept_buffer_eligible AS sept,
               count(*) AS n, count(DISTINCT v.loan_id) AS unique_n,
               count(*) FILTER (
                   WHERE v.grade IS DISTINCT FROM g.grade OR v.dti IS DISTINCT FROM f.dti
                      OR v.grade IS NULL OR v.grade NOT IN ('A','B','C','D','E','F','G')
                      OR v.issue_date IS DISTINCT FROM f.issue_date
                      OR v.cohort_split IS DISTINCT FROM f.cohort_split
                      OR v.term_months IS DISTINCT FROM t.term_months
                      OR v.is_sept_buffer_eligible IS DISTINCT FROM f.is_sept_buffer_eligible
                      OR v.is_mature_cohort IS DISTINCT FROM f.is_mature_cohort
                      OR NOT v.is_mature_cohort
                      OR v.issue_date < DATE '2011-01-01'
                      OR (v.cohort_split = 'dev' AND
                         v.issue_date >= CASE v.term_months WHEN 36 THEN DATE '2015-01-01' ELSE DATE '2013-01-01' END)
                      OR (v.cohort_split = 'holdout' AND
                         extract(year FROM v.issue_date) <> CASE v.term_months WHEN 36 THEN 2015 ELSE 2013 END)
                      OR v.is_sept_buffer_eligible IS DISTINCT FROM
                         (v.issue_date < CASE v.term_months WHEN 36 THEN DATE '2015-10-01' ELSE DATE '2013-10-01' END)
               ) AS invalid_n
        FROM analytics.vw_policy_origination_features AS v
        JOIN analytics.fact_loans AS f ON f.loan_id = v.loan_id
        JOIN analytics.dim_grade AS g ON f.grade_key = g.grade_key
        JOIN analytics.dim_term AS t ON f.term_key = t.term_key
        WHERE v.cohort_split IN ('dev', 'holdout')
        GROUP BY 1, 2, 3
    """)
    counts = Counter()
    for row in cur:
        if row["invalid_n"] or row["n"] != row["unique_n"]:
            raise ValueError("Live feature lineage or chronology verification failed")
        term, split = row["term_months"], row["cohort_split"]
        counts[term, split, "full"] += row["n"]
        if split == "holdout" and row["sept"]:
            counts[term, split, "september"] += row["n"]
    if counts != evidence:
        raise ValueError("PostgreSQL and Parquet disagree on cohort membership counts")


def evaluate_sql(design, split, policies, identity, evidence):
    name = {"dev": "q19_development.sql", "holdout": "q20_holdout.sql"}[split]
    query = (SQL / name).read_text(encoding="utf-8") + "\n" + (SQL / "policy_metrics.sql").read_text(encoding="utf-8")
    with connect() as conn:
        conn.read_only = True
        conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET LOCAL statement_timeout = '120s'")
            cur.execute("SET LOCAL lock_timeout = '5s'")
            cur.execute("SET LOCAL work_mem = '64MB'")
            cur.execute("SET LOCAL jit = off")
            warehouse_preflight(cur, design, identity, evidence)
            print(f"{name}: read-only warehouse lineage and structural checks passed", flush=True)
            cur.execute(query, {"cohorts": json.dumps(design["cohorts"]), "policies": json.dumps(policies)})
            return read_grain(cur.fetchall())


def _slice_metrics(batch):
    if not batch.num_rows:
        return ZERO.copy()
    charged = batch.filter(batch.column("is_charged_off"))
    paid = batch.filter(pc.invert(batch.column("is_charged_off")))
    net = charged.column("net_principal_loss_proxy")
    negative = pc.filter(net, pc.less(net, Decimal("0.00")))
    net_total = pc.sum(net).as_py() or Decimal("0.00")
    negative_total = pc.sum(negative).as_py() or Decimal("0.00")
    return {
        "loans": batch.num_rows, "funded_usd": pc.sum(batch.column("funded_amnt")).as_py(),
        "charged_off": charged.num_rows, "charged_off_funded_usd": pc.sum(charged.column("funded_amnt")).as_py() or Decimal("0.00"),
        "fully_paid_funded_usd": pc.sum(paid.column("funded_amnt")).as_py() or Decimal("0.00"),
        "gross_loss_proxy_usd": pc.sum(charged.column("gross_principal_loss_proxy")).as_py() or Decimal("0.00"),
        "net_loss_proxy_usd": net_total,
        "capped_loss_proxy_usd": net_total - negative_total,
        "negative_proxy_count": len(negative),
    }


def _policy_mask(batch, rule):
    grade_ok = pa.repeat(True, batch.num_rows) if rule["max_grade"] is None else (
        pc.less_equal(batch.column("grade"), rule["max_grade"])
    )
    if rule["dti_below"] is not None:
        dti = batch.column("dti")
        dti_ok = pc.and_kleene(pc.greater_equal(dti, Decimal("0.00")), pc.less(dti, Decimal(rule["dti_below"])))
        return pc.fill_null(pc.and_kleene(grade_ok, dti_ok), False)
    # Grade is absent from the retain-all predicate. Source integrity is checked separately.
    return pc.fill_null(grade_ok, False)


def evaluate_parquet(catalog, design, split, policies):
    columns = ("term_months", "is_sept_buffer_eligible", "grade", "dti", "funded_amnt", "loan_status_raw",
               "is_charged_off", "gross_principal_loss_proxy", "net_principal_loss_proxy")
    eligible = ((ds.field("cohort_split") == split) & ds.field("is_mature_cohort")
                & ds.field("is_resolved") & ~ds.field("is_legacy_policy"))
    totals = defaultdict(ZERO.copy)
    for batch in catalog.to_batches(columns=list(columns), filter=eligible, batch_size=50_000, use_threads=False):
        off = batch.column("is_charged_off")
        status = batch.column("loan_status_raw")
        if off.null_count or pc.any(pc.not_equal(off, pc.equal(status, "Charged Off"))).as_py():
            raise ValueError("Eligible Parquet charge-off classification differs from raw status")
        if pc.any(pc.and_(pc.invert(off), pc.not_equal(status, "Fully Paid"))).as_py():
            raise ValueError("A nonstandard outcome entered the eligible cohort")
        for column in ("gross_principal_loss_proxy", "net_principal_loss_proxy"):
            if pc.any(pc.not_equal(pc.is_valid(batch.column(column)), off)).as_py():
                raise ValueError("A signed loss proxy is missing or populated outside standard charge-offs")
        if pc.any(pc.invert(pc.is_in(batch.column("grade"), value_set=VALID_GRADES))).as_py():
            raise ValueError("An invalid origination grade entered policy evaluation")
        for c in design["cohorts"]:
            term = c["term"]
            population = batch.filter(pc.equal(batch.column("term_months"), term))
            windows = {"full": population}
            if split == "holdout":
                windows["september"] = population.filter(population.column("is_sept_buffer_eligible"))
            for window, group in windows.items():
                baseline = _slice_metrics(group)
                for rule in policies:
                    retained = _slice_metrics(group.filter(_policy_mask(group, rule)))
                    results = {"retained": retained, "excluded": {k: baseline[k] - retained[k] for k in METRICS}}
                    for decision, row in results.items():
                        target = totals[term, window, rule["policy"], decision]
                        for metric in METRICS:
                            target[metric] += row[metric]
    return dict(totals)


def _confirm_dev_benchmarks(grain):
    rows = read_rows(PROJECT_ROOT / "docs/sql_results/q06_risk_by_term.csv")
    for row in rows:
        actual = grain[int(row["term_months"]), "full", "retain_all", "retained"]
        expected = (int(row["dev_resolved_loans"]), int(row["dev_co_count"]), Decimal(row["dev_funded_usd"]),
                    Decimal(row["dev_net_loss_proxy_usd"]))
        if tuple(actual[k] for k in ("loans", "charged_off", "funded_usd", "net_loss_proxy_usd")) != expected:
            raise ValueError("Q19 development baseline differs from approved Phase 4 benchmarks")


def _assert_equal_grain(python, sql):
    if python != sql:
        raise ValueError("SQL and Python disagree on reconciled policy counts or exact financial values")


def _file_binding():
    return {path.relative_to(PROJECT_ROOT).as_posix(): file_hash(path) for path in METHOD_FILES}


def _evidence_rows(evidence):
    return [{"term_months": term, "split": split, "window": window, "issued_loans": count}
            for (term, split, window), count in sorted(evidence.items())]


def _grain_rows(grain):
    return [{**dict(zip(KEYS, key)), **row} for key, row in sorted(grain.items())]


def run_development(design, identity, catalog, evidence):
    frozen = verify_freeze(design, identity) if FREEZE.exists() or DIGEST.exists() else None
    started = time.perf_counter()
    binding = _file_binding()
    policies = design["policies"]
    sql = evaluate_sql(design, "dev", policies, identity, evidence)
    python = evaluate_parquet(catalog, design, "dev", policies)
    _assert_equal_grain(python, sql)
    validate_grain(python, design, "dev", policies)
    _confirm_dev_benchmarks(python)
    if binding != _file_binding():
        raise ValueError("Method files changed during Q19")
    if frozen:
        _assert_equal_grain(python, frozen[2])
        print(f"Reproduced {len(python)} frozen Q19 rows without replacing evidence")
        return
    export(DEV_GRAIN, _grain_rows(python))
    export(RESULTS / "q19_development_policies.csv", summarize(python, "dev", design))
    sensitivity = [{"minimum_loan_and_funded_retention_pct": floor,
                    "development_winner": choose_policy(python, design, floor)}
                   for floor in design["selection"]["minimum_benchmark_floors"]]
    export(RESULTS / "q19_retention_sensitivity.csv", sensitivity)
    write_json(DEV_RECEIPT, {"completed_at_utc": utc_now(), "stage": "Q19 development only",
                            "sql_python_exact_match": True, "aggregate_rows": len(python),
                            "decimal_tolerance_usd": "0.00", "verified_phase4_benchmarks": True,
                            "elapsed_seconds": round(time.perf_counter() - started, 3),
                            "development_csv_sha256": file_hash(DEV_GRAIN), "dataset": identity,
                            "membership": _evidence_rows(evidence), "method_sha256": binding})
    print(f"Q19 verified {len(python)} aggregate rows against independent Parquet and PostgreSQL results")


def freeze_policy(design, identity, evidence):
    if FREEZE.exists() or DIGEST.exists():
        raise ValueError("A policy freeze already exists. This command never replaces a lock")
    receipt = json.loads(DEV_RECEIPT.read_bytes())
    bound_files = _file_binding()
    if (not receipt["sql_python_exact_match"] or receipt["stage"] != "Q19 development only"
        or receipt["method_sha256"] != bound_files or receipt["dataset"] != identity
        or receipt["membership"] != _evidence_rows(evidence)
        or receipt["development_csv_sha256"] != file_hash(DEV_GRAIN)):
        raise ValueError("Development evidence integrity validation failed")
    grain = read_grain(read_rows(DEV_GRAIN))
    validate_grain(grain, design, "dev", design["policies"])
    _confirm_dev_benchmarks(grain)
    selected = choose_policy(grain, design)
    policy, = [rule for rule in design["policies"] if rule["policy"] == selected]
    snapshot = {
        "frozen_at_utc": utc_now(), "stage": "before Q20 outcome access", "selected_policy": policy,
        "development_completed_at_utc": receipt["completed_at_utc"], "dataset": identity,
        "development_csv_sha256": file_hash(DEV_GRAIN), "development_receipt_sha256": file_hash(DEV_RECEIPT),
        "method_sha256": bound_files, "design": design,
    }
    with FREEZE.open("xb") as handle:
        handle.write(json_bytes(snapshot))
    digest = file_hash(FREEZE)
    with DIGEST.open("x", encoding="ascii", newline="\n") as handle:
        handle.write(f"{digest}  {FREEZE.name}\n")
    print(f"Policy frozen: {selected}; SHA-256 {digest}")


def verify_freeze(design, identity):
    locked = FREEZE.read_bytes()
    digest = sha256(locked).hexdigest()
    if DIGEST.read_text(encoding="ascii").strip() != f"{digest}  {FREEZE.name}":
        raise ValueError("Policy freeze hash mismatch; Q20 remains locked")
    freeze = json.loads(locked)
    if (freeze["stage"] != "before Q20 outcome access" or freeze["design"] != design or freeze["dataset"] != identity
        or freeze["method_sha256"] != _file_binding() or freeze["development_csv_sha256"] != file_hash(DEV_GRAIN)
        or freeze["development_receipt_sha256"] != file_hash(DEV_RECEIPT)
        or datetime.fromisoformat(freeze["development_completed_at_utc"]) >= datetime.fromisoformat(freeze["frozen_at_utc"])):
        raise ValueError("Policy freeze binding failed; Q20 remains locked")
    dev = read_grain(read_rows(DEV_GRAIN))
    candidate = freeze["selected_policy"]
    if candidate not in design["policies"] or choose_policy(dev, design) != candidate["policy"]:
        raise ValueError("Policy freeze does not reproduce the development selection")
    return freeze, digest, dev


def run_holdout(design, identity, catalog, evidence):
    freeze, digest, dev = verify_freeze(design, identity)
    if json.loads(DEV_RECEIPT.read_bytes())["membership"] != _evidence_rows(evidence):
        raise ValueError("Cohort membership changed after freeze")
    authorized_at = utc_now()
    if datetime.fromisoformat(authorized_at) <= datetime.fromisoformat(freeze["frozen_at_utc"]):
        raise ValueError("Q20 authorization must follow the policy freeze")
    started = time.perf_counter()
    policies = [design["policies"][0]]
    if freeze["selected_policy"] != policies[0]:
        policies.append(freeze["selected_policy"])
    sql = evaluate_sql(design, "holdout", policies, identity, evidence)
    python = evaluate_parquet(catalog, design, "holdout", policies)
    _assert_equal_grain(python, sql)
    validate_grain(python, design, "holdout", policies)
    if verify_freeze(design, identity)[1] != digest:
        raise ValueError("The policy freeze changed during holdout evaluation")
    aggregate = RESULTS / "q20_holdout_aggregates.csv"
    policy_table = RESULTS / "q20_holdout_policies.csv"
    comparison = RESULTS / "q20_development_holdout_comparison.csv"
    report = RESULTS / "q20_reconciliation.json"
    if report.exists():
        prior = json.loads(report.read_bytes())
        if prior["policy_freeze_sha256"] != digest or prior["output_sha256"] != {
            path.name: file_hash(path) for path in (aggregate, policy_table, comparison)
        }:
            raise ValueError("Saved Q20 evidence does not match the evaluated freeze")
        _assert_equal_grain(python, read_grain(read_rows(aggregate)))
        print(f"Reproduced {len(python)} original Q20 rows without replacing evidence")
        return
    export(aggregate, _grain_rows(python))
    export(policy_table, summarize(python, "holdout", design))
    export(comparison, stability(dev, python))
    write_json(report,
               {"holdout_gate_verified_at_utc": authorized_at, "completed_at_utc": utc_now(),
                "policy_freeze_sha256": digest, "evaluated_policies": [rule["policy"] for rule in policies],
                "sql_python_exact_match": True, "aggregate_rows": len(python),
                "output_sha256": {path.name: file_hash(path) for path in (aggregate, policy_table, comparison)},
                "decimal_tolerance_usd": "0.00", "elapsed_seconds": round(time.perf_counter() - started, 3)})
    print(f"Q20 verified {len(python)} aggregate rows for the full and September holdouts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("development", "freeze", "holdout", "verify"))
    stage = parser.parse_args().stage
    design = design_config()
    identity = verify_pinned_dataset()
    if stage == "verify":
        _, digest, _ = verify_freeze(design, identity)
        print(f"Policy freeze verified: {digest}")
        return
    if stage == "holdout":
        verify_freeze(design, identity)
    catalog = ds.dataset(LOANS_PATH, format="parquet")
    evidence = structural_evidence(catalog, design)
    RESULTS.mkdir(parents=True, exist_ok=True)
    if stage == "freeze":
        freeze_policy(design, identity, evidence)
    else:
        run = run_development if stage == "development" else run_holdout
        try:
            run(design, identity, catalog, evidence)
        except psycopg.OperationalError as exc:
            raise SystemExit(f"PostgreSQL stopped before publishing results ({type(exc).__name__}, SQLSTATE {exc.sqlstate})") from None


if __name__ == "__main__":
    main()
