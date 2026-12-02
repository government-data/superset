"""The quality dimensions' dashboards (core decision 0095, point 3.5), one
per language: per field, a heatmap field x dimension with the value as a
percentage and the table of counts beneath; per cut, a line per dimension
over the last twelve cuts. Completeness is a share missing, never 1 - x:
it has its own panels, its colours reversed (green at 0 %) and "lower is
better" in its titles, tooltips and axis. Generic: no organisation's names.

Read by generate.py; the texts people read are the only Spanish here.
"""

import uuid

# Fixed: an installation's links and the embedded records name them.
DASHBOARD_UUIDS = {"es": "ee42502e-e1dc-4396-aa25-509e6944c6a8",
                   "en": "d0ef0d4a-7422-4c74-a424-622a795950cd"}
# superset_config.py's EXTRA_SEQUENTIAL_COLOR_SCHEMES.
HIGHER_BETTER = "qd_red_green"
LOWER_BETTER = "qd_green_red"

DIMENSIONS = {
    "en": {"completeness": "Missing (completeness)", "validity": "Validity",
           "uniqueness": "Uniqueness", "accuracy": "Accuracy", "consistency": "Consistency",
           "timeliness": "Timeliness"},
    "es": {"completeness": "Faltantes (completitud)", "validity": "Validez",
           "uniqueness": "Unicidad", "accuracy": "Exactitud", "consistency": "Consistencia",
           "timeliness": "Oportunidad"},
}

COLUMNS = {
    "en": {"dataset": "Dataset", "cut": "Cut", "field": "Field", "dimension": "Dimension (key)",
           "dimension_label": "Dimension", "kind": "Kind", "n": "N (records)", "hits": "Counted",
           "hits_2": "Counted (expenses above income)", "sum_a": "ΣA", "sum_b": "ΣB",
           "value": "Value", "lower_better": "Lower is better", "for_cut": "Cut of the trend",
           "fields": "Fields measured"},
    "es": {"dataset": "Conjunto de datos", "cut": "Corte", "field": "Campo",
           "dimension": "Dimensión (clave)", "dimension_label": "Dimensión", "kind": "Tipo",
           "n": "N (registros)", "hits": "Contados",
           "hits_2": "Contados (egresos mayores que ingresos)", "sum_a": "ΣA", "sum_b": "ΣB",
           "value": "Valor", "lower_better": "Más bajo es mejor",
           "for_cut": "Corte de la tendencia", "fields": "Campos medidos"},
}

TEXTS = {
    "en": {
        "title": "Quality dimensions", "filter_dataset": "Dataset", "filter_cut": "Cut",
        "heatmap": "Dimensions per field (higher is better)",
        "heatmap_metric": "Value (higher is better)",
        "missing_heatmap": "Missing (completeness) per field: lower is better",
        "missing_metric": "Missing (lower is better)",
        "table": "Counts per field and dimension",
        "trend": "Dimensions over the last 12 cuts (higher is better)",
        "trend_metric": "Mean of the fields (higher is better)",
        "missing_trend": "Missing (completeness) over the last 12 cuts: lower is better",
        "missing_trend_metric": "Missing, mean of the fields (lower is better)",
        "higher_note": "Share of the records that meet the dimension: 100 % is best.",
        "lower_note": "Share of the records with the field empty: lower is better, 0 % is best.",
        "table_note": "The counts behind each value, so it can be checked by hand.",
    },
    "es": {
        "title": "Dimensiones de calidad", "filter_dataset": "Conjunto de datos",
        "filter_cut": "Corte",
        "heatmap": "Dimensiones por campo (más alto es mejor)",
        "heatmap_metric": "Valor (más alto es mejor)",
        "missing_heatmap": "Faltantes (completitud) por campo: más bajo es mejor",
        "missing_metric": "Faltantes (más bajo es mejor)",
        "table": "Conteos por campo y dimensión",
        "trend": "Dimensiones en los últimos 12 cortes (más alto es mejor)",
        "trend_metric": "Media de los campos (más alto es mejor)",
        "missing_trend": "Faltantes (completitud) en los últimos 12 cortes: más bajo es mejor",
        "missing_trend_metric": "Faltantes, media de los campos (más bajo es mejor)",
        "higher_note": "Proporción de registros que cumplen la dimensión: 100 % es lo mejor.",
        "lower_note": "Proporción de registros con el campo vacío: más bajo es mejor, 0 % es lo mejor.",
        "table_note": "Los conteos detrás de cada valor, para comprobarlo a mano.",
    },
}

BY_FIELD = [("dataset", "VARCHAR"), ("cut", "DATE"), ("field", "VARCHAR"), ("dimension", "VARCHAR"),
            ("dimension_label", "VARCHAR"), ("kind", "VARCHAR"), ("n", "BIGINT"), ("hits", "BIGINT"),
            ("hits_2", "BIGINT"), ("sum_a", "DOUBLE"), ("sum_b", "DOUBLE"), ("value", "DOUBLE"),
            ("lower_better", "BOOLEAN")]
BY_CUT = [("dataset", "VARCHAR"), ("cut", "DATE"), ("for_cut", "DATE"), ("dimension", "VARCHAR"),
          ("dimension_label", "VARCHAR"), ("fields", "BIGINT"), ("value", "DOUBLE"),
          ("lower_better", "BOOLEAN")]


def label_sql(lang):
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in DIMENSIONS[lang].items())
    return f"CASE dimension {whens} ELSE dimension END AS dimension_label"


def datasets():
    """Per language, one dataset per chart table (the current run of each
    cut), with the dimension's name in that language."""
    out = []
    for lang in ("en", "es"):
        for key, view, cols, dttm in (("by_field", "v_chart_dimensions_by_field", BY_FIELD, None),
                                      ("by_cut", "v_chart_dimensions_by_cut", BY_CUT, "for_cut")):
            select = ", ".join(label_sql(lang) if c == "dimension_label" else c for c, _ in cols)
            out.append({"key": f"{key}_{lang}", "name": f"qd_dimensions_{key}_{lang}",
                        "sql": f"SELECT {select}\nFROM quality_gold.{view}", "dttm": dttm,
                        "columns": [(c, ty, COLUMNS[lang][c]) for c, ty in cols]})
    return out


def dashboards():
    return [{"lang": lang, "slug": f"qd-dimensions-{lang}", "uuid": DASHBOARD_UUIDS[lang],
             "filter_dataset": f"by_field_{lang}", "texts": TEXTS[lang]} for lang in ("es", "en")]


def metric(expr, label):
    return {"expressionType": "SQL", "sqlExpression": expr, "label": label,
            "hasCustomLabel": True, "optionName": "metric_" + str(uuid.uuid5(uuid.NAMESPACE_URL, expr))[:8]}


def where(expr):
    return {"expressionType": "SQL", "sqlExpression": expr, "clause": "WHERE", "isExtra": False,
            "filterOptionName": "filter_" + str(uuid.uuid5(uuid.NAMESPACE_URL, expr))[:8]}


HIGHER = where("NOT coalesce(lower_better, false)")
LOWER = where("coalesce(lower_better, false)")


def heatmap(label, scheme, only):
    return {"viz_type": "heatmap_v2", "x_axis": "dimension_label", "groupby": "field",
            "metric": metric("AVG(value)", label), "adhoc_filters": [only], "row_limit": 10000,
            "sort_x_axis": "alpha_asc", "sort_y_axis": "alpha_asc", "normalize_across": "heatmap",
            "legend_type": "continuous", "linear_color_scheme": scheme, "xscale_interval": -1,
            "yscale_interval": -1, "left_margin": "auto", "bottom_margin": "auto",
            "value_bounds": [0, 1], "y_axis_format": ".1%", "x_axis_time_format": "smart_date",
            "currency_format": {}, "show_legend": True, "show_percentage": False,
            "show_values": True, "normalized": False}


def trend(label, y_title, only, by_dimension):
    return {"viz_type": "echarts_timeseries_line", "x_axis": "for_cut", "time_grain_sqla": "P1D",
            "metrics": [metric("AVG(value)", label)],
            "groupby": ["dimension_label"] if by_dimension else [], "adhoc_filters": [only],
            "row_limit": 10000, "x_axis_sort_asc": True, "seriesType": "line", "show_value": False,
            "markerEnabled": True, "markerSize": 6, "show_legend": True, "legendType": "scroll",
            "legendOrientation": "top", "x_axis_title": "", "x_axis_title_margin": 15,
            "y_axis_title": y_title, "y_axis_title_margin": 40, "y_axis_title_position": "Left",
            "y_axis_format": ".0%", "y_axis_bounds": [0, 1], "truncateYAxis": True,
            "x_axis_time_format": "%Y-%m-%d", "rich_tooltip": True, "tooltipTimeFormat": "%Y-%m-%d",
            "truncateXAxis": True, "zoomable": False, "comparison_type": "values",
            "forecastEnabled": False, "color_scheme": "supersetColors"}


def counts_table():
    return {"viz_type": "table", "query_mode": "raw",
            "all_columns": ["field", "dimension_label", "kind", "n", "hits", "hits_2", "sum_a",
                            "sum_b", "value"],
            "order_by_cols": ['["field", true]', '["dimension_label", true]'], "groupby": [],
            "metrics": [], "percent_metrics": [], "adhoc_filters": [], "row_limit": 10000,
            "server_page_length": 20, "server_pagination": False, "include_search": True,
            "show_cell_bars": False, "table_timestamp_format": "smart_date",
            "column_config": {"value": {"d3NumberFormat": ".1%"}}}


def charts(lang):
    """The dashboard's charts in order, with their row and size."""
    t = TEXTS[lang]
    return [
        {"key": "heatmap", "title": t["heatmap"], "description": t["higher_note"], "dataset": f"by_field_{lang}",
         "row": "field", "width": 8, "height": 70,
         "params": heatmap(t["heatmap_metric"], HIGHER_BETTER, HIGHER)},
        {"key": "missing_heatmap", "title": t["missing_heatmap"], "description": t["lower_note"],
         "dataset": f"by_field_{lang}", "row": "field", "width": 4, "height": 70,
         "params": heatmap(t["missing_metric"], LOWER_BETTER, LOWER)},
        {"key": "table", "title": t["table"], "description": t["table_note"], "dataset": f"by_field_{lang}",
         "row": "table", "width": 12, "height": 60, "params": counts_table()},
        {"key": "trend", "title": t["trend"], "description": t["higher_note"], "dataset": f"by_cut_{lang}",
         "row": "cut", "width": 8, "height": 60,
         "params": trend(t["trend_metric"], t["trend_metric"], HIGHER, True)},
        {"key": "missing_trend", "title": t["missing_trend"], "description": t["lower_note"],
         "dataset": f"by_cut_{lang}", "row": "cut", "width": 4, "height": 60,
         "params": trend(t["missing_trend_metric"], t["missing_metric"], LOWER, False)},
    ]
