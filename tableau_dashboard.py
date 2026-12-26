"""Make the Tableau workbook from the alerts. Run: python scan.py export

The page "Overview" is for all readers. The page "Find alerts" is for the analyst.
"""

import uuid
import zipfile
from urllib.parse import quote
from xml.sax.saxutils import quoteattr

import cases
import config

DS = "federated.alerts"
RED, ORANGE, YELLOW, GREY, BLUE, TEXT = "#b42318", "#e07b26", "#e3b341", "#98a2b3", "#2f6fab", "#1f2937"
RISKS = {"Critical": RED, "High": ORANGE, "Medium": YELLOW, "Low": GREY}
STATUSES = {"New": BLUE, "Investigating": YELLOW, "Escalated": RED, "Dismissed": GREY}
SOURCES = {"bank": "Bank", "bitcoin": "Bitcoin", "mobile_money": "Mobile money", "online_payments": "Online payments"}
SEARCH, SELECTED = "[Parameters].[Parameter 1]", "[Parameters].[Parameter 2]"

# name in the hyper file: Tableau type
FIELDS = {"alertId": "string", "datasetSource": "string", "messageId": "string", "timestamp": "datetime",
          "sourceAccount": "string", "targetAccount": "string", "amount": "real", "currency": "string",
          "amount_usd": "real", "ModelScore": "real", "RiskLevel": "string", "Reasons": "string",
          "Status": "string", "created_at": "datetime", "updated_at": "datetime", "queue_rank": "integer"}
CAPTIONS = {"alertId": "Alert", "currency": "Currency", "timestamp": "Payment date",
            "Payment amount": "Amount", "Alert status": "Status"}
NUMBERS = ("amount", "amount_usd", "ModelScore", "queue_rank")


def names(field, values):
    return f"CASE [{field}] " + " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in values.items()) + f" ELSE [{field}] END"


SOURCE = names("datasetSource", SOURCES)
RISK = names("RiskLevel", {r.upper(): r for r in RISKS})


def selected(field):
    return f"{{FIXED : MAX(IF [alertId] = {SELECTED} THEN [{field}] END)}}"


# name: type, formula, number format
DIMENSIONS = {
    "Source": ("string", SOURCE, None),
    "Risk": ("string", RISK, None),
    # A bar on the Overview writes one of these texts in the search box.
    "Source search": ("string", f"'Source: ' + ({SOURCE})", None),
    "Risk search": ("string", f"'Risk: ' + ({RISK})", None),
    "Alert status": ("string", names("Status", {s.lower(): s for s in STATUSES}), None),
    "From account": ("string", "IFNULL([sourceAccount], 'Transaction ' + [messageId])", None),
    "To account": ("string", "IFNULL([targetAccount], '-')", None),
    "Payment amount": ("real", "[amount]", "n#,##0.00##"),
    "Paid on": ("string", "IFNULL(STR(DAY([timestamp])) + ' ' + LEFT(DATENAME('month', [timestamp]), 3) + ' ' + "
                          "STR(YEAR([timestamp])), 'No date')", None),
    "Why": ("string", "'• ' + REPLACE(REPLACE([Reasons], 'Rule: ', ''), '. ', '.' + CHAR(10) + '• ')", None),
    "All alerts": ("string", "IF ISNULL([alertId]) THEN 'no' ELSE 'yes' END", None),
    "Matches search": ("boolean", "CONTAINS(LOWER([alertId] + ' ' + [messageId] + ' ' + IFNULL([sourceAccount], '') + ' ' + "
                                  "IFNULL([targetAccount], '') + ' ' + IFNULL([currency], '') + ' ' + [Reasons] + ' Source: ' + "
                                  f"({SOURCE}) + ' Risk: ' + ({RISK}) + ' Status: ' + [Status]), "
                                  f"LOWER(TRIM({SEARCH})))", None),
    "Is selected": ("boolean", f"[alertId] = {SELECTED}", None),
    "Same account": ("boolean", f"IFNULL([alertId] <> {SELECTED} AND [datasetSource] = {selected('datasetSource')} AND ("
                                + " OR ".join(f"[{a}] = {selected(b)}" for a in ("sourceAccount", "targetAccount")
                                              for b in ("sourceAccount", "targetAccount")) + "), FALSE)", None),
}
MEASURES = {
    "Alerts": ("integer", "COUNT([alertId])", "n#,##0"),
    "New alerts": ("integer", "SUM(IF [Status] = 'new' THEN 1 ELSE 0 END)", "n#,##0"),
    "Critical alerts": ("integer", "SUM(IF [RiskLevel] = 'CRITICAL' THEN 1 ELSE 0 END)", "n#,##0"),
    "Escalated alerts": ("integer", "SUM(IF [Status] = 'escalated' THEN 1 ELSE 0 END)", "n#,##0"),
    "Amount in US dollars": ("real", "IFNULL(SUM([amount_usd]), 0)", 'c"$"#,##0,," million"'),
    "Score": ("integer", "INT(MAX([ModelScore]) * 100)", "n0"),  # INT: a score of 99.9 must not show as 100
    "Queue order": ("integer", "MIN([queue_rank])", "n0"),
}
CALCS = DIMENSIONS | MEASURES


def uid(name):
    return f"<simple-id uuid='{{{str(uuid.uuid5(uuid.NAMESPACE_URL, name)).upper()}}}' />"


def instance(name):
    """Give the name that Tableau uses for a field on a sheet."""
    if name in MEASURES:
        return f"[usr:{name}:qk]"
    if name == "timestamp":
        return "[none:timestamp:qk]"
    if name == "week":
        return "[twk:timestamp:ok]"
    return f"[none:{name}:{'ok' if name == 'Payment amount' else 'nk'}]"


def ref(name):
    return f"[{DS}].{instance(name)}"


def column(name):
    if name in FIELDS:
        kind = FIELDS[name]
        role, scale = (("measure", "quantitative") if name in NUMBERS else
                       ("dimension", "ordinal" if kind == "datetime" else "nominal"))
        return f"<column caption='{CAPTIONS.get(name, name)}' datatype='{kind}' name='[{name}]' role='{role}' type='{scale}' />"
    kind, formula, style = CALCS[name]
    role = "measure" if name in MEASURES else "dimension"
    scale = "quantitative" if name in MEASURES else "ordinal" if kind == "real" else "nominal"
    style = f" default-format={quoteattr(style)}" if style else ""
    return (f"<column caption='{CAPTIONS.get(name, name)}' datatype='{kind}'{style} name='[{name}]' role='{role}' type='{scale}'>"
            f"<calculation class='tableau' formula={quoteattr(formula)} /></column>")


def column_instance(name):
    raw, how, scale = name, "None", "nominal"
    if name in MEASURES:
        how, scale = "User", "quantitative"
    elif name == "timestamp":
        scale = "quantitative"
    elif name == "week":
        raw, how, scale = "timestamp", "Week-Trunc", "ordinal"
    elif name == "Payment amount":
        scale = "ordinal"
    return (f"<column-instance column='[{raw}]' derivation='{how}' name='{instance(name)}' pivot='key' "
            f"type='{scale}' />")


def parameters(first_alert):
    return "".join(
        f"<column caption='{caption}' datatype='string' name='[Parameter {i}]' param-domain-type='any' role='measure' "
        f"type='nominal' value='&quot;{value}&quot;'><calculation class='tableau' formula='&quot;{value}&quot;' /></column>"
        for i, (caption, value) in enumerate((("Search", ""), ("Selected alert", first_alert)), 1))


def datasource(first_alert):
    def palette(name, colors):
        maps = "".join(f"<map to='{c}'><bucket>&quot;{k}&quot;</bucket></map>" for k, c in colors.items())
        return f"<encoding attr='color' field='{instance(name)}' type='palette'>{maps}</encoding>"

    remote = {"string": 129, "real": 5, "integer": 20, "datetime": 135}
    records = "".join(
        f"<metadata-record class='column'><remote-name>{n}</remote-name><remote-type>{remote[t]}</remote-type>"
        f"<local-name>[{n}]</local-name><parent-name>[alerts]</parent-name><remote-alias>{n}</remote-alias>"
        f"<ordinal>{i}</ordinal><local-type>{t}</local-type>"
        f"<aggregation>{'Sum' if n in NUMBERS else 'Year' if t == 'datetime' else 'Count'}</aggregation>"
        f"<contains-null>true</contains-null></metadata-record>" for i, (n, t) in enumerate(FIELDS.items()))
    return f"""<datasource caption='Alerts' inline='true' name='{DS}' version='18.1'>
<connection class='federated'><named-connections><named-connection caption='alerts' name='hyper.alerts'>
<connection authentication='auth-none' author-locale='en_US' class='hyper' dbname='Data/Extracts/alerts.hyper'
 default-settings='yes' port='' schema='public' server='' sslmode='' tablename='alerts' username='tableau_internal_user' />
</named-connection></named-connections>
<relation connection='hyper.alerts' name='alerts' table='[public].[alerts]' type='table' />
<metadata-records>{records}</metadata-records></connection>
<aliases enabled='yes' />
{"".join(column(n) for n in [*FIELDS, *CALCS])}
{"".join(column_instance(n) for n in ("Risk", "Alert status"))}
<layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
<style><style-rule element='mark'>{palette("Risk", RISKS)}{palette("Alert status", STATUSES)}</style-rule></style>
<datasource-dependencies datasource='Parameters'>{parameters(first_alert)}</datasource-dependencies>
</datasource>"""


def order(name, values):
    items = "".join(f"<bucket>&quot;{v}&quot;</bucket>" for v in values)
    return f"<manual-sort column='{ref(name)}' direction='ASC'><dictionary>{items}</dictionary></manual-sort>"


def only(name):
    """Keep the rows where a yes/no field is true."""
    return (f"<filter class='categorical' column='{ref(name)}'><groupfilter function='member' level='{instance(name)}' "
            f"member='true' user:ui-domain='relevant' user:ui-enumeration='inclusive' user:ui-marker='enumerate' /></filter>")


def run(text, size=9, color=TEXT, bold=False):
    return f"<run bold='{str(bold).lower()}' fontcolor='{color}' fontsize='{size}'>{text}</run>"


def value(name):
    return f"&lt;{ref(name)}&gt;"


def sheet(name, title, uses, first_alert, rows="", cols="", mark="Bar", encodings=(), sorts="", filters="", sliced=(),
          label="", style="", labels=True, choices=()):
    used = list(dict.fromkeys([*uses, *sliced, *choices]))
    formulas = " ".join(CALCS[n][1] for n in used if n in CALCS)
    raw = [f for f in FIELDS if f in used or f"[{f}]" in formulas or f == "timestamp" and "week" in used]
    # One filter group for each field: a filter changes all the sheets that have it.
    common = "".join(f"<filter class='categorical' column='{ref(n)}' filter-group='{i}'><groupfilter function='level-members' "
                     f"level='{instance(n)}' user:ui-enumeration='all' user:ui-marker='enumerate' /></filter>"
                     for i, n in enumerate(choices, 2))
    marks = "".join(f"<{kind} column='{ref(n)}' />" for kind, n in encodings)
    slices = "".join(f"<column>{ref(n)}</column>" for n in [*choices, *sliced])
    label = f"<customized-label><formatted-text>{label}</formatted-text></customized-label>" if label else ""
    tip = "<tooltip-style tooltip-mode='none' />" if mark == "Text" else ""  # it would cover the details
    if mark == "Bar":
        label = ("<customized-tooltip><formatted-text>" + run(" ".join(value(n) for n in uses if n in ("Source", "Risk", "week")), 10, bold=True)
                 + run(f"&#10;{value('Alerts')} alerts", 10) + "</formatted-text></customized-tooltip>")
    has_parameter = "[Parameters]" in formulas
    return f"""<worksheet name='{name}'><layout-options><title><formatted-text>{run(title, 11, bold=True)}</formatted-text></title></layout-options>
<table><view><datasources><datasource caption='Alerts' name='{DS}' />{"<datasource name='Parameters' />" if has_parameter else ""}</datasources>
{f"<datasource-dependencies datasource='Parameters'>{parameters(first_alert)}</datasource-dependencies>" if has_parameter else ""}
<datasource-dependencies datasource='{DS}'>
{"".join(column(n) for n in [*raw, *(n for n in used if n in CALCS)])}
{"".join(column_instance(n) for n in used)}</datasource-dependencies>
{common}{filters}{sorts}{f"<slices>{slices}</slices>" if slices else ""}<aggregation value='true' /></view>
<style>{style}</style>
<panes><pane selection-relaxation-option='selection-relaxation-allow'><view><breakdown value='auto' /></view>
<mark class='{mark}' /><encodings>{marks}</encodings>{label}
<style><style-rule element='mark'><format attr='mark-labels-show' value='{str(labels).lower()}' />
<format attr='mark-labels-cull' value='true' /></style-rule></style></pane></panes>
<rows>{rows}</rows><cols>{cols}</cols>{tip}</table>{uid("sheet " + name)}</worksheet>"""


def shelf(names):
    text = ref(names[-1])
    for name in reversed(names[:-1]):
        text = f"({ref(name)} / {text})"
    return text


def table_style(widths):
    no_band = "<format attr='band-size' scope='rows' value='0' />"
    return ("<style-rule element='header'>" + "".join(f"<format attr='width' field='{ref(n)}' value='{w}' />"
                                                      for n, w in widths.items())
            + f"{no_band}</style-rule><style-rule element='pane'>{no_band}</style-rule>")


def sheets(first_alert):
    risk, state = order("Risk", RISKS), order("Alert status", STATUSES)
    by_rank = f"<computed-sort column='{ref('alertId')}' direction='ASC' using='{ref('Queue order')}' />"
    hide_axis = f"<style-rule element='axis'><format attr='display' class='0' field='{ref('Alerts')}' scope='cols' value='false' /></style-rule>"
    week_style = (f"<style-rule element='label'><format attr='text-format' field='{ref('week')}' value='*d mmm yy' />"
                  "</style-rule><style-rule element='worksheet'><format attr='display-field-labels' scope='cols' "
                  "value='false' /></style-rule>")
    dated = f"<filter class='quantitative' column='{ref('timestamp')}' included-values='non-null' />"
    left = ("<style-rule element='cell'><format attr='text-align' value='left' />"
            "<format attr='vertical-align' value='top' /></style-rule>")
    search = {"filters": only("Matches search"), "sliced": ["Matches search"], "choices": ("Source", "Risk", "Alert status")}
    results = {"alertId": 80, "Source": 95, "From account": 140, "To account": 140, "Payment amount": 90, "currency": 80,
               "Paid on": 80, "Alert status": 70}
    others = {"alertId": 75, "From account": 125, "To account": 125, "Payment amount": 75}
    risk_marks = {"mark": "Text", "encodings": [("color", "Risk"), ("text", "Risk"), ("text", "Score")],
                  "label": f"<run>{value('Risk')} {value('Score')}</run>"}
    facts = ["alertId", "Risk", "Score", "Alert status", "From account", "To account", "Payment amount", "currency", "Paid on", "Why"]
    made = {}

    def add(name, title, uses, **more):
        made[name] = sheet(name, title, uses, first_alert, **more)

    def number(name, title, color=TEXT, measure=None, **more):
        measure = measure or name
        add(name, title, [measure], mark="Text", encodings=[("text", measure)],
            label=run(value(measure), 24, color, True), style=left, **more)

    number("New alerts", "Alerts that nobody has examined", BLUE)
    number("Critical alerts", "Critical alerts: examine these first", RED)
    number("Escalated alerts", "Alerts escalated by an analyst")
    number("Amount in US dollars", "Value of the payments (without Bitcoin)")
    add("Risk levels", "How serious are the alerts? Select a bar to see them.", ["Risk", "Risk search", "All alerts", "Alerts"], rows=ref("Risk"),
        cols=ref("Alerts"), encodings=[("color", "Risk"), ("text", "Alerts"), ("lod", "Risk search"), ("lod", "All alerts")], sorts=risk, style=hide_axis)
    add("Sources", "Where do they come from? Select a bar to see them.", ["Source", "Source search", "All alerts", "Alert status", "Alerts"],
        rows=ref("Source"), cols=ref("Alerts"), encodings=[("color", "Alert status"), ("text", "Alerts"), ("lod", "Source search"), ("lod", "All alerts")], sorts=state,
        style=hide_axis)
    add("Alerts by week", "When were the payments made? (Weeks without alerts are not shown. Bitcoin has no dates.)",
        ["week", "timestamp", "Risk", "Alerts"], rows=ref("Alerts"), cols=ref("week"), encodings=[("color", "Risk")],
        sorts=risk, filters=dated, style=week_style, labels=False)
    number("Alerts found", "Alerts found", BLUE, "Alerts", **search)
    add("Results", "Select a row to see its details. The first rows have the highest scores of each source.",
        [*results, "Risk", "Score", "Queue order"], rows=shelf([*results]), sorts=by_rank, style=table_style(results),
        **search, **risk_marks)
    add("Alert details", "Details of the selected alert", facts, mark="Text", encodings=[("text", n) for n in facts],
        filters=only("Is selected"), sliced=["Is selected"], style=left,
        label=run(f"{value('Risk')} risk, score {value('Score')} of 100", 13, bold=True)
        + run(f"&#10;Alert: {value('alertId')}&#10;Status: {value('Alert status')}&#10;&#10;From: {value('From account')}&#10;To: {value('To account')}&#10;"
              f"Amount: {value('Payment amount')} {value('currency')}&#10;Paid on: {value('Paid on')}&#10;&#10;", 10)
        + run("Facts about this payment", 10, bold=True) + run(f"&#10;{value('Why')}", 10))
    add("Same accounts", "Other alerts of the same accounts (empty if there are none)",
        [*others, "Risk", "Score", "Queue order"], rows=shelf([*others]), sorts=by_rank, style=table_style(others),
        filters=only("Same account"), sliced=["Same account"], **risk_marks)
    return made


def dashboards(first_alert):
    ids = iter(range(10, 1000))

    def zone(x, y, w, h, extra, inner=""):
        return (f"<zone h='{h}' id='{next(ids)}' w='{w}' x='{x}' y='{y}' {extra}>{inner}"
                f"<zone-style><format attr='margin' value='4' /></zone-style></zone>")

    def view(x, y, w, h, name, extra=""):
        return zone(x, y, w, h, f"{extra} name='{name}'")

    def wide(w):
        return f"fixed-size='{w * 1400 // 100000}' is-fixed='true'"  # the page is 1,400 pixels wide

    def row(y, h, *parts, fixed=True):
        size = f"fixed-size='{h // 100}' is-fixed='true' " if fixed else ""  # 100 units are 1 pixel
        return zone(0, y, 100000, h, size + "param='horz' type-v2='layout-flow'", "".join(parts))

    def stack(x, y, w, h, *parts):
        return zone(x, y, w, h, "param='vert' type-v2='layout-flow'", "".join(parts))

    def words(y, h, *runs):
        return row(y, h, zone(0, y, 100000, h, "type-v2='text'", f"<formatted-text>{''.join(runs)}</formatted-text>"))

    def page(name, *rows):
        root, body = next(ids), "".join(rows)
        return (f"<dashboard name='{name}'><style /><size maxheight='1000' maxwidth='1400' minheight='1000' "
                f"minwidth='1400' sizing-mode='fixed' /><datasources><datasource caption='Alerts' name='{DS}' />"
                f"<datasource name='Parameters' /></datasources>"
                f"<datasource-dependencies datasource='Parameters'>{parameters(first_alert)}</datasource-dependencies>"
                f"<datasource-dependencies datasource='{DS}'>"
                + "".join(column(n) for n in ("datasetSource", "RiskLevel", "Status", "Source", "Risk", "Alert status"))
                + "".join(column_instance(n) for n in ("Source", "Risk", "Alert status")) +
                f"</datasource-dependencies><zones><zone h='100000' id='{root}' type-v2='layout-basic' w='100000' x='0' y='0'>"
                + stack(0, 0, 100000, 100000, body) + f"</zone></zones>{uid('dashboard ' + name)}</dashboard>")

    numbers = ("New alerts", "Critical alerts", "Escalated alerts", "Amount in US dollars")
    legend = zone(50000, 61000, 50000, 5000, f"fixed-size='50' is-fixed='true' leg-item-layout='horz' name='Sources' "
                                             f"pane-specification-id='0' param='{ref('Alert status')}' type-v2='color'")
    overview = page(
        "Overview",
        words(0, 6000, run("Financial Crime Investigation Command Center", 20, bold=True)),
        words(6000, 6000, run("An alert is a payment that the software finds suspicious. An analyst must examine it. An alert "
                              "is not proof of a crime. To examine alerts, open the page Find alerts.", 11)),
        row(12000, 13000, *(view(i * 25000, 12000, 25000, 13000, n, wide(25000)) for i, n in enumerate(numbers))),
        row(25000, 41000, view(0, 25000, 50000, 41000, "Risk levels"),
            stack(50000, 25000, 50000, 41000, view(50000, 25000, 50000, 36000, "Sources"), legend), fixed=False),
        row(66000, 30000, view(0, 66000, 100000, 30000, "Alerts by week")),
        words(96000, 4000, run("The data is from public research sets and samples.")))
    find = page(
        "Find alerts",
        words(0, 6000, run("Find alerts", 20, bold=True)),
        words(6000, 5000, run("Write a part of an account, transaction or alert number, a currency, or a word from the facts, "
                              "for example circle. Then press Enter. To see all the alerts, make the box empty.", 10)),
        row(11000, 11000, zone(0, 11000, 31000, 11000, f"{wide(31000)} mode='type_in' param='{SEARCH}' type-v2='paramctrl'"),
            *(zone(31000 + i * 17000, 11000, 17000, 11000,
                   f"{wide(17000)} mode='checkdropdown' name='Results' param='{ref(n)}' type-v2='filter'")
              for i, n in enumerate(("Source", "Risk", "Alert status"))),
            view(82000, 11000, 18000, 11000, "Alerts found")),
        row(22000, 78000, view(0, 22000, 63000, 78000, "Results", wide(63000)),
            stack(63000, 22000, 37000, 78000, view(63000, 22000, 37000, 42000, "Alert details"),
                  view(63000, 64000, 37000, 36000, "Same accounts")), fixed=False))
    return {"Overview": overview, "Find alerts": find}


def actions():
    """A bar opens its alerts on the page Find alerts. A row shows its details."""
    bars = (("Risk levels", "Risk"), ("Sources", "Source"))
    # A filter action also opens its target page. This field has one value, so the action hides no alerts.
    # The link names the field. Without the link, Tableau filters on all the fields of the bar.
    expression = f"tsl:Find%20alerts?{quote(ref('All alerts'))}"
    links = "".join(
        f"<action caption='Open Find alerts ({name})' name='[Action{i}]'><activation auto-clear='false' type='on-select' />"
        f"<source dashboard='Overview' type='sheet' worksheet='{name}' />"
        f"<link caption='Open Find alerts' delimiter=',' escape='\\' expression='{expression}~s0=&lt;{ref('All alerts')}~na&gt;' "
        f"include-null='true' multi-select='true' url-escape='true' />"
        f"<command command='tsc:tsl-filter'><param name='target' value='Find alerts' /></command></action>"
        for i, (name, _) in enumerate(bars, 1))

    def fill(i, page, name, field, parameter):
        return (f"<edit-parameter-action caption='Use the selected {field.lower()} ({name})' name='[Action{i}]'>"
                f"<activation type='on-select' /><source dashboard='{page}' type='sheet' worksheet='{name}' />"
                f"<agg-type type='attr' /><clear-option type='do-nothing' value='s::' /><params>"
                f"<param name='source-field' value='{ref(field)}' /><param name='target-parameter' value='{parameter}' />"
                f"</params></edit-parameter-action>")

    searches = "".join(fill(i, "Overview", name, f"{field} search", SEARCH) for i, (name, field) in enumerate(bars, 3))
    details = "".join(fill(i, "Find alerts", name, "alertId", SELECTED) for i, name in enumerate(("Results", "Same accounts"), 5))
    return f"<actions>{links}{searches}{details}</actions>"


def workbook(first_alert):
    made, pages = sheets(first_alert), dashboards(first_alert)
    cards = ("<cards><edge name='left'><strip size='160'><card type='pages' /><card type='filters' />"
             "<card type='marks' /></strip></edge><edge name='top'><strip size='2147483647'><card type='columns' />"
             "</strip><strip size='2147483647'><card type='rows' /></strip><strip size='31'><card type='title' />"
             "</strip></edge></cards>")

    def page_window(name, body):
        views = "".join(f"<viewpoint name='{n}'><zoom type='{'fit-width' if n in ('Results', 'Same accounts') else 'entire-view'}' />"
                        "</viewpoint>" for n in made if f"name='{n}'" in body)
        first = " maximized='true'" if name == "Overview" else ""
        return (f"<window class='dashboard'{first} name='{name}'><viewpoints>{views}</viewpoints><active id='-1' />"
                f"{uid('window ' + name)}</window>")

    windows = "".join(f"<window class='worksheet' hidden='true' name='{n}'>{cards}{uid('window ' + n)}</window>" for n in made)
    return f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook original-version='18.1' source-build='2026.2.0 (20262.26.0528.2205)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
<document-format-change-manifest><SheetIdentifierTracking /><SortTagCleanup /><WindowsPersistSimpleIdentifiers /></document-format-change-manifest>
<preferences /><datasources>
<datasource hasconnection='false' inline='true' name='Parameters' version='18.1'><aliases enabled='yes' />{parameters(first_alert)}</datasource>
{datasource(first_alert)}</datasources>
{actions()}<worksheets>{"".join(made.values())}</worksheets>
<dashboards>{"".join(pages.values())}</dashboards>
<windows>{"".join(page_window(n, body) for n, body in pages.items())}{windows}</windows></workbook>"""


def build():
    """Put the workbook and its data in one file that Tableau can open."""
    alerts = cases.tables()["alerts"]
    # The page opens with an alert that has accounts, if there is one.
    ids = [*alerts.loc[alerts["sourceAccount"].notna(), "alertId"], *alerts["alertId"], ""]
    path = config.OUTPUT_DIR / "command_center.twbx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as file:
        file.writestr("command_center.twb", workbook(ids[0]))
        file.write(config.HYPER_DIR / "alerts.hyper", "Data/Extracts/alerts.hyper")
    return path
