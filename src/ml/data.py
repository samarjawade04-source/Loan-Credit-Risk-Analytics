"""Project the validated Parquet through the existing origination whitelist."""

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.dataset as ds

from clean_data import ORIGINATION_POLICY_WHITELIST, POST_ORIGINATION_LEAKAGE_BLACKLIST

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config/ml_phase2.json"
WINDOWS = ("train", "tune", "calibrate", "select", "evaluate")
LABELS = {"Fully Paid": 0, "Charged Off": 1}
META = ("loan_id", "issue_date", "loan_status_raw", "term_months", "cohort_split",
        "is_mature_cohort", "is_legacy_policy", "is_resolved", "is_charged_off",
        "funded_amnt", "income_band", "is_sept_buffer_eligible")


def features(config):
    names = [*config["numeric"], *config["categorical"]]
    forbidden = set(META) | POST_ORIGINATION_LEAKAGE_BLACKLIST
    if not names or len(names) != len(set(names)) or set(names) & forbidden:
        raise ValueError("Duplicate or prohibited model feature")
    if not set(names) <= ORIGINATION_POLICY_WHITELIST:
        raise ValueError("Model feature outside the approved origination whitelist")
    return names


def read_config():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    features(config)
    expected = ["2011-01-01", "2014-01-01", "2014-07-01", "2014-10-01", "2015-01-01", "2016-01-01"]
    if config["term"] != 36 or [config[k] for k in WINDOWS] != [
        expected[i:i + 2] for i in range(len(WINDOWS))
    ]:
        raise ValueError("Temporal protocol or term differs from approved design")
    return config


def model_frame(frame, config):
    names = features(config)
    if frame.columns.has_duplicates or set(frame.columns) != set(names) or frame.empty:
        raise ValueError("Input must contain exactly the approved predictor columns")
    result = {}
    for name in config["numeric"]:
        column = frame[name]
        if pd.api.types.is_bool_dtype(column) or (
            not pd.api.types.is_numeric_dtype(column) and column.notna().any()
        ):
            raise ValueError(f"Expected numeric or null for {name}")
        values = column.to_numpy(dtype=np.float64, na_value=np.nan, copy=True)
        if np.isinf(values).any():
            raise ValueError(f"Infinite numeric input for {name}")
        # Existing policy treats negative or out-of-range DTI as unusable.
        if name == "dti":
            values[(values < 0) | (values > 100)] = np.nan
        if name == "annual_inc":
            values[values <= 0] = np.nan
        result[name] = values
    for name in config["categorical"]:
        series = frame[name]
        if not all(isinstance(value, str) for value in series.dropna()):
            raise ValueError(f"Expected string or null for {name}")
        result[name] = series.to_numpy(dtype=object, na_value=np.nan)
    return pd.DataFrame(result, index=frame.index)


def eligible(frame, config, first, last, cohort):
    dates = pd.to_datetime(frame["issue_date"])
    mask = (dates.ge(first) & dates.lt(last) & frame["term_months"].eq(config["term"])
            & frame["is_mature_cohort"].eq(True) & frame["cohort_split"].eq(cohort)
            & frame["is_legacy_policy"].eq(False) & frame["is_resolved"].eq(True)
            & frame["loan_status_raw"].isin(LABELS))
    selected = frame.loc[mask].copy()
    target = selected["loan_status_raw"].map(LABELS).astype("int8")
    ids = selected["loan_id"]
    if selected.empty or ids.isna().any() or ids.duplicated().any():
        raise ValueError("Empty cohort or missing/duplicate loan identifiers")
    if not selected["is_charged_off"].eq(target.eq(1)).fillna(False).all():
        raise ValueError("Status and charge-off flag disagree")
    if not selected["is_sept_buffer_eligible"].eq(
        (dates.loc[mask].dt.month <= 9) if cohort == "holdout" else True
    ).fillna(False).all():
        raise ValueError("September eligibility disagrees with the frozen cohort")
    selected["target"] = target
    return selected.sort_values("loan_id", kind="stable").reset_index(drop=True)


def load_population(path, config, evaluation=False):
    # Training never materializes 2015 outcome columns.
    first = config["evaluate"][0] if evaluation else config["train"][0]
    last = config["evaluate"][1] if evaluation else config["select"][1]
    dataset = ds.dataset(path, format="parquet")
    names = features(config)
    for name in names:
        field = dataset.schema.field(name).type
        if name in config["numeric"]:
            valid = pa.types.is_integer(field) or pa.types.is_decimal(field) or pa.types.is_floating(field)
        else:
            valid = pa.types.is_string(field) or pa.types.is_large_string(field)
        if not valid:
            raise ValueError(f"Unexpected Parquet feature type for {name}: {field}")
    table = dataset.to_table(
        columns=[*META, *names],
        filter=(ds.field("term_months") == config["term"])
        & (ds.field("issue_date") >= date.fromisoformat(first))
        & (ds.field("issue_date") < date.fromisoformat(last)),
        use_threads=False,
    )
    # Float conversion is only for model inputs. Funded USD stays Decimal.
    for name in config["numeric"]:
        index = table.schema.get_field_index(name)
        table = table.set_column(index, name, table[name].cast(pa.float64()))
    frame = eligible(table.to_pandas(), config, first, last, "holdout" if evaluation else "dev")
    frame["issue_date"] = pd.to_datetime(frame["issue_date"])
    frame["funded_cents"] = [int(amount * 100) for amount in frame["funded_amnt"]]
    return frame.drop(columns=["funded_amnt"])


def windows(population, config, names):
    dates = pd.to_datetime(population["issue_date"])
    groups = {name: population.loc[dates.ge(config[name][0]) & dates.lt(config[name][1])]
              for name in names}
    if sum(map(len, groups.values())) != len(population) or any(
        group["target"].nunique() != 2 for group in groups.values()
    ):
        raise ValueError("Nonexclusive, incomplete or single-class temporal window")
    return groups


def inspect_warehouse(config, evaluation):
    """Use the published governance views and a read-only session."""
    from db_config import connect

    with connect() as connection:
        connection.read_only = True
        with connection.cursor() as cursor:
            cursor.execute("SHOW transaction_read_only")
            if cursor.fetchone()[0] != "on":
                raise ValueError("Read-only warehouse session required")
            cursor.execute("""
                SELECT column_name FROM information_schema.columns
                WHERE table_schema = 'analytics' AND table_name = 'vw_policy_origination_features'
            """)
            expected = ORIGINATION_POLICY_WHITELIST | {
                "loan_id", "issue_date", "cohort_split", "is_mature_cohort", "is_sept_buffer_eligible"
            }
            if {row[0] for row in cursor} != expected:
                raise ValueError("Live feature view differs from the approved whitelist")
            cursor.execute("""
                SELECT extract(year from f.issue_date)::int, count(*), count(DISTINCT f.loan_id),
                       count(*) FILTER (WHERE f.loan_status_raw = 'Charged Off')
                FROM analytics.vw_policy_origination_features v
                JOIN analytics.vw_mature_resolved_cohorts f ON f.loan_id = v.loan_id
                WHERE v.term_months = %s AND v.issue_date >= %s AND v.issue_date < %s
                  AND v.is_mature_cohort AND v.cohort_split = %s AND NOT f.is_legacy_policy
                  AND f.loan_status_raw IN ('Fully Paid', 'Charged Off')
                GROUP BY 1 ORDER BY 1
            """, (config["term"], "2011-01-01", "2016-01-01" if evaluation else "2015-01-01",
                  "holdout" if evaluation else "dev"))
            return [list(row) for row in cursor]


def reconcile_warehouse(population, config, evaluation):
    expected = [[int(year), len(group), group["loan_id"].nunique(), int(group["target"].sum())]
                for year, group in population.groupby(population["issue_date"].dt.year)]
    warehouse = inspect_warehouse(config, evaluation)
    if evaluation:
        # The query's holdout cohort filter leaves only 2015.
        expected = [row for row in expected if row[0] == 2015]
    if warehouse != expected:
        raise ValueError("Warehouse and Parquet eligible counts disagree")
    return warehouse
