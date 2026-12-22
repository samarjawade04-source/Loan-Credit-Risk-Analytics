"""Aggregate figures for the Phase 5 notebooks."""

from datetime import date
from decimal import Decimal

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from IPython.display import Image, display
from matplotlib.ticker import FuncFormatter, PercentFormatter

from phase5_analysis import GRADES, RESULTS, TERMS

INK, TEAL, LOSS, AMBER, GRAY, LIGHT = "#2C3E50", "#1F6F8B", "#B83B3B", "#A35A16", "#6C757D", "#D8E1E9"
TERM_COLORS = {36: TEAL, 60: LOSS}
TERM_MARKERS = {36: "o", 60: "s"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.labelcolor": INK,
                     "text.color": INK, "axes.edgecolor": LIGHT, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titleweight": "bold", "axes.titlepad": 11,
                     "xtick.color": INK, "ytick.color": INK, "grid.color": LIGHT, "grid.alpha": .75,
                     "axes.axisbelow": True, "legend.frameon": False})


def _figure(title, note, *, height=5.1, left=.11, right=.97, bottom=.19, columns=1):
    fig, axes = plt.subplots(1, columns, figsize=(11, height), facecolor="white")
    fig.subplots_adjust(left=left, right=right, top=.79, bottom=bottom, wspace=.32)
    fig.suptitle(title, x=.055, y=.945, ha="left", fontsize=20, fontweight="bold")
    fig.text(.055, .048, note, fontsize=9, va="bottom", color=GRAY)
    return fig, axes


def _show(fig, name):
    path = RESULTS / "charts" / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)
    display(Image(filename=str(path), width=1040))


def status_chart(rows):
    names = {"Does not meet the credit policy. Status:Charged Off": "Legacy policy · charged off",
             "Does not meet the credit policy. Status:Fully Paid": "Legacy policy · fully paid"}
    colors = {"Fully Paid": TEAL, "Charged Off": LOSS, "Current": AMBER, "Default": AMBER,
              "In Grace Period": AMBER, "Late (16-30 days)": AMBER, "Late (31-120 days)": AMBER}
    rows = sorted(rows, key=lambda row: -int(row["loans"]))
    fig, ax = _figure("Most loans were fully paid or current",
                      "All 2,260,668 issued loans at the inferred March / April 2019 snapshot. Source: Q01.",
                      left=.25, right=.91, height=5.9, bottom=.18)
    shares = [float(row["snapshot_loan_share_pct"]) for row in rows]
    ax.barh([names.get(row["loan_status_raw"], row["loan_status_raw"]) for row in rows], shares,
            color=[colors.get(row["loan_status_raw"], GRAY) for row in rows], height=.65)
    for index, (row, share) in enumerate(zip(rows, shares)):
        pct = format(share, ".4f" if share < .01 else ".2f")
        ax.text(share + .7, index, f"{pct}%  ·  {int(row['loans']):,}", va="center", fontsize=9)
    ax.invert_yaxis()
    ax.set(xlim=(0, 63), xlabel="Share of issued loans")
    ax.set_xticks(range(0, 61, 10))
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.grid(axis="x")
    _show(fig, "01_portfolio_status")


def distribution_chart(histograms):
    fig, axes = _figure("Loan size, reported income and DTI distributions",
                        "Each panel uses all nonmissing values as its denominator. Display ranges are shown on the axes.\n"
                        "Values outside those ranges remain in the analysis.",
                        columns=3, left=.075, bottom=.25, height=5.3)
    panels = (("funded_amnt", "Funded principal", "USD", [0, 10_000, 20_000, 30_000, 40_000]),
              ("annual_inc", "Reported annual income", "USD", [0, 50_000, 100_000, 150_000, 200_000, 250_000]),
              ("dti", "Debt-to-income ratio", "DTI", [0, 15, 30, 45, 60]))
    for ax, (field, title, unit, ticks) in zip(axes, panels):
        counts, edges, observed = histograms[field]
        ax.bar(edges[:-1], counts / observed, width=np.diff(edges), align="edge", color=TEAL, edgecolor="white",
               linewidth=.4)
        ax.set(title=title, xlim=(edges[0], edges[-1]), ylim=(0, None), xlabel=unit)
        ax.set_xticks(ticks)
        formatter = (lambda x, _: "$" + f"{x / 1000:,.0f}K" if x else "$0") if unit == "USD" else (
            lambda x, _: f"{x:.0f}%")
        ax.xaxis.set_major_formatter(FuncFormatter(formatter))
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.text(.0, -.23, f"{observed:,} observed  ·  {observed - int(sum(counts)):,} outside view",
                transform=ax.transAxes, fontsize=8, color=GRAY)
        ax.grid(axis="y")
    axes[0].set_ylabel("Share of observed loans")
    _show(fig, "02_origination_distributions")


def origination_chart(rows):
    dates = [date.fromisoformat(row["issue_date"]) for row in rows]
    funded = [float(row["funded_usd"]) / 1e9 for row in rows]
    rolling = [float(row["rolling_3m_avg_funded_usd"]) / 1e9 for row in rows]
    fig, ax = _figure("Monthly originations grew sharply after 2012",
                      "June 2007–December 2018. The rolling average uses up to three observed months. Source: Q11.")
    ax.plot(dates, funded, color=TEAL, linewidth=1.25, label="Monthly funded principal")
    ax.plot(dates, rolling, color=INK, linewidth=1.65, linestyle="--", label="3-month rolling average")
    ax.set(xlabel="Issue year", ylabel="Funded principal (USD)", ylim=(0, None))
    ax.xaxis.set_major_locator(mdates.YearLocator(2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: "$" + f"{x:.1f}B" if x else "$0"))
    ax.legend(loc="upper left")
    ax.grid(axis="y")
    _show(fig, "03_monthly_originations")


def loss_chart(pareto, scenarios):
    capped_delta = Decimal(scenarios[2]["delta_vs_baseline_usd"])
    fig, (ax, right) = _figure("Loss concentration and recovery sensitivity",
                              "Standard Charged Off only (268,559 loans). Loss amounts are estimated principal proxies.\n"
                              f"The capped interpretive check is ${capped_delta:,.2f} above the signed baseline. Sources: Q14–Q15.",
                              columns=2, height=5.45, left=.09, right=.91, bottom=.21)
    ax.bar([row["grade"] for row in pareto], [float(row["net_loss_proxy_usd"]) / 1e6 for row in pareto],
           color=LOSS, width=.68)
    top = sum(float(row["loss_share_pct"]) for row in pareto[:3])
    ax.set(title=f"Top 3 grades account for {top:.1f}% of proxy loss",
           xlabel="Credit grade, ordered by loss", ylabel="Signed net loss proxy (USD)", ylim=(0, 900))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: "$" + f"{x:,.0f}M" if x else "$0"))
    ax.grid(axis="y")
    labels = ["Signed baseline", "No recovery credit", "Capped at zero"]
    amounts = [float(row["aggregate_loss_proxy_usd"]) / 1e9 for row in scenarios]
    y = np.arange(3)
    right.barh(y, amounts, color=[LOSS, INK, GRAY], height=.55)
    right.set(xlim=(0, 3.65), yticks=[], title="Portfolio loss proxy by scenario", xlabel="Estimated loss proxy (USD)")
    for i, (label, amount) in enumerate(zip(labels, amounts)):
        right.text(.12, i, label, color="white", va="center", fontsize=9, fontweight="bold")
        right.text(amount + .065, i, "$" + f"{amount:.2f}B", va="center", fontsize=9)
    right.invert_yaxis()
    right.xaxis.set_major_formatter(FuncFormatter(lambda x, _: "$" + f"{x:g}B" if x else "$0"))
    right.grid(axis="x")
    _show(fig, "04_loss_and_recovery")


def _rate_marks(ax, rows, positions, term):
    rates = np.array([row["rate"] for row in rows])
    lower, upper = (np.array([row[key] for row in rows]) for key in ("ci_low", "ci_high"))
    ax.errorbar(positions, rates, yerr=[rates - lower, upper - rates],
                color=TERM_COLORS[term], marker=TERM_MARKERS[term], capsize=3, linestyle="none",
                label=f"{term} months", markersize=5)
    for row, position in zip(rows, positions):
        if not row["eligible_for_segment_comparison"]:
            ax.scatter(position, row["rate"], marker=TERM_MARKERS[term], facecolor="white",
                       edgecolor=TERM_COLORS[term], s=30, zorder=4)


def vintage_chart(rates, structural):
    fig, (ax, right) = _figure("Comparable vintages and unresolved recent loans",
                              "Left: resolved, non-legacy development loans with 95% Wilson intervals. "
                              "Right: unresolved share of later excluded vintages.\nBoth panels use issue year. "
                              "The outcome panel uses development cohorts only. Source: Parquet and Q13.",
                              columns=2, bottom=.22, height=5.5)
    for term in TERMS:
        rows = [row for row in rates if row["view"] == "vintage" and row["term_months"] == term]
        _rate_marks(ax, rows, [row["segment"] for row in rows], term)
        latest = [row for row in structural if int(row["term_months"]) == term]
        right.plot([int(row["issue_year"]) for row in latest], [float(row["unresolved_pct"]) / 100 for row in latest],
                   color=TERM_COLORS[term], marker=TERM_MARKERS[term], linestyle="-" if term == 36 else "--",
                   label=f"{term} months", markersize=5)
    ax.set(title="Development charge-off share", xlabel="Issue year", ylabel="Share of eligible loans",
           xticks=[2011, 2012, 2013, 2014], ylim=(0, .38))
    right.set(title="Unresolved share of later excluded vintages", xlabel="Issue year",
              ylabel="Unresolved share of issued loans", ylim=(0, 1), xticks=[2014, 2015, 2016, 2017, 2018])
    for subplot in (ax, right):
        subplot.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        subplot.legend(loc="upper left")
        subplot.grid(axis="y")
    _show(fig, "05_vintage_comparability")


def grade_chart(rates):
    fig, ax = _figure("Charge-off share rises across credit grades",
                      "Mature, resolved, non-legacy development loans within each term. Bars show pointwise 95% Wilson intervals.\n"
                      "The hollow marker identifies a descriptive grade with fewer than 250 loans.",
                      height=5.35)
    for term, offset in ((36, -.12), (60, .12)):
        rows = [row for row in rates if row["view"] == "grade" and row["term_months"] == term]
        _rate_marks(ax, rows, np.arange(len(GRADES)) + offset, term)
    ax.set(xlabel="Credit grade", ylabel="Charge-off share", xticks=range(len(GRADES)),
           xticklabels=GRADES, ylim=(0, None))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.legend(loc="upper left")
    ax.grid(axis="y")
    _show(fig, "06_grade_chargeoff_intervals")


def association_chart(tests):
    labels = {"grade": "Credit grade", "dti_band": "DTI band", "income_band": "Income band",
              "purpose": "Loan purpose", "addr_state": "State", "emp_length_clean": "Employment length",
              "lti_band": "LTI band", "funded_amnt": "Funded principal", "annual_inc": "Reported income",
              "int_rate": "Contractual rate", "dti": "DTI", "fico_range_low": "FICO range low",
              "loan_to_income_ratio": "Loan-to-income ratio"}
    fig, axes = _figure("Association strength varies by feature and term",
                        "Loan-level development comparisons. Larger absolute effects indicate stronger marginal separation.\n"
                        "The panels use different effect measures. Estimates are unadjusted for other loan attributes.",
                        columns=2, left=.19, right=.97, bottom=.20, height=5.8)
    fig.subplots_adjust(wspace=.74)
    for ax, family, title in zip(axes, ("categorical", "numeric"), ("Categorical · Cramér’s V", "Numeric · rank-biserial")):
        rows = [row for row in tests if row["family"] == family and row["effect"] is not None]
        order = sorted({row["field"] for row in rows}, key=lambda field: -max(abs(row["effect"]) for row in rows
                                                                              if row["field"] == field))
        for term, offset in ((36, -.12), (60, .12)):
            selected = [row for row in rows if row["term_months"] == term]
            ax.scatter([row["effect"] for row in selected], [order.index(row["field"]) + offset for row in selected],
                       marker=TERM_MARKERS[term], color=TERM_COLORS[term], label=f"{term} months", zorder=3)
        ax.axvline(0, color=GRAY, linewidth=.9)
        ax.set(title=title, yticks=range(len(order)), yticklabels=[labels[field] for field in order],
               xlabel="Effect size" if family == "categorical" else "Effect size · positive is higher in Charged Off")
        ax.invert_yaxis()
        ax.grid(axis="x")
    axes[0].set_xlim(left=0)
    axes[0].legend(loc="lower right")
    _show(fig, "07_association_effect_sizes")


def segment_chart(rows):
    labels = {"< 10%": "<10%", "10%–19.9%": "10–19.9%", "20%–29.9%": "20–29.9%", "30%–39.9%": "30–39.9%"}
    fig, axes = _figure("Signed loss proxy by credit grade and DTI",
                        "Signed net principal loss proxy / funded USD in each development cell. Source: Q18.\n"
                        "An asterisk identifies cells below 250 loans. Those cells are descriptive and have no rank.",
                        columns=2, height=6.35, left=.09, right=.88, bottom=.23)
    max_rate = max(float(row["net_loss_rate_pct"]) for row in rows)
    min_rate = min(0, min(float(row["net_loss_rate_pct"]) for row in rows))
    for ax, term in zip(axes, TERMS):
        matrix = {(row["grade"], row["dti_band"]): row for row in rows if int(row["term_months"]) == term}
        data = np.full((len(GRADES), len(labels)), np.nan)
        for i, grade in enumerate(GRADES):
            for j, band in enumerate(labels):
                if (grade, band) in matrix:
                    row = matrix[grade, band]
                    data[i, j] = float(row["net_loss_rate_pct"])
                    text = f"{data[i, j]:.1f}%" + ("*" if row["low_sample_flag"] == "True" else "")
                    ax.text(j, i, text, color="white" if data[i, j] > max_rate * .56 else INK,
                            ha="center", va="center", fontsize=9)
        heat = ax.imshow(data, cmap="Blues", vmin=min_rate, vmax=max_rate, aspect="auto")
        ax.set(title=f"{term}-month development", xlabel="DTI band", xticks=range(len(labels)),
               xticklabels=list(labels.values()), yticks=range(len(GRADES)), yticklabels=GRADES)
    axes[0].set_ylabel("Credit grade")
    cax = fig.add_axes([.91, .25, .015, .52])
    fig.colorbar(heat, cax=cax, format=PercentFormatter(100, decimals=0))
    _show(fig, "08_combined_risk_segments")
