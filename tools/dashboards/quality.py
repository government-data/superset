"""The quality dashboards (core decision 0089, point 7), one per language,
over gold's rule charts (`v_chart_<id>`, the rows the core's chart SQL
gives for each cut). Read from top to bottom, as the user guide's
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
reach every chart. Generic: no organisation's names. Read by generate.py;
the texts people read are the only Spanish here.
"""

import uuid

# Fixed: an installation's links and the embedded records name them.
DASHBOARD_UUIDS = {"es": "6f0f5c2e-3b8e-4d61-9a57-2f1c8d7e4b10",
                   "en": "a3d9e1b4-7c25-4f80-b6e2-91d4c0f7a5e3"}

# The bars draw the worst this many; the tables beneath hold all.
TOP = 15

# The web's `charts.*` texts and the guide's names.
DIMENSIONS = {
    "en": {"completeness": "Completeness", "validity": "Validity", "uniqueness": "Uniqueness",
           "accuracy": "Accuracy", "consistency": "Consistency", "timeliness": "Timeliness"},
    "es": {"completeness": "Completitud", "validity": "Validez", "uniqueness": "Unicidad",
           "accuracy": "Exactitud", "consistency": "Consistencia", "timeliness": "Oportunidad"},
}
SEVERITIES = {"en": {"blocking": "Blocking", "major": "Major", "minor": "Minor"},
              "es": {"blocking": "Bloqueante", "major": "Mayor", "minor": "Menor"}}
NONE = {"en": "(none)", "es": "(ninguna)"}

# One blue, light to dark by a failure's weight (an ordinal ramp, checked
# with the dataviz validator: monotone, the light end at 2.06:1).
SEVERITY_COLOURS = {"minor": "#84b9f3", "major": "#2370cd", "blocking": "#0e3d7e"}
# Conformity and the IGCD: two categorical slots, every line also named
# in the legend and its figures in the table beneath.
SERIES_COLOURS = {"conformity": "#257de0", "igcd": "#f47230"}
BAR_COLOUR = "#257de0"

COLUMNS = {
    "en": {"dataset": "Dataset", "cut": "Cut", "for_cut": "Cut of the trend",
           "records": "Records", "failures": "Failures", "conformity": "Conformity",
           "igcd": "IGCD", "rule": "Rule", "field": "Field", "dimension": "Dimension (key)",
           "dimension_label": "Dimension", "severity": "Severity (key)",
           "severity_label": "Severity", "applies": "Applies to", "rules": "Rules",
           "icd": "Mean ICD", "worst_rank": "Rank (worst first)"},
    "es": {"dataset": "Conjunto de datos", "cut": "Corte", "for_cut": "Corte de la tendencia",
           "records": "Registros", "failures": "Fallos", "conformity": "Conformidad",
           "igcd": "IGCD", "rule": "Regla", "field": "Campo", "dimension": "Dimensión (clave)",
           "dimension_label": "Dimensión", "severity": "Severidad (clave)",
           "severity_label": "Severidad", "applies": "Aplica a", "rules": "Reglas",
           "icd": "ICD promedio", "worst_rank": "Orden (peor primero)"},
}

TEXTS = {
    "en": {
        "title": "Data quality", "filter_dataset": "Dataset", "filter_cut": "Cut",
        "tile_conformity": "Conformity of the cut", "tile_igcd": "IGCD of the cut",
        "tile_records": "Records evaluated",
        "tile_conformity_note": "All the cut's failures over all its rules' applications.",
        "tile_igcd_note": "The mean ICD of the entities (of the records without an entity key).",
        "tile_records_note": "The records of the cut's evaluation.",
        "trend": "Conformity and IGCD by cut",
        "trend_note": ("The last 12 cuts up to the chosen one. The axis does not start at zero: "
                       "read the table before speaking of a change."),
        "rules": f"Rules with the lowest conformity (worst {TOP})",
        "rules_note": ("1 − failures / applies per rule. A rule that applied to no record has no "
                       "conformity and is left out of the bars."),
        "dimensions": "Failures by dimension and severity",
        "dimensions_note": "A record failing three rules counts three. Blocking and major first.",
        "fields": f"Fields with the most failures (top {TOP})",
        "fields_note": "The failures of the rules that check each field (their `field`).",
        "icd": f"Fields with the lowest ICD (lowest {TOP})",
        "icd_note": ("Each field's mean ICD over the records where it has one; it weighs severity "
                     "and, for fields that expire, their age."),
        "trend_table": "Conformity and IGCD by cut (table)",
        "rules_table": "Conformity by rule (table)",
        "dimensions_table": "Failures by dimension and severity (table)",
        "fields_table": "Failures by field (table)",
        "icd_table": "ICD by field (table)",
    },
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
              [("rule", V), ("field", V), ("dimension", V), ("dimension_label", V),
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
        elif c == "worst_rank":
            exprs.append(f"{RANKS[key]} AS worst_rank")
        else:
            exprs.append(c)
    return "SELECT " + ",\n  ".join(exprs) + f"\nFROM quality_gold.{view}"


def datasets():
    out = []
    for lang in ("en", "es"):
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


def dashboards():
    return [{"lang": lang, "slug": f"qd-quality-{lang}", "uuid": DASHBOARD_UUIDS[lang],
             "filter_dataset": f"trend_{lang}", "texts": TEXTS[lang],
             "label_colors": label_colours(lang)} for lang in ("es", "en")]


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


def bars(category, expr, label, filters, fmt, share, asc, groupby=None):
    """Horizontal bars, one per category, value labels on; a share's axis
    is 0-100 %, a count's from zero."""
    return {"viz_type": "echarts_timeseries_bar", "x_axis": category,
            "metrics": [metric(expr, label)], "groupby": [groupby] if groupby else [],
            "adhoc_filters": filters, "row_limit": 10000, "orientation": "horizontal",
            "x_axis_sort": label, "x_axis_sort_asc": asc, "stack": "Stack" if groupby else None,
            "show_value": True, "only_total": bool(groupby), "show_legend": bool(groupby),
            "legendType": "plain", "legendOrientation": "top",
            "sort_series_type": "name", "sort_series_ascending": True,
            "x_axis_title": "", "x_axis_title_margin": 15, "y_axis_title": "",
            "y_axis_title_margin": 15, "y_axis_title_position": "Left",
            "y_axis_format": fmt, "y_axis_bounds": [0, 1] if share else [0, None],
            "truncateYAxis": True, "xAxisLabelRotation": 0, "truncateXAxis": True,
            "rich_tooltip": True, "zoomable": False, "comparison_type": "values",
            "forecastEnabled": False, "color_scheme": "supersetColors"}


def table(columns, order, formats):
    return {"viz_type": "table", "query_mode": "raw", "all_columns": columns,
            "order_by_cols": [f'["{c}", {str(asc).lower()}]' for c, asc in order],
            "groupby": [], "metrics": [], "percent_metrics": [], "adhoc_filters": [],
            "row_limit": 10000, "server_page_length": 20, "server_pagination": False,
            "include_search": True, "show_cell_bars": True, "table_timestamp_format": "%Y-%m-%d",
            "column_config": {c: {"d3NumberFormat": f} for c, f in formats.items()}}


def charts(lang):
    """The dashboard's charts in order, with their row and size (a row is
    12 wide; a height unit is 8 px)."""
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
                [top, where("conformity IS NOT NULL")], ".1%", True, True),
           note=t["rules_note"]),
        ch("dimensions", "dimensions", "rules", 6, 80,
           bars("dimension_label", "SUM(failures)", c["failures"], [], ",d", False, True,
                groupby="severity_label"),
           note=t["dimensions_note"]),
        ch("fields", "fields", "fields", 6, 80,
           bars("field", "SUM(failures)", c["failures"], [top], ",d", False, False),
           note=t["fields_note"]),
        ch("icd", "icd", "fields", 6, 80,
           bars("field", "MIN(icd)", c["icd"], [top], ".3f", True, True), note=t["icd_note"]),
        ch("rules_table", "rules", "rules_table", 12, 60,
           table(["rule", "field", "dimension_label", "severity_label", "applies", "failures",
                  "conformity"], [("worst_rank", True)], {"conformity": ".1%"})),
        ch("dimensions_table", "dimensions", "detail", 6, 50,
           table(["dimension_label", "severity_label", "rules", "applies", "failures"],
                 [("failures", False), ("dimension_label", True)], {})),
        ch("fields_table", "fields", "detail", 6, 50,
           table(["field", "rules", "applies", "failures"], [("worst_rank", True)], {})),
        ch("trend_table", "trend", "detail_2", 6, 50,
           table(["for_cut", "records", "failures", "conformity", "igcd"], [("for_cut", False)],
                 {"conformity": ".1%", "igcd": ".4f"})),
        ch("icd_table", "icd", "detail_2", 6, 50,
           table(["field", "icd"], [("worst_rank", True)], {"icd": ".4f"})),
    ]
