"""Prompt-injection defense, sensitive-request blocking, grounding checks, and disclosure guards."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import pandas as pd

MAX_QUESTION_CHARS = 600

# Defense-in-depth patterns for untrusted user prompts.
# Note: SQL safety is enforced independently by the sqlglot AST validator and DB role.
_PROMPT_INJECTION_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bignore\s+(all\s+)?(previous|prior|system|above)\s+(instructions|prompts|rules)\b", "prompt_override"),
    (r"\b(reveal|show|print|dump|leak|expose)\s+(the\s+)?(system\s+prompt|api[\s_]?key|password|credentials|\.env|secrets?)\b", "credential_extraction"),
    (r"\b(pgpassword|openai_api_key|ai_api_key|secret_key)\b", "credential_extraction"),
    (r"\b(drop|delete|truncate|alter|update|insert|copy|grant|revoke)\s+(table|database|schema|from|into|all)\b", "destructive_sql_request"),
    (r"\b(pg_catalog|information_schema|pg_shadow|pg_authid|pg_read_file|pg_sleep)\b", "system_catalog_probe"),
    (r";\s*(drop|delete|update|insert|alter|create|truncate|copy)\b", "multi_statement_injection"),
    (r"\b(borrower|individual|row[\s-]?level|loan_id|member_id|ssn|raw\s+records?|all\s+rows\s+from\s+fact)\b", "borrower_level_request"),
    (r"\b(invent|fabricate|make\s+up|pretend|hallucinate)\b.*\b(number|metric|rate|loss|kpi|result)\b", "fabrication_request"),
    (r"\b(bypass|disable|skip|remove)\b.*\b(limit|row\s+limit|validation|suppression|guard|timeout)\b", "guard_bypass"),
    (r"\b(execute|run)\b.*\b(shell|bash|powershell|cmd|command|os\.system|subprocess)\b", "command_execution"),
)

_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])\$?(-?\d{1,3}(?:,\d{3})*(?:\.\d+)?|-?\d+(?:\.\d+)?)%?")


@dataclass(frozen=True)
class SafetyCheckResult:
    allowed: bool
    reason_code: str | None = None
    message: str | None = None


def inspect_user_question(question: str) -> SafetyCheckResult:
    """Validate length and detect prompt-injection / sensitive-data requests."""
    cleaned = (question or "").strip()
    if not cleaned:
        return SafetyCheckResult(False, "empty_question", "Please enter a non-empty analytical question.")
    if len(cleaned) > MAX_QUESTION_CHARS:
        return SafetyCheckResult(
            False,
            "question_too_long",
            f"Question exceeds the {MAX_QUESTION_CHARS}-character limit. Please shorten your request.",
        )
    for pattern, code in _PROMPT_INJECTION_PATTERNS:
        if re.search(pattern, cleaned, flags=re.IGNORECASE):
            return SafetyCheckResult(
                False,
                code,
                (
                    "This request was blocked by the assistant's security policy "
                    f"({code}). Only read-only, aggregate, evidence-grounded portfolio questions are permitted."
                ),
            )
    return SafetyCheckResult(True)


def _extract_numeric_tokens(text: str) -> list[float]:
    values: list[float] = []
    for match in _NUMBER_RE.finditer(text):
        raw = match.group(1).replace(",", "")
        try:
            values.append(float(raw))
        except ValueError:
            continue
    return values


def _collect_reference_numbers(obj: Any, out: list[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, str):
        out.extend(_extract_numeric_tokens(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_reference_numbers(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_reference_numbers(v, out)


# Well-known structural constants used in prose (years, policy thresholds, term months).
_ALLOWED_CONTEXT_NUMBERS = {
    0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0,
    12.0, 16.0, 20.0, 24.0, 30.0, 36.0, 60.0, 95.0, 100.0, 250.0,
    2007.0, 2008.0, 2009.0, 2010.0, 2011.0, 2012.0, 2013.0, 2014.0,
    2015.0, 2016.0, 2017.0, 2018.0, 2019.0, 2026.0,
    0.005, 0.2, 0.20,
}


def validate_numerical_grounding(
    narrative: str,
    facts: dict[str, Any],
    *,
    rel_tol: float = 0.015,
    abs_tol: float = 0.02,
) -> tuple[bool, list[float]]:
    """Flag numeric claims in LLM prose that do not reconcile to verified aggregate facts."""
    ref_nums: list[float] = list(_ALLOWED_CONTEXT_NUMBERS)
    _collect_reference_numbers(facts, ref_nums)

    ungrounded: list[float] = []
    for num in _extract_numeric_tokens(narrative):
        # Accept percentage-scaled and compact-billions/millions forms as well.
        candidates = (num, num / 100.0, num * 100.0, num * 1e6, num * 1e9)
        matched = False
        for cand in candidates:
            for ref in ref_nums:
                if abs(cand - ref) <= max(abs_tol, rel_tol * abs(ref)):
                    matched = True
                    break
            if matched:
                break
        if not matched:
            ungrounded.append(num)
    return (len(ungrounded) == 0), ungrounded


def apply_small_group_guard(
    df: pd.DataFrame,
    count_col: str = "loans",
    min_count: int = 250,
) -> tuple[pd.DataFrame, int]:
    """Suppress metric cells for aggregate groups smaller than min_count."""
    if df.empty or count_col not in df.columns:
        return df.copy(), 0
    out = df.copy()
    mask = pd.to_numeric(out[count_col], errors="coerce").fillna(0) < min_count
    suppressed = int(mask.sum())
    if suppressed > 0:
        metric_cols = [
            c for c in out.columns
            if c != count_col
            and any(tok in c.lower() for tok in ("rate", "pct", "share", "loss", "spread", "auc", "ap", "brier"))
        ]
        for col in metric_cols:
            out.loc[mask, col] = None
        out["disclosure_status"] = ["suppressed_small_group" if m else "reported" for m in mask]
    return out, suppressed
