"""Author the four native PBIR report pages in the checked-in project."""

import json
from hashlib import sha1
from pathlib import Path

from build_powerbi_model import PBI, write_json


REPORT = PBI / "CreditRisk.Report"
DEFINITION = REPORT / "definition"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
INK, MUTED, TEAL, RED, LINE, CANVAS = "#142B42", "#43596C", "#1F6F8B", "#B83B3B", "#DCE5EC", "#EDF3F7"
PAGES = ("Executive overview", "Borrower & segment risk", "Portfolio & vintage performance", "Lending policy simulator")
WIDTH, HEIGHT = 1440, 900


def key(value):
    return sha1(value.encode()).hexdigest()[:20]


def lit(value):
    if isinstance(value, bool):
        value = str(value).lower()
    elif isinstance(value, int):
        value = f"{value}L"
    elif isinstance(value, str):
        value = "'" + value.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": value}}}


def fill(color):
    return {"solid": {"color": lit(color)}}


def obj(**properties):
    return [{"properties": {k: v if isinstance(v, (dict, list)) else lit(v) for k, v in properties.items()}}]


def ref(entity, prop, label=None, measure=False):
    field = {"Measure" if measure else "Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}
    result = {"field": field, "queryRef": f"{entity}.{prop}", "nativeQueryRef": label or prop}
    if label:
        result["displayName"] = label
    return result


def measure(name, label=None):
    return ref("KPI Measures", name, label, measure=True)


def col(table, field, label=None):
    return ref(table, field, label)


TERM = col("Term", "Term label", "Term")
GRADE = col("Grade", "Grade")
DTI = col("DTI", "DTI")
TABLE_DISPLAY = {
    "Signed grade loss proxy", "Status loans", "Status outstanding", "Development loans", "Development funded",
    "Gross loss proxy", "Gross recovery", "Net recovery", "Collection fees",
    *(f"{mode} {item}" for mode in ("Dev", "Locked") for item in (
        "Eligible loans", "Retained loans", "Excluded fully paid", "excluded paid funding M",
        "retained funding M", "excluded proxy M")),
}


class Page:
    def __init__(self, title, subtitle):
        self.id = key(title)
        self.folder = DEFINITION / "pages" / self.id
        self.title = title
        self.interactions = []
        self.visuals = []
        self.text("heading", (24, 7, 750, 54), title, 24, bold=True)
        self.text("scope", (25, 57, 1388, 36), subtitle, 11, color=MUTED)
        self.visual("navigation", "pageNavigator", (669, 13, 745, 41), "",
                    container={"background": obj(show=False)},
                    objects={"text": [
                        *obj(fontSize=10, fontFamily="Segoe UI"),
                        *({"properties": {"fontSize": {"expr": {"Literal": {"Value": "8D"}}}},
                           "selector": {"id": state}}
                          for state in ("default", "hover", "press", "selected")),
                    ]})

    def visual(self, tag, kind, rect, title, roles=None, objects=None, container=None, sort=None):
        vid = key(self.id + tag)
        x, y, w, h = rect
        if x < 0 or y < 0 or x + w > WIDTH or y + h > HEIGHT:
            raise ValueError(f"Visual outside the canvas: {tag}")
        order = len(self.visuals) * 1000
        self.visuals.append(vid)
        if container is None:
            container = {
                "title": obj(show=bool(title), text=title, fontColor=fill(INK), fontSize=12,
                             fontFamily="Segoe UI Semibold"),
                "subTitle": obj(show=False),
                "background": obj(show=True, color=fill("#FFFFFF"), transparency=0),
                "border": obj(show=True, color=fill(LINE)),
                "general": obj(altText=title),
            }
        definition = {"visualType": kind, "visualContainerObjects": container}
        if roles:
            definition["query"] = {"queryState": {name: {"projections": items} for name, items in roles.items()}}
            if sort:
                field, direction = sort
                definition["query"]["sortDefinition"] = {"sort": [{"field": field["field"], "direction": direction}]}
        if objects:
            definition["objects"] = objects
        write_json(self.folder / "visuals" / vid / "visual.json", {
            "$schema": SCHEMA + "visualContainer/2.9.0/schema.json", "name": vid,
            "position": {"x": x, "y": y, "width": w, "height": h, "z": order, "tabOrder": order},
            "visual": definition,
        })
        return vid

    def text(self, tag, rect, content, size, *, bold=False, color=INK, shade=None):
        style = {"fontFamily": "Segoe UI", "fontSize": f"{size}pt", "color": color}
        if bold:
            style["fontWeight"] = "bold"
        return self.visual(tag, "textbox", rect, "", objects={
            "general": obj(paragraphs=[{"textRuns": [{"value": line, "textStyle": style}]}
                                       for line in content.splitlines()])
        }, container={"background": obj(show=bool(shade), color=fill(shade or CANVAS), transparency=0),
                      "title": obj(show=False)})

    def card(self, tag, rect, name, label, *, precision=2, size=20, accent=INK):
        return self.visual(tag, "card", rect, label, {"Values": [measure(name)]}, {
            "labels": obj(fontSize=size, labelDisplayUnits=1, labelPrecision=precision, color=fill(accent)),
            "categoryLabels": obj(show=False),
        })

    def slicer(self, tag, rect, field, title, *, single=False):
        x, y, w, _ = rect
        return self.visual(tag, "slicer", (x, y, w, 76), title, {"Values": [field]}, {
            "data": obj(mode="Dropdown"), "header": obj(show=False),
            "selection": obj(singleSelect=single, selectAllCheckboxEnabled=not single)
        })

    def chart(self, tag, rect, kind, title, category, values, *, series=None, secondary=None,
              tooltip=(), sort=None, color=TEAL, legend=None, continuous=False):
        roles = {"Category": [category], "Y": values}
        if series:
            roles["Series"] = [series]
        if secondary:
            roles["Y2"] = secondary
        if tooltip:
            roles["Tooltips"] = list(tooltip)
        objects = {
            "categoryAxis": obj(fontSize=10, showAxisTitle=False, labelColor=fill(MUTED)),
            "valueAxis": obj(fontSize=9, showAxisTitle=False, labelColor=fill(MUTED)),
            "legend": obj(show=(series is not None or len(values) > 1 or bool(secondary)) if legend is None else legend,
                          showTitle=False, fontSize=10, position="TopCenter"),
        }
        if continuous:
            objects["categoryAxis"][0]["properties"]["axisType"] = lit("Scalar")
        if not series and not secondary and len(values) == 1:
            objects["dataPoint"] = obj(defaultColor=fill(color))
        return self.visual(tag, kind, rect, title, roles, objects, sort=sort)

    def table(self, tag, rect, title, items, sort=None):
        projections = []
        for item in items:
            prop = item["field"].get("Measure", {}).get("Property")
            projections.append(measure(prop + " display", item["nativeQueryRef"]) if prop in TABLE_DISPLAY else item)
        return self.visual(tag, "tableEx", rect, title, {"Values": projections}, {
            "columnHeaders": obj(fontSize=10, fontColor=fill(INK), backColor=fill("#EAF1F7"), wordWrap=True),
            "values": obj(fontSize=10, fontColorPrimary=fill(INK), backColorSecondary=fill("#F1F6FA")),
            "total": obj(totals=False),
        }, sort=sort)

    def interaction(self, source, target, kind):
        self.interactions.append({"source": source, "target": target, "type": kind})

    def finish(self):
        write_json(self.folder / "page.json", {"$schema": SCHEMA + "page/2.1.0/schema.json", "name": self.id,
                   "displayName": self.title, "displayOption": "FitToPage", "height": HEIGHT, "width": WIDTH,
                   "objects": {"background": obj(color=fill(CANVAS), transparency=0)},
                   "visualInteractions": self.interactions})


def overview():
    page = Page(PAGES[0], "Issued LendingClub loans, 2007–2018  |  Portfolio snapshot inferred March/April 2019")
    term = page.slicer("term", (24, 95, 198, 56), TERM, "Loan term")
    year = page.slicer("year", (238, 95, 182, 56), col("Calendar", "Year"), "Origination year")
    page.text("filter_note", (435, 107, 968, 36),
              "Term applies across the page. Origination year applies to the six portfolio cards and monthly trend.", 10, color=MUTED)
    for i, (value, label, precision, size) in enumerate((
        ("Issued loans", "Issued loans", 0, 22), ("Funded principal B", "Funded principal (USD)", 2, 21),
        ("Outstanding principal B", "Outstanding (USD)", 2, 21), ("Snapshot CO share", "Charge-off share", 2, 21),
        ("Default status rate", "Default status rate", 6, 18), ("Snapshot signed net loss B", "Signed loss proxy", 2, 21),
    )):
        page.card(f"kpi{i}", (24 + i * 233, 180, 221, 91), value + " display", label, precision=precision, size=size,
                  accent=RED if i == 5 else INK)
    month = col("Calendar", "Month date", "Issue month")
    page.chart("month", (24, 286, 885, 340), "lineChart", "Monthly funded principal (USD)", month,
               [measure("Funded principal", "Funded USD")],
               tooltip=[measure("Issued loans"), measure("Weighted contractual rate"), measure("Snapshot CO share")],
               sort=(month, "Ascending"), continuous=True)
    loss = measure("Signed grade loss proxy", "Signed loss USD")
    concentration = page.table("loss", (926, 286, 487, 340), "Loss concentration by grade · all years",
                               [GRADE, loss, measure("Grade loss share", "Loss share"), measure("Grade funded share", "Funded share")],
                               sort=(GRADE, "Ascending"))
    status = page.table("status", (24, 643, 885, 182), "Snapshot balances by status · all years",
                        [col("Status", "Status"), measure("Status loans", "Loans"), measure("Status outstanding", "Outstanding USD")],
                        sort=(col("Status", "Status"), "Ascending"))
    development = page.table("dev", (926, 643, 487, 182), "Mature development cohorts · term-specific",
                             [TERM, measure("Development loans", "Eligible loans"),
                              measure("Development CO rate", "CO rate"), measure("Development net loss rate", "Signed loss rate")])
    for target in (concentration, status, development):
        page.interaction(year, target, "NoFilter")
    page.text("note", (24, 837, 1390, 40),
              "Snapshot rates include unresolved loans in the denominator. The Default status is separate from Charged Off.\n"
              "Losses are estimated signed principal proxies. Outstanding principal is a snapshot balance.", 10, color=MUTED)
    return page


def borrower():
    page = Page(PAGES[1], "Mature resolved non-legacy development loans  |  36 months: 2011–2014  •  60 months: 2011–2012")
    page.slicer("term", (24, 95, 195, 56), TERM, "Loan term")
    page.text("detail_note", (238, 106, 1168, 38),
              "Select a grade or DTI bar to filter the combined cells. Income, purpose and geography are separate term-level breakdowns.", 10, color=MUTED)
    bar = "clusteredBarChart"
    co = measure("Development CO rate", "Charge-off share")
    risk_tips = [measure("Development loans", "Eligible loans"), measure("Development charge offs", "Charge-offs"),
                 measure("Development net loss rate", "Signed loss rate")]
    grade = page.chart("grade", (24, 179, 444, 228), bar, "Grade · charge-off share", GRADE, [co],
                       series=TERM, tooltip=risk_tips, sort=(GRADE, "Ascending"))
    dti = page.chart("dti", (484, 179, 444, 228), bar, "DTI · charge-off share", DTI, [co],
                     series=TERM, tooltip=risk_tips, sort=(DTI, "Ascending"))
    income = col("Income", "Income")
    details = []
    for tag, rect, title, field, prefix in (
        ("income", (944, 179, 469, 228), "Income · charge-off share", income, "Income"),
        ("purpose", (24, 423, 444, 243), "Purpose · charge-off share", col("Purpose", "Purpose"), "Purpose"),
        ("region", (484, 423, 444, 243), "Geography · charge-off share", col("Region", "Region"), "Geography"),
    ):
        rate = measure(f"{prefix} CO rate", "Charge-off share")
        details.append(page.chart(tag, rect, bar, title, field, [rate], series=TERM,
                                  tooltip=[measure(f"{prefix} loans", "Eligible loans"),
                                           measure(f"{prefix} charge offs", "Charge-offs")],
                                  sort=(field, "Ascending")))
    pareto = page.chart("pareto", (944, 423, 469, 243), "lineClusteredColumnComboChart",
                       "Loss Pareto · all snapshot years", GRADE, [measure("Signed grade loss proxy", "Signed loss USD")],
                       secondary=[measure("Grade cumulative loss share", "Cumulative share")],
                       tooltip=[measure("Grade funded share", "Funded share"), measure("Grade loss share", "Loss share")],
                       sort=(measure("Signed grade loss proxy"), "Descending"), color=RED)
    combined = page.table("combined", (24, 681, 1389, 148), "Combined risk cells · term × grade × DTI",
                          [TERM, GRADE, DTI, measure("Development loans", "Eligible loans"),
                           measure("Development funded", "Funded USD"), co,
                           measure("Development net loss rate", "Signed loss rate"),
                           measure("Development cell indicator", "Sample use")],
                          sort=(GRADE, "Ascending"))
    for src, other in ((grade, dti), (dti, grade)):
        page.interaction(src, other, "DataFilter")
        page.interaction(src, combined, "DataFilter")
        for target in [*details, pareto]:
            page.interaction(src, target, "NoFilter")
    for src in [*details, pareto]:
        for target in [grade, dti, combined, pareto, *details]:
            if src != target:
                page.interaction(src, target, "NoFilter")
    page.text("note", (24, 841, 1390, 42),
              "Cells below 250 are descriptive. Small purposes (<500) and states (<200) are pooled within term.\n"
              "Combined cells provide aggregate detail. Portfolio loss Pareto uses standard charge-offs from all snapshot years.", 10, color=MUTED)
    return page


def vintage():
    page = Page(PAGES[2], "Issuance: June 2007–December 2018  |  Comparable development only: 36m 2011–2014; 60m 2011–2012")
    page.slicer("term", (24, 95, 197, 56), TERM, "Loan term")
    page.text("window_note", (239, 104, 1169, 36),
              "Recovery and loss panels use standard Charged Off loans in the inferred March/April 2019 snapshot.", 10, color=MUTED)
    month = col("Calendar", "Month date", "Issue month")
    year = col("Vintage", "Year", "Issue year")
    page.chart("issuance", (24, 180, 690, 303), "lineChart", "Monthly originations · funded principal (USD)",
               month, [measure("Funded principal", "Funded USD")], tooltip=[measure("Issued loans"), measure("Weighted contractual rate")],
               sort=(month, "Ascending"), continuous=True)
    page.chart("co", (730, 180, 683, 303), "lineChart", "Comparable development vintage · charge-off share",
               year, [measure("Vintage CO rate", "Charge-off share")], series=TERM,
               tooltip=[measure("Vintage loans", "Eligible loans"), measure("Vintage charge offs", "Charge-offs"),
                        measure("Vintage net loss rate", "Signed loss rate")], sort=(year, "Ascending"))
    recovery = page.chart("recovery", (24, 501, 690, 327), "clusteredColumnChart", "Recovery rates by grade · snapshot",
                          GRADE, [measure("Gross recovery rate"), measure("Net recovery rate")],
                          tooltip=[measure("Gross loss proxy"), measure("Collection fees"), measure("Net recovery")],
                          sort=(GRADE, "Ascending"))
    ledger = page.table("ledger", (730, 501, 683, 327), "Recovery accounting and signed loss estimates · USD",
                       [GRADE, measure("Gross loss proxy", "Gross loss"), measure("Gross recovery", "Gross rec."),
                        measure("Collection fees", "Fees"), measure("Net recovery", "Net rec."),
                        measure("Signed grade loss proxy", "Signed net loss")], sort=(GRADE, "Ascending"))
    page.interaction(recovery, ledger, "DataFilter")
    page.text("note", (24, 842, 1390, 42),
              "Development windows differ by term. Recent cohorts are right-censored and outcomes are lifetime snapshot proportions.\n"
              "Recovery rates use gross loss proxy as their denominator. Recovery composition is unverified and timing varies.", 10, color=MUTED)
    return page


def policy():
    page = Page(PAGES[3], "Retrospective issued-loan scenarios  |  Development choices are separate from the frozen chronological holdout")
    page.slicer("term", (24, 95, 171, 57), TERM, "Loan term")
    dev_slicer = page.slicer("scenario", (211, 95, 490, 57), col("Scenario", "Scenario"), "Development what-if scenario", single=True)
    window_slicer = page.slicer("window", (732, 95, 260, 57), col("Window", "Window"), "Locked holdout window", single=True)
    page.text("rule", (1009, 100, 400, 51), "Locked rule · Grades A–E + DTI <30%\n2015 (36m) and 2013 (60m)", 10, color=MUTED)
    sides = {"Dev": [], "Locked": []}
    for mode, x, width, caption in (("Dev", 24, 677, "Development · selected historical scenario"),
                                    ("Locked", 732, 681, "Chronological holdout · frozen rule")):
        y = 180
        for i, (suffix, label, decimals) in enumerate((
            ("Retained loans", "Retained loans · KPI-13", 0),
            ("funded retention", "Funded volume retained", 2),
            ("excluded proxy M", "Excluded signed proxy", 2),
        )):
            sides[mode].append(page.card(mode + suffix, (x + i * 228, y, 220, 91), f"{mode} {suffix} display", label,
                                        precision=decimals, size=18, accent=RED if i == 2 else INK))
        sides[mode].append(page.table(mode+"risk", (x, 275, width, 169), caption+" · charge-off trade-off",
                                      [TERM, measure(f"{mode} Eligible loans", "Eligible"),
                                       measure(f"{mode} Retained loans", "Retained"),
                                       measure(f"{mode} baseline CO rate", "Baseline CO %"),
                                       measure(f"{mode} retained CO rate", "Retained CO %"),
                                       measure(f"{mode} retained loss rate", "Signed loss %")]))
        sides[mode].append(page.table(mode+"tradeoff", (x, 453, width, 166), caption+" · financial trade-off",
                                      [TERM, measure(f"{mode} retained funding M", "Retained USD"),
                                       measure(f"{mode} Excluded fully paid", "Fully Paid excluded"),
                                       measure(f"{mode} excluded paid funding M", "Paid funding excluded"),
                                       measure(f"{mode} excluded proxy M", "Signed proxy excluded")]))
        sides[mode].append(page.card(mode+"selection", (x, 623, width, 86), f"{mode} selection",
                                     "Applied development scenario" if mode == "Dev" else "Applied holdout window",
                                     size=15))
    for target in sides["Locked"]:
        page.interaction(dev_slicer, target, "NoFilter")
    for target in sides["Dev"]:
        page.interaction(window_slicer, target, "NoFilter")
    page.text("adverse", (24, 715, 1389, 88),
              "Holdout stability · full-cohort evidence\n"
              "36m: retained charge-off share rose 1.36 pp versus development (95% CI +1.18 to +1.54 pp).\n"
              "60m: September loan and funded retention both fell to 79.64%, below the 80% development selection floors.",
              13, color=INK, shade="#F7E9E9")
    page.text("note", (24, 815, 1390, 59),
              "KPI-14 is signed estimated loss linked to excluded loans. KPI-15 counts excluded Fully Paid loans and their funded USD.\n"
              "Retention is a share of eligible historical issued loans. Outcomes come from a static snapshot with inferred timing and recovery lag.",
              10, color=MUTED)
    return page


def main():
    pages = [overview(), borrower(), vintage(), policy()]
    for page in pages:
        page.finish()
    write_json(DEFINITION / "pages/pages.json", {"$schema": SCHEMA + "pagesMetadata/1.1.0/schema.json",
               "pageOrder": [p.id for p in pages], "activePageName": pages[0].id})
    # Desktop may omit schema pointers from the two shortcuts when saving.
    for path, schema in (
        (PBI / "CreditRisk.pbip", "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json"),
        (REPORT / "definition.pbir", "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json"),
    ):
        shortcut = json.loads(path.read_text(encoding="utf-8-sig"))
        write_json(path, {"$schema": schema, **{k: v for k, v in shortcut.items() if k != "$schema"}})
    report = json.loads((DEFINITION / "report.json").read_text(encoding="utf-8-sig"))
    report["$schema"] = SCHEMA + "report/3.3.0/schema.json"
    report.pop("linguisticSchemaSyncVersion", None)
    report.setdefault("settings", {})["locale"] = "en-US"
    theme = {"name": "CreditRiskSlate.json", "dataColors": [TEAL, RED, "#A45D1A", "#547692", "#6C757D", "#7A5992"],
             "background": "#FFFFFF", "foreground": INK, "tableAccent": TEAL,
             "textClasses": {"label": {"fontFace": "Segoe UI", "fontSize": 10, "color": INK},
                             "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK}}}
    write_json(REPORT / "StaticResources/RegisteredResources/CreditRiskSlate.json", theme)
    report["themeCollection"]["customTheme"] = {"name": "CreditRiskSlate.json", "type": "RegisteredResources",
                                               "reportVersionAtImport": report["themeCollection"]["baseTheme"]["reportVersionAtImport"]}
    report["resourcePackages"] = [package for package in report["resourcePackages"] if package["name"] != "RegisteredResources"]
    report["resourcePackages"].append({"name": "RegisteredResources", "type": "RegisteredResources", "items": [
        {"name": "CreditRiskSlate.json", "path": "CreditRiskSlate.json", "type": "CustomTheme"}
    ]})
    write_json(DEFINITION / "report.json", report)
    print("Generated four native PBIR pages:", ", ".join(f"{p.title} ({len(p.visuals)})" for p in pages))


if __name__ == "__main__":
    main()
