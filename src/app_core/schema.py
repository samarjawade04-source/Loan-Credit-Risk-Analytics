"""Strict Pydantic schemas, feature bounds, and fictional example profiles."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_GRADES = ("A", "B", "C", "D", "E", "F", "G")
ALLOWED_EMP_LENGTH = (
    "< 1 year",
    "1 year",
    "2 years",
    "3 years",
    "4 years",
    "5 years",
    "6 years",
    "7 years",
    "8 years",
    "9 years",
    "10+ years",
    "Unknown / Missing",
)
ALLOWED_HOME_OWNERSHIP = ("MORTGAGE", "RENT", "OWN", "OTHER", "NONE", "ANY")
ALLOWED_VERIFICATION = ("Not Verified", "Source Verified", "Verified")
ALLOWED_PURPOSES = (
    "debt_consolidation",
    "credit_card",
    "home_improvement",
    "other",
    "major_purchase",
    "small_business",
    "car",
    "medical",
    "moving",
    "vacation",
    "house",
    "wedding",
    "renewable_energy",
    "educational",
)

NUMERIC_FEATURES = (
    "loan_amnt",
    "annual_inc",
    "dti",
    "delinq_2yrs",
    "fico_range_low",
    "inq_last_6mths",
    "open_acc",
    "pub_rec",
    "revol_bal",
    "revol_util",
    "total_acc",
)
CATEGORICAL_FEATURES = (
    "grade",
    "emp_length_clean",
    "home_ownership",
    "verification_status",
    "purpose",
)
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

RESEARCH_DISCLAIMER = (
    "Research-only historical resolved-loan charge-off classification estimate. "
    "Not a loan approval decision, credit score, fixed-horizon default probability, "
    "fairness assessment, or regulatory adverse-action explanation."
)

SYNTHETIC_DISCLAIMER = (
    "Public synthetic demonstration mode using independently generated fictional data "
    "and a separate synthetic model. Outputs are for workflow demonstration only and "
    "do not reflect historical LendingClub performance or real borrowers."
)


class LoanFeatures(BaseModel):
    """Approved origination-only feature schema (matches config/ml_phase2.json)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    loan_amnt: float = Field(..., ge=500.0, le=40000.0, description="Requested loan amount (USD)")
    annual_inc: float | None = Field(
        default=None, gt=0.0, le=10_000_000.0, description="Annual self-reported income (USD)"
    )
    dti: float | None = Field(
        default=None, ge=0.0, le=100.0, description="Debt-to-income ratio (%)"
    )
    delinq_2yrs: float | None = Field(
        default=None, ge=0.0, le=50.0, description="Delinquencies in past 2 years"
    )
    fico_range_low: float | None = Field(
        default=None, ge=500.0, le=850.0, description="Lower bound of FICO score range"
    )
    inq_last_6mths: float | None = Field(
        default=None, ge=0.0, le=50.0, description="Credit inquiries in past 6 months"
    )
    open_acc: float | None = Field(
        default=None, ge=0.0, le=100.0, description="Number of open credit lines"
    )
    pub_rec: float | None = Field(
        default=None, ge=0.0, le=50.0, description="Number of derogatory public records"
    )
    revol_bal: float | None = Field(
        default=None, ge=0.0, le=5_000_000.0, description="Total revolving credit balance (USD)"
    )
    revol_util: float | None = Field(
        default=None, ge=0.0, le=200.0, description="Revolving line utilization rate (%)"
    )
    total_acc: float | None = Field(
        default=None, ge=0.0, le=200.0, description="Total number of credit lines"
    )
    grade: str | None = Field(default=None, max_length=16, description="Lender loan grade (A–G)")
    emp_length_clean: str | None = Field(
        default=None, max_length=32, description="Employment length bucket"
    )
    home_ownership: str | None = Field(
        default=None, max_length=32, description="Home ownership status"
    )
    verification_status: str | None = Field(
        default=None, max_length=32, description="Income verification status"
    )
    purpose: str | None = Field(default=None, max_length=64, description="Stated loan purpose")

    @field_validator("grade")
    @classmethod
    def validate_grade(cls, value: str | None) -> str | None:
        if value is not None and value not in ALLOWED_GRADES:
            raise ValueError(f"grade must be one of {ALLOWED_GRADES}")
        return value

    @field_validator("emp_length_clean")
    @classmethod
    def validate_emp_length(cls, value: str | None) -> str | None:
        if value is not None and value not in ALLOWED_EMP_LENGTH:
            raise ValueError(f"emp_length_clean must be one of {ALLOWED_EMP_LENGTH}")
        return value

    @field_validator("home_ownership")
    @classmethod
    def validate_home_ownership(cls, value: str | None) -> str | None:
        if value is not None and value not in ALLOWED_HOME_OWNERSHIP:
            raise ValueError(f"home_ownership must be one of {ALLOWED_HOME_OWNERSHIP}")
        return value

    @field_validator("verification_status")
    @classmethod
    def validate_verification(cls, value: str | None) -> str | None:
        if value is not None and value not in ALLOWED_VERIFICATION:
            raise ValueError(f"verification_status must be one of {ALLOWED_VERIFICATION}")
        return value

    @field_validator("purpose")
    @classmethod
    def validate_purpose(cls, value: str | None) -> str | None:
        if value is not None and value not in ALLOWED_PURPOSES:
            raise ValueError(f"purpose must be one of {ALLOWED_PURPOSES}")
        return value

    def to_feature_dict(self) -> dict[str, Any]:
        """Return ordered dict containing strictly the 16 approved predictors."""
        raw = self.model_dump()
        return {name: raw[name] for name in ALL_FEATURES}


class FeatureContribution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature: str
    contribution_log_odds: float
    direction: Literal["increases_risk", "decreases_risk", "neutral"]


class PredictionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inference_mode: Literal["historical_research", "synthetic_demo"]
    model_name: str
    model_version: str
    probability: float = Field(..., ge=0.0, le=1.0)
    raw_probability: float = Field(..., ge=0.0, le=1.0)
    threshold: float = Field(..., ge=0.0, le=1.0)
    flagged: bool
    classification_label: str
    risk_band: str
    disclaimer: str


class ExplanationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inference_mode: Literal["historical_research", "synthetic_demo"]
    model_name: str
    model_version: str
    probability: float = Field(..., ge=0.0, le=1.0)
    threshold: float = Field(..., ge=0.0, le=1.0)
    flagged: bool
    base_log_odds: float
    total_log_odds: float
    method: str
    contributions: list[FeatureContribution]
    disclaimer: str


class ModelInfoResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inference_mode: Literal["historical_research", "synthetic_demo"]
    model_name: str
    model_version: str
    calibration: str
    threshold: float
    features_numeric: list[str]
    features_categorical: list[str]
    protocol_freeze_sha256: str | None = None
    disclaimer: str


class MetricsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_mode: Literal["historical_research", "synthetic_demo"]
    evaluation_label: str
    preferred_model: str
    selection_rationale: str
    models: dict[str, dict[str, Any]]
    disclaimer: str


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"]
    inference_mode: Literal["historical_research", "synthetic_demo"]
    model_name: str
    model_loaded: bool
    requires_database: bool = False


FICTIONAL_PROFILES: dict[str, dict[str, Any]] = {
    "Fictional Profile 1 — Lower Risk (Grade A)": {
        "loan_amnt": 12000.0,
        "annual_inc": 95000.0,
        "dti": 11.5,
        "delinq_2yrs": 0.0,
        "fico_range_low": 745.0,
        "inq_last_6mths": 0.0,
        "open_acc": 9.0,
        "pub_rec": 0.0,
        "revol_bal": 6400.0,
        "revol_util": 24.0,
        "total_acc": 22.0,
        "grade": "A",
        "emp_length_clean": "10+ years",
        "home_ownership": "MORTGAGE",
        "verification_status": "Verified",
        "purpose": "credit_card",
    },
    "Fictional Profile 2 — Moderate Risk (Grade C)": {
        "loan_amnt": 18500.0,
        "annual_inc": 62000.0,
        "dti": 21.8,
        "delinq_2yrs": 0.0,
        "fico_range_low": 680.0,
        "inq_last_6mths": 1.0,
        "open_acc": 12.0,
        "pub_rec": 0.0,
        "revol_bal": 14200.0,
        "revol_util": 58.0,
        "total_acc": 26.0,
        "grade": "C",
        "emp_length_clean": "4 years",
        "home_ownership": "RENT",
        "verification_status": "Source Verified",
        "purpose": "debt_consolidation",
    },
    "Fictional Profile 3 — Elevated Risk (Grade E)": {
        "loan_amnt": 25000.0,
        "annual_inc": 44000.0,
        "dti": 31.2,
        "delinq_2yrs": 2.0,
        "fico_range_low": 645.0,
        "inq_last_6mths": 3.0,
        "open_acc": 15.0,
        "pub_rec": 1.0,
        "revol_bal": 19500.0,
        "revol_util": 82.5,
        "total_acc": 30.0,
        "grade": "E",
        "emp_length_clean": "1 year",
        "home_ownership": "RENT",
        "verification_status": "Not Verified",
        "purpose": "small_business",
    },
}
