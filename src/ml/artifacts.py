"""Run receipts and trusted-local model bundle loading."""

import hashlib
import json
from pathlib import Path

import joblib

from .data import CONFIG


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def write_json(path, payload):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(path)


def signature():
    src = Path(__file__).parent.parent
    return {path.name: digest(path) for path in [
        CONFIG, src / "run_ml.py", src.parent / "constraints.txt", *sorted(Path(__file__).parent.glob("*.py"))
    ]}


def seal(run, bundle, decision, identity, training, versions):
    run.mkdir(parents=True, exist_ok=False)
    bundle_path = run / "models.joblib"
    joblib.dump(bundle, bundle_path, compress=3)
    write_json(run / "development.json", training)
    write_json(run / "freeze.json", {
        "decision": decision, "dataset": identity, "config": bundle.config, "versions": versions,
        "protocol_sha256": signature(), "model_sha256": digest(bundle_path),
        "development_sha256": digest(run / "development.json"),
    })
    (run / "freeze.sha256").write_text(digest(run / "freeze.json") + "\n", encoding="ascii")


def load_frozen(run):
    """Load exclusively from a trusted local run folder. Joblib can execute code."""
    receipt = run / "freeze.json"
    calculated = digest(receipt)
    if (run / "freeze.sha256").read_text(encoding="ascii").strip() != calculated:
        raise ValueError("Freeze receipt hash mismatch")
    frozen = json.loads(receipt.read_text(encoding="utf-8"))
    if frozen["protocol_sha256"] != signature():
        raise ValueError("Configuration or implementation differs from frozen protocol")
    if frozen["development_sha256"] != digest(run / "development.json"):
        raise ValueError("Development evidence differs from freeze")
    artifact = run / "models.joblib"
    if frozen["model_sha256"] != digest(artifact):
        raise ValueError("Model bundle differs from freeze")
    return joblib.load(artifact), frozen, calculated
