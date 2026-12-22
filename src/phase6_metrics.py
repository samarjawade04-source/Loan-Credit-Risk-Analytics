"""Aggregate policy metrics, selection, and uncertainty for Q19 and Q20."""

from decimal import ROUND_HALF_UP, Decimal
from math import hypot

from scipy.stats import binomtest


KEYS = ("term_months", "evaluation_window", "policy", "decision")
COUNTS = ("loans", "charged_off", "negative_proxy_count")
MONEY = ("funded_usd", "charged_off_funded_usd", "fully_paid_funded_usd", "gross_loss_proxy_usd",
         "net_loss_proxy_usd", "capped_loss_proxy_usd")
METRICS = ("loans", "funded_usd", "charged_off", *MONEY[1:], "negative_proxy_count")
ZERO = {key: 0 if key in COUNTS else Decimal("0.00") for key in METRICS}


def decimal_ratio(numerator, denominator):
    return Decimal(numerator) / Decimal(denominator) if denominator else None


def percent(ratio):
    return (Decimal(str(ratio)) * 100).quantize(Decimal("0.0001"), ROUND_HALF_UP) if ratio is not None else None


def interval(events, n):
    if not n:
        return None, None
    return tuple(binomtest(events, n).proportion_ci(.95, method="wilson"))


def read_grain(rows):
    result = {}
    for row in rows:
        key = tuple(int(row[k]) if k == "term_months" else row[k] for k in KEYS)
        if key in result:
            raise ValueError(f"Duplicate aggregate key {key}")
        values = {}
        for metric in METRICS:
            if metric in COUNTS:
                values[metric] = int(row[metric])
                continue
            value = Decimal(row[metric])
            cents = value.quantize(Decimal("0.01"))
            if value != cents:
                raise ValueError(f"Sub-cent financial value in {metric}")
            values[metric] = cents
        result[key] = values
    return result


def validate_grain(grain, design, split, policies):
    windows = ("full", "september") if split == "holdout" else ("full",)
    expected = {(c["term"], window, r["policy"], decision)
                for c in design["cohorts"] for window in windows for r in policies
                for decision in ("retained", "excluded")}
    if set(grain) != expected:
        raise ValueError("Missing or additional policy, term, window, or decision rows")
    for cohort in design["cohorts"]:
        term = cohort["term"]
        for window in windows:
            base = grain[term, window, "retain_all", "retained"]
            size_key = "dev_issued" if split == "dev" else (
                "holdout_resolved" if window == "full" else "sept_resolved"
            )
            if base["loans"] != cohort[size_key] or grain[term, window, "retain_all", "excluded"] != ZERO:
                raise ValueError("Baseline population does not match the approved eligible count")
            for rule in policies:
                slices = [grain[term, window, rule["policy"], d] for d in ("retained", "excluded")]
                if any(sum(s[k] for s in slices) != base[k] for k in METRICS):
                    raise ValueError("Retained and excluded rows do not reconcile to baseline")
                for row in slices:
                    if not 0 <= row["negative_proxy_count"] <= row["charged_off"] <= row["loans"]:
                        raise ValueError("Inconsistent loan, charge-off or negative proxy counts")
                    if row["charged_off_funded_usd"] + row["fully_paid_funded_usd"] != row["funded_usd"]:
                        raise ValueError("Funded amounts do not partition by outcome")
                    if row["capped_loss_proxy_usd"] < row["net_loss_proxy_usd"]:
                        raise ValueError("Capped sensitivity is below the signed loss proxy")


def choose_policy(grain, design, floor=None):
    selection = design["selection"]
    loan_floor = Decimal(selection["minimum_loan_retention_percent"] if floor is None else floor) / 100
    usd_floor = Decimal(selection["minimum_funded_retention_percent"] if floor is None else floor) / 100
    scores = []
    for rule in design["policies"]:
        policy = rule["policy"]
        retention, dollars, gains = [], [], []
        for cohort in design["cohorts"]:
            term = cohort["term"]
            base = grain[term, "full", "retain_all", "retained"]
            row = grain[term, "full", policy, "retained"]
            retention.append(decimal_ratio(row["loans"], base["loans"]))
            dollars.append(decimal_ratio(row["funded_usd"], base["funded_usd"]))
            if row["funded_usd"]:
                gains.append(decimal_ratio(base["net_loss_proxy_usd"], base["funded_usd"])
                             - decimal_ratio(row["net_loss_proxy_usd"], row["funded_usd"]))
        complexity = int(rule["max_grade"] is not None) + int(rule["dti_below"] is not None)
        if min(retention) >= loan_floor and min(dollars) >= usd_floor and len(gains) == len(retention) and min(gains) > 0:
            scores.append((-min(gains), complexity, -min(dollars), policy))
    return min(scores)[-1] if scores else "retain_all"


def summarize(grain, split, design):
    result = []
    cohorts = {c["term"]: c for c in design["cohorts"]}
    for (term, window, policy, decision), retained in sorted(grain.items()):
        if decision != "retained":
            continue
        base = grain[term, window, "retain_all", "retained"]
        excluded = grain[term, window, policy, "excluded"]
        cohort = cohorts[term]
        issued = cohort["dev_issued"] if split == "dev" else (
            cohort["holdout_issued"] if window == "full" else cohort["sept_issued"]
        )
        lo, hi = interval(retained["charged_off"], retained["loans"])
        base_co = decimal_ratio(base["charged_off"], base["loans"])
        ret_co = decimal_ratio(retained["charged_off"], retained["loans"])
        base_lr = decimal_ratio(base["net_loss_proxy_usd"], base["funded_usd"])
        ret_lr = decimal_ratio(retained["net_loss_proxy_usd"], retained["funded_usd"])
        excluded_paid = excluded["loans"] - excluded["charged_off"]
        base_paid = base["loans"] - base["charged_off"]
        summary = {
            "split": split, "term_months": term, "evaluation_window": window, "policy": policy,
            "issued_before_eligibility": issued, "eligible_loans": base["loans"],
            "unresolved_or_legacy_excluded": issued - base["loans"],
            "baseline_funded_usd": base["funded_usd"], "baseline_fully_paid": base_paid,
            "baseline_charged_off": base["charged_off"], "baseline_chargeoff_pct": percent(base_co),
            "baseline_net_loss_proxy_usd": base["net_loss_proxy_usd"],
            "baseline_net_loss_rate_pct": percent(base_lr),
            "loan_retention_pct": percent(decimal_ratio(retained["loans"], base["loans"])),
            "funded_retention_pct": percent(decimal_ratio(retained["funded_usd"], base["funded_usd"])),
            "retained_chargeoff_pct": percent(ret_co), "retained_chargeoff_ci_low_pct": percent(lo),
            "retained_chargeoff_ci_high_pct": percent(hi),
            "retained_chargeoff_change_pp": percent(ret_co - base_co) if ret_co is not None else None,
            "retained_net_loss_rate_pct": percent(ret_lr),
            "retained_net_loss_rate_change_pp": percent(ret_lr - base_lr) if ret_lr is not None else None,
            "excluded_chargeoff_pct": percent(decimal_ratio(excluded["charged_off"], excluded["loans"])),
            "excluded_fully_paid": excluded_paid,
            "excluded_fully_paid_share_pct": percent(decimal_ratio(excluded_paid, base_paid)),
            "excluded_net_loss_share_pct": percent(decimal_ratio(excluded["net_loss_proxy_usd"],
                                                                 base["net_loss_proxy_usd"])),
        }
        summary.update({f"{decision}_{key}": value for decision, metrics in
                        (("retained", retained), ("excluded", excluded)) for key, value in metrics.items()})
        result.append(summary)
    return result


def stability(dev, holdout):
    result = []
    for k, retained in sorted(holdout.items()):
        term, window, policy, decision = k
        if decision != "retained":
            continue
        previous = dev[term, "full", policy, "retained"]
        current_base = holdout[term, window, "retain_all", "retained"]
        previous_base = dev[term, "full", "retain_all", "retained"]
        measures = {
            "chargeoff_share": (decimal_ratio(previous["charged_off"], previous["loans"]),
                                decimal_ratio(retained["charged_off"], retained["loans"])),
            "signed_loss_rate": (decimal_ratio(previous["net_loss_proxy_usd"], previous["funded_usd"]),
                                 decimal_ratio(retained["net_loss_proxy_usd"], retained["funded_usd"])),
            "loan_retention": (decimal_ratio(previous["loans"], previous_base["loans"]),
                               decimal_ratio(retained["loans"], current_base["loans"])),
            "funded_retention": (decimal_ratio(previous["funded_usd"], previous_base["funded_usd"]),
                                 decimal_ratio(retained["funded_usd"], current_base["funded_usd"])),
        }
        for measure, (dev_rate, holdout_rate) in measures.items():
            gap = holdout_rate - dev_rate if dev_rate is not None and holdout_rate is not None else None
            low = high = None
            if measure == "chargeoff_share" and gap is not None:
                d0, d1 = interval(previous["charged_off"], previous["loans"])
                h0, h1 = interval(retained["charged_off"], retained["loans"])
                low = float(gap) - hypot(float(holdout_rate) - h0, d1 - float(dev_rate))
                high = float(gap) + hypot(h1 - float(holdout_rate), float(dev_rate) - d0)
            result.append({
                "term_months": term, "holdout_window": window, "policy": policy, "metric": measure,
                "dev_retained_loans": previous["loans"], "holdout_retained_loans": retained["loans"],
                "dev_pct": percent(dev_rate), "holdout_pct": percent(holdout_rate), "holdout_minus_dev_pp": percent(gap),
                "relative_change_pct": percent(decimal_ratio(gap, dev_rate) if gap is not None else None),
                "newcombe_95_low_pp": percent(low), "newcombe_95_high_pp": percent(high),
            })
    return result
