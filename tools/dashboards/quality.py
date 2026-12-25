"""The quality dashboard (core decision 0089, point 7), in Spanish only
(the user's ruling of 2026-12-01: dashboards ship in Spanish), over
gold's rule charts (`v_chart_<id>`, the rows the core's chart SQL gives
for each cut). Read from top to bottom, as the user guide's
Formulaciones page orders them:

- three tiles for the chosen cut: its conformity, its IGCD, its records;
- conformity and IGCD over the last twelve cuts (section 4), one axis
  (both shares), not from zero as the guide says;
- rules with the lowest conformity (section 3) beside failures by
  dimension and severity (section 5, stacked by severity in one hue,
  lighter is lighter);
- fields with the most failures (section 6) beside fields with the
  lowest ICD (section 7);
- each chart's rows as a table beneath, for the figures behind the bars.

The dataset and cut filters (required, one choice, the newest cut first)
reach every chart; they offer only cuts whose run evaluated rules, and a
tab whose charts need something of the dataset says first which apply
(tools/dashboards/applies.py, core decision 0103). Generic: no organisation's names. Read by generate.py;
the texts people read are the only Spanish here.
"""

import uuid

import dimensions

# Fixed: an installation's links and the embedded records name them.
DASHBOARD_UUIDS = {"es": "6f0f5c2e-3b8e-4d61-9a57-2f1c8d7e4b10"}
# The languages shipped.
LANGS = ("es",)

# The bars draw the worst this many; the tables beneath hold all.
TOP = 15
# A rule's text in the table, at most this many characters (the whole
# text is in the bar's tooltip).
SHORT = 48

# The web's `charts.*` texts and the guide's names.
DIMENSIONS = {
    "es": {"completeness": "Completitud", "validity": "Validez", "uniqueness": "Unicidad",
           "accuracy": "Exactitud", "consistency": "Consistencia", "timeliness": "Oportunidad"},
}
SEVERITIES = {"es": {"blocking": "Bloqueante", "major": "Mayor", "minor": "Menor"}}
NONE = {"es": "(ninguna)"}

# One blue, light to dark by a failure's weight (an ordinal ramp, checked
# with the dataviz validator: monotone, the light end at 2.06:1).
SEVERITY_COLOURS = {"minor": "#84b9f3", "major": "#2370cd", "blocking": "#0e3d7e"}
# Conformity and the IGCD: two categorical slots, every line also named
# in the legend and its figures in the table beneath.
SERIES_COLOURS = {"conformity": "#257de0", "igcd": "#f47230"}
BAR_COLOUR = "#257de0"
# superset_config.py's one-colour categorical scheme, for bars whose series
# only carry their tooltip's text.
SINGLE_SCHEME = "qd_one_blue"

COLUMNS = {
    "es": {"dataset": "Conjunto de datos", "cut": "Corte", "for_cut": "Corte de la tendencia",
           "records": "Registros", "failures": "Fallos", "conformity": "Conformidad",
           "igcd": "IGCD", "rule": "Regla", "rule_text": "Descripción",
           "rule_hover": "Regla y descripción", "rule_text_short": "Descripción", "field": "Campo", "dimension": "Dimensión (clave)",
           "dimension_label": "Dimensión", "severity": "Severidad (clave)",
           "severity_label": "Severidad", "applies": "Aplica a", "rules": "Reglas",
           "icd": "ICD promedio", "worst_rank": "Orden (peor primero)"},
}

TEXTS = {
    "es": {
        "title": "Calidad de los datos", "filter_dataset": "Conjunto de datos",
        "filter_cut": "Corte",
        "tile_conformity": "Conformidad del corte", "tile_igcd": "IGCD del corte",
        "tile_records": "Registros evaluados",
        "tile_conformity_note": "Todos los fallos del corte sobre todas las aplicaciones de sus reglas.",
        "tile_igcd_note": "La media del ICD de las entidades (de los registros, sin llave de entidad).",
        "tile_records_note": "Los registros de la evaluación del corte.",
        "trend": "Conformidad e IGCD por corte",
        "trend_note": ("Los últimos doce cortes hasta el elegido. El eje vertical no empieza en "
                       "cero: mira la tabla antes de hablar de un cambio."),
        "rules": f"Reglas con menor conformidad (las {TOP} peores)",
        "rules_note": ("1 − fallos / aplica, por regla. Una regla que no aplicó a ningún registro "
                       "no tiene conformidad y queda fuera de las barras."),
        "dimensions": "Fallos por dimensión y severidad",
        "dimensions_note": ("Un registro que falla tres reglas cuenta tres. Primero los "
                            "bloqueantes y mayores."),
        "fields": f"Campos con más fallos (los {TOP} primeros)",
        "fields_note": "Los fallos de las reglas que revisan cada campo (su `field`).",
        "icd": f"Campos con menor ICD (los {TOP} más bajos)",
        "icd_note": ("El ICD medio de cada campo sobre los registros en que lo tiene; pondera la "
                     "severidad y, en los campos que caducan, la antigüedad."),
        "trend_table": "Conformidad e IGCD por corte (tabla)",
        "rules_table": "Conformidad por regla (tabla)",
        "dimensions_table": "Fallos por dimensión y severidad (tabla)",
        "fields_table": "Fallos por campo (tabla)",
        "icd_table": "ICD por campo (tabla)",
    },
}

V, D, B, F = "VARCHAR", "DATE", "BIGINT", "DOUBLE"
KEYS = [("dataset", V), ("cut", D)]
# Per dataset: its view, its columns (as the dataset shows them) and the
# SELECT's expressions for the ones the view does not have.
TABLES = {
    "trend": ("v_chart_trend_by_cut", "for_cut",
              [("for_cut", D), ("records", B), ("failures", B), ("conformity", F), ("igcd", F)]),
    "rules": ("v_chart_conformity_by_rule", None,
              [("rule", V), ("rule_text", V), ("rule_hover", V), ("rule_text_short", V),
               ("field", V), ("dimension", V), ("dimension_label", V),
               ("severity", V), ("severity_label", V), ("applies", B), ("failures", B),
               ("conformity", F), ("worst_rank", B)]),
    "dimensions": ("v_chart_failures_by_dimension", None,
                   [("dimension", V), ("dimension_label", V), ("severity", V),
                    ("severity_label", V), ("rules", B), ("applies", B), ("failures", B)]),
    "fields": ("v_chart_failures_by_field", None,
               [("field", V), ("rules", B), ("applies", B), ("failures", B),
                ("worst_rank", B)]),
    "icd": ("v_chart_lowest_icd", None, [("field", V), ("icd", F), ("worst_rank", B)]),
}
# Native filters wrap a dataset's query, so a rank is per dataset and cut.
PER = "PARTITION BY dataset, cut"
RANKS = {
    "rules": f"row_number() OVER ({PER} ORDER BY conformity ASC NULLS LAST, rule)",
    "fields": f"row_number() OVER ({PER} ORDER BY failures DESC, field)",
    "icd": f"row_number() OVER ({PER} ORDER BY icd ASC, field)",
}


def case(column, names, none):
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in names.items())
    return f"coalesce(CASE {column} {whens} ELSE {column} END, '{none}')"


def select(lang, key):
    view, _, cols = TABLES[key]
    exprs = []
    for c, _ in KEYS + cols:
        if c == "dimension_label":
            exprs.append(case("dimension", DIMENSIONS[lang], NONE[lang]) + " AS dimension_label")
        elif c == "severity_label":
            exprs.append(case("severity", SEVERITIES[lang], NONE[lang]) + " AS severity_label")
        elif c == "rule_hover":
            # The bar's series: its tooltip names the rule and its text.
            exprs.append("rule || coalesce(' · ' || rule_text, '') AS rule_hover")
        elif c == "rule_text_short":
            exprs.append(f"CASE WHEN length(rule_text) > {SHORT} "
                         f"THEN substr(rule_text, 1, {SHORT - 1}) || '…' "
                         "ELSE rule_text END AS rule_text_short")
        elif c == "worst_rank":
            exprs.append(f"{RANKS[key]} AS worst_rank")
        else:
            exprs.append(c)
    return "SELECT " + ",\n  ".join(exprs) + f"\nFROM quality_gold.{view}"


def datasets():
    out = []
    for lang in LANGS:
        for key, (_, dttm, cols) in TABLES.items():
            out.append({"key": f"{key}_{lang}", "name": f"qd_quality_{key}_{lang}",
                        "sql": select(lang, key), "dttm": dttm,
                        "columns": [(c, ty, COLUMNS[lang][c]) for c, ty in KEYS + cols]})
    return out


def label_colours(lang):
    c = COLUMNS[lang]
    out = {SEVERITIES[lang][k]: v for k, v in SEVERITY_COLOURS.items()}
    out.update({c[k]: v for k, v in SERIES_COLOURS.items()})
    return out


# The summary tab's rows; the rest of rule_charts' go to the rules' tab.
SUMMARY_ROWS = ("tiles", "trend", "trend_table")
# The dashboard's tabs, in order (the user's ruling of 2026-12-02).
TABS = {"es": [("summary", "Resumen"), ("dimensions", "Dimensiones"),
               ("rules", "Reglas y campos"), ("entity", "Entidad"), ("sfc", "SFC"),
               ("groups", "Grupos y colas")]}


def dashboards():
    return [{"lang": lang, "slug": f"qd-quality-{lang}", "uuid": DASHBOARD_UUIDS[lang],
             "filter_dataset": f"runs_{lang}", "filter_sort_metric": "opens_first",
             "filter_cut_sort_metric": "cut_first",
             "texts": TEXTS[lang], "tabs": TABS[lang],
             "label_colors": {**label_colours(lang), **entity_module().label_colours(lang),
                              **groups_module().label_colours(lang),
                              **sfc_module().label_colours(lang)}}
            for lang in LANGS]


def entity_module():
    """tools/dashboards/entity.py, which builds on this module."""
    import entity

    return entity


def groups_module():
    """tools/dashboards/groups.py, which builds on this module."""
    import groups

    return groups


def sfc_module():
    """tools/dashboards/sfc.py, which builds on this module."""
    import sfc

    return sfc


def emails_module():
    """tools/dashboards/emails.py, which builds on this module."""
    import emails

    return emails


def applies_module():
    """tools/dashboards/applies.py, which builds on this module."""
    import applies

    return applies


def metric(expr, label):
    return {"expressionType": "SQL", "sqlExpression": expr, "label": label,
            "hasCustomLabel": True,
            "optionName": "metric_" + str(uuid.uuid5(uuid.NAMESPACE_URL, expr + label))[:8]}


def where(expr):
    return {"expressionType": "SQL", "sqlExpression": expr, "clause": "WHERE", "isExtra": False,
            "filterOptionName": "filter_" + str(uuid.uuid5(uuid.NAMESPACE_URL, expr))[:8]}


def tile(expr, label, fmt):
    return {"viz_type": "big_number_total", "metric": metric(expr, label),
            "adhoc_filters": [where("for_cut = cut")], "header_font_size": 0.4,
            "subtitle": "", "subtitle_font_size": 0.15, "y_axis_format": fmt,
            "show_metric_name": False, "force_timestamp_formatting": False,
            "time_format": "smart_date", "currency_format": {}}


def trend(lang):
    c = COLUMNS[lang]
    return {"viz_type": "echarts_timeseries_line", "x_axis": "for_cut", "time_grain_sqla": "P1D",
            "metrics": [metric("MAX(conformity)", c["conformity"]),
                        metric("MAX(igcd)", c["igcd"])],
            "groupby": [], "adhoc_filters": [], "row_limit": 10000, "x_axis_sort_asc": True,
            "seriesType": "line", "show_value": False, "markerEnabled": True, "markerSize": 8,
            "show_legend": True, "legendType": "plain", "legendOrientation": "top",
            "x_axis_title": "", "x_axis_title_margin": 15, "y_axis_title": "",
            "y_axis_title_margin": 15, "y_axis_title_position": "Left", "y_axis_format": ".1%",
            "y_axis_bounds": [None, None], "truncateYAxis": True,
            "x_axis_time_format": "%Y-%m-%d", "rich_tooltip": True,
            "tooltipTimeFormat": "%Y-%m-%d", "truncateXAxis": True, "zoomable": False,
            "comparison_type": "values", "forecastEnabled": False,
            "color_scheme": "supersetColors"}


def bars(category, expr, label, filters, fmt, share, top, groupby=None, hover=None):
    """Horizontal bars, one per category, the most important at the top
    (`top`: "low" for the lowest value, "high" for the highest), value
    labels on; a share's axis is 0-100 %, a count's from zero. ECharts
    draws a horizontal bar chart's first category at the bottom, so the
    order is the reverse of the reading order. `groupby` stacks the bars by
    that column, with a legend; `hover` instead makes one series per bar
    named by that column, in one colour and without a legend, so its
    tooltip shows that column's text (a bar's tooltip shows only series
    names and values)."""
    series = groupby or hover
    return {"viz_type": "echarts_timeseries_bar", "x_axis": category,
            "metrics": [metric(expr, label)], "groupby": [series] if series else [],
            "adhoc_filters": filters, "row_limit": 10000, "orientation": "horizontal",
            # With series, the bars sort by their total ("sum"), else by the metric.
            "x_axis_sort": "sum" if series else label, "x_axis_sort_asc": top == "high",
            "stack": "Stack" if series else None, "show_value": True,
            "only_total": bool(series), "show_legend": bool(groupby),
            "legendType": "plain", "legendOrientation": "top",
            "sort_series_type": "name", "sort_series_ascending": True,
            "x_axis_title": "", "x_axis_title_margin": 15, "y_axis_title": "",
            "y_axis_title_margin": 15, "y_axis_title_position": "Left",
            "y_axis_format": fmt, "y_axis_bounds": [0, 1] if share else [0, None],
            "truncateYAxis": True, "xAxisLabelRotation": 0, "truncateXAxis": True,
            "rich_tooltip": not hover, "zoomable": False, "comparison_type": "values",
            "forecastEnabled": False,
            "color_scheme": SINGLE_SCHEME if hover else "supersetColors"}


def table(columns, order, formats):
    return {"viz_type": "table", "query_mode": "raw", "all_columns": columns,
            "order_by_cols": [f'["{c}", {str(asc).lower()}]' for c, asc in order],
            "groupby": [], "metrics": [], "percent_metrics": [], "adhoc_filters": [],
            "row_limit": 10000, "server_page_length": 20, "server_pagination": False,
            "include_search": True, "show_cell_bars": True, "table_timestamp_format": "%Y-%m-%d",
            "column_config": {c: {"d3NumberFormat": f} for c, f in formats.items()}}


def charts(lang):
    """The dashboard's charts in order, each with its tab, row and size (a
    row is 12 wide; a height unit is 8 px): the summary's, the quality
    dimensions' (tools/dashboards/dimensions.py), the rules' with the
    profiling's, the entity's (tools/dashboards/entity.py), the SFC's
    (tools/dashboards/sfc.py) and the groups' and queues'
    (tools/dashboards/groups.py); the tabs after the summary and the
    rules' open with which of their charts apply, and the rules' e-mail
    section (tools/dashboards/emails.py) after its own
    (tools/dashboards/applies.py)."""
    own = rule_charts(lang)
    applies = applies_module()
    summary = applies.charts(lang, "summary") + [
        {**ch, "tab": "summary"} for ch in own if ch["row"] in SUMMARY_ROWS]
    rules = [{**ch, "tab": "rules"} for ch in own if ch["row"] not in SUMMARY_ROWS]
    dims = applies.charts(lang, "dimensions") + [
        {**ch, "key": "dim_" + ch["key"], "tab": "dimensions"} for ch in dimensions.charts(lang)]
    more = entity_module().charts(lang)
    profiling = [ch for ch in more if ch["tab"] == "rules"]
    mail = applies.charts(lang, "rules") + emails_module().charts(lang)
    entity = applies.charts(lang, "entity") + [ch for ch in more if ch["tab"] == "entity"]
    late = groups_module().charts(lang)
    sfc = applies.charts(lang, "sfc") + sfc_module().charts(lang)
    grouped = applies.charts(lang, "groups") + [ch for ch in late if ch["tab"] == "groups"]
    return summary + dims + rules + profiling + mail + entity + sfc + grouped


def rule_charts(lang):
    """The summary's and the rules' charts in order."""
    t, c = TEXTS[lang], COLUMNS[lang]
    ds = {k: f"{k}_{lang}" for k in TABLES}
    top = where(f"worst_rank <= {TOP}")

    def ch(key, dataset, row, width, height, params, title=None, note=None):
        return {"key": key, "title": title or t[key], "description": note,
                "dataset": ds[dataset], "row": row, "width": width, "height": height,
                "params": params}

    return [
        ch("tile_conformity", "trend", "tiles", 4, 26,
           tile("MAX(conformity)", c["conformity"], ".1%"), note=t["tile_conformity_note"]),
        ch("tile_igcd", "trend", "tiles", 4, 26, tile("MAX(igcd)", c["igcd"], ".3f"),
           note=t["tile_igcd_note"]),
        ch("tile_records", "trend", "tiles", 4, 26, tile("MAX(records)", c["records"], ",d"),
           note=t["tile_records_note"]),
        ch("trend", "trend", "trend", 12, 60, trend(lang), note=t["trend_note"]),
        ch("rules", "rules", "rules", 6, 80,
           bars("rule", "MIN(conformity)", c["conformity"],
                [top, where("conformity IS NOT NULL")], ".1%", True, "low", hover="rule_hover"),
           note=t["rules_note"]),
        ch("dimensions", "dimensions", "rules", 6, 80,
           bars("dimension_label", "SUM(failures)", c["failures"], [], ",d", False, "high",
                groupby="severity_label"),
           note=t["dimensions_note"]),
        ch("fields", "fields", "fields", 6, 80,
           bars("field", "SUM(failures)", c["failures"], [top], ",d", False, "high"),
           note=t["fields_note"]),
        ch("icd", "icd", "fields", 6, 80,
           bars("field", "MIN(icd)", c["icd"], [top], ".3f", True, "low"), note=t["icd_note"]),
        ch("rules_table", "rules", "rules_table", 12, 60,
           table(["rule", "rule_text_short", "field", "dimension_label", "severity_label",
                  "applies", "failures", "conformity"], [("worst_rank", True)],
                 {"conformity": ".1%"})),
        ch("dimensions_table", "dimensions", "detail", 4, 50,
           table(["dimension_label", "severity_label", "rules", "applies", "failures"],
                 [("failures", False), ("dimension_label", True)], {})),
        ch("fields_table", "fields", "detail", 4, 50,
           table(["field", "rules", "applies", "failures"], [("worst_rank", True)], {})),
        ch("trend_table", "trend", "trend_table", 12, 40,
           table(["for_cut", "records", "failures", "conformity", "igcd"], [("for_cut", False)],
                 {"conformity": ".1%", "igcd": ".4f"})),
        ch("icd_table", "icd", "detail", 4, 50,
           table(["field", "icd"], [("worst_rank", True)], {"icd": ".4f"})),
    ]
