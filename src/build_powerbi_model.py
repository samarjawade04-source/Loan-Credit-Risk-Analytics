"""Generate the self-contained, aggregate-only Power BI import semantic model."""

from __future__ import annotations

import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

from powerbi_data import PBI, collect


MODEL = PBI / "CreditRisk.SemanticModel"
USD = '"$"#,0.00;-"$"#,0.00;"$"0.00'
USD_B = '"$"0.00"B";-"$"0.00"B";"$"0.00"B"'
USD_M = '"$"0.00"M";-"$"0.00"M";"$"0.00"M"'
PCT = "0.00%;-0.00%;0.00%"
NUMBER = "#,0"

SCENARIOS = {
    "retain_all": "Retain all", "grade_C": "Grades A–C", "grade_D": "Grades A–D",
    "grade_E": "Grades A–E", "grade_F": "Grades A–F", "dti_20": "DTI <20%",
    "dti_30": "DTI <30%", "grade_E_dti_30": "Grades A–E + DTI <30%",
    "grade_F_dti_30": "Grades A–F + DTI <30%",
}
WINDOWS = {"full": "Full year", "september": "Through September"}
DTI = {
    "< 10%": 1, "10%–19.9%": 2, "20%–29.9%": 3, "30%–39.9%": 4,
    "40%–99.9%": 5, ">= 100% / Anomaly (incl. 999)": 6, "Negative / Missing": 7,
}
INCOME = {
    "< $30k": 1, "$30k–$49.9k": 2, "$50k–$74.9k": 3, "$75k–$99.9k": 4,
    "$100k–$149.9k": 5, "$150k+": 6, "Zero / Missing": 7,
}


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def m_literal(value):
    if isinstance(value, str):
        return '"' + value.replace('"', '""') + '"'
    if isinstance(value, (int, Decimal)):
        return str(value)
    if isinstance(value, date):
        return f"#date({value.year}, {value.month}, {value.day})"
    raise TypeError(type(value))


def table(name, rows, visible=(), sort=None):
    fields = tuple(rows[0])
    sort = sort or {}
    columns, transforms = [], []
    for field in fields:
        value = rows[0][field]
        if isinstance(value, date):
            dtype, mtype = "dateTime", "type date"
        elif isinstance(value, str):
            dtype, mtype = "string", "type text"
        elif isinstance(value, Decimal):
            dtype, mtype = "decimal", "Currency.Type"
        else:
            dtype, mtype = "int64", "Int64.Type"
        column = {"name": field, "dataType": dtype, "sourceColumn": field, "summarizeBy": "none",
                  "isHidden": field not in visible}
        if field in sort:
            column["sortByColumn"] = sort[field]
        if dtype == "dateTime":
            column["formatString"] = "MMM yyyy"
        columns.append(column)
        transforms.append("{" + m_literal(field) + ", " + mtype + "}")
    names = "{" + ", ".join(map(m_literal, fields)) + "}"
    data = ["        {" + ", ".join(m_literal(row[f]) for f in fields) + "}" for row in rows]
    expression = ["let", f"    Snapshot = #table({names}, {{", ",\n".join(data), "    }),",
                  '    Typed = Table.TransformColumnTypes(Snapshot, {' + ", ".join(transforms) + '}, "en-US")',
                  "in", "    Typed"]
    return {"name": name, "columns": columns,
            "partitions": [{"name": name, "mode": "import", "source": {"type": "m", "expression": expression}}]}


def model_measures(policy_label):
    measures = []

    def add(name, formula, fmt=None, folder="Portfolio", description=None):
        record = {"name": name, "expression": formula, "displayFolder": folder}
        if fmt:
            record["formatString"] = fmt
        if description:
            record["description"] = description
        measures.append(record)

    for name, column, fmt, description in (
        ("Issued loans", "Loans", NUMBER, "KPI-01. Sum of disjoint monthly warehouse loan counts."),
        ("Requested principal", "Requested USD", USD, "KPI-02. Requested principal, USD."),
        ("Funded principal", "Funded USD", USD, "KPI-03. Funded principal, USD."),
        ("Outstanding principal", "Outstanding USD", USD, "KPI-04. Balance at the inferred March / April 2019 snapshot."),
        ("Snapshot charge offs", "Charge offs", NUMBER, "Standard Charged Off status only."),
        ("Snapshot defaults", "Defaults", NUMBER, "Default status kept distinct from Charged Off."),
        ("Snapshot signed net loss", "Signed net loss USD", USD, "KPI-08. Signed estimated net principal loss proxy."),
    ):
        add(name, f"SUM('Portfolio'[{column}])", fmt, description=description)
    add("Snapshot CO share", "DIVIDE([Snapshot charge offs], [Issued loans])", PCT,
        description="KPI-05a. Standard charged-off loans over all issued loans in scope.")
    add("Default status rate", "DIVIDE([Snapshot defaults], [Issued loans])", "0.000000%",
        description="KPI-06. Transitional Default status over all issued loans in scope.")
    add("Weighted contractual rate", "DIVIDE(SUM('Portfolio'[Weighted rate numerator]), [Funded principal] * 100)", PCT,
        description="KPI-11. Contractual rate weighted by funded principal. Origination pricing.")
    for name, base in (("Funded principal B", "Funded principal"), ("Outstanding principal B", "Outstanding principal"),
                       ("Snapshot signed net loss B", "Snapshot signed net loss")):
        add(name, f"DIVIDE([{base}], 1000000000)", USD_B)
    add("Status loans", "SUM('Status'[Loans])", NUMBER)
    add("Status outstanding", "SUM('Status'[Outstanding USD])", USD)

    for prefix, fact in (("Development", "Dev Risk"), ("Income", "Dev Income"), ("Purpose", "Dev Purpose"),
                         ("Geography", "Dev Region"), ("Vintage", "Dev Vintage")):
        add(f"{prefix} loans", f"SUM('{fact}'[Loans])", NUMBER, "Development")
        add(f"{prefix} charge offs", f"SUM('{fact}'[Charge offs])", NUMBER, "Development")
        add(f"{prefix} CO rate", f"IF(HASONEVALUE('Term'[Term]), DIVIDE([{prefix} charge offs], [{prefix} loans]))",
            PCT, "Development", "KPI-05b. Standard charge-offs over eligible mature resolved development loans, within term.")
    for prefix, fact in (("Development", "Dev Risk"), ("Vintage", "Dev Vintage")):
        add(f"{prefix} funded", f"SUM('{fact}'[Funded USD])", USD, "Development")
        add(f"{prefix} net loss", f"SUM('{fact}'[Signed net loss USD])", USD, "Development")
        add(f"{prefix} net loss rate", f"IF(HASONEVALUE('Term'[Term]), DIVIDE([{prefix} net loss], [{prefix} funded]))",
            PCT, "Development", "KPI-09. Signed estimated net loss divided by funded principal in the same eligible term.")

    add("Development cell indicator", 'IF(HASONEVALUE(\'Term\'[Term]) && HASONEVALUE(\'Grade\'[Grade]) && '
        'HASONEVALUE(\'DTI\'[DTI]), IF([Development loans] < 250, "Descriptive", "250+ loans"))', folder="Development")
    for name, col in (("Gross loss proxy", "Gross loss USD"), ("Signed grade loss proxy", "Signed net loss USD"),
                      ("Gross recovery", "Recovery USD"), ("Net recovery", "Net recovery USD"),
                      ("Collection fees", "Fee USD"), ("Grade funded principal", "Funded USD")):
        add(name, f"SUM('Loss'[{col}])", USD, "Loss and recovery")
    add("Gross recovery rate", "DIVIDE([Gross recovery], [Gross loss proxy])", PCT, "Loss and recovery",
        "KPI-10. Standard charge-offs only.")
    add("Net recovery rate", "DIVIDE([Net recovery], [Gross loss proxy])", PCT, "Loss and recovery",
        "KPI-10. Gross recoveries less fees over the gross loss proxy.")
    add("Grade loss share", "DIVIDE([Signed grade loss proxy], CALCULATE([Signed grade loss proxy], REMOVEFILTERS('Grade')))",
        PCT, "Loss and recovery", "KPI-12. Grade signed loss proxy share of all grades in the selected term scope.")
    add("Grade funded share", "DIVIDE([Grade funded principal], CALCULATE([Grade funded principal], REMOVEFILTERS('Grade')))",
        PCT, "Loss and recovery")
    add("Grade cumulative loss share", """VAR GradeName = SELECTEDVALUE('Grade'[Grade])
VAR CurrentLoss = [Signed grade loss proxy]
VAR ByGrade = ADDCOLUMNS(ALL('Grade'[Grade]), "@Loss", [Signed grade loss proxy])
RETURN IF(NOT ISBLANK(GradeName), DIVIDE(SUMX(FILTER(ByGrade, [@Loss] > CurrentLoss ||
    ([@Loss] = CurrentLoss && 'Grade'[Grade] <= GradeName)), [@Loss]), SUMX(ByGrade, [@Loss])))""",
        PCT, "Loss and recovery")

    for mode, fact, dim, selector, fallback in (
        ("Dev", "Dev Policy", "Scenario", "Scenario", policy_label),
        ("Locked", "Holdout", "Window", "Window", WINDOWS["full"]),
    ):
        folder = "Development scenario" if mode == "Dev" else "Locked holdout"
        add(f"{mode} selection", f'SELECTEDVALUE(\'{dim}\'[{selector}], "{fallback}")', folder=folder,
            description="Uses the frozen rule or full holdout as the display default when the selector is unfiltered.")
        names = {"Eligible loans": NUMBER, "Eligible funded USD": USD, "Baseline CO": NUMBER,
                 "Retained loans": NUMBER, "Retained funded USD": USD, "Retained CO": NUMBER,
                 "Excluded loans": NUMBER, "Excluded funded USD": USD, "Excluded CO": NUMBER,
                 "Excluded signed loss USD": USD, "Excluded fully paid": NUMBER, "Excluded fully paid USD": USD,
                 "Retained signed loss USD": USD}
        for field, fmt in names.items():
            add(f"{mode} {field}", f"""VAR Choice = [{mode} selection]
RETURN CALCULATE(SUM('{fact}'[{field}]), '{dim}'[{selector}] = Choice)""", fmt, folder)
        add(f"{mode} loan retention", f"DIVIDE([{mode} Retained loans], [{mode} Eligible loans])", PCT, folder,
            "KPI-13. Historical loan retention among mature eligible issued loans.")
        add(f"{mode} funded retention", f"DIVIDE([{mode} Retained funded USD], [{mode} Eligible funded USD])", PCT, folder)
        add(f"{mode} baseline CO rate", f"IF(HASONEVALUE('Term'[Term]), DIVIDE([{mode} Baseline CO], [{mode} Eligible loans]))", PCT, folder)
        add(f"{mode} retained CO rate", f"IF(HASONEVALUE('Term'[Term]), DIVIDE([{mode} Retained CO], [{mode} Retained loans]))", PCT, folder)
        add(f"{mode} retained loss rate", f"IF(HASONEVALUE('Term'[Term]), DIVIDE([{mode} Retained signed loss USD], [{mode} Retained funded USD]))",
            PCT, folder)
        add(f"{mode} excluded proxy M", f"DIVIDE([{mode} Excluded signed loss USD], 1000000)", USD_M, folder,
            "KPI-14. Historical signed loss proxy associated with excluded loans, USD millions.")
        add(f"{mode} excluded paid funding M", f"DIVIDE([{mode} Excluded fully paid USD], 1000000)", USD_M, folder,
            "KPI-15. Historical funded principal for excluded Fully Paid loans, USD millions.")
        add(f"{mode} retained funding M", f"DIVIDE([{mode} Retained funded USD], 1000000)", USD_M, folder)
    for base in ("Funded principal", "Outstanding principal", "Snapshot signed net loss"):
        usd, usd_m, usd_b = (fmt.replace('"', '""') for fmt in (USD, USD_M, USD_B))
        add(f"{base} B display", f'''VAR Amount = [{base}]
RETURN SWITCH(TRUE(), ISBLANK(Amount), "—",
    ABS(Amount) >= 1000000000, FORMAT(Amount / 1000000000, "{usd_b}", "en-US"),
    ABS(Amount) >= 1000000, FORMAT(Amount / 1000000, "{usd_m}", "en-US"),
    FORMAT(Amount, "{usd}", "en-US"))''',
            folder="US-English display", description=f"US-English USD display of [{base}] scaled to its magnitude.")
    display_values = {
        "Issued loans": NUMBER, "Snapshot CO share": PCT, "Default status rate": "0.000000%",
        "Dev Retained loans": NUMBER, "Dev funded retention": PCT, "Dev excluded proxy M": USD_M,
        "Locked Retained loans": NUMBER, "Locked funded retention": PCT, "Locked excluded proxy M": USD_M,
        "Signed grade loss proxy": USD, "Status loans": NUMBER, "Status outstanding": USD,
        "Development loans": NUMBER, "Development funded": USD, "Gross loss proxy": USD,
        "Gross recovery": USD, "Net recovery": USD, "Collection fees": USD,
    }
    for mode in ("Dev", "Locked"):
        display_values.update({f"{mode} Eligible loans": NUMBER, f"{mode} Excluded fully paid": NUMBER,
                               f"{mode} excluded paid funding M": USD_M, f"{mode} retained funding M": USD_M})
    for name, fmt in display_values.items():
        dax_format = fmt.replace('"', '""')
        add(f"{name} display", f'IF(NOT ISBLANK([{name}]), FORMAT([{name}], "{dax_format}", "en-US"), "—")',
            folder="US-English display", description=f"US-English display of [{name}]. The source measure remains numeric.")
    return measures


def refresh_tmdl(tables, digest):
    """Update aggregate values in Desktop's saved TMDL without resetting model metadata."""
    definition = MODEL / "definition"
    model = (definition / "model.tmdl").read_text(encoding="utf-8-sig")
    if f"annotation FrozenPolicySHA256 = {digest}" not in model.splitlines():
        raise ValueError("The saved TMDL and the approved policy freeze do not match.")
    updates = {}
    for table_def in tables:
        path = definition / "tables" / f"{table_def['name']}.tmdl"
        original = path.read_text(encoding="utf-8-sig")
        match = re.search(r"(?m)^\tpartition (?:'[^']+'|\S+) = m\n\t\tmode: import\n\t\tsource =\n((?:\t{4}[^\n]*\n)+)", original)
        if not match:
            raise ValueError(f"Expected one native aggregate import block in {path.name}")
        expression = "\n".join(table_def["partitions"][0]["source"]["expression"])
        current = "\n".join(line[4:] for line in match.group(1).splitlines())
        if current.splitlines()[1] != expression.splitlines()[1]:
            raise ValueError(f"Aggregate columns changed in {path.name}")
        if current != expression:
            source = "".join(f"\t\t\t\t{line}\n" for line in expression.splitlines())
            updates[path] = original[: match.start(1)] + source + original[match.end(1) :]
    for path, updated in updates.items():
        path.write_text(updated, encoding="utf-8")


def build(facts, freeze, digest):
    for row in facts["Dev Policy"]:
        row["Scenario"] = SCENARIOS[row["Scenario"]]
    for row in facts["Holdout"]:
        row["Window"] = WINDOWS[row["Window"]]
    dimensions = {
        "Term": [{"Term": n, "Term label": f"{n} months"} for n in (36, 60)],
        "Calendar": [{"Month": m, "Year": int(m[:4]), "Month date": date.fromisoformat(m + "-01")}
                     for m in sorted({r["Month"] for r in facts["Portfolio"]})],
        "Grade": [{"Grade": grade} for grade in "ABCDEFG"],
        "DTI": [{"DTI": label, "Sort": i} for label, i in DTI.items()
                if any(row["DTI"] == label for row in facts["Dev Risk"])],
        "Income": [{"Income": label, "Sort": i} for label, i in INCOME.items()
                   if any(row["Income"] == label for row in facts["Dev Income"])],
        "Purpose": [{"Purpose": label} for label in sorted({r["Purpose"] for r in facts["Dev Purpose"]})],
        "Region": [{"Region": label} for label in sorted({r["Region"] for r in facts["Dev Region"]})],
        "Vintage": [{"Year": year} for year in sorted({r["Year"] for r in facts["Dev Vintage"]})],
        "Scenario": [{"Scenario": label, "Sort": i} for i, label in enumerate(SCENARIOS.values())],
        "Window": [{"Window": label, "Sort": i} for i, label in enumerate(WINDOWS.values())],
    }
    relationships = []
    extra = {"Portfolio": [("Month", "Calendar", "Month")], "Dev Risk": [("Grade", "Grade", "Grade"), ("DTI", "DTI", "DTI")],
             "Dev Income": [("Income", "Income", "Income")], "Dev Purpose": [("Purpose", "Purpose", "Purpose")],
             "Dev Region": [("Region", "Region", "Region")], "Dev Vintage": [("Year", "Vintage", "Year")],
             "Loss": [("Grade", "Grade", "Grade")], "Dev Policy": [("Scenario", "Scenario", "Scenario")],
             "Holdout": [("Window", "Window", "Window")]}
    tables = []
    for name, rows in facts.items():
        tables.append(table(name, rows, {"Status"} if name == "Status" else ()))
        for field, dim, key in [("Term", "Term", "Term"), *extra.get(name, [])]:
            if set(row[field] for row in rows) - set(row[key] for row in dimensions[dim]):
                raise ValueError(f"Orphan foreign key: {name}.{field}")
            relationships.append({"name": f"{name}-{field}", "fromTable": name, "fromColumn": field,
                                  "fromCardinality": "many", "toTable": dim, "toColumn": key,
                                  "toCardinality": "one", "crossFilteringBehavior": "oneDirection"})
    for name, rows in dimensions.items():
        sort = {"Term label": "Term"} if name == "Term" else (
            {next(iter(rows[0])): "Sort"} if "Sort" in rows[0] else {}
        )
        visible = set(rows[0]) - {"Sort", "Term"}
        tables.append(table(name, rows, visible, sort))
    measures = table("KPI Measures", [{"Key": 1}])
    measures["measures"] = model_measures(SCENARIOS[freeze["selected_policy"]["policy"]])
    tables.append(measures)
    database = {"name": "CreditRisk", "id": "CreditRisk", "compatibilityLevel": 1600, "model": {
        "culture": "en-US", "sourceQueryCulture": "en-US", "defaultPowerBIDataSourceVersion": "powerBI_V3",
        "discourageImplicitMeasures": True, "tables": tables, "relationships": relationships,
        "annotations": [{"name": "PBI_TimeIntelligenceEnabled", "value": "0"},
                        {"name": "FrozenPolicySHA256", "value": digest}]}}
    if (MODEL / "definition" / "model.tmdl").is_file():
        refresh_tmdl(tables, digest)
    else:
        write_json(MODEL / "definition.pbism", {"$schema":
            "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
            "version": "1.0", "settings": {}})
        write_json(MODEL / "model.bim", database)
    return {"table_rows": {name: len(rows) for name, rows in (facts | dimensions).items()},
            "relationships": len(relationships), "measures": len(measures["measures"])}


if __name__ == "__main__":
    facts, checks, freeze, digest = collect()
    evidence = build(facts, freeze, digest)
    write_json(PBI / "warehouse_reconciliation.json", {**evidence, "policy_freeze_sha256": digest, "checks": checks})
    print(f"Generated the model with {len(checks)} exact reconciliations.")
