"""Loan & Credit Risk Analytics — Advanced Edition Interactive Web Application.

Supports two strictly separated execution modes:
- Public Synthetic Demo Mode: independently generated fictional dataset & model (zero private data).
- Historical Research Mode (local only): approved frozen Phase 2 Logistic Regression artifact.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

SRC_DIR = str(Path(__file__).resolve().parents[1])
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from app_core.analytics import (
    CANONICAL_SELECTION_RATIONALE,
    build_model_comparison_table,
    load_dti_risk,
    load_grade_loss_pareto,
    load_income_risk,
    load_ml_summary,
    load_portfolio_kpis,
    load_risk_vs_rate,
    load_status_breakdown,
    load_vintage_performance,
    load_yoy_growth,
)
from app_core.drift import (
    calculate_categorical_psi,
    calculate_numeric_psi,
    group_error_summary,
)
from app_core.inference import InferenceEngine, historical_available
from app_core.schema import (
    ALLOWED_EMP_LENGTH,
    ALLOWED_GRADES,
    ALLOWED_HOME_OWNERSHIP,
    ALLOWED_PURPOSES,
    ALLOWED_VERIFICATION,
    FICTIONAL_PROFILES,
    LoanFeatures,
)
from ai_assistant.providers import get_default_provider
from ai_assistant.service import (
    SUGGESTED_QUESTIONS,
    ask_question,
    explain_prediction_plain_language,
    generate_portfolio_summary,
)

# ---------------------------------------------------------------------------
# Page config & visual theme
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Loan & Credit Risk Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

PRIMARY = "#1B4F72"
TEAL = "#0D9488"
AMBER = "#B45309"
CRIMSON = "#B91C1C"
SLATE = "#334155"
MUTED = "#64748B"

st.markdown(
    """
    <style>
      .block-container { padding-top: 1.4rem; padding-bottom: 2.5rem; max-width: 1320px; }
      .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 3px solid #1B4F72;
        border-radius: 10px;
        padding: 0.9rem 1.05rem;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        margin-bottom: 0.65rem;
        min-height: 132px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
      }
      .kpi-label {
        font-size: 0.78rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: #64748B;
        margin-bottom: 0.25rem;
      }
      .kpi-value {
        font-size: 1.30rem;
        font-weight: 700;
        color: #0F172A;
        line-height: 1.2;
        overflow-wrap: break-word;
      }
      .kpi-sub {
        font-size: 0.76rem;
        color: #475569;
        margin-top: 0.25rem;
      }
      .mode-banner {
        border-radius: 8px;
        padding: 0.6rem 0.95rem;
        font-size: 0.86rem;
        font-weight: 500;
        margin-bottom: 1rem;
        border: 1px solid transparent;
      }
      .mode-hist {
        background: #EFF6FF;
        border-color: #BFDBFE;
        color: #1E3A8A;
      }
      .mode-syn {
        background: #ECFDF5;
        border-color: #A7F3D0;
        color: #065F46;
      }
      .disclaimer-box {
        background: #F8FAFC;
        border-left: 3px solid #64748B;
        padding: 0.55rem 0.85rem;
        font-size: 0.80rem;
        color: #475569;
        margin-top: 0.8rem;
        border-radius: 0 6px 6px 0;
      }
      @media (max-width: 768px) {
        .kpi-value { font-size: 1.25rem; }
        .block-container { padding-left: 0.85rem; padding-right: 0.85rem; }
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def fmt_usd_compact(value: float) -> str:
    abs_val = abs(value)
    sign = "-" if value < 0 else ""
    if abs_val >= 1e9:
        return f"{sign}${abs_val / 1e9:.2f}B"
    if abs_val >= 1e6:
        return f"{sign}${abs_val / 1e6:.2f}M"
    if abs_val >= 1e3:
        return f"{sign}${abs_val / 1e3:.1f}K"
    return f"{sign}${abs_val:,.2f}"


def kpi_card(label: str, value: str, sub: str = "", accent: str = PRIMARY) -> None:
    st.markdown(
        f"""
        <div class="kpi-card" style="border-top-color:{accent};">
          <div class="kpi-label">{label}</div>
          <div class="kpi-value">{value}</div>
          <div class="kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_chart_style(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=20, r=20, t=42, b=30),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#0F172A", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0.0),
    )
    fig.update_xaxes(showgrid=False, linecolor="#CBD5E1")
    fig.update_yaxes(gridcolor="#E2E8F0", zerolinecolor="#CBD5E1")
    return fig


# ---------------------------------------------------------------------------
# Cached resources
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def get_engine(mode: str) -> InferenceEngine:
    return InferenceEngine(mode=mode)  # type: ignore[arg-type]


@st.cache_data(show_spinner=False)
def get_portfolio_data() -> dict[str, Any]:
    return {
        "kpis": load_portfolio_kpis(),
        "status": load_status_breakdown(),
        "pareto": load_grade_loss_pareto(),
        "risk_rate": load_risk_vs_rate(),
        "income": load_income_risk(),
        "dti": load_dti_risk(),
        "yoy": load_yoy_growth(),
        "vintage": load_vintage_performance(),
        "ml_summary": load_ml_summary(),
    }


def render_mode_banner(engine: InferenceEngine) -> None:
    if engine.is_historical:
        st.markdown(
            '<div class="mode-banner mode-hist">'
            '<strong>Historical Research Mode (Local):</strong> Scoring uses the approved frozen Phase 2 '
            'Logistic Regression artifact (20% threshold). No borrower-level records are displayed.'
            '</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="mode-banner mode-syn">'
            '<strong>Public Synthetic Demo Mode:</strong> Scoring uses an independently generated fictional '
            'dataset and separate synthetic model. Outputs are for workflow demonstration only.'
            '</div>',
            unsafe_allow_html=True,
        )


def render_feature_inputs(defaults: dict[str, Any], key_prefix: str) -> dict[str, Any]:
    """Render clean grouped input controls returning raw dict for LoanFeatures validation."""
    c1, c2, c3 = st.columns(3)
    with c1:
        grade = st.selectbox(
            "Loan Grade",
            options=list(ALLOWED_GRADES),
            index=list(ALLOWED_GRADES).index(defaults.get("grade", "C")),
            key=f"{key_prefix}_grade",
            help="Lender-assigned origination credit grade (A = lowest risk, G = highest).",
        )
        loan_amnt = st.number_input(
            "Loan Amount (USD)",
            min_value=500.0,
            max_value=40000.0,
            value=float(defaults.get("loan_amnt", 15000.0)),
            step=500.0,
            key=f"{key_prefix}_loan_amnt",
        )
        annual_inc = st.number_input(
            "Annual Income (USD)",
            min_value=1000.0,
            max_value=2000000.0,
            value=float(defaults.get("annual_inc", 65000.0)),
            step=2500.0,
            key=f"{key_prefix}_annual_inc",
        )
        dti = st.number_input(
            "Debt-to-Income Ratio (%)",
            min_value=0.0,
            max_value=100.0,
            value=float(defaults.get("dti", 18.0)),
            step=0.5,
            key=f"{key_prefix}_dti",
        )
        purpose = st.selectbox(
            "Loan Purpose",
            options=list(ALLOWED_PURPOSES),
            index=list(ALLOWED_PURPOSES).index(defaults.get("purpose", "debt_consolidation")),
            key=f"{key_prefix}_purpose",
        )
    with c2:
        fico_range_low = st.number_input(
            "FICO Range Low",
            min_value=500.0,
            max_value=850.0,
            value=float(defaults.get("fico_range_low", 690.0)),
            step=5.0,
            key=f"{key_prefix}_fico",
        )
        revol_util = st.number_input(
            "Revolving Utilization (%)",
            min_value=0.0,
            max_value=200.0,
            value=float(defaults.get("revol_util", 50.0)),
            step=1.0,
            key=f"{key_prefix}_revol_util",
        )
        revol_bal = st.number_input(
            "Revolving Balance (USD)",
            min_value=0.0,
            max_value=500000.0,
            value=float(defaults.get("revol_bal", 12000.0)),
            step=500.0,
            key=f"{key_prefix}_revol_bal",
        )
        home_ownership = st.selectbox(
            "Home Ownership",
            options=list(ALLOWED_HOME_OWNERSHIP),
            index=list(ALLOWED_HOME_OWNERSHIP).index(defaults.get("home_ownership", "RENT")),
            key=f"{key_prefix}_home",
        )
        verification_status = st.selectbox(
            "Verification Status",
            options=list(ALLOWED_VERIFICATION),
            index=list(ALLOWED_VERIFICATION).index(defaults.get("verification_status", "Source Verified")),
            key=f"{key_prefix}_verif",
        )
    with c3:
        emp_length_clean = st.selectbox(
            "Employment Length",
            options=list(ALLOWED_EMP_LENGTH),
            index=list(ALLOWED_EMP_LENGTH).index(defaults.get("emp_length_clean", "5 years")),
            key=f"{key_prefix}_emp",
        )
        inq_last_6mths = st.number_input(
            "Inquiries (Last 6 Months)",
            min_value=0.0,
            max_value=50.0,
            value=float(defaults.get("inq_last_6mths", 1.0)),
            step=1.0,
            key=f"{key_prefix}_inq",
        )
        delinq_2yrs = st.number_input(
            "Delinquencies (Last 2 Years)",
            min_value=0.0,
            max_value=50.0,
            value=float(defaults.get("delinq_2yrs", 0.0)),
            step=1.0,
            key=f"{key_prefix}_delinq",
        )
        open_acc = st.number_input(
            "Open Credit Lines",
            min_value=0.0,
            max_value=100.0,
            value=float(defaults.get("open_acc", 11.0)),
            step=1.0,
            key=f"{key_prefix}_open_acc",
        )
        total_acc = st.number_input(
            "Total Credit Lines",
            min_value=0.0,
            max_value=200.0,
            value=float(defaults.get("total_acc", 24.0)),
            step=1.0,
            key=f"{key_prefix}_total_acc",
        )
        pub_rec = st.number_input(
            "Public Records",
            min_value=0.0,
            max_value=50.0,
            value=float(defaults.get("pub_rec", 0.0)),
            step=1.0,
            key=f"{key_prefix}_pub_rec",
        )

    return {
        "loan_amnt": loan_amnt,
        "annual_inc": annual_inc,
        "dti": dti,
        "delinq_2yrs": delinq_2yrs,
        "fico_range_low": fico_range_low,
        "inq_last_6mths": inq_last_6mths,
        "open_acc": open_acc,
        "pub_rec": pub_rec,
        "revol_bal": revol_bal,
        "revol_util": revol_util,
        "total_acc": total_acc,
        "grade": grade,
        "emp_length_clean": emp_length_clean,
        "home_ownership": home_ownership,
        "verification_status": verification_status,
        "purpose": purpose,
    }


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def page_portfolio_overview(data: dict[str, Any]) -> None:
    st.title("Portfolio Overview")
    st.caption("Verified aggregate LendingClub historical snapshot (2007–2018 originations, inferred Mar/Apr 2019 snapshot).")

    k = data["kpis"]
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("Total Issued Loans", f"{int(k['total_loans']):,}", "Unique validated loans", PRIMARY)
    with c2:
        kpi_card("Funded Principal", fmt_usd_compact(float(k["funded_principal_usd"])),
                 f"Outstanding: {fmt_usd_compact(float(k['out_prncp_usd']))}", TEAL)
    with c3:
        kpi_card("Snapshot Charge-Off Share", f"{float(k['snapshot_co_share_pct']):.2f}%",
                 f"{int(k['charged_off_count']):,} Charged Off · {int(k['default_status_count'])} Default", AMBER)
    with c4:
        kpi_card("Est. Net Principal Loss Proxy", fmt_usd_compact(float(k["co_net_loss_proxy_usd"])),
                 f"Net recoveries: {fmt_usd_compact(float(k['co_net_recovery_usd']))}", CRIMSON)

    st.divider()
    col_l, col_r = st.columns([1.2, 1.0])
    with col_l:
        st.subheader("Loss Concentration by Grade (Pareto)")
        pareto = data["pareto"].copy()
        pareto["net_loss_m"] = pareto["net_loss_proxy_usd"] / 1e6
        fig = go.Figure()
        fig.add_bar(
            x=pareto["grade"], y=pareto["net_loss_m"], name="Net Loss Proxy ($M)",
            marker_color=PRIMARY,
            hovertemplate="Grade %{x}<br>Net Loss Proxy: $%{y:,.1f}M<extra></extra>",
        )
        fig.add_scatter(
            x=pareto["grade"], y=pareto["cumulative_loss_share_pct"],
            name="Cumulative Share (%)", yaxis="y2", mode="lines+markers",
            line=dict(color=CRIMSON, width=2.5),
            hovertemplate="Grade %{x}<br>Cumulative: %{y:.2f}%<extra></extra>",
        )
        fig.update_layout(
            yaxis=dict(title="Net Principal Loss Proxy ($M)"),
            yaxis2=dict(title="Cumulative Share (%)", overlaying="y", side="right", range=[0, 108]),
        )
        st.plotly_chart(apply_chart_style(fig, 350), width="stretch")
        st.caption("Grades C, D, and E account for 70.55% of the $2.73B signed estimated net principal loss proxy.")

    with col_r:
        st.subheader("Loan Status Distribution")
        status_df = data["status"].copy().sort_values("loans", ascending=True)
        fig_s = px.bar(
            status_df, x="loans", y="loan_status_raw", orientation="h",
            labels={"loans": "Loan Count", "loan_status_raw": ""},
            color_discrete_sequence=[TEAL],
        )
        fig_s.update_traces(hovertemplate="%{y}: %{x:,} loans<extra></extra>")
        st.plotly_chart(apply_chart_style(fig_s, 350), width="stretch")

    st.divider()
    term_choice = st.radio(
        "Filter Development Segment Views by Loan Term",
        options=["36 months", "60 months"],
        horizontal=True,
    )
    term_val = 36 if term_choice == "36 months" else 60
    r1, r2, r3 = st.columns(3)
    with r1:
        st.subheader("Charge-Off Rate by Grade")
        rr = data["risk_rate"]
        sub_rr = rr[rr["term_months"] == term_val]
        fig_g = px.bar(
            sub_rr, x="grade", y="co_rate_pct",
            labels={"grade": "Grade", "co_rate_pct": "Charge-Off Rate (%)"},
            color_discrete_sequence=[PRIMARY],
        )
        st.plotly_chart(apply_chart_style(fig_g, 290), width="stretch")
    with r2:
        st.subheader("Charge-Off Rate by Income Band")
        inc = data["income"]
        sub_inc = inc[inc["term_months"] == term_val]
        fig_i = px.bar(
            sub_inc, x="income_band", y="co_rate_pct",
            labels={"income_band": "Annual Income", "co_rate_pct": "Charge-Off Rate (%)"},
            color_discrete_sequence=[TEAL],
        )
        st.plotly_chart(apply_chart_style(fig_i, 290), width="stretch")
    with r3:
        st.subheader("Charge-Off Rate by DTI Band")
        dti = data["dti"]
        sub_dti = dti[dti["term_months"] == term_val]
        fig_d = px.bar(
            sub_dti, x="dti_band", y="co_rate_pct",
            labels={"dti_band": "DTI Band", "co_rate_pct": "Charge-Off Rate (%)"},
            color_discrete_sequence=[AMBER],
        )
        st.plotly_chart(apply_chart_style(fig_d, 290), width="stretch")

    st.divider()
    v1, v2 = st.columns(2)
    with v1:
        st.subheader("Annual Funded Originations (USD)")
        yoy = data["yoy"].copy()
        yoy["funded_b"] = yoy["funded_usd"] / 1e9
        fig_y = px.bar(
            yoy, x="issue_year", y="funded_b",
            labels={"issue_year": "Origination Year", "funded_b": "Funded Principal ($B)"},
            color_discrete_sequence=[PRIMARY],
        )
        st.plotly_chart(apply_chart_style(fig_y, 310), width="stretch")
    with v2:
        st.subheader("Comparable Development Vintages")
        vin = data["vintage"].copy()
        dev_vin = vin[vin["dev_co_rate_pct_masked_holdout"].notna()].copy()
        dev_vin["Term"] = dev_vin["term_months"].astype(str) + " months"
        fig_v = px.line(
            dev_vin, x="issue_year", y="dev_co_rate_pct_masked_holdout", color="Term",
            markers=True,
            labels={"issue_year": "Origination Year", "dev_co_rate_pct_masked_holdout": "Charge-Off Rate (%)"},
            color_discrete_sequence=[PRIMARY, CRIMSON],
        )
        st.plotly_chart(apply_chart_style(fig_v, 310), width="stretch")
        st.caption("Holdout and recent right-censored vintages are masked here to preserve canonical development boundaries.")

    st.markdown(
        '<div class="disclaimer-box"><strong>Population & Limitations:</strong> All metrics come from approved '
        'aggregate SQL exports (Q01–Q16). No individual borrower records are shown. The outstanding balance reflects '
        'one inferred snapshot (Mar/Apr 2019). The signed USD loss proxy reflects unpaid principal net of recoveries '
        'and collection fees and is not realized investor ROI or accounting loss.</div>',
        unsafe_allow_html=True,
    )


def page_risk_estimator(engine: InferenceEngine) -> None:
    st.title("Credit Risk Estimator")
    render_mode_banner(engine)

    profile_name = st.selectbox(
        "Load Fictional Example Profile",
        options=list(FICTIONAL_PROFILES.keys()),
        index=1,
        help="All preset profiles are independently invented fictional examples.",
    )
    defaults = FICTIONAL_PROFILES[profile_name]

    with st.form("estimator_form"):
        st.subheader("Origination Features")
        raw_inputs = render_feature_inputs(defaults, "est")
        submitted = st.form_submit_button("Estimate Charge-Off Classification Probability", type="primary")

    try:
        validated = LoanFeatures.model_validate(raw_inputs)
        pred = engine.predict(validated)
        exp = engine.explain(validated)
    except Exception as exc:
        st.error(f"Invalid input: {exc}")
        return

    st.divider()
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("Estimated Probability", f"{pred.probability * 100:.2f}%",
                 f"Raw (uncalibrated): {pred.raw_probability * 100:.2f}%",
                 CRIMSON if pred.flagged else TEAL)
    with c2:
        kpi_card("Classification Flag", "FLAGGED" if pred.flagged else "NOT FLAGGED",
                 f"Threshold: {pred.threshold * 100:.0f}%",
                 CRIMSON if pred.flagged else TEAL)
    with c3:
        kpi_card("Risk Band", pred.risk_band, pred.model_name, PRIMARY)
    with c4:
        kpi_card("Inference Mode",
                 "Historical Research" if engine.is_historical else "Synthetic Demo",
                 f"Version: {pred.model_version}", SLATE)

    st.subheader("Model Feature Contributions (Log-Odds)")
    st.caption(f"{exp.method}. Base log-odds: {exp.base_log_odds:+.4f} · Total log-odds: {exp.total_log_odds:+.4f}")

    cdf = pd.DataFrame([c.model_dump() for c in exp.contributions]).head(12).iloc[::-1]
    cdf["Color"] = np.where(cdf["contribution_log_odds"] >= 0, "Increases risk", "Decreases risk")
    fig_c = px.bar(
        cdf, x="contribution_log_odds", y="feature", orientation="h", color="Color",
        color_discrete_map={"Increases risk": CRIMSON, "Decreases risk": TEAL},
        labels={"contribution_log_odds": "Contribution (log-odds)", "feature": ""},
    )
    st.plotly_chart(apply_chart_style(fig_c, 380), width="stretch")

    plain = explain_prediction_plain_language(validated, engine)
    with st.expander("Plain-Language AI Explanation", expanded=True):
        st.write(plain["plain_language"])
        st.caption(
            f"Provider: {plain['provider_label']} · Mode: {plain['inference_mode']} · "
            f"Grounding verified: {plain['grounding_verified']}"
        )

    st.markdown(f'<div class="disclaimer-box">{pred.disclaimer}</div>', unsafe_allow_html=True)
    if submitted:
        st.toast("Estimate updated using shared inference engine.")


def page_what_if(engine: InferenceEngine) -> None:
    st.title("Interactive What-If Simulator")
    render_mode_banner(engine)
    st.caption("Compare a baseline fictional profile against a modified scenario. Differences reflect model sensitivity, not causal effects.")

    profile_name = st.selectbox(
        "Select Starting Fictional Profile",
        options=list(FICTIONAL_PROFILES.keys()),
        index=1,
        key="wi_profile",
    )
    base_dict = dict(FICTIONAL_PROFILES[profile_name])

    col_base, col_mod = st.columns(2)
    with col_base:
        st.subheader("Baseline Profile (Fixed)")
        st.json(
            {
                "grade": base_dict["grade"],
                "annual_inc": f"${base_dict['annual_inc']:,.0f}",
                "dti": f"{base_dict['dti']:.1f}%",
                "loan_amnt": f"${base_dict['loan_amnt']:,.0f}",
                "fico_range_low": int(base_dict["fico_range_low"]),
                "revol_util": f"{base_dict['revol_util']:.1f}%",
                "purpose": base_dict["purpose"],
                "home_ownership": base_dict["home_ownership"],
            }
        )
    with col_mod:
        st.subheader("Modified Scenario Controls")
        m_grade = st.selectbox("Modified Grade", list(ALLOWED_GRADES),
                               index=list(ALLOWED_GRADES).index(base_dict["grade"]), key="wi_grade")
        m_inc = st.slider("Modified Annual Income (USD)", 15000, 250000,
                          int(base_dict["annual_inc"]), step=2500, key="wi_inc")
        m_dti = st.slider("Modified DTI (%)", 0.0, 45.0, float(base_dict["dti"]), step=0.5, key="wi_dti")
        m_amt = st.slider("Modified Loan Amount (USD)", 1000, 35000,
                          int(base_dict["loan_amnt"]), step=500, key="wi_amt")
        m_fico = st.slider("Modified FICO Range Low", 600, 820, int(base_dict["fico_range_low"]), step=5, key="wi_fico")
        m_util = st.slider("Modified Revolving Utilization (%)", 0.0, 100.0,
                           float(base_dict["revol_util"]), step=1.0, key="wi_util")
        m_purpose = st.selectbox("Modified Purpose", list(ALLOWED_PURPOSES),
                                 index=list(ALLOWED_PURPOSES).index(base_dict["purpose"]), key="wi_purpose")

    mod_dict = dict(base_dict)
    mod_dict.update(
        {
            "grade": m_grade,
            "annual_inc": float(m_inc),
            "dti": float(m_dti),
            "loan_amnt": float(m_amt),
            "fico_range_low": float(m_fico),
            "revol_util": float(m_util),
            "purpose": m_purpose,
        }
    )

    try:
        res = engine.what_if(base_dict, mod_dict)
    except Exception as exc:
        st.error(f"Scenario validation failed: {exc}")
        return

    st.divider()
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_card("Baseline Probability", f"{res['base_probability'] * 100:.2f}%",
                 "Flagged" if res["base_flagged"] else "Not flagged", PRIMARY)
    with k2:
        kpi_card("Modified Probability", f"{res['modified_probability'] * 100:.2f}%",
                 "Flagged" if res["modified_flagged"] else "Not flagged",
                 CRIMSON if res["modified_flagged"] else TEAL)
    with k3:
        pp = res["percentage_point_diff"]
        kpi_card("Change (pp)", f"{pp:+.2f} pp", "Modified minus baseline",
                 CRIMSON if pp > 0 else TEAL)
    with k4:
        rel = res["relative_percent_diff"]
        rel_txt = f"{rel:+.1f}%" if rel is not None else "N/A"
        kpi_card("Relative Change", rel_txt, f"Threshold: {res['threshold'] * 100:.0f}%", SLATE)

    st.subheader("Change in Feature Contributions (Modified − Baseline)")
    if res["contribution_deltas"]:
        ddf = pd.DataFrame(res["contribution_deltas"]).iloc[::-1]
        ddf["Effect"] = np.where(ddf["delta_log_odds"] >= 0, "Increases risk", "Decreases risk")
        fig_d = px.bar(
            ddf, x="delta_log_odds", y="feature", orientation="h", color="Effect",
            color_discrete_map={"Increases risk": CRIMSON, "Decreases risk": TEAL},
            labels={"delta_log_odds": "Delta Log-Odds", "feature": ""},
        )
        st.plotly_chart(apply_chart_style(fig_d, 340), width="stretch")
    else:
        st.info("No feature changes applied yet. Adjust any control above to inspect model sensitivity.")

    st.markdown(
        '<div class="disclaimer-box"><strong>Sensitivity vs. Causality:</strong> Changing one origination feature '
        'in a predictive model demonstrates conditional model sensitivity only. It does not imply that a real borrower '
        'would experience the same change in actual repayment risk.</div>',
        unsafe_allow_html=True,
    )


def page_model_performance(data: dict[str, Any]) -> None:
    st.title("Model Performance Dashboard")
    summary = data["ml_summary"]
    table = build_model_comparison_table(summary)
    st.caption(
        "Reconciled directly to docs/ml_results/summary.json — 2015 retrospective evaluation "
        "(283,026 eligible 36-month loans, 42,132 observed charge-offs)."
    )

    c1, c2, c3, c4 = st.columns(4)
    lr = table[table["key"] == "logistic"].iloc[0]
    with c1:
        kpi_card("Selected Model", "Logistic Regression", "Frozen on Oct–Dec 2014", PRIMARY)
    with c2:
        kpi_card("ROC-AUC (2015)", f"{lr['ROC-AUC']:.4f}", "LightGBM: 0.6822", TEAL)
    with c3:
        kpi_card("Average Precision (2015)", f"{lr['Average Precision']:.4f}", "Grade only: 0.2306", AMBER)
    with c4:
        kpi_card("Brier Score (2015)", f"{lr['Brier Score']:.5f}", "Prevalence: 0.12726", SLATE)

    st.subheader("Canonical Model Comparison (2015 Retrospective Evaluation)")
    display_cols = [
        "Model", "ROC-AUC", "Average Precision", "Brier Score", "Log Loss",
        "KS", "Mean Predicted", "Observed Rate", "Precision", "Recall", "Loan Retention",
    ]
    st.dataframe(
        table[display_cols],
        width="stretch",
        hide_index=True,
        column_config={
            "ROC-AUC": st.column_config.NumberColumn(format="%.4f"),
            "Average Precision": st.column_config.NumberColumn(format="%.4f"),
            "Brier Score": st.column_config.NumberColumn(format="%.5f"),
            "Log Loss": st.column_config.NumberColumn(format="%.4f"),
            "KS": st.column_config.NumberColumn(format="%.4f"),
            "Mean Predicted": st.column_config.NumberColumn(format="%.4f"),
            "Observed Rate": st.column_config.NumberColumn(format="%.4f"),
            "Precision": st.column_config.NumberColumn(format="%.4f"),
            "Recall": st.column_config.NumberColumn(format="%.4f"),
            "Loan Retention": st.column_config.NumberColumn(format="%.4f"),
        },
    )
    st.info(f"**Selection Rationale:** {CANONICAL_SELECTION_RATIONALE}")

    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("ROC-AUC & Average Precision Comparison")
        melted = table.melt(id_vars="Model", value_vars=["ROC-AUC", "Average Precision"],
                            var_name="Metric", value_name="Score")
        fig_m = px.bar(
            melted, x="Model", y="Score", color="Metric", barmode="group",
            color_discrete_sequence=[PRIMARY, TEAL],
        )
        st.plotly_chart(apply_chart_style(fig_m, 330), width="stretch")

    with col_b:
        st.subheader("Calibration Curve (Decile Bands)")
        model_key = st.selectbox(
            "Model", ["logistic", "lightgbm", "grade"],
            format_func=lambda k: {"logistic": "Logistic Regression", "lightgbm": "LightGBM", "grade": "Grade only"}[k],
            key="cal_model",
        )
        bands = pd.DataFrame(summary["models"][model_key]["risk_bands"])
        fig_cal = go.Figure()
        fig_cal.add_scatter(
            x=[0, 0.36], y=[0, 0.36], mode="lines", name="Perfect Calibration",
            line=dict(color="#94A3B8", dash="dash"),
        )
        fig_cal.add_scatter(
            x=bands["predicted"], y=bands["observed"], mode="lines+markers",
            name="Observed vs Predicted", line=dict(color=PRIMARY, width=2.5),
            marker=dict(size=8),
        )
        fig_cal.update_layout(xaxis_title="Mean Predicted Probability", yaxis_title="Observed Charge-Off Rate")
        st.plotly_chart(apply_chart_style(fig_cal, 330), width="stretch")

    st.divider()
    col_c, col_d = st.columns([1.0, 1.2])
    with col_c:
        st.subheader("Confusion Matrix (20% Frozen Threshold)")
        cm_model = st.selectbox(
            "Confusion Matrix Model", ["logistic", "lightgbm", "grade"],
            format_func=lambda k: {"logistic": "Logistic Regression", "lightgbm": "LightGBM", "grade": "Grade only"}[k],
            key="cm_model",
        )
        sel = summary["models"][cm_model]["selected_threshold"]
        cm_mat = np.array([[sel["tn"], sel["fp"]], [sel["fn"], sel["tp"]]])
        fig_cm = go.Figure(
            data=go.Heatmap(
                z=cm_mat,
                x=["Pred < 20%", "Pred ≥ 20% (Flag)"],
                y=["Fully Paid", "Charged Off"],
                text=[[f"{v:,}" for v in row] for row in cm_mat],
                texttemplate="%{text}",
                colorscale="Blues",
                showscale=False,
            )
        )
        fig_cm = apply_chart_style(fig_cm, 300)
        fig_cm.update_layout(margin=dict(l=90, r=20, t=24, b=45))
        st.plotly_chart(fig_cm, width="stretch")
        st.caption(
            f"Retained loans: {sel['loan_retention'] * 100:.2f}% · "
            f"Retained funded USD: {sel['funded_retention'] * 100:.2f}% · "
            f"Precision: {sel['precision'] * 100:.2f}% · Recall: {sel['recall'] * 100:.2f}%"
        )

    with col_d:
        st.subheader("Phase 2 Evaluation Figures (ROC, PR & Calibration)")
        fig_dir = Path(__file__).resolve().parents[2] / "docs/ml_results"
        disc_img = fig_dir / "discrimination.png"
        if disc_img.exists():
            st.image(str(disc_img), caption="Published Phase 2 ROC and Precision-Recall curves (docs/ml_results/discrimination.png)",
                     width="stretch")
        else:
            st.info("Published discrimination curve image not found in docs/ml_results/.")


def page_drift_error(engine: InferenceEngine, data: dict[str, Any]) -> None:
    st.title("Drift & Error Analysis")
    render_mode_banner(engine)

    if engine.is_historical:
        st.info(
            "In local Historical Research Mode, portfolio-level comparisons below show aggregate Phase 2 "
            "evaluation error counts alongside synthetic PSI demonstrations. Individual borrower-level "
            "records remain strictly excluded from the web interface."
        )

    # Use synthetic bundle for interactive PSI and group error demo (zero private data exposed).
    syn_engine = engine if not engine.is_historical else get_engine("synthetic")
    sb = syn_engine.synthetic_bundle
    assert sb is not None

    st.subheader("Population Stability Index (PSI) — Reference vs. Comparison")
    st.caption(
        "Demonstrated on the independently generated synthetic dataset (dev reference vs. shifted eval split). "
        "Zero-proportion bins use epsilon smoothing (1e-6); missing values receive a dedicated bucket. "
        "Retrospective or synthetic comparisons are not live production monitoring."
    )

    psi_rows = []
    for col in ("loan_amnt", "annual_inc", "dti", "fico_range_low", "revol_util"):
        r = calculate_numeric_psi(sb.reference_df[col], sb.eval_df[col], n_bins=10)
        psi_rows.append({"Feature": col, "Type": "Numeric", "PSI": r["psi"], "Status": r["band"]})
    for col in ("grade", "home_ownership", "purpose"):
        r = calculate_categorical_psi(sb.reference_df[col], sb.eval_df[col])
        psi_rows.append({"Feature": col, "Type": "Categorical", "PSI": r["psi"], "Status": r["band"]})
    score_psi = calculate_numeric_psi(sb.reference_scores, sb.eval_scores, n_bins=10)
    psi_rows.append({"Feature": "model_score", "Type": "Score", "PSI": score_psi["psi"], "Status": score_psi["band"]})

    psi_df = pd.DataFrame(psi_rows).sort_values("PSI", ascending=False)
    c1, c2 = st.columns([1.15, 1.0])
    with c1:
        fig_p = px.bar(
            psi_df, x="PSI", y="Feature", orientation="h", color="Status",
            color_discrete_map={
                "Stable (< 0.10)": TEAL,
                "Moderate shift (0.10–0.25)": AMBER,
                "Significant shift (>= 0.25)": CRIMSON,
            },
        )
        fig_p.add_vline(x=0.10, line_dash="dash", line_color=AMBER)
        fig_p.add_vline(x=0.25, line_dash="dash", line_color=CRIMSON)
        st.plotly_chart(apply_chart_style(fig_p, 350), width="stretch")
    with c2:
        st.dataframe(psi_df, width="stretch", hide_index=True)

    st.divider()
    st.subheader("Aggregate Error Analysis with Small-Group Suppression")
    st.caption("Groups with fewer than 250 observations or fewer than 20 events in either class are automatically suppressed.")
    group_col = st.selectbox("Group by", ["grade", "home_ownership", "verification_status", "purpose"], key="err_grp")
    err_df = group_error_summary(sb.eval_df, group_col, sb.eval_target, sb.eval_scores, threshold=sb.threshold)
    st.dataframe(err_df, width="stretch", hide_index=True)

    reported = err_df[err_df["status"] == "reported"]
    if not reported.empty:
        fig_e = go.Figure()
        fig_e.add_bar(x=reported[group_col], y=reported["fp_rate"], name="False Positive Rate", marker_color=AMBER)
        fig_e.add_bar(x=reported[group_col], y=reported["fn_rate"], name="False Negative Rate", marker_color=CRIMSON)
        fig_e.update_layout(barmode="group", yaxis_title="Rate")
        st.plotly_chart(apply_chart_style(fig_e, 310), width="stretch")

    st.divider()
    st.subheader("Historical Development vs. 2015 Evaluation Summary (Approved Aggregates)")
    summary = data["ml_summary"]
    dev_sel = summary["validation_selection"]["logistic"]
    eval_lr = summary["models"]["logistic"]["metrics"]
    comp = pd.DataFrame(
        [
            {"Window": "Oct–Dec 2014 (Validation)", "AP": round(dev_sel["ap"], 4), "Brier": round(dev_sel["brier"], 5),
             "Observed Rate": round(summary["cohorts"]["select"]["charged_off"] / summary["cohorts"]["select"]["n"], 4)},
            {"Window": "2015 (Retrospective Eval)", "AP": round(eval_lr["ap"], 4), "Brier": round(eval_lr["brier"], 5),
             "Observed Rate": round(eval_lr["prevalence"], 4)},
        ]
    )
    st.dataframe(comp, width="stretch", hide_index=True)
    st.markdown(
        '<div class="disclaimer-box"><strong>Important Safeguard:</strong> Retrospective comparisons and synthetic '
        'PSI metrics are diagnostic checks only. They do not represent live production monitoring, fairness certification, '
        'discrimination testing, or regulatory compliance claims.</div>',
        unsafe_allow_html=True,
    )


def page_ai_assistant(engine: InferenceEngine) -> None:
    st.title("AI Analytics Assistant")
    provider = get_default_provider()
    backend = os.getenv("AI_SQL_BACKEND", "aggregate_local").strip().lower()
    if backend not in ("aggregate_local", "postgres_readonly"):
        backend = "aggregate_local"

    st.markdown(
        f'<div class="mode-banner mode-syn">'
        f'<strong>Active Provider:</strong> {provider.provider_label} &nbsp;|&nbsp; '
        f'<strong>SQL Mode:</strong> {backend} (AST-validated, read-only, aggregate views only) &nbsp;|&nbsp; '
        f'<strong>Inference Mode:</strong> {"Historical Research (Local)" if engine.is_historical else "Public Synthetic Demo"}'
        f'</div>',
        unsafe_allow_html=True,
    )

    if "ai_history" not in st.session_state:
        st.session_state["ai_history"] = []
    if "ai_pending_q" not in st.session_state:
        st.session_state["ai_pending_q"] = ""

    col_q, col_s = st.columns([2.2, 1.0])
    with col_q:
        st.subheader("Ask a Portfolio Question")
        question_input = st.text_input(
            "Natural-language question",
            value=st.session_state["ai_pending_q"],
            max_chars=600,
            placeholder="e.g., Which loan grades have the highest historical charge-off rates?",
            key="ai_question_box",
        )
        btn_ask, btn_clear = st.columns([1, 1])
        ask_clicked = btn_ask.button("Ask Assistant", type="primary", width="stretch")
        if btn_clear.button("Reset Conversation", width="stretch"):
            st.session_state["ai_history"] = []
            st.session_state["ai_pending_q"] = ""
            st.rerun()

        st.caption("Suggested analytical questions:")
        sq_cols = st.columns(2)
        for idx, sq in enumerate(SUGGESTED_QUESTIONS):
            if sq_cols[idx % 2].button(sq, key=f"sq_{idx}", width="stretch"):
                st.session_state["ai_pending_q"] = sq
                with st.spinner("Running AST validation and evidence lookup..."):
                    res = ask_question(sq, provider=provider, sql_backend=backend)
                st.session_state["ai_history"].insert(0, res.to_dict())
                st.rerun()

        if ask_clicked and question_input.strip():
            with st.spinner("Running AST validation and evidence lookup..."):
                res = ask_question(question_input.strip(), provider=provider, sql_backend=backend)
            st.session_state["ai_history"].insert(0, res.to_dict())
            st.session_state["ai_pending_q"] = ""

    with col_s:
        st.subheader("Executive Portfolio Summary")
        st.caption("Generate a verified, downloadable Markdown summary using approved aggregate outputs.")
        if st.button("Generate Summary", type="secondary", width="stretch"):
            with st.spinner("Compiling verified aggregate summary..."):
                st.session_state["ai_summary_doc"] = generate_portfolio_summary(
                    provider=provider, sql_backend=backend
                )
        summary_doc = st.session_state.get("ai_summary_doc")
        if summary_doc:
            st.download_button(
                label="Download Summary (.md)",
                data=summary_doc["markdown"],
                file_name="credit_risk_portfolio_summary.md",
                mime="text/markdown",
                width="stretch",
            )
            with st.expander("Preview Summary", expanded=True):
                st.markdown(summary_doc["markdown"])
                st.caption(
                    f"Provider: {summary_doc['provider_label']} · "
                    f"Grounding verified: {summary_doc['grounding_verified']}"
                )

    st.divider()
    st.subheader("Conversation History")
    if not st.session_state["ai_history"]:
        st.info("Select a suggested question or type your own above to run a verified aggregate query.")
    for idx, item in enumerate(st.session_state["ai_history"]):
        status = item.get("status", "ok")
        badge = {"ok": "✅ Verified", "blocked": "🛡️ Blocked", "unsupported": "ℹ️ Unavailable", "clarification_needed": "❓ Clarify"}.get(status, status)
        with st.container(border=True):
            st.markdown(f"**Q:** {item['question']}  \n**Status:** {badge} · **Provider:** {item['provider_label']} · **Mode:** `{item['execution_mode']}`")
            if item.get("used_fallback") and item.get("fallback_reason"):
                st.warning(item["fallback_reason"])
            st.write(item["answer"])
            if item.get("sql_query"):
                with st.expander("Generated & AST-Validated SQL"):
                    st.code(item["sql_query"], language="sql")
            records = item.get("table_records") or []
            if records:
                rdf = pd.DataFrame(records)
                st.dataframe(rdf, width="stretch", hide_index=True)
                cspec = item.get("chart_spec")
                if cspec and cspec.get("x") in rdf.columns and cspec.get("y") in rdf.columns:
                    if cspec["type"] == "line":
                        fig = px.line(
                            rdf.dropna(subset=[cspec["y"]]),
                            x=cspec["x"], y=cspec["y"], color=cspec.get("color"),
                            markers=True, title=cspec.get("title", ""),
                            color_discrete_sequence=[PRIMARY, CRIMSON],
                        )
                    else:
                        fig = px.bar(
                            rdf, x=cspec["x"], y=cspec["y"], title=cspec.get("title", ""),
                            color_discrete_sequence=[PRIMARY],
                        )
                    st.plotly_chart(apply_chart_style(fig, 300), width="stretch", key=f"ai_chart_{idx}")
            if item.get("data_sources"):
                st.caption(f"Sources: {', '.join(item['data_sources'])}")
            if item.get("definitions"):
                st.caption(f"Definitions: {item['definitions']}")
            if item.get("suppressed_rows", 0) > 0:
                st.caption(f"Small-group safeguard: {item['suppressed_rows']} row(s) suppressed (< 250 loans).")
            st.caption(f"Limitations: {item['limitations']}")


# ---------------------------------------------------------------------------
# Sidebar & routing
# ---------------------------------------------------------------------------
def main() -> None:
    st.sidebar.title("Credit Risk Analytics")
    st.sidebar.caption("Advanced Edition · Phase 3")

    default_env = os.getenv("CREDIT_RISK_MODE", "auto").strip().lower()
    hist_ok = historical_available()
    mode_options = ["synthetic", "historical"] if hist_ok and default_env != "synthetic" else ["synthetic"]
    default_idx = 1 if (default_env == "historical" and hist_ok) else 0

    selected_mode = st.sidebar.radio(
        "Inference Mode",
        options=mode_options,
        index=default_idx,
        format_func=lambda m: "Public Synthetic Demo" if m == "synthetic" else "Historical Research (Local)",
    )

    page = st.sidebar.radio(
        "Navigation",
        options=[
            "Portfolio Overview",
            "Credit Risk Estimator",
            "Interactive What-If Simulator",
            "Model Performance Dashboard",
            "Drift & Error Analysis",
            "AI Analytics Assistant",
        ],
    )

    st.sidebar.divider()
    st.sidebar.caption(
        "No private dataset, PostgreSQL connection, or historical model artifact is required for "
        "Public Synthetic Demo mode."
    )

    try:
        engine = get_engine(selected_mode)
    except Exception as exc:
        st.error(f"Could not initialize inference engine ({selected_mode}): {exc}")
        return

    data = get_portfolio_data()

    if page == "Portfolio Overview":
        page_portfolio_overview(data)
    elif page == "Credit Risk Estimator":
        page_risk_estimator(engine)
    elif page == "Interactive What-If Simulator":
        page_what_if(engine)
    elif page == "Model Performance Dashboard":
        page_model_performance(data)
    elif page == "Drift & Error Analysis":
        page_drift_error(engine, data)
    elif page == "AI Analytics Assistant":
        page_ai_assistant(engine)


if __name__ == "__main__":
    main()
