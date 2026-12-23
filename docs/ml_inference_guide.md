# Shared Model Inference Documentation

Both Streamlit (`src/app/streamlit_app.py`) and FastAPI (`src/api/main.py`) route every validation, prediction, explanation, and what-if request through `src/app_core/inference.py`.

```mermaid
flowchart LR
    UI["Streamlit App"] --> CORE["app_core.inference.InferenceEngine"]
    API["FastAPI Backend"] --> CORE
    CORE --> SCHEMA["app_core.schema (Pydantic extra='forbid')"]
    CORE --> HIST["Local Historical Mode (phase2-final freeze)"]
    CORE --> SYN["Public Synthetic Mode (seed=202604)"]
    UI --> AGG["app_core.analytics (approved aggregates)"]
    UI --> DRIFT["app_core.drift (PSI & suppression)"]
    API --> AGG
```

## Consistency Guarantees

- **Single feature contract:** 11 numeric and 5 categorical origination-only predictors matching `config/ml_phase2.json`.
- **Single validation layer:** `LoanFeatures` rejects out-of-range numeric values, unknown categorical labels, and unexpected extra keys.
- **Frozen integrity verification:** Historical Research Mode calls `ml.artifacts.load_frozen`, verifying `freeze.sha256`, `protocol_sha256`, `development_sha256`, and `model_sha256` before loading `models.joblib`.
- **Exact explanations:** Linear log-odds contributions (`x_i * w_i`) are aggregated from one-hot encoded columns back to source features and satisfy `base_log_odds + sum(contributions) == total_log_odds`.
- **Strict mode separation:** Historical Research Mode uses the approved Phase 2 Logistic Regression model (`threshold = 0.20`). Public Synthetic Mode generates an independent fictional dataset (`seed = 202604`) and fits a separate reproducible Logistic Regression model in memory.

## Why Separate `requirements-app.txt` and `constraints.txt`?

`data/ml/phase2-final/freeze.json` pins `pyarrow==27.0.0`, and `src/ml/artifacts.py` hashes `constraints.txt` into `protocol_sha256`. Streamlit `1.69.0` specifies `pyarrow<27`. Keeping `constraints.txt` untouched preserves Phase 2 freeze integrity in `.venv`, while `requirements-app.txt` defines the reproducible Streamlit/FastAPI dependency set (`pyarrow>=20,<27`) for `.venv-streamlit`, Docker images, and Streamlit Community Cloud.
