# FastAPI Inference Service Documentation

The FastAPI backend (`src/api/main.py`) exposes the exact same shared inference engine (`src/app_core/inference.py`) used by the Streamlit application.

## Start Locally

```powershell
# Public synthetic demonstration mode (default when local historical model is absent)
$env:CREDIT_RISK_MODE="synthetic"
$env:PYTHONPATH="src"
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Interactive OpenAPI documentation is available at:
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Schema JSON: `http://127.0.0.1:8000/openapi.json`

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Service status, active inference mode, model load state, and `requires_database: false`. |
| `GET` | `/model-info` | Model name, version, calibration method, 20% threshold, allowed feature lists, and optional freeze hash (local historical mode only). |
| `GET` | `/metrics` | Reconciled Phase 2 2015 metrics (historical mode) or synthetic holdout metrics (synthetic mode). |
| `POST` | `/predict` | Validate 16 origination features and return calibrated probability, raw probability, threshold flag, risk band, and disclaimer. |
| `POST` | `/explain` | Validate 16 origination features and return exact additive log-odds feature contributions aggregated to source features. |

## Validation and Security Controls

- **Strict Pydantic schemas (`extra="forbid"`):** Unexpected fields return `422 Unprocessable Entity`.
- **Range and category checks:** Numeric fields enforce realistic origination bounds; categorical fields reject unknown labels. Optional features may be `null`.
- **Request-size limit:** Bodies larger than 64 KB (`65,536` bytes) return `413 Payload Too Large`.
- **No sensitive logging:** Validation errors and request handlers never log raw borrower inputs or credentials.
- **No database dependency:** Operates offline from PostgreSQL in both modes.

## Example Request (`POST /predict`)

```json
{
  "loan_amnt": 18500,
  "annual_inc": 62000,
  "dti": 21.8,
  "delinq_2yrs": 0,
  "fico_range_low": 680,
  "inq_last_6mths": 1,
  "open_acc": 12,
  "pub_rec": 0,
  "revol_bal": 14200,
  "revol_util": 58.0,
  "total_acc": 26,
  "grade": "C",
  "emp_length_clean": "4 years",
  "home_ownership": "RENT",
  "verification_status": "Source Verified",
  "purpose": "debt_consolidation"
}
```
