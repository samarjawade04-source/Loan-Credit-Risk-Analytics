# Docker Setup Guide

Both the FastAPI inference API and the Streamlit web application are packaged as reproducible, non-root containers running **exclusively in Public Synthetic Demo Mode** (`CREDIT_RISK_MODE=synthetic`).

## Files

- `Dockerfile.fastapi` — Builds the FastAPI service on `python:3.13-slim`, runs as `appuser`, exposes port `8000`, includes `/health` check.
- `Dockerfile.streamlit` — Builds the Streamlit app on `python:3.13-slim`, runs as `appuser`, exposes port `8501`, includes `/_stcore/health` check.
- `docker-compose.yml` — Orchestrates both services bound to `127.0.0.1` with health checks and startup ordering.
- `.dockerignore` — Explicitly excludes raw datasets, processed Parquet files, historical model binaries (`*.joblib`), `.env`, credentials, Power BI artifacts, notebooks, and detailed sparse CSVs.
- `.env.app.example` — Non-secret configuration template.

## Build and Run

```powershell
docker compose up --build
```

Verify services once healthy:

- FastAPI health: `http://127.0.0.1:8000/health`
- FastAPI docs: `http://127.0.0.1:8000/docs`
- Streamlit app: `http://127.0.0.1:8501`

Stop and clean up:

```powershell
docker compose down
```

## Security Boundary

No private dataset, PostgreSQL credential, `.env`, or frozen historical model artifact is copied into either image. Public containers require zero database connectivity.
