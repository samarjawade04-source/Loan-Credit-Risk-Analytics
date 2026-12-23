# Advanced Edition Phase 3 sign-off

**PARTIAL (all local implementation, regression testing, mode separation, static container isolation, security audit, and browser screenshot verification complete; Docker Desktop daemon runtime and remote public deployment remain pending).**

## Verification Results

| Check | Result |
| --- | --- |
| Complete applicable regression suite (`.venv`) | **90 passed, 6 skipped in 123.67 s** (0 failures). The 6 skipped tests are live PostgreSQL warehouse checks requiring localhost DB access outside the sandbox. |
| Phase 3 app tests (`.venv-streamlit`) | **11 passed, 1 deselected in 8.86 s** (`tests/test_phase3_app.py`). |
| Dependency checks (`pip check`) | **PASS** in both `.venv` (`pyarrow==27.0.0`, `scikit-learn==1.9.1`, `lightgbm==4.7.0`) and `.venv-streamlit` (`streamlit==1.69.0`, `pyarrow==26.0.1`). |
| Historical vs. synthetic mode separation | **PASS** — Verified distinct `inference_mode` (`historical_research` vs. `synthetic_demo`), `model_version` (`phase2-final` vs. `synthetic-demo-1.0.0`), `disclaimer`, `protocol_freeze_sha256` (`2e46b23539fe88de...` vs. `None`), and probabilities (`0.202065` vs. `0.278164` on Fictional Profile 2). |
| Clean synthetic cloud configuration | **PASS** — `CREDIT_RISK_MODE=synthetic` with nonexistent `CREDIT_RISK_MODEL_DIR` initializes cleanly with zero private data or database access. Updated `.streamlit/config.toml` to `enableCORS = true` to remove Streamlit's cross-origin WebSocket warning. |
| Dockerfiles & `.dockerignore` static isolation | **PASS** — Neither `Dockerfile.fastapi` nor `Dockerfile.streamlit` copies `data/`, `.env`, `*.joblib`, `*.parquet`, `powerbi/`, or sparse CSVs; zero bind mounts; non-root `appuser`. |
| Docker build & container runtime | **UNVERIFIED (Blocked)** — Docker CLI `29.8.2` is installed, but the Docker Desktop Linux engine daemon is not running (`npipe:////./pipe/dockerDesktopLinuxEngine` unavailable). |
| Publication & security audit | **PASS** — `0` secret/credential pattern hits across `219` candidate files; `0` `loan_id` columns in non-ignored aggregate CSVs; `.env`, `data/`, `*.joblib`, and `.venv-streamlit/` confirmed ignored by `.gitignore`. |
| Browser verification & screenshots | **PASS** — Recaptured polished screenshots across all 5 desktop pages (`1280×900`), mobile (`390×844`), and FastAPI Swagger UI (`/docs`) in `docs/app_screenshots/` (8 PNGs). Verified 5-decimal Brier scores (`0.12726`, `0.12191`, `0.12075`, `0.12037`), unclipped Confusion Matrix axes, uniform What-If cards, and mobile vertical stacking. Final post-capture tweak wrapped `RISK BAND` text cleanly (`min-height: 132px`) and placed Model Performance top KPIs inside `with c1..c4:` columns (`py_compile` passed). |
| Public hosting & GitHub-hosted CI | **PENDING (User Action)** — Ready to deploy to Streamlit Community Cloud (`src/app/streamlit_app.py`, `requirements-app.txt`, `CREDIT_RISK_MODE = "synthetic"`) once repository publication is authorized. |

## Constraints Preserved

- Existing Phase 1–2 files, `constraints.txt`, Power BI assets, and frozen Phase 2 artifact (`data/ml/phase2-final`) remain untouched.
- No files were staged, committed, or pushed, and Phase 4 has not started.
