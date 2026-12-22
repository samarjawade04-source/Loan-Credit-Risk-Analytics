"""Execute the Phase 6 aggregate-only notebook in a fresh project kernel."""

import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import nbformat
from jupyter_client import AsyncKernelManager
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks/04_policy_backtesting.ipynb"


def main():
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    manager = AsyncKernelManager(kernel_name="python3", ip="127.0.0.1")
    manager.kernel_spec.argv = [sys.executable, "-B", "-m", "ipykernel_launcher",
                               "-f", "{connection_file}", "--IPKernelApp.log_level=ERROR"]
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="loan-phase6-") as runtime:
        result = NotebookClient(notebook, km=manager, timeout=180).execute(
            cwd=str(ROOT), env={**os.environ, "IPYTHONDIR": runtime, "JUPYTER_RUNTIME_DIR": runtime},
            cleanup_kc=True,
        )
    nbformat.validate(result)
    nbformat.write(result, NOTEBOOK)
    cells = [cell for cell in result.cells if cell.cell_type == "code"]
    outputs = [output for cell in cells for output in cell.outputs]
    report = {
        "notebook": NOTEBOOK.relative_to(ROOT).as_posix(),
        "kernel_python_version": result.metadata.language_info.version,
        "elapsed_seconds": round(time.perf_counter() - start, 2),
        "executed_code_cells": len(cells),
        "figure_outputs": sum("image/png" in output.get("data", {}) for output in outputs),
        "error_outputs": sum(output.output_type == "error" for output in outputs),
    }
    (ROOT / "docs/phase6_results/notebook_execution.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(report)


if __name__ == "__main__":
    main()
