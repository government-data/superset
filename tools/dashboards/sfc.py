"""The data quality dashboard's "SFC" tab (core decision 0104, point 5: the
SFC indicator is field by dimension), over gold's `v_chart_sfc_view`: one
row per cell, a (field, dimension) pair the dataset's measures declare,
with its value over the active records, whether it passes (90 % or more),
what it misses and its margin in records, its distance to 90 %, and the
dataset's indicator (passing cells / cells) with its band.
tools/dashboards/quality.py places it after its applicability table
(tools/dashboards/applies.py). Read from top to bottom:

- the indicator of the chosen cut, coloured against 90 % (adequate) and
  100 % (the target), beside its band in words with the cells counted;
- the matrix: field by the six dimensions, each cell its value coloured
  green when it passes and red when not, empty where the field is not
  measured in that dimension (not a cell);
- the cells nearest the threshold, by |value - 90 %|: those a few records
  turn from passing to failing or back;
- every cell's figures, last.

A cell's value is the share of its active records right: for
completeness the filled ones (not the dimensions tab's share missing),
for accuracy the mean of its two checks, for consistency the dimension's
value (it counts sums, not records, so it has no missing or margin). A
failing value is shown at most 89.99 %, so no red cell reads 90 %.

Spanish only. Read by generate.py and quality.py; the texts people read
are the only Spanish here.
"""

import dimensions as d
import quality as q

V, B, F = q.V, q.B, q.F
LANGS = q.LANGS

THRESHOLD = 0.9
# The most a failing cell's value shows, so it never reads 90 %.
SHOWN_BELOW = "0.8999"
# The matrix's columns: the six dimensions, in the guide's names; a cell's
# completeness is its share filled.
DIMENSIONS = {"es": {**d.DIMENSIONS["es"], "completeness": "Completitud (llenos)"}}
PASS = {"es": {True: "Cumple", False: "No cumple"}}
BANDS = {"es": {"target": "Meta cumplida: 100 %", "adequate": "Adecuado: ≥ 90 %",
                "below": "Por debajo del 90 %"}}
SUBTITLE = {"es": "Adecuado ≥ 90 % · meta 100 %"}
CELL = {"fails": "#f4a6a0", "passes": "#b5dfa0"}
TEXT = {"fails": "#c0392b", "passes": "#1a7f37"}
# The nearest cells the table lists.
NEAR = 15

COLUMNS = {"es": {
    "dataset": "Conjunto de datos", "cut": "Corte", "field": "Campo",
    "dimension": "Dimensión (clave)", "dimension_label": "Dimensión", "kind": "Tipo (clave)",
    "kind_label": "Tipo", "n": "Registros activos", "correct": "Activos correctos",
    "value": "Valor", "shown": "Valor", "passes": "Cumple (sí o no)", "pass_label": "Cumple",
    "missing": "Faltan para cumplir", "margin": "Margen", "distance": "Distancia al 90 %",
    "nearness": "|Distancia al 90 %|", "near_rank": "Orden (más cerca primero)",
    "cells": "Celdas", "passing": "Celdas que cumplen", "indicator": "Indicador SFC",
    "band": "Banda (clave)", "band_label": "Banda", "cell_rank": "Orden"}}

TEXTS = {"es": {
    "tile": "Indicador SFC del corte",
    "tile_note": ("Celdas que cumplen sobre celdas medidas. Una celda es un campo en una "
                  "dimensión de las medidas declaradas, y cumple con al menos 90 % de los "
                  "registros activos correctos. Rojo por debajo del 90 %; verde adecuado desde "
                  "90 %; la meta es 100 %."),
    "band": "Banda del indicador",
    "band_note": "Adecuado desde 90 % de celdas que cumplen; la meta es el 100 %.",
    "matrix": "Celdas del indicador SFC: campo por dimensión",
    "matrix_note": ("El valor de cada celda sobre los registros activos: verde cumple "
                    "(≥ 90 %), rojo no cumple. Vacía donde el campo no se mide en esa "
                    "dimensión: no es una celda. En completitud, la proporción de llenos. Una "
                    "celda sin registros activos no tiene valor: no cumple y se ve en 0 %."),
    "near": f"Celdas más cerca del umbral (las {NEAR} primeras)",
    "near_note": ("Por |valor − 90 %|: las que pocos registros hacen cumplir (faltan) o dejar "
                  "de cumplir (margen). Consistencia compara sumas: no cuenta registros."),
    "table": "Celdas del indicador SFC (tabla)",
    "table_note": "Por celda: sus registros activos, los correctos, lo que falta y el margen.",
}}


def case(column, names):
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in names.items())
    return f"CASE {column} {whens} ELSE {column} END"


def shown(prefix=""):
    """The value shown: a failing one at most 89.99 %."""
    return (f"CASE WHEN {prefix}passes THEN {prefix}value "
            f"ELSE least({prefix}value, {SHOWN_BELOW}) END")


def cells_sql(lang):
    """The cells with their labels, the value shown (a failing one at most
    89.99 %) and their rank by nearness to 90 %. Native filters wrap this
    query, so every window is per dataset and cut."""
    return (
        "SELECT dataset, cut, field, dimension,\n"
        f"  {case('dimension', DIMENSIONS[lang])} AS dimension_label, kind,\n"
        f"  {case('kind', d.KINDS[lang])} AS kind_label, n, correct, value,\n"
        f"  {shown()} AS shown, passes,\n"
        f"  CASE WHEN passes THEN '{PASS[lang][True]}' ELSE '{PASS[lang][False]}' END "
        "AS pass_label,\n"
        "  missing, margin, distance,\n"
        "  abs(distance) AS nearness,\n"
        f"  row_number() OVER ({q.PER} ORDER BY abs(distance) ASC NULLS LAST, field, "
        "dimension) AS near_rank,\n"
        f"  row_number() OVER ({q.PER} ORDER BY field, dimension) AS cell_rank,\n"
        "  cells, passing, indicator, band,\n"
        f"  {case('band', BANDS[lang])} AS band_label\n"
        "FROM quality_gold.v_chart_sfc_view\n"
        "WHERE field IS NOT NULL")


def matrix_sql(lang):
    """Every field of the cut by the six dimensions: its cell's value
    shown (0 for a cell without one, which fails), NULL where it has no
    cell, so the matrix has the six columns and its grey cells empty."""
    keys = ", ".join(f"'{k}'" for k in d.ORDER)
    labels = case("u.dimension", DIMENSIONS[lang])
    return (
        f"SELECT f.dataset, f.cut, f.field, u.dimension, {labels} AS dimension_label,\n"
        f"  CASE WHEN c.field IS NOT NULL THEN coalesce({shown('c.')}, 0) END AS shown\n"
        "FROM (SELECT DISTINCT dataset, cut, field FROM quality_gold.v_chart_sfc_view\n"
        "  WHERE field IS NOT NULL) f\n"
        f"CROSS JOIN UNNEST(ARRAY[{keys}]) AS u (dimension)\n"
        "LEFT JOIN quality_gold.v_chart_sfc_view c\n"
        "  ON c.dataset = f.dataset AND c.cut = f.cut AND c.field = f.field "
        "AND c.dimension = u.dimension")


CELLS = [("field", V), ("dimension", V), ("dimension_label", V), ("kind", V),
         ("kind_label", V), ("n", B), ("correct", F), ("value", F), ("shown", F),
         ("passes", "BOOLEAN"), ("pass_label", V), ("missing", B), ("margin", B),
         ("distance", F), ("nearness", F), ("near_rank", B), ("cell_rank", B), ("cells", B),
         ("passing", B), ("indicator", F), ("band", V), ("band_label", V)]
MATRIX = [("field", V), ("dimension", V), ("dimension_label", V), ("shown", F)]


def datasets():
    out = []
    for lang in LANGS:
        c = COLUMNS[lang]
        for key, sql, cols in (("sfc", cells_sql(lang), CELLS),
                               ("sfc_matrix", matrix_sql(lang), MATRIX)):
            out.append({"key": f"{key}_{lang}", "name": f"qd_quality_{key}_{lang}",
                        "sql": sql, "dttm": None,
                        "columns": [(k, ty, c[k]) for k, ty in q.KEYS + cols]})
    return out


def label_colours(lang):
    return {PASS[lang][True]: TEXT["passes"], PASS[lang][False]: TEXT["fails"]}


def passing(column, colours, top=None):
    """Red below 90 %, green from it (and, with `top`, a darker green at
    100 %); each value in one rule."""
    def rule(colour, op, **target):
        return {"column": column, "colorScheme": colour, "operator": op, "useGradient": False,
                **target}
    rules = [rule(colours["fails"], "<", targetValue=THRESHOLD)]
    if top:
        rules += [rule(colours["passes"], "≤ x <", targetValueLeft=THRESHOLD, targetValueRight=1),
                  rule(top, "≥", targetValue=1)]
    else:
        rules.append(rule(colours["passes"], "≥", targetValue=THRESHOLD))
    return rules


def tile(lang):
    label = COLUMNS[lang]["indicator"]
    return {**q.tile("MAX(indicator)", label, ".1%"), "adhoc_filters": [],
            "subtitle": SUBTITLE[lang],
            "conditional_formatting": passing(label, TEXT, top="#0e5a24")}


def band_table(lang):
    c = COLUMNS[lang]
    return {**q.table([], [], {}), "query_mode": "aggregate", "all_columns": [],
            "groupby": ["band_label"],
            "metrics": [q.metric("MAX(indicator)", c["indicator"]),
                        q.metric("MAX(passing)", c["passing"]),
                        q.metric("MAX(cells)", c["cells"])],
            "order_by_cols": [], "include_search": False, "show_cell_bars": False,
            "column_config": {c["indicator"]: {"d3NumberFormat": ".1%"}}}


def matrix(lang):
    """Rows: the fields; columns: the six dimensions; cells: the value
    shown, green when it passes, red when not, empty where no cell."""
    value = COLUMNS[lang]["shown"]
    return {"viz_type": "pivot_table_v2", "groupbyRows": ["field"],
            "groupbyColumns": ["dimension_label"],
            "metrics": [q.metric("MAX(shown)", value)], "metricsLayout": "COLUMNS",
            "adhoc_filters": [], "row_limit": 10000, "series_limit": 0,
            "aggregateFunction": "Maximum", "rowTotals": False, "colTotals": False,
            "rowSubTotals": False, "colSubTotals": False, "transposePivot": False,
            "combineMetric": False, "valueFormat": ".2%", "date_format": "smart_date",
            "rowOrder": "key_a_to_z", "colOrder": "key_a_to_z", "currency_format": {},
            "allow_render_html": False, "conditional_formatting": passing(value, CELL)}


def charts(lang):
    """The SFC tab's charts, in order."""
    t = TEXTS[lang]

    def ch(key, text, dataset, row, width, height, params):
        return {"tab": "sfc", "key": key, "title": t[text], "description": t[f"{text}_note"],
                "dataset": f"{dataset}_{lang}", "row": row, "width": width, "height": height,
                "params": params}

    near = {**q.table(["field", "dimension_label", "kind_label", "shown", "pass_label",
                       "distance", "missing", "margin", "n"], [("near_rank", True)],
                      {"shown": ".2%", "distance": "+.2%"}),
            "adhoc_filters": [q.where(f"near_rank <= {NEAR}"), q.where("distance IS NOT NULL")],
            "show_cell_bars": False,
            "conditional_formatting": passing("shown", TEXT)}
    every = {**q.table(["field", "dimension_label", "kind_label", "n", "correct", "shown",
                        "pass_label", "missing", "margin", "distance"], [("cell_rank", True)],
                       {"shown": ".2%", "distance": "+.2%", "correct": ",.1f"}),
             "show_cell_bars": False}
    return [
        ch("sfc_tile", "tile", "sfc", "sfc", 4, 40, tile(lang)),
        ch("sfc_band", "band", "sfc", "sfc", 8, 40, band_table(lang)),
        ch("sfc", "matrix", "sfc_matrix", "sfc_matrix", 12, 90, matrix(lang)),
        ch("sfc_near", "near", "sfc", "sfc_near", 12, 60, near),
        ch("sfc_table", "table", "sfc", "sfc_table", 12, 60, every),
    ]
