"""Execute both Phase 5 notebooks in separate kernels from this Python environment."""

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
NOTEBOOKS = ("03_portfolio_eda.ipynb", "03_eda_statistics.ipynb")


def main() -> None:
    if sys.platform == "win32":
        # ZeroMQ can register its sockets directly on a selector loop on Windows.
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    report = []
    for name in NOTEBOOKS:
        path = ROOT / "notebooks" / name
        notebook = nbformat.read(path, as_version=4)
        manager = AsyncKernelManager(kernel_name="python3", ip="127.0.0.1")
        manager.kernel_spec.argv = [
            sys.executable, "-B", "-m", "ipykernel_launcher", "-f", "{connection_file}",
            "--IPKernelApp.log_level=ERROR",
        ]
        client = NotebookClient(notebook, km=manager, timeout=180)
        started = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="loan-phase5-") as runtime:
            env = {**os.environ, "IPYTHONDIR": runtime, "JUPYTER_RUNTIME_DIR": runtime}
            executed = client.execute(cwd=str(ROOT), env=env, cleanup_kc=True)
        nbformat.validate(executed)
        nbformat.write(executed, path)
        outputs = [output for cell in executed.cells if cell.cell_type == "code" for output in cell.outputs]
        entry = {
            "notebook": f"notebooks/{name}", "elapsed_seconds": round(time.perf_counter() - started, 2),
            "executed_code_cells": sum(cell.cell_type == "code" and cell.execution_count is not None
                                       for cell in executed.cells),
            "figure_outputs": sum("image/png" in output.get("data", {}) for output in outputs),
            "error_outputs": sum(output.output_type == "error" for output in outputs),
            "kernel_python_version": executed.metadata.language_info.version,
        }
        report.append(entry)
        print(entry, flush=True)
    path = ROOT / "docs/phase5_results/notebook_execution.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
