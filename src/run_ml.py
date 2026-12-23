"""Train, evaluate or explain a named local Advanced Edition Phase 2 run."""

import argparse
import csv
from datetime import datetime, timezone
from importlib.metadata import version

from calculate_kpi_benchmarks import LOANS_PATH, verify_pinned_dataset
from ml.artifacts import load_frozen, seal, write_json
from ml.data import ROOT, load_population, read_config, reconcile_warehouse
from ml.evaluation import evaluate, make_charts
from ml.explain import explain
from ml.models import train_models


def canonical_counts(population, evaluation):
    name, year = ("q20_holdout_policies.csv", "2015") if evaluation else ("q19_development_policies.csv", "2011–2014")
    with (ROOT / "docs/phase6_results" / name).open(encoding="utf-8", newline="") as handle:
        row, = (r for r in csv.DictReader(handle) if r["term_months"] == "36"
                and r["policy"] == "retain_all" and r["evaluation_window"] == "full")
    actual = (len(population), int(population["target"].sum()))
    if actual != (int(row["eligible_loans"]), int(row["baseline_charged_off"])):
        raise ValueError(f"Parquet cohort does not match approved {year} baseline")


def package_versions():
    return {name: version(name) for name in ("scikit-learn", "lightgbm", "numpy", "pandas", "pyarrow",
                                              "scipy", "joblib", "threadpoolctl")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["train", "evaluate", "explain"])
    parser.add_argument("--run", required=True, help="New or existing run name under data/ml/")
    parser.add_argument("--warehouse", action="store_true", help="Independently reconcile counts in read-only PostgreSQL")
    args = parser.parse_args()
    if not args.run.isascii() or not args.run.replace("-", "").replace("_", "").isalnum():
        parser.error("Run name must use letters, numbers, hyphens or underscores")
    run = ROOT / "data/ml" / args.run
    config = read_config()
    identity = verify_pinned_dataset()
    versions = package_versions()
    if args.stage == "train":
        if run.exists():
            parser.error("Use a new run name to preserve the existing freeze")
        population = load_population(LOANS_PATH, config)
        canonical_counts(population, False)
        reconciliation = reconcile_warehouse(population, config, False) if args.warehouse else None
        bundle, decision, development = train_models(population, config)
        development["warehouse_counts"] = reconciliation
        development["frozen_utc"] = datetime.now(timezone.utc).isoformat()
        seal(run, bundle, decision, identity, development, versions)
        print(f"Frozen {args.run}: {len(population):,} development loans, preferred {decision['preferred']}", flush=True)
        return
    bundle, frozen, freeze_sha = load_frozen(run)
    if frozen["versions"] != versions or frozen["dataset"] != identity or frozen["config"] != config:
        raise ValueError("Dependency versions, configuration or dataset differ from freeze")
    if (run / f"{args.stage}.json").exists():
        parser.error("Stage already completed for this run")
    if args.stage == "evaluate":
        # This is the first branch that projects 2015 outcomes.
        population = load_population(LOANS_PATH, config, evaluation=True)
        canonical_counts(population, True)
        reconciliation = reconcile_warehouse(population, config, True) if args.warehouse else None
        result = evaluate(bundle, frozen["decision"], population)
        make_charts(result, run)
        result["warehouse_counts"] = reconciliation
    else:
        population = load_population(LOANS_PATH, config)
        result = explain(bundle, frozen["decision"], population, run)
    result["freeze_sha256"] = freeze_sha
    result["completed_utc"] = datetime.now(timezone.utc).isoformat()
    write_json(run / f"{args.stage}.json", result)
    print(f"Completed {args.stage} for {args.run}", flush=True)


if __name__ == "__main__":
    main()
