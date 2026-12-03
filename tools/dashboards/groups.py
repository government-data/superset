"""The data quality dashboard's "SFC" and "Grupos y colas" tabs (core
decision 0089, point 7; the user guide's chart pages: the SFC indicator,
the p′ chart by group, the largest groups, the groups that changed most,
outliers by group, PSI by deciles and the remediation queues), over gold's
`v_chart_<id>`. tools/dashboards/quality.py places them, each tab after
its applicability table (tools/dashboards/applies.py).

Where the guide's figure does not fit Superset:

- the SFC's dots on a common scale with the 90 % line and the 80–90 %
  band: horizontal bars of each cell's share, coloured by its state (it
  passes, it is in the 80–90 % band, it is below), since a bar chart over
  categories draws no reference line or band;
- the p′ chart: a bubble per group (records across, share with a serious
  failure up, coloured by its signal), as the guide draws its points; the
  limits, which differ per group, are in the table beneath;
- one figure per grouping field: Superset cannot repeat a chart per value,
  so every group is named "field · group" in one figure.

Spanish only. Read by generate.py and quality.py; the texts people read
are the only Spanish here.
"""

import quality as q

V, B, F = q.V, q.B, q.F
LANGS = q.LANGS

EMPTY_GROUP = {"es": "(vacío)"}
# The SFC cell's state, by its share (the guide: 90 % threshold, 80–90 %
# the band of most priority), coloured as the entity bands.
SFC_STATES = {"es": {"passes": "1 · Cumple (≥ 90 %)", "band": "2 · No cumple, franja 80–90 %",
                     "below": "3 · No cumple (< 80 %)"}}
SFC_COLOURS = {"passes": "#1a7f37", "band": "#d9a400", "below": "#c0392b"}
# The p′ chart's signals, as the guide colours them (in control grey).
SIGNALS = {"es": {"above": "Por encima del límite", "in": "Dentro de los límites",
                  "below": "Por debajo del límite"}}
SIGNAL_COLOURS = {"above": "#c0392b", "in": "#8a8f98", "below": "#1a7f37"}
CHANGES = {"es": {"worse": "Más fallos graves", "better": "Menos fallos graves"}}
CHANGE_COLOURS = {"worse": "#c0392b", "better": "#1a7f37"}
# Outliers: low in orange, high in blue; queues: overdue in red, the rest
# in blue; PSI: the previous cut grey, this cut blue (the guide's colours).
OUTLIERS = {"es": {"low": "Bajos", "high": "Altos"}}
QUEUES = {"es": {"overdue": "Vencidos", "on_time": "Abiertos en plazo"}}
PART_COLOURS = {"low": "#f47230", "high": "#257de0", "overdue": "#c0392b",
                "on_time": "#257de0"}
PSI_SERIES = {"es": {"base": "Corte anterior (deciles)", "now": "Este corte en esos deciles"}}
PSI_COLOURS = {"base": "#8a8f98", "now": "#257de0"}
# The guide's reading of the PSI.
PSI_READING = {"es": [(0.10, "Estable"), (0.25, "Deriva moderada"),
                      (None, "Deriva significativa")]}

COLUMNS = {"es": {
    "dataset": "Conjunto de datos", "cut": "Corte", "cell": "Celda (campo)",
    "ok": "Activos correctos", "total": "Activos", "p": "Proporción correcta",
    "passes": "Cumple (sí o no)", "missing": "Faltan para cumplir", "margin": "Margen",
    "closeness": "Cercanía (Prox)", "sfc": "Indicador SFC", "state_label": "Estado",
    "p_rank": "Orden (peor primero)", "dimension": "Campo de agrupación", "grp": "Grupo (valor)",
    "group_label": "Grupo", "records": "Registros", "serious": "Con falla grave",
    "p_bar": "Promedio del campo (p̄)", "lcl": "Límite inferior", "ucl": "Límite superior",
    "signal": "Señal (clave)", "signal_label": "Señal", "serious_share": "Proporción con falla grave",
    "icd": "ICD promedio", "size_rank": "Orden (más grande primero)",
    "before_share": "Corte anterior", "now_share": "Este corte", "change": "Cambio",
    "direction_label": "Sentido", "change_rank": "Orden (más cambio primero)",
    "open": "Abiertos", "overdue": "Vencidos", "resolved": "Resueltos en este corte",
    "oldest_days": "Abierto más antiguo (días)", "sla_days": "ANS (días)",
    "priority": "Prioridad sumada", "part_label": "Parte", "part_count": "Hallazgos",
    "open_rank": "Orden (más abiertos primero)", "variable": "Variable",
    "low": "Bajos", "high": "Altos", "share": "Proporción de atípicos",
    "outliers": "Atípicos", "outlier_rank": "Orden (más atípicos primero)",
    "decile": "Decil", "decile_label": "Decil", "base_share": "Corte anterior",
    "psi": "PSI", "psi_reading": "Lectura"}}

TEXTS = {"es": {
    "sfc_tile": "Indicador SFC del corte",
    "sfc_tile_note": "La proporción de celdas que cumplen: al menos el 90 % de los registros "
                     "activos con el campo correcto.",
    "sfc": "Celdas del indicador SFC",
    "sfc_note": ("La proporción de registros activos correctos de cada celda, la peor arriba. "
                 "Verde cumple (≥ 90 %); ámbar no cumple y está en la franja 80–90 %, donde "
                 "menos correcciones la hacen cumplir; rojo, por debajo."),
    "sfc_table": "Celdas del indicador SFC (tabla)",
    "sfc_table_note": "Por celda: lo que falta para cumplir, el margen antes de dejar de cumplir "
                      "y la cercanía al umbral.",
    "p_chart": "Carta p′ por grupo",
    "p_chart_note": ("Un punto por grupo: a lo ancho sus registros, a lo alto su proporción con "
                     "una falla grave. Solo los grupos fuera de sus límites (rojo por encima, "
                     "verde por debajo) son señales; no los ordenes por altura."),
    "p_chart_table": "Carta p′ por grupo (tabla, con sus límites)",
    "largest": f"Grupos más grandes (los {q.TOP} primeros)",
    "largest_note": "Los registros de cada grupo; un «(vacío)» grande es un problema de captura.",
    "largest_table": "Grupos más grandes (tabla)",
    "changed": f"Grupos que más cambiaron (los {q.TOP} primeros)",
    "changed_note": ("El cambio de su proporción con falla grave desde el corte evaluado "
                     "anterior, en puntos porcentuales: a la derecha peor, a la izquierda mejor. "
                     "Necesita un corte evaluado anterior."),
    "changed_table": "Grupos que más cambiaron (tabla)",
    "queues": f"Colas de remediación (las {q.TOP} con más abiertos)",
    "queues_note": ("Los hallazgos abiertos de cada cola, en rojo los vencidos por su ANS. El ANS "
                    "es el vigente al evaluar el corte: un cambio se ve al evaluar de nuevo."),
    "queues_table": "Colas de remediación (tabla)",
    "outliers": f"Atípicos por grupo (los {q.TOP} con más)",
    "outliers_note": ("Importes con un z robusto de más de 3,5 dentro de su grupo, bajos en "
                      "naranja y altos en azul. Un atípico no es por sí mismo un error."),
    "outliers_table": "Atípicos por grupo (tabla)",
    "psi": "PSI por deciles",
    "psi_note": ("Los deciles del corte evaluado anterior (gris, cerca de 10 % cada uno) y la "
                 "proporción de este corte en ellos (azul). Necesita un corte evaluado anterior."),
    "psi_table": "PSI por variable",
    "psi_table_note": "Estable por debajo de 0,10; deriva moderada de 0,10 a 0,25; "
                      "significativa por encima.",
}}


def label(column, pairs):
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in pairs.items())
    return f"CASE {column} {whens} END"


def rank(order, fn="row_number"):
    """A rank per dataset and cut; `dense_rank` for an unpivoted dataset,
    whose two rows of a group share it."""
    return f"{fn}() OVER ({q.PER} ORDER BY {order})"


def group_label(lang, prefix=""):
    return (f"{prefix}dimension || ' · ' || CASE WHEN {prefix}grp = '' "
            f"THEN '{EMPTY_GROUP[lang]}' ELSE {prefix}grp END")


def parts(a, b):
    """An unpivot of two counts, each (key, expression), into rows of
    (part, part_count)."""
    return (f"CROSS JOIN UNNEST(ARRAY['{a[0]}', '{b[0]}'], ARRAY[{a[1]}, {b[1]}]) "
            "AS u (part, part_count)")


def tables(lang):
    """Per dataset: its view, what follows its FROM, its columns (name,
    type, the SELECT's expression)."""
    s = SFC_STATES[lang]
    state = (f"CASE WHEN passes THEN '{s['passes']}' WHEN p >= 0.8 THEN '{s['band']}' "
             f"ELSE '{s['below']}' END")
    psi_reading = "CASE " + " ".join(
        f"WHEN psi < {lim} THEN '{text}'" for lim, text in PSI_READING[lang] if lim) + \
        f" ELSE '{PSI_READING[lang][-1][1]}' END"
    queues = parts(("overdue", "overdue"), ("on_time", "open - overdue"))
    outliers = parts(("low", "low"), ("high", "high"))
    g = group_label(lang)
    return {
        "sfc": ("v_chart_sfc_view", "",
                [("cell", V, "cell"), ("ok", B, "ok"), ("total", B, "total"), ("p", F, "p"),
                 ("passes", "BOOLEAN", "passes"), ("missing", B, "missing"),
                 ("margin", B, "margin"), ("closeness", F, "closeness"), ("sfc", F, "sfc"),
                 ("state_label", V, state), ("p_rank", B, rank("p ASC NULLS LAST, cell"))]),
        "groups_p": ("v_chart_groups_p_chart", "",
                     [("dimension", V, "dimension"), ("grp", V, "grp"), ("group_label", V, g),
                      ("records", B, "records"), ("serious", B, "serious"), ("p", F, "p"),
                      ("p_bar", F, "p_bar"), ("lcl", F, "lcl"), ("ucl", F, "ucl"),
                      ("signal", V, "signal"),
                      ("signal_label", V, label("signal", SIGNALS[lang])),
                      ("p_rank", B, rank("CASE signal WHEN 'in' THEN 1 ELSE 0 END, "
                                         "records DESC, dimension, grp"))]),
        "groups_largest": ("v_chart_largest_groups", "",
                           [("dimension", V, "dimension"), ("group_label", V, g),
                            ("records", B, "records"), ("serious", B, "serious"),
                            ("serious_share", F, "serious_share"), ("icd", F, "icd"),
                            ("size_rank", B, rank("records DESC, dimension, grp"))]),
        "groups_changed": ("v_chart_groups_changed", "",
                           [("dimension", V, "dimension"), ("group_label", V, g),
                            ("before_share", F, "before_share"), ("now_share", F, "now_share"),
                            ("change", F, "change"),
                            ("direction_label", V,
                             (f"CASE WHEN change > 0 THEN '{CHANGES[lang]['worse']}' "
                              f"ELSE '{CHANGES[lang]['better']}' END")),
                            ("change_rank", B, rank("abs(change) DESC, dimension, grp"))]),
        "groups_queues": ("v_chart_remediation_queues", queues,
                          [("dimension", V, "dimension"), ("group_label", V, group_label(lang)),
                           ("open", B, "open"), ("overdue", B, "overdue"),
                           ("resolved", B, "resolved"), ("oldest_days", B, "oldest_days"),
                           ("sla_days", B, "sla_days"), ("priority", F, "priority"),
                           ("part_label", V, label("u.part", QUEUES[lang])),
                           ("part_count", B, "u.part_count"),
                           ("open_rank", B, rank("open DESC, dimension, grp", "dense_rank"))]),
        "groups_outliers": ("v_chart_outliers_by_group", outliers,
                            [("variable", V, "variable"), ("dimension", V, "dimension"),
                             ("group_label", V, group_label(lang)), ("records", B, "records"),
                             ("low", B, "low"), ("high", B, "high"), ("share", F, "share"),
                             ("part_label", V, label("u.part", OUTLIERS[lang])),
                             ("part_count", B, "u.part_count"),
                             ("outlier_rank", B,
                              rank("low + high DESC, variable, dimension, grp", "dense_rank"))]),
        "groups_psi": ("v_chart_psi_by_decile", "",
                       [("variable", V, "variable"), ("decile", B, "decile"),
                        ("decile_label", V,
                         "variable || ' · D' || lpad(CAST(decile AS VARCHAR), 2, '0')"),
                        ("base_share", F, "base_share"), ("now_share", F, "now_share"),
                        ("psi", F, "psi"), ("psi_reading", V, psi_reading)]),
    }


def datasets():
    out = []
    for lang in LANGS:
        for key, (view, join, cols) in tables(lang).items():
            select = ",\n  ".join(["dataset", "cut"] + [f"{e} AS {c}" for c, _, e in cols])
            out.append({"key": f"{key}_{lang}", "name": f"qd_quality_{key}_{lang}",
                        "sql": f"SELECT {select}\nFROM quality_gold.{view} {join}".rstrip(),
                        "dttm": None,
                        "columns": [(c, ty, COLUMNS[lang][c])
                                    for c, ty in q.KEYS + [(c, ty) for c, ty, _ in cols]]})
    return out


def label_colours(lang):
    out = {SFC_STATES[lang][k]: v for k, v in SFC_COLOURS.items()}
    out.update({SIGNALS[lang][k]: v for k, v in SIGNAL_COLOURS.items()})
    out.update({CHANGES[lang][k]: v for k, v in CHANGE_COLOURS.items()})
    parts_ = {**OUTLIERS[lang], **QUEUES[lang]}
    out.update({parts_[k]: v for k, v in PART_COLOURS.items()})
    out.update({PSI_SERIES[lang][k]: v for k, v in PSI_COLOURS.items()})
    return out


def bubbles(lang):
    """The p′ chart: a bubble per group, records across, share up."""
    c = COLUMNS[lang]
    return {"viz_type": "bubble_v2", "entity": "group_label", "series": "signal_label",
            "x": q.metric("MAX(records)", c["records"]),
            "y": q.metric("MAX(p)", c["serious_share"]),
            "size": q.metric("MAX(records)", c["records"]), "adhoc_filters": [],
            "orderby": [], "order_desc": True, "row_limit": 10000,
            "color_scheme": "supersetColors", "show_legend": True, "legendType": "plain",
            "legendOrientation": "top", "max_bubble_size": "15", "opacity": 0.7,
            "tooltipSizeFormat": ",d", "x_axis_label": c["records"], "xAxisFormat": ",d",
            "logXAxis": False, "x_axis_title_margin": 30, "y_axis_label": c["serious_share"],
            "y_axis_format": ".1%", "logYAxis": False, "y_axis_title_margin": 50,
            "y_axis_bounds": [0, None], "truncateYAxis": True, "xAxisLabelRotation": 0,
            "yAxisLabelRotation": 0}


def psi_columns(lang):
    """Each decile's two shares side by side, deciles in order."""
    s = PSI_SERIES[lang]
    return {**q.bars("decile_label", "MAX(base_share)", s["base"], [], ".0%", True, "high"),
            "metrics": [q.metric("MAX(base_share)", s["base"]),
                        q.metric("MAX(now_share)", s["now"])],
            "orientation": "vertical", "x_axis_sort": "decile_label", "x_axis_sort_asc": True,
            "show_legend": True}


def psi_table(lang):
    c = COLUMNS[lang]
    return {**q.table([], [], {}), "query_mode": "aggregate", "all_columns": [],
            "groupby": ["variable", "psi_reading"], "metrics": [q.metric("MAX(psi)", c["psi"])],
            "order_by_cols": [], "timeseries_limit_metric": q.metric("MAX(psi)", c["psi"]),
            "order_desc": True, "show_cell_bars": False,
            "column_config": {c["psi"]: {"d3NumberFormat": ".4f"}}}


def charts(lang):
    """The SFC tab's charts, then the groups' tab's, in order."""
    t, c = TEXTS[lang], COLUMNS[lang]

    def ch(tab, key, dataset, row, width, height, params, note=None):
        name = key if key.startswith(tab) else f"{tab}_{key}"
        return {"tab": tab, "key": name, "title": t[key], "description": note,
                "dataset": f"{dataset}_{lang}", "row": row, "width": width, "height": height,
                "params": params}

    def top(column):
        return [q.where(f"{column} <= {q.TOP}")]

    # A table over an unpivoted dataset reads one part's rows: one per row.
    queues_one = q.where(f"part_label = '{QUEUES[lang]['overdue']}'")
    outliers_one = q.where(f"part_label = '{OUTLIERS[lang]['low']}'")
    return [
        ch("sfc", "sfc_tile", "sfc", "sfc", 4, 60,
           {**q.tile("MAX(sfc)", c["sfc"], ".1%"), "adhoc_filters": []}, t["sfc_tile_note"]),
        ch("sfc", "sfc", "sfc", "sfc", 8, 60,
           q.bars("cell", "MAX(p)", c["p"], [], ".1%", True, "low", groupby="state_label"),
           t["sfc_note"]),
        ch("sfc", "sfc_table", "sfc", "sfc_table", 12, 50,
           q.table(["cell", "ok", "total", "p", "state_label", "missing", "margin",
                    "closeness"], [("p_rank", True)], {"p": ".1%", "closeness": ".1f"}),
           t["sfc_table_note"]),
        ch("groups", "p_chart", "groups_p", "p_chart", 12, 70, bubbles(lang), t["p_chart_note"]),
        ch("groups", "p_chart_table", "groups_p", "p_chart_table", 12, 50,
           q.table(["group_label", "records", "serious", "p", "p_bar", "lcl", "ucl",
                    "signal_label"], [("p_rank", True)],
                   {"p": ".1%", "p_bar": ".1%", "lcl": ".1%", "ucl": ".1%"})),
        ch("groups", "largest", "groups_largest", "groups", 6, 70,
           q.bars("group_label", "SUM(records)", c["records"], top("size_rank"), ",d", False,
                  "high"), t["largest_note"]),
        ch("groups", "changed", "groups_changed", "groups", 6, 70,
           {**q.bars("group_label", "SUM(change)", c["change"], top("change_rank"), "+.1%",
                     False, "high", groupby="direction_label"), "y_axis_bounds": [None, None]},
           t["changed_note"]),
        ch("groups", "largest_table", "groups_largest", "groups_tables", 6, 50,
           q.table(["group_label", "records", "serious", "serious_share", "icd"],
                   [("size_rank", True)], {"serious_share": ".1%", "icd": ".4f"})),
        ch("groups", "changed_table", "groups_changed", "groups_tables", 6, 50,
           q.table(["group_label", "before_share", "now_share", "change"],
                   [("change_rank", True)],
                   {"before_share": ".1%", "now_share": ".1%", "change": "+.1%"})),
        ch("groups", "queues", "groups_queues", "queues", 12, 70,
           q.bars("group_label", "SUM(part_count)", c["part_count"], top("open_rank"), ",d",
                  False, "high", groupby="part_label"), t["queues_note"]),
        ch("groups", "queues_table", "groups_queues", "queues_table", 12, 50,
           {**q.table(["group_label", "open", "overdue", "resolved", "oldest_days", "sla_days",
                       "priority"], [("open_rank", True)], {"priority": ".4f"}),
            "adhoc_filters": [queues_one]}),
        ch("groups", "outliers", "groups_outliers", "outliers", 6, 70,
           q.bars("group_label", "SUM(part_count)", c["outliers"], top("outlier_rank"), ",d",
                  False, "high", groupby="part_label"), t["outliers_note"]),
        ch("groups", "outliers_table", "groups_outliers", "outliers", 6, 70,
           {**q.table(["variable", "group_label", "records", "low", "high", "share"],
                      [("outlier_rank", True)], {"share": ".1%"}),
            "adhoc_filters": [outliers_one]}),
        ch("groups", "psi", "groups_psi", "psi", 8, 70, psi_columns(lang), t["psi_note"]),
        ch("groups", "psi_table", "groups_psi", "psi", 4, 70, psi_table(lang),
           t["psi_table_note"]),
    ]
