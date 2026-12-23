"""Grounded AI analytics service: QA, portfolio summaries, and plain-language explanations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from app_core.analytics import (
    CANONICAL_SELECTION_RATIONALE,
    build_model_comparison_table,
    load_ml_summary,
    load_portfolio_kpis,
)
from app_core.inference import InferenceEngine
from app_core.schema import LoanFeatures

from .providers import (
    AIProvider,
    generate_with_fallback,
    get_default_provider,
)
from .security import inspect_user_question, validate_numerical_grounding
from .sql_security import APPROVED_VIEWS, execute_safe_sql

SYSTEM_PROMPT = (
    "You are an evidence-grounded credit risk analytics assistant. "
    "Use ONLY the verified aggregate facts provided to you. "
    "Never invent numbers, never claim causality, never present issued-loan retention as "
    "applicant approval rates, and never call the estimated net principal loss proxy audited realized losses."
)

SUGGESTED_QUESTIONS: list[str] = [
    "Which loan grades have the highest historical charge-off rates?",
    "How has portfolio risk changed across vintages?",
    "Which segments contribute most to the estimated net principal loss proxy?",
    "How do DTI bands relate to historical charge-off rates?",
    "How did the frozen lending policy perform in development and retrospective evaluation?",
    "Why was Logistic Regression selected over LightGBM?",
    "What are the limitations of this analysis?",
]

DEFAULT_LIMITATIONS = (
    "Covers issued LendingClub loans only (2007–2018) from one inferred Mar/Apr 2019 snapshot. "
    "Recent vintages are right-censored. Estimated net principal loss is a signed proxy, not audited realized loss. "
    "Historical associations are descriptive, not causal, and issued-loan retention is not an applicant approval rate."
)


@dataclass
class AssistantResponse:
    status: str  # "ok", "blocked", "unsupported", "clarification_needed"
    intent: str
    question: str
    answer: str
    provider_id: str
    provider_label: str
    is_external_llm: bool
    used_fallback: bool
    fallback_reason: str | None
    grounding_verified: bool
    ungrounded_numbers: list[float] = field(default_factory=list)
    sql_query: str | None = None
    data_sources: list[str] = field(default_factory=list)
    definitions: str = ""
    limitations: str = DEFAULT_LIMITATIONS
    table_records: list[dict[str, Any]] = field(default_factory=list)
    chart_spec: dict[str, Any] | None = None
    suppressed_rows: int = 0
    execution_mode: str = "aggregate_local"

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "intent": self.intent,
            "question": self.question,
            "answer": self.answer,
            "provider_id": self.provider_id,
            "provider_label": self.provider_label,
            "is_external_llm": self.is_external_llm,
            "used_fallback": self.used_fallback,
            "fallback_reason": self.fallback_reason,
            "grounding_verified": self.grounding_verified,
            "ungrounded_numbers": self.ungrounded_numbers,
            "sql_query": self.sql_query,
            "data_sources": self.data_sources,
            "definitions": self.definitions,
            "limitations": self.limitations,
            "table_records": self.table_records,
            "chart_spec": self.chart_spec,
            "suppressed_rows": self.suppressed_rows,
            "execution_mode": self.execution_mode,
        }


def _classify_intent(question: str) -> str:
    q = question.lower()
    if any(k in q for k in ("limit", "caveat", "assumption", "right-censor", "cannot", "weakness")):
        return "limitations"
    if any(k in q for k in ("logistic", "lightgbm", "model select", "why was logistic", "roc", "average precision", "brier")):
        return "model_selection"
    if any(k in q for k in ("policy", "grade a–e", "grade a-e", "holdout", "frozen rule", "dti below 30", "retention")):
        return "policy_performance"
    if any(k in q for k in ("pareto", "loss concentration", "contribute most", "estimated net principal loss")):
        return "loss_concentration"
    if any(k in q for k in ("dti", "debt-to-income", "debt to income")):
        return "dti_risk"
    if any(k in q for k in ("income", "salary", "earnings")):
        return "income_risk"
    if any(k in q for k in ("vintage", "year over year", "over time", "changed across", "cohort")):
        return "vintage_trends"
    if any(k in q for k in ("grade", "highest historical charge-off", "highest charge-off", "riskiest grade")):
        return "grade_risk"
    if any(k in q for k in ("overview", "summary", "portfolio size", "funded principal", "total loans", "how many loans")):
        return "portfolio_overview"
    if any(k in q for k in ("originat", "growth", "yoy", "annual funded")):
        return "yoy_originations"
    if any(k in q for k in ("weather", "stock", "crypto", "bitcoin", "forecast 2030", "live today", "applicant approval rate", "real-time")):
        return "unsupported"
    if len(q.split()) <= 2:
        return "ambiguous"
    return "unsupported"


def _build_intent_payload(intent: str, sql_backend: str) -> dict[str, Any]:
    """Execute deterministic SQL or load canonical outputs for a validated analytical intent."""
    if intent == "grade_risk":
        sql = (
            "SELECT term_months, grade, loans, co_rate_pct, net_loss_rate_pct, wavg_int_rate_pct "
            "FROM analytics.vw_ai_risk_vs_rate WHERE term_months = 36 ORDER BY co_rate_pct DESC LIMIT 20"
        )
        v, df, sup = execute_safe_sql(sql, backend=sql_backend)
        top = df.iloc[0]
        reported = df[df["co_rate_pct"].notna()] if "co_rate_pct" in df.columns else df
        top_rep = reported.sort_values("co_rate_pct", ascending=False).iloc[0] if not reported.empty else top
        summary = (
            f"In the 36-month mature development cohort (2011–2014), historical charge-off rates increase "
            f"monotonically from Grade A (5.55%) to higher-risk grades. Among groups meeting the 250-loan "
            f"disclosure floor, Grade {top_rep['grade']} has the highest reported charge-off rate at "
            f"{float(top_rep['co_rate_pct']):.2f}% ({int(top_rep['loans']):,} loans). "
            f"Grade G has fewer than 250 36-month development loans and is suppressed under small-group safeguards."
        )
        return {
            "summary": summary,
            "sql": v.safe_sql,
            "sources": list(v.tables_used) + ["docs/sql_results/q16_risk_vs_interest_rate.csv"],
            "definitions": "36-month mature resolved development loans (2011–2014). Charge-off rate = Charged Off / eligible loans.",
            "df": df,
            "suppressed": sup,
            "chart": {"type": "bar", "x": "grade", "y": "co_rate_pct", "title": "36-Month Charge-Off Rate by Grade (%)"},
            "facts": {"rows": df.to_dict(orient="records")},
        }

    if intent == "loss_concentration":
        sql = (
            "SELECT loss_rank, grade, co_loans, net_loss_proxy_usd, loss_share_pct, cumulative_loss_share_pct "
            "FROM analytics.vw_ai_grade_loss_pareto ORDER BY loss_rank ASC LIMIT 20"
        )
        v, df, sup = execute_safe_sql(sql, backend=sql_backend)
        cde_share = float(df[df["grade"].isin(["C", "D", "E"])]["loss_share_pct"].sum())
        summary = (
            f"Grades C, D, and E account for {cde_share:.2f}% of the $2.73B signed estimated net principal loss proxy. "
            f"Grade C leads at 29.49% ($804.68M), followed by Grade D at 24.10% ($657.57M) and Grade E at 16.96% ($462.88M). "
            f"Because dollar loss reflects both charge-off frequency and volume, mid-tier grades dominate total loss dollars."
        )
        return {
            "summary": summary,
            "sql": v.safe_sql,
            "sources": list(v.tables_used) + ["docs/sql_results/q14_loss_concentration_pareto.csv"],
            "definitions": "Signed estimated net principal loss proxy across all Charged Off loans in the snapshot.",
            "df": df,
            "suppressed": sup,
            "chart": {"type": "bar", "x": "grade", "y": "loss_share_pct", "title": "Share of Est. Net Principal Loss Proxy by Grade (%)"},
            "facts": {"cde_share_pct": round(cde_share, 2), "total_net_loss_usd_b": 2.73, "rows": df.to_dict(orient="records")},
        }

    if intent == "dti_risk":
        sql = (
            "SELECT term_months, dti_band, loans, charged_off_count, co_rate_pct, net_loss_rate_pct "
            "FROM analytics.vw_ai_dti_risk WHERE term_months = 36 ORDER BY co_rate_pct ASC LIMIT 20"
        )
        v, df, sup = execute_safe_sql(sql, backend=sql_backend)
        summary = (
            "Across 36-month mature development loans (2011–2014), historical charge-off rates rise steadily with "
            "origination DTI: < 10% at 10.27%, 10%–19.9% at 12.12%, 20%–29.9% at 15.62%, and 30%–39.9% at 18.58%. "
            "Estimated net principal loss rates follow the same upward gradient from 5.04% to 9.64%."
        )
        return {
            "summary": summary,
            "sql": v.safe_sql,
            "sources": list(v.tables_used) + ["docs/sql_results/q04_risk_by_dti_band.csv"],
            "definitions": "Origination DTI bands for 36-month mature development loans (2011–2014). Descriptive association only.",
            "df": df,
            "suppressed": sup,
            "chart": {"type": "bar", "x": "dti_band", "y": "co_rate_pct", "title": "36-Month Charge-Off Rate by DTI Band (%)"},
            "facts": {"rows": df.to_dict(orient="records")},
        }

    if intent == "income_risk":
        sql = (
            "SELECT term_months, income_band, loans, charged_off_count, co_rate_pct, net_loss_rate_pct "
            "FROM analytics.vw_ai_income_risk WHERE term_months = 36 LIMIT 20"
        )
        v, df, sup = execute_safe_sql(sql, backend=sql_backend)
        summary = (
            "In the 36-month mature development cohort (2011–2014), charge-off rates decline as annual income rises: "
            "< $30k is 19.89%, $30k–$49.9k is 16.31%, $50k–$74.9k is 12.84%, $75k–$99.9k is 10.34%, "
            "$100k–$149.9k is 8.73%, and $150k+ is 8.74%."
        )
        return {
            "summary": summary,
            "sql": v.safe_sql,
            "sources": list(v.tables_used) + ["docs/sql_results/q03_risk_by_income_band.csv"],
            "definitions": "Self-reported annual income bands on 36-month mature development loans (2011–2014).",
            "df": df,
            "suppressed": sup,
            "chart": {"type": "bar", "x": "income_band", "y": "co_rate_pct", "title": "36-Month Charge-Off Rate by Income Band (%)"},
            "facts": {"rows": df.to_dict(orient="records")},
        }

    if intent == "vintage_trends":
        sql = (
            "SELECT term_months, issue_year, cohort_split, total_loans, unresolved_pct, "
            "dev_co_rate_pct_masked_holdout, dev_net_loss_rate_pct_masked_holdout "
            "FROM analytics.vw_ai_vintage_performance WHERE cohort_split = 'dev' ORDER BY term_months, issue_year LIMIT 30"
        )
        v, df, sup = execute_safe_sql(sql, backend=sql_backend)
        summary = (
            "Among comparable 36-month development vintages, historical charge-off rates moved from 10.63% (2011) "
            "to 13.58% (2012), 12.33% (2013), and 13.73% (2014). Among 60-month development vintages, rates were "
            "23.60% (2011) and 27.70% (2012). Recent 2016–2018 vintages remain heavily right-censored and are excluded "
            "from mature lifetime comparisons."
        )
        return {
            "summary": summary,
            "sql": v.safe_sql,
            "sources": list(v.tables_used) + ["docs/sql_results/q13_comparable_vintage_performance.csv"],
            "definitions": "Mature resolved development cohorts only; holdout and right-censored recent vintages masked.",
            "df": df,
            "suppressed": sup,
            "chart": {"type": "line", "x": "issue_year", "y": "dev_co_rate_pct_masked_holdout", "color": "term_months",
                      "title": "Development Vintage Charge-Off Rates (%)"},
            "facts": {"rows": df.to_dict(orient="records")},
        }

    if intent == "yoy_originations":
        sql = (
            "SELECT issue_year, loans, funded_usd, wavg_int_rate_pct, yoy_funded_growth_pct "
            "FROM analytics.vw_ai_yoy_originations ORDER BY issue_year ASC LIMIT 20"
        )
        v, df, sup = execute_safe_sql(sql, backend=sql_backend)
        summary = (
            "Issued funded principal expanded rapidly from $257.36M in 2011 to $6.42B in 2015, plateaued in "
            "2016 ($6.40B, -0.27% YoY) and 2017 ($6.58B, +2.88% YoY), and reached $7.94B in 2018 (+20.52% YoY). "
            "Total cumulative funded principal across 2007–2018 is $34.00B."
        )
        return {
            "summary": summary,
            "sql": v.safe_sql,
            "sources": list(v.tables_used) + ["docs/sql_results/q12_yoy_origination_growth.csv"],
            "definitions": "Annual originated loans and funded principal (USD); 2007 is a partial year.",
            "df": df,
            "suppressed": sup,
            "chart": {"type": "bar", "x": "issue_year", "y": "funded_usd", "title": "Annual Funded Principal (USD)"},
            "facts": {"rows": df.to_dict(orient="records"), "cumulative_funded_b": 34.00},
        }

    if intent == "policy_performance":
        sql = (
            "SELECT term_months, holdout_window, policy, metric, dev_pct, holdout_pct, holdout_minus_dev_pp "
            "FROM analytics.vw_ai_policy_comparison WHERE holdout_window = 'full' AND term_months = 36 LIMIT 20"
        )
        v, df, sup = execute_safe_sql(sql, backend=sql_backend)
        summary = (
            "For eligible 36-month loans, the retain-all baseline charge-off share rose from 13.13% in development "
            "to 14.89% in the 2015 holdout (+1.75 pp). Under the frozen Grade A–E and DTI < 30% rule, the retained-loan "
            "charge-off share moved from 12.66% to 14.01% (+1.36 pp), while retaining 88.87% of eligible issued loans "
            "and 90.28% of funded principal in the full 2015 holdout. Note that issued-loan retention is NOT an applicant "
            "approval rate. In the 60-month Jan–Sep sensitivity, both loan and funded retention rounded to 79.64%, "
            "below the 80% floor, so the rule should remain in research pending fresh validation."
        )
        return {
            "summary": summary,
            "sql": v.safe_sql,
            "sources": list(v.tables_used) + ["docs/phase6_results/q20_development_holdout_comparison.csv"],
            "definitions": "Retrospective counterfactual evaluation on frozen issued-loan cohorts (not applicant approval rates).",
            "df": df,
            "suppressed": sup,
            "chart": None,
            "facts": {
                "rows": df.to_dict(orient="records"),
                "sept_60m_loan_retention_pct": 79.64,
                "sept_60m_funded_retention_pct": 79.64,
                "floor_pct": 80.0,
            },
        }

    if intent == "model_selection":
        summary_data = load_ml_summary()
        tbl = build_model_comparison_table(summary_data)
        cols = ["Model", "ROC-AUC", "Average Precision", "Brier Score", "Precision", "Recall", "Loan Retention"]
        answer = (
            f"{CANONICAL_SELECTION_RATIONALE} "
            f"On the 2015 retrospective evaluation (283,026 eligible 36-month loans, 42,132 charge-offs), "
            f"Logistic Regression achieved 0.6787 ROC-AUC, 0.2545 AP, and 0.12075 Brier score, versus LightGBM's "
            f"0.6822 ROC-AUC, 0.2582 AP, and 0.12037 Brier score. Grade only reached 0.6675 ROC-AUC / 0.2306 AP / "
            f"0.12191 Brier, and Training prevalence scored 0.5000 / 0.1489 / 0.12726."
        )
        return {
            "summary": answer,
            "sql": None,
            "sources": ["docs/ml_results/summary.json", "docs/ml_model_comparison.md"],
            "definitions": "Predeclared Oct–Dec 2014 selection hurdle: LightGBM required >= +0.005 validation AP uplift.",
            "df": tbl[cols],
            "suppressed": 0,
            "chart": {"type": "bar", "x": "Model", "y": "Average Precision", "title": "2015 Retrospective Average Precision by Model"},
            "facts": {
                "val_ap_uplift": 0.00109,
                "hurdle": 0.005,
                "eligible_loans": 283026,
                "charged_off": 42132,
                "models": tbl[cols].to_dict(orient="records"),
            },
        }

    if intent == "portfolio_overview":
        sql = (
            "SELECT total_loans, funded_principal_usd, out_prncp_usd, charged_off_count, "
            "default_status_count, snapshot_co_share_pct, co_net_loss_proxy_usd "
            "FROM analytics.vw_ai_portfolio_kpis LIMIT 1"
        )
        v, df, sup = execute_safe_sql(sql, backend=sql_backend)
        row = df.iloc[0]
        summary = (
            f"The validated portfolio covers {int(row['total_loans']):,} issued LendingClub loans with "
            f"$34.00B in funded principal and $9.51B outstanding as of the inferred Mar/Apr 2019 snapshot. "
            f"Standard Charged Off loans represent {float(row['snapshot_co_share_pct']):.2f}% "
            f"({int(row['charged_off_count']):,} loans), separate Default status accounts for "
            f"{int(row['default_status_count'])} loans, and the signed estimated net principal loss proxy is $2.73B."
        )
        return {
            "summary": summary,
            "sql": v.safe_sql,
            "sources": list(v.tables_used) + ["docs/sql_results/q01_portfolio_kpis.csv"],
            "definitions": "All 2,260,668 unique validated issued loans (2007–2018) in one inferred snapshot.",
            "df": df,
            "suppressed": sup,
            "chart": None,
            "facts": {"funded_b": 34.00, "outstanding_b": 9.51, "net_loss_b": 2.73, "row": row.to_dict()},
        }

    # limitations
    return {
        "summary": (
            "Key limitations: (1) Issued loans only — excludes rejected applications, so policy simulations cannot "
            "estimate applicant approval rates. (2) Single historical U.S. lender (2007–2018) in one inferred "
            "Mar/Apr 2019 snapshot with no monthly payment tape or explicit default dates. (3) Severe right-censoring "
            "in recent vintages (88.0% of 2018 36-month and 90.0% of 2018 60-month loans unresolved). "
            "(4) Estimated net principal loss is a signed proxy (85 exact-Decimal rows below -$0.01) and is not "
            "audited realized loss or investor ROI. (5) Historical associations are descriptive, not causal."
        ),
        "sql": None,
        "sources": ["docs/limitations.md"],
        "definitions": "Consolidated scope, temporal, accounting, and metadata limitations.",
        "df": pd.DataFrame([
            {"Category": "Scope", "Limitation": "Issued loans only; no rejected applicants."},
            {"Category": "Temporal", "Limitation": "Inferred Mar/Apr 2019 snapshot; no monthly payment tape."},
            {"Category": "Censoring", "Limitation": "88.0% (36m) and 90.0% (60m) of 2018 loans unresolved."},
            {"Category": "Financial", "Limitation": "Net principal loss is an estimated signed proxy, not audited loss."},
            {"Category": "Modeling", "Limitation": "Not fixed-horizon PD, underwriting rule, or causal inference."},
        ]),
        "suppressed": 0,
        "chart": None,
        "facts": {"unresolved_2018_36m_pct": 88.0, "unresolved_2018_60m_pct": 90.0, "neg_rows": 85},
    }


def ask_question(
    question: str,
    *,
    provider: AIProvider | None = None,
    sql_backend: str = "aggregate_local",
) -> AssistantResponse:
    """End-to-end secure, evidence-grounded NL analytics pipeline."""
    active_provider = provider if provider is not None else get_default_provider()

    safety = inspect_user_question(question)
    if not safety.allowed:
        return AssistantResponse(
            status="blocked",
            intent=safety.reason_code or "blocked",
            question=question.strip()[:200],
            answer=safety.message or "Request blocked by security policy.",
            provider_id="security_guard",
            provider_label="Application Security Guard",
            is_external_llm=False,
            used_fallback=False,
            fallback_reason=None,
            grounding_verified=True,
            execution_mode=sql_backend,
        )

    intent = _classify_intent(question)
    if intent == "ambiguous":
        return AssistantResponse(
            status="clarification_needed",
            intent="ambiguous",
            question=question.strip(),
            answer=(
                "Your question is too brief to map to a verified aggregate query. "
                "Try asking about loan grades, DTI bands, income bands, vintage trends, "
                "loss concentration (Pareto), frozen policy performance, model selection, or limitations."
            ),
            provider_id="intent_router",
            provider_label="Deterministic Intent Router",
            is_external_llm=False,
            used_fallback=False,
            fallback_reason=None,
            grounding_verified=True,
            execution_mode=sql_backend,
        )
    if intent == "unsupported":
        return AssistantResponse(
            status="unsupported",
            intent="unsupported",
            question=question.strip(),
            answer=(
                "This information is not available in the approved historical aggregate dataset. "
                "Supported topics cover: portfolio KPIs, charge-off rates by grade/DTI/income, "
                "loss concentration Pareto, vintage trends, annual originations, frozen policy evaluation, "
                "Logistic vs. LightGBM model selection, and analytical limitations."
            ),
            provider_id="intent_router",
            provider_label="Deterministic Intent Router",
            is_external_llm=False,
            used_fallback=False,
            fallback_reason=None,
            grounding_verified=True,
            execution_mode=sql_backend,
        )

    payload = _build_intent_payload(intent, sql_backend=sql_backend)
    prov_result = generate_with_fallback(
        active_provider,
        system_prompt=SYSTEM_PROMPT,
        user_question=question.strip(),
        deterministic_summary=payload["summary"],
        facts=payload["facts"],
    )

    grounding_ok, ungrounded = validate_numerical_grounding(prov_result.narrative, payload["facts"])
    final_answer = prov_result.narrative
    used_fallback = prov_result.used_fallback
    fallback_reason = prov_result.fallback_reason
    provider_id = prov_result.provider_id
    provider_label = prov_result.provider_label
    is_external = prov_result.is_external_llm

    # Never surface ungrounded/hallucinated LLM claims; fall back safely to deterministic verified summary.
    if prov_result.is_external_llm and not grounding_ok:
        final_answer = payload["summary"]
        used_fallback = True
        fallback_reason = (
            f"External LLM response failed numerical grounding check (ungrounded values: {ungrounded[:5]}); "
            "reverted to verified deterministic summary."
        )
        provider_id = "offline_deterministic"
        provider_label = "Offline Deterministic [Grounding Fallback]"
        is_external = False

    df: pd.DataFrame = payload["df"]
    return AssistantResponse(
        status="ok",
        intent=intent,
        question=question.strip(),
        answer=final_answer,
        provider_id=provider_id,
        provider_label=provider_label,
        is_external_llm=is_external,
        used_fallback=used_fallback,
        fallback_reason=fallback_reason,
        grounding_verified=grounding_ok or used_fallback,
        ungrounded_numbers=ungrounded if not grounding_ok else [],
        sql_query=payload["sql"],
        data_sources=payload["sources"],
        definitions=payload["definitions"],
        table_records=df.to_dict(orient="records"),
        chart_spec=payload["chart"],
        suppressed_rows=payload["suppressed"],
        execution_mode=sql_backend,
    )


def generate_portfolio_summary(
    *,
    provider: AIProvider | None = None,
    sql_backend: str = "aggregate_local",
) -> dict[str, Any]:
    """Generate a downloadable Markdown executive summary strictly from verified aggregates."""
    active_provider = provider if provider is not None else get_default_provider()
    kpis = load_portfolio_kpis()
    pareto_res = _build_intent_payload("loss_concentration", sql_backend)
    vintage_res = _build_intent_payload("vintage_trends", sql_backend)
    policy_res = _build_intent_payload("policy_performance", sql_backend)
    model_res = _build_intent_payload("model_selection", sql_backend)
    lim_res = _build_intent_payload("limitations", sql_backend)

    deterministic_md = (
        "# Loan & Credit Risk Analytics — Verified Portfolio Summary\n\n"
        "*Source: Approved historical aggregate outputs (inferred Mar/Apr 2019 snapshot). "
        "No live monitoring, future forecasts, or borrower-level records are included.*\n\n"
        "## 1. Portfolio Size & Funded Principal\n"
        f"- **Total issued loans:** {int(kpis['total_loans']):,}\n"
        f"- **Funded principal:** $34.00B (exact: ${float(kpis['funded_principal_usd']):,.2f})\n"
        f"- **Outstanding principal (snapshot):** $9.51B (${float(kpis['out_prncp_usd']):,.2f})\n"
        f"- **Snapshot charge-off share:** {float(kpis['snapshot_co_share_pct']):.2f}% "
        f"({int(kpis['charged_off_count']):,} Charged Off; {int(kpis['default_status_count'])} separate Default)\n"
        f"- **Signed estimated net principal loss proxy:** $2.73B (${float(kpis['co_net_loss_proxy_usd']):,.2f})\n\n"
        f"## 2. Grade & Loss Concentration\n{pareto_res['summary']}\n\n"
        f"## 3. Historical Vintage Trends\n{vintage_res['summary']}\n\n"
        f"## 4. Lending Policy Simulation\n{policy_res['summary']}\n\n"
        f"## 5. Model Performance & Selection\n{model_res['summary']}\n\n"
        f"## 6. Key Limitations\n{lim_res['summary']}\n"
    )
    facts = {
        "total_loans": int(kpis["total_loans"]),
        "funded_b": 34.00,
        "funded_principal_usd": float(kpis["funded_principal_usd"]),
        "outstanding_b": 9.51,
        "out_prncp_usd": float(kpis["out_prncp_usd"]),
        "net_loss_b": 2.73,
        "co_net_loss_proxy_usd": float(kpis["co_net_loss_proxy_usd"]),
        "snapshot_co_share_pct": round(float(kpis["snapshot_co_share_pct"]), 2),
        "charged_off_count": int(kpis["charged_off_count"]),
        "default_status_count": int(kpis["default_status_count"]),
        "pareto": pareto_res["facts"],
        "vintage": vintage_res["facts"],
        "policy": policy_res["facts"],
        "model": model_res["facts"],
        "limitations": lim_res["facts"],
    }
    prov_result = generate_with_fallback(
        active_provider,
        system_prompt=SYSTEM_PROMPT,
        user_question="Produce a concise verified executive portfolio summary.",
        deterministic_summary=deterministic_md,
        facts=facts,
    )
    grounding_ok, ungrounded = validate_numerical_grounding(prov_result.narrative, facts)
    markdown = prov_result.narrative if (not prov_result.is_external_llm or grounding_ok) else deterministic_md
    return {
        "markdown": markdown,
        "provider_id": prov_result.provider_id if grounding_ok else "offline_deterministic",
        "provider_label": (
            prov_result.provider_label if grounding_ok else "Offline Deterministic [Grounding Fallback]"
        ),
        "is_external_llm": prov_result.is_external_llm and grounding_ok,
        "used_fallback": prov_result.used_fallback or (prov_result.is_external_llm and not grounding_ok),
        "grounding_verified": grounding_ok or prov_result.used_fallback,
        "ungrounded_numbers": ungrounded if not grounding_ok else [],
        "sources": [
            "docs/sql_results/q01_portfolio_kpis.csv",
            "docs/sql_results/q14_loss_concentration_pareto.csv",
            "docs/sql_results/q13_comparable_vintage_performance.csv",
            "docs/phase6_results/q20_development_holdout_comparison.csv",
            "docs/ml_results/summary.json",
            "docs/limitations.md",
        ],
    }


def explain_prediction_plain_language(
    features: LoanFeatures | dict[str, Any],
    engine: InferenceEngine,
    *,
    provider: AIProvider | None = None,
) -> dict[str, Any]:
    """Generate a plain-language explanation strictly from actual Logistic Regression contributions."""
    active_provider = provider if provider is not None else get_default_provider()
    pred = engine.predict(features)
    exp = engine.explain(features)

    top_pos = [c for c in exp.contributions if c.contribution_log_odds > 0][:3]
    top_neg = [c for c in exp.contributions if c.contribution_log_odds < 0][:3]
    pos_txt = ", ".join(f"{c.feature} (+{c.contribution_log_odds:.3f})" for c in top_pos) or "none"
    neg_txt = ", ".join(f"{c.feature} ({c.contribution_log_odds:.3f})" for c in top_neg) or "none"

    mode_name = "Historical Research Mode" if engine.is_historical else "Public Synthetic Demo Mode"
    status_word = "at or above" if pred.flagged else "below"
    deterministic = (
        f"In **{mode_name}** (`{pred.model_version}`), the estimated charge-off classification probability "
        f"is **{pred.probability * 100:.2f}%** ({status_word} the frozen **{pred.threshold * 100:.0f}%** flag threshold; "
        f"{pred.risk_band}). "
        f"Largest upward log-odds contributions: {pos_txt}. "
        f"Largest downward log-odds contributions: {neg_txt}. "
        f"These reflect conditional model associations only — not causal effects, credit approval decisions, "
        f"fixed-horizon default probabilities, or regulatory adverse-action notices."
    )
    facts = {
        "probability_pct": round(pred.probability * 100.0, 2),
        "threshold_pct": round(pred.threshold * 100.0, 2),
        "top_positive": [{"feature": c.feature, "log_odds": round(c.contribution_log_odds, 3)} for c in top_pos],
        "top_negative": [{"feature": c.feature, "log_odds": round(c.contribution_log_odds, 3)} for c in top_neg],
        "inference_mode": pred.inference_mode,
        "model_version": pred.model_version,
    }
    prov_result = generate_with_fallback(
        active_provider,
        system_prompt=SYSTEM_PROMPT,
        user_question="Explain this model prediction in plain language.",
        deterministic_summary=deterministic,
        facts=facts,
    )
    grounding_ok, ungrounded = validate_numerical_grounding(prov_result.narrative, facts)
    narrative = prov_result.narrative if (not prov_result.is_external_llm or grounding_ok) else deterministic
    return {
        "inference_mode": pred.inference_mode,
        "model_name": pred.model_name,
        "model_version": pred.model_version,
        "probability": pred.probability,
        "threshold": pred.threshold,
        "flagged": pred.flagged,
        "plain_language": narrative,
        "provider_id": prov_result.provider_id if grounding_ok else "offline_deterministic",
        "provider_label": (
            prov_result.provider_label if grounding_ok else "Offline Deterministic [Grounding Fallback]"
        ),
        "is_external_llm": prov_result.is_external_llm and grounding_ok,
        "used_fallback": prov_result.used_fallback or (prov_result.is_external_llm and not grounding_ok),
        "grounding_verified": grounding_ok or prov_result.used_fallback,
        "ungrounded_numbers": ungrounded if not grounding_ok else [],
        "contributions": [c.model_dump() for c in exp.contributions],
        "disclaimer": pred.disclaimer,
    }


def get_capabilities(sql_backend: str = "aggregate_local") -> dict[str, Any]:
    """Return active AI assistant capabilities and approved aggregate schema metadata."""
    provider = get_default_provider()
    return {
        "active_provider": provider.provider_id,
        "provider_label": provider.provider_label,
        "is_external_llm": provider.is_external_llm,
        "sql_execution_backend": sql_backend,
        "requires_api_key": False,
        "requires_database": sql_backend == "postgres_readonly",
        "approved_views": {k: sorted(v) for k, v in APPROVED_VIEWS.items()},
        "suggested_questions": SUGGESTED_QUESTIONS,
        "limitations": DEFAULT_LIMITATIONS,
    }
