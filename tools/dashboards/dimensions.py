"""The quality dimensions' dashboards (core decision 0095, point 3.5), one
per language shipped (`LANGS`: Spanish only), read from top to bottom:

- six tiles, one per dimension: the dataset's value for the chosen cut
  (the plain mean of its fields), coloured by band;
- the fields table: one row per field measured, worst first, one column
  per dimension the dataset measures (with how many fields it measures),
  each cell a percentage coloured by band, empty where the field is not
  measured in that dimension, and the kind (validity, accuracy) beside the
  field;
- one small line per dimension over the last twelve cuts, 0-100 %;
- the counts behind every value, last.

Completeness is a share missing, never 1 - x: its tile, cells and panel
are labelled "lower is better" and coloured the other way (green at 0 %).
Generic: no organisation's names. Read by generate.py; the texts people
read are the only Spanish here.
"""

import uuid

# The languages shipped: Spanish only (the user's ruling of 2026-12-01).
LANGS = ("es",)
# Fixed: an installation's links and the embedded records name them.
DASHBOARD_UUIDS = {"es": "ee42502e-e1dc-4396-aa25-509e6944c6a8",
                   "en": "d0ef0d4a-7422-4c74-a424-622a795950cd"}

# The guide's order and names (the user guide's dimensions page).
ORDER = ("completeness", "validity", "uniqueness", "accuracy", "consistency", "timeliness")
DIMENSIONS = {
    "en": {"completeness": "Missing (completeness)", "validity": "Validity",
           "uniqueness": "Uniqueness", "accuracy": "Accuracy", "consistency": "Consistency",
           "timeliness": "Timeliness"},
    "es": {"completeness": "Faltantes (completitud)", "validity": "Validez",
           "uniqueness": "Unicidad", "accuracy": "Precisión", "consistency": "Consistencia",
           "timeliness": "Oportunidad"},
}
# The kinds a measure names (validity's kinds, accuracy's pair).
KINDS = {
    "en": {"document": "document", "name": "name", "phone": "phone", "email": "email",
           "date": "date", "financial": "financial", "income": "income", "expenses": "expenses"},
    "es": {"document": "documento", "name": "nombre", "phone": "teléfono",
           "email": "correo electrónico", "date": "fecha", "financial": "financiero",
           "income": "ingresos", "expenses": "egresos"},
}

# Bands: where higher is better, below 80 % is bad and from 95 % good; for
# the share missing, up to 5 % is good and above 20 % bad.
HIGHER_BANDS = (0.80, 0.95)
LOWER_BANDS = (0.05, 0.20)
CELL = {"bad": "#f4a6a0", "warn": "#fee08b", "good": "#b5dfa0"}
TEXT = {"bad": "#c0392b", "warn": "#a15c00", "good": "#1a7f37"}

COLUMNS = {
    "en": {"dataset": "Dataset", "cut": "Cut", "field": "Field", "dimension": "Dimension (key)",
           "dimension_label": "Dimension", "kind": "Kind (key)", "kind_label": "Kind",
           "field_kinds": "Kind (validity, accuracy)", "worst_rank": "Rank (worst first)",
           "fields_label": "Fields measured", "n": "N (records)", "hits": "Counted",
           "hits_2": "Counted (expenses above income)", "sum_a": "ΣA", "sum_b": "ΣB",
           "value": "Value", "lower_better": "Lower is better", "for_cut": "Cut of the trend",
           "fields": "Fields measured"},
    "es": {"dataset": "Conjunto de datos", "cut": "Corte", "field": "Campo",
           "dimension": "Dimensión (clave)", "dimension_label": "Dimensión",
           "kind": "Tipo (clave)", "kind_label": "Tipo",
           "field_kinds": "Tipo (validez, precisión)",
           "worst_rank": "Orden (peor primero)", "fields_label": "Campos medidos",
           "n": "N (registros)", "hits": "Contados",
           "hits_2": "Contados (egresos mayores que ingresos)", "sum_a": "ΣA", "sum_b": "ΣB",
           "value": "Valor", "lower_better": "Más bajo es mejor",
           "for_cut": "Corte de la tendencia", "fields": "Campos medidos"},
}

TEXTS = {
    "en": {
        "title": "Quality dimensions", "filter_dataset": "Dataset", "filter_cut": "Cut",
        "higher": "Higher is better", "lower": "Lower is better",
        "missing_tile": "Missing (completeness) — lower is better",
        "fields_word": "fields", "value": "Value",
        "fields": "Fields per dimension, worst first",
        "fields_note": ("One row per field measured; an empty cell is a dimension the field is "
                        "not measured in. Green from 95 %, red below 80 %; for Missing "
                        "(completeness), lower is better: green up to 5 %, red above 20 %."),
        "trend": "{} over the last 12 cuts",
        "missing_trend": "Missing (completeness) over the last 12 cuts — lower is better",
        "higher_note": "Share of the records that meet the dimension: 100 % is best.",
        "lower_note": "Share of the records with the field empty: lower is better, 0 % is best.",
        "tile_note": "The dataset's value for the cut: the plain mean of its fields.",
        "table": "Counts per field and dimension (detail)",
        "table_note": "The counts behind each value, so it can be checked by hand.",
    },
    "es": {
        "title": "Dimensiones de calidad", "filter_dataset": "Conjunto de datos",
        "filter_cut": "Corte", "higher": "Más alto es mejor", "lower": "Más bajo es mejor",
        "missing_tile": "Faltantes (completitud) — más bajo es mejor",
        "fields_word": "campos", "value": "Valor",
        "fields": "Campos por dimensión, el peor primero",
        "fields_note": ("Una fila por campo medido; una celda vacía es una dimensión en la que "
                        "el campo no se mide. Verde desde 95 %, rojo por debajo de 80 %; en "
                        "Faltantes (completitud) más bajo es mejor: verde hasta 5 %, rojo por "
                        "encima de 20 %."),
        "trend": "{} en los últimos 12 cortes",
        "missing_trend": "Faltantes (completitud) en los últimos 12 cortes — más bajo es mejor",
        "higher_note": "Proporción de registros que cumplen la dimensión: 100 % es lo mejor.",
        "lower_note": "Proporción de registros con el campo vacío: más bajo es mejor, 0 % es lo mejor.",
        "tile_note": "El valor del conjunto en el corte: la media simple de sus campos.",
        "table": "Conteos por campo y dimensión (detalle)",
        "table_note": "Los conteos detrás de cada valor, para comprobarlo a mano.",
    },
}

BY_FIELD = [("dataset", "VARCHAR"), ("cut", "DATE"), ("field", "VARCHAR"), ("dimension", "VARCHAR"),
            ("dimension_label", "VARCHAR"), ("kind", "VARCHAR"), ("kind_label", "VARCHAR"),
            ("field_kinds", "VARCHAR"), ("worst_rank", "BIGINT"), ("fields_label", "VARCHAR"),
            ("n", "BIGINT"), ("hits", "BIGINT"), ("hits_2", "BIGINT"), ("sum_a", "DOUBLE"),
            ("sum_b", "DOUBLE"), ("value", "DOUBLE"), ("lower_better", "BOOLEAN")]
BY_CUT = [("dataset", "VARCHAR"), ("cut", "DATE"), ("for_cut", "DATE"), ("dimension", "VARCHAR"),
          ("dimension_label", "VARCHAR"), ("fields", "BIGINT"), ("value", "DOUBLE"),
          ("lower_better", "BOOLEAN")]


def case(column, names):
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in names.items())
    return f"CASE {column} {whens} ELSE {column} END"


def by_field_sql(lang):
    """The run's values with, per field, its kinds and its rank (worst
    first: the lowest value, the share missing read as 1 - x only to rank),
    and per dimension how many fields it measures. Native filters wrap
    this query, so every window is per dataset and cut."""
    per = "PARTITION BY dataset, cut"
    kinds = (f"array_join(array_distinct(filter(array_agg(CASE WHEN kind_label IS NOT NULL "
             f"THEN dimension_label || ': ' || kind_label END) OVER ({per}, field), "
             f"x -> x IS NOT NULL)), '; ')")
    return (
        "SELECT dataset, cut, field, dimension, dimension_label, kind, kind_label,\n"
        "  coalesce(field_kinds, '') AS field_kinds,\n"
        f"  dense_rank() OVER ({per} ORDER BY field_worst ASC NULLS LAST, field) AS worst_rank,\n"
        f"  CAST(dimension_fields AS VARCHAR) || ' {TEXTS[lang]['fields_word']}' AS fields_label,\n"
        "  n, hits, hits_2, sum_a, sum_b, value, lower_better\n"
        "FROM (\n"
        f"  SELECT v.*, min(score) OVER ({per}, field) AS field_worst,\n"
        f"    {kinds} AS field_kinds,\n"
        f"    count(value) OVER ({per}, dimension) AS dimension_fields\n"
        "  FROM (\n"
        "    SELECT dataset, cut, field, dimension,\n"
        f"      {case('dimension', DIMENSIONS[lang])} AS dimension_label, kind,\n"
        f"      {case('kind', KINDS[lang])} AS kind_label, n, hits, hits_2, sum_a, sum_b, value,\n"
        "      lower_better,\n"
        "      CASE WHEN coalesce(lower_better, false) THEN 1 - value ELSE value END AS score\n"
        "    FROM quality_gold.v_chart_dimensions_by_field\n"
        "  ) v\n"
        ") w")


def by_cut_sql(lang):
    select = ", ".join(f"{case('dimension', DIMENSIONS[lang])} AS dimension_label"
                       if c == "dimension_label" else c for c, _ in BY_CUT)
    return f"SELECT {select}\nFROM quality_gold.v_chart_dimensions_by_cut"


def datasets():
    """Per language, one dataset per chart table (the current run of each
    cut), with the names in that language."""
    out = []
    for lang in LANGS:
        for key, sql, cols, dttm in (("by_field", by_field_sql(lang), BY_FIELD, None),
                                     ("by_cut", by_cut_sql(lang), BY_CUT, "for_cut")):
            out.append({"key": f"{key}_{lang}", "name": f"qd_dimensions_{key}_{lang}",
                        "sql": sql, "dttm": dttm,
                        "columns": [(c, ty, COLUMNS[lang][c]) for c, ty in cols]})
    return out


def dashboards():
    return [{"lang": lang, "slug": f"qd-dimensions-{lang}", "uuid": DASHBOARD_UUIDS[lang],
             "filter_dataset": f"by_field_{lang}", "texts": TEXTS[lang]} for lang in LANGS]


def metric(expr, label):
    return {"expressionType": "SQL", "sqlExpression": expr, "label": label,
            "hasCustomLabel": True,
            "optionName": "metric_" + str(uuid.uuid5(uuid.NAMESPACE_URL, expr + label))[:8]}


def where(expr):
    return {"expressionType": "SQL", "sqlExpression": expr, "clause": "WHERE", "isExtra": False,
            "filterOptionName": "filter_" + str(uuid.uuid5(uuid.NAMESPACE_URL, expr))[:8]}


def bands(column, lower, colours):
    """Solid colours by band for `column` (a metric's label, or a column
    value of a pivot's cell), each value in exactly one band."""
    def rule(colour, op, **target):
        return {"column": column, "colorScheme": colours[colour], "operator": op,
                "useGradient": False, **target}
    if lower:
        good, bad = LOWER_BANDS
        return [rule("good", "≤", targetValue=good),
                rule("warn", "< x ≤", targetValueLeft=good, targetValueRight=bad),
                rule("bad", ">", targetValue=bad)]
    bad, good = HIGHER_BANDS
    return [rule("bad", "<", targetValue=bad),
            rule("warn", "≤ x <", targetValueLeft=bad, targetValueRight=good),
            rule("good", "≥", targetValue=good)]


def tile(lang, dim):
    t, label = TEXTS[lang], DIMENSIONS[lang][dim]
    lower = dim == "completeness"
    return {"viz_type": "big_number_total", "metric": metric("AVG(value)", label),
            "adhoc_filters": [where(f"dimension = '{dim}'"), where("for_cut = cut")],
            "header_font_size": 0.4, "subtitle": t["lower" if lower else "higher"],
            "subtitle_font_size": 0.15, "y_axis_format": ".1%", "show_metric_name": False,
            "conditional_formatting": bands(label, lower, TEXT), "force_timestamp_formatting": False,
            "time_format": "smart_date", "currency_format": {}}


def fields_table(lang):
    """Rows: rank, field, kinds; columns: the dimensions present, each with
    how many fields it measures; cells: the value, coloured by band (the
    completeness column's bands after the others', so they win there)."""
    value = TEXTS[lang]["value"]
    return {"viz_type": "pivot_table_v2", "groupbyRows": ["worst_rank", "field", "field_kinds"],
            "groupbyColumns": ["dimension_label", "fields_label"],
            "metrics": [metric("AVG(value)", value)], "metricsLayout": "COLUMNS",
            "adhoc_filters": [], "row_limit": 10000, "series_limit": 0,
            "aggregateFunction": "Average", "rowTotals": False, "colTotals": False,
            "rowSubTotals": False, "colSubTotals": False, "transposePivot": False,
            "combineMetric": False, "valueFormat": ".1%", "date_format": "smart_date",
            "rowOrder": "key_a_to_z", "colOrder": "key_a_to_z", "currency_format": {},
            "allow_render_html": False,
            "conditional_formatting": (bands(value, False, CELL)
                                       + bands(DIMENSIONS[lang]["completeness"], True, CELL))}


def trend(lang, dim):
    label = DIMENSIONS[lang][dim]
    return {"viz_type": "echarts_timeseries_line", "x_axis": "for_cut", "time_grain_sqla": "P1D",
            "metrics": [metric("AVG(value)", label)], "groupby": [],
            "adhoc_filters": [where(f"dimension = '{dim}'")], "row_limit": 10000,
            "x_axis_sort_asc": True, "seriesType": "line", "show_value": False,
            "markerEnabled": True, "markerSize": 8, "show_legend": False, "x_axis_title": "",
            "x_axis_title_margin": 15, "y_axis_title": "", "y_axis_title_margin": 15,
            "y_axis_title_position": "Left", "y_axis_format": ".0%", "y_axis_bounds": [0, 1],
            "truncateYAxis": True, "x_axis_time_format": "%Y-%m-%d", "rich_tooltip": True,
            "tooltipTimeFormat": "%Y-%m-%d", "truncateXAxis": True, "zoomable": False,
            "comparison_type": "values", "forecastEnabled": False,
            "color_scheme": "supersetColors"}


def counts_table():
    return {"viz_type": "table", "query_mode": "raw",
            "all_columns": ["field", "dimension_label", "kind_label", "n", "hits", "hits_2",
                            "sum_a", "sum_b", "value"],
            "order_by_cols": ['["field", true]', '["dimension_label", true]'], "groupby": [],
            "metrics": [], "percent_metrics": [], "adhoc_filters": [], "row_limit": 10000,
            "server_page_length": 20, "server_pagination": False, "include_search": True,
            "show_cell_bars": False, "table_timestamp_format": "smart_date",
            "column_config": {"value": {"d3NumberFormat": ".1%"}}}


def charts(lang):
    """The dashboard's charts in order, with their row and size (a row is
    12 wide; a height unit is 8 px)."""
    t, names = TEXTS[lang], DIMENSIONS[lang]
    by_field, by_cut = f"by_field_{lang}", f"by_cut_{lang}"
    out = []
    for dim in ORDER:
        lower = dim == "completeness"
        out.append({"key": f"tile_{dim}", "title": t["missing_tile"] if lower else names[dim],
                    "description": t["tile_note"] + " " + t["lower_note" if lower else "higher_note"],
                    "dataset": by_cut, "row": "tiles", "width": 2, "height": 26,
                    "params": tile(lang, dim)})
    out.append({"key": "fields", "title": t["fields"], "description": t["fields_note"],
                "dataset": by_field, "row": "fields", "width": 12, "height": 110,
                "params": fields_table(lang)})
    for n, dim in enumerate(ORDER):
        lower = dim == "completeness"
        out.append({"key": f"trend_{dim}",
                    "title": t["missing_trend"] if lower else t["trend"].format(names[dim]),
                    "description": t["lower_note" if lower else "higher_note"],
                    "dataset": by_cut, "row": f"trend_{n // 3 + 1}", "width": 4, "height": 44,
                    "params": trend(lang, dim)})
    out.append({"key": "table", "title": t["table"], "description": t["table_note"],
                "dataset": by_field, "row": "table", "width": 12, "height": 60,
                "params": counts_table()})
    return out
