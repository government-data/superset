"""The owners' dashboard, `qd-owners-es` "Calidad por asesor" (core
decision 0098, point 6), in Spanish only, over gold's per-owner charts
(`v_chart_owner_score`, `v_chart_owner_fields`,
`v_chart_owner_timeline`) and each owner's owner_group
(`v_owner_group`). One dashboard for every owner: in four tabs,

- Mi calidad: the score tile with its band (red below 80, amber below
  95, green from 95), clients, failures, open and overdue findings; the
  score over the last twelve cuts; the split by dataset (natural and
  legal persons, as the entity names its datasets);
- Qué corregir: the rules to fix first, by the summed priority of their
  open findings (core decision 0059), each rule's text on hover; the
  fields with the most open findings; the detail beneath;
- Registros por corregir: each client record failing a rule, with who
  the client is and its fields (tools/dashboards/owner_records.py);
- Correcciones: findings opened, closed and still open per cut, and the
  closure rate (closed over the previous cut's open);
- Asesores: the supervisors' ranking, the owners with the most
  failures, the lowest scores and the most overdue findings, and how the
  scores are distributed;
- Campañas: each campaign's progress (core decision 0098, point 8) over
  `v_chart_campaign_progress`: the share of the findings open at its
  start now closed, the score, the findings open and overdue, and each
  owner's progress toward the goal. The campaign filter (optional, by
  the campaign's name) is the one the campaign's e-mail sets in its link
  (`NATIVE_FILTER-campaign`, column `campaign_name`).

The score of several datasets together is 100 × their clients' mean
record ICD: each dataset's mean weighed by its clients. The cut filter
(required, the newest first, its choices never empty: cuts_sql), the
owner_group filter and the owner filter
(optional, an owner among the owner_group's) reach every chart: every
dataset has `cut`, `owner_group` and `owner`. Trino's row filter keeps each
person to the owners they may read (core decision 0098): an owner to
their own code, an owner_group supervisor to their groups' owners, a
supervisor to all. So the owner_group and owner filters list only those:
Superset cannot show a native filter or a tab to some roles only, so an
owner sees them too, with their own code alone. Generic: no
organisation's names. Read by generate.py; the texts people read are the
only Spanish here.
"""

import uuid

import owner_records as rec

LANG = "es"
DASHBOARD_UUID = "0b7d2f64-6c1e-4f0a-9a43-5e2d8b1c7a98"
SLUG = "qd-owners-es"
# The bars draw this many; the tables beneath hold all.
TOP = 15
# The score's bands (core decision 0095's).
RED_BELOW, AMBER_BELOW = 80, 95
TEXT = {"bad": "#c0392b", "warn": "#a15c00", "good": "#1a7f37"}
NO_OWNER, NO_GROUP = "(sin [[owner]])", "(sin [[group]])"
BAR_SCHEME = "qd_one_blue"
SERIES_COLOURS = {"Abiertos": "#257de0", "Nuevos": "#f47230", "Cerrados": "#1a7f37"}

COLUMNS = {
    "dataset": "Conjunto de datos", "cut": "Corte", "owner": "[[Owner]]", "owner_group": "[[Group]]",
    "clients": "[[Records]] activos", "failures": "Fallos", "icd": "ICD promedio",
    "score": "Puntaje", "band": "Banda (clave)", "band_label": "Banda",
    "open": "Hallazgos abiertos", "new": "Hallazgos nuevos", "closed": "Hallazgos cerrados",
    "overdue": "Hallazgos vencidos", "open_before": "Abiertos en el corte anterior",
    "closure_rate": "Tasa de cierre", "field": "Campo", "rule": "Regla",
    "rule_text": "Descripción", "rule_hover": "Regla y descripción",
    "dimension": "Dimensión", "severity": "Severidad", "priority": "Prioridad",
    "for_cut": "Corte de la tendencia", "opened": "Hallazgos abiertos en el corte",
    "score_from": "Puntaje desde",
    "campaign_name": "Campaña", "goal": "Meta (clave)", "target": "Meta",
    "baseline_cut": "Corte de inicio", "open_at_start": "Abiertos al inicio",
}

TEXTS = {
    "title": "Calidad por [[owner]]", "filter_cut": "Corte", "filter_group": "[[Group]]",
    "filter_owner": "[[Owner]]",
    "score": "Puntaje de calidad",
    "score_note": ("100 × el ICD promedio de los [[records]] activos. Verde desde "
                   f"{AMBER_BELOW}, ámbar desde {RED_BELOW}, rojo por debajo de {RED_BELOW}."),
    "bands": f"Verde ≥ {AMBER_BELOW} · ámbar ≥ {RED_BELOW} · rojo < {RED_BELOW}",
    # The tiles are 2 of 12 wide: their titles one short word, the rest
    # under the number (`*_sub`), else Superset cuts the title.
    "clients": "[[Records]]", "clients_sub": "activos", "failures": "Fallos",
    "failures_note": "Las reglas que fallan en sus [[records]]; uno que falla tres reglas cuenta tres.",
    "open": "Abiertos", "overdue": "Vencidos", "findings_sub": "hallazgos",
    "overdue_note": "Abiertos desde hace más días que el plazo de corrección de su cola (30 días si no tiene uno).",
    "trend": "Puntaje en los últimos 12 cortes",
    "trend_note": "El puntaje de cada corte hasta el elegido. El eje no empieza en cero.",
    "split": "Por conjunto de datos",
    "split_note": "Personas naturales y jurídicas, con los nombres que la entidad les da.",
    "fix_rules": f"Reglas a corregir primero (las {TOP} de mayor prioridad)",
    "fix_rules_note": ("La suma de la prioridad de los hallazgos abiertos de cada regla: pesa la "
                       "importancia del campo, lo que le falta a su ICD y la cercanía al umbral "
                       "de la SFC. Pasar el cursor por una barra para leer la regla."),
    "fix_fields": f"Campos con más hallazgos abiertos (los {TOP} primeros)",
    "fix_table": "Qué corregir (detalle)",
    "timeline": "Hallazgos abiertos, nuevos y cerrados por corte",
    "timeline_note": "Cerrados: estaban en el corte anterior y ya no están.",
    "closure": "Tasa de cierre del corte",
    "closure_note": ("Cerrados en el corte sobre los abiertos en el corte anterior. Sin corte "
                     "anterior, o sin abiertos en él, la tasa no se define: se muestra sin dato."),
    "closure_sub": "Sin dato si no hay abiertos en un corte anterior",
    "closure_trend": "Tasa de cierre por corte",
    "rank_failures": f"[[Owners]] con más fallos (los {TOP} primeros)",
    "rank_score": f"[[Owners]] con menor puntaje (los {TOP} más bajos)",
    "rank_overdue": f"[[Owners]] con más hallazgos vencidos (los {TOP} primeros)",
    "distribution": "Distribución de los puntajes",
    "distribution_note": "Cuántos [[owners]] tienen su puntaje en cada tramo de 5 puntos.",
    "rank_table": "[[Owners]] (detalle)",
    "filter_campaign": "Campaña",
    "camp_progress": "Avance de la campaña",
    "camp_progress_note": ("Hallazgos de las reglas de la campaña abiertos en su corte de inicio "
                           "que ya se cerraron, sobre los abiertos al inicio."),
    "camp_score": "Puntaje en la campaña",
    "camp_start": "Al inicio", "camp_start_sub": "hallazgos abiertos",
    "camp_closed": "Cerrados", "camp_closed_sub": "desde el inicio",
    "camp_open": "Abiertos ahora", "camp_overdue": "Vencidos ahora",
    "camp_lowest": f"[[Owners]] con menor avance (los {TOP} más bajos)",
    "camp_lowest_note": "El avance hacia la meta de cada [[owner]]: el porcentaje cerrado o el puntaje.",
    "camp_table": "Avance por [[owner]]",
    "camp_table_note": ("Meta de cierre: el porcentaje de los hallazgos abiertos al inicio ya "
                        "cerrados. Meta de puntaje: el puntaje. Cumplida cuando alcanza la meta."),
}

V, D, B, F = "VARCHAR", "DATE", "BIGINT", "DOUBLE"
KEYS = [("dataset", V), ("cut", D), ("owner", V), ("owner_group", V)]
OWNER = f"CASE WHEN t.owner = '' THEN '{NO_OWNER}' ELSE t.owner END AS owner"
GROUP = f"coalesce(o.group_code, '{NO_GROUP}') AS owner_group"
# A score over several rows: each row's mean ICD weighed by its clients.
SCORE = "100 * SUM(icd * clients) / NULLIF(SUM(CASE WHEN icd IS NOT NULL THEN clients END), 0)"


def view(name, cols):
    """A view's rows with the owner named and its owner_group beside them."""
    exprs = ["t.dataset", "t.cut", OWNER, GROUP] + [f"t.{c}" for c, _ in cols]
    return ("SELECT " + ",\n  ".join(exprs) + f"\nFROM quality_gold.{name} t\n"
            "LEFT JOIN quality_gold.v_owner_group o ON o.owner = t.owner")


SCORE_COLS = [("clients", B), ("failures", B), ("icd", F), ("score", F), ("band", V),
              ("open", B), ("new", B), ("closed", B), ("overdue", B), ("open_before", B),
              ("closure_rate", F)]
FIELD_COLS = [("field", V), ("rule", V), ("dimension", V), ("severity", V), ("failures", B),
              ("open", B), ("new", B), ("priority", F), ("rule_text", V)]
TIMELINE_COLS = [("for_cut", D), ("clients", B), ("icd", F), ("opened", B), ("closed", B),
                 ("open", B), ("open_before", B)]
CAMPAIGN_COLS = [("campaign_name", V), ("goal", V), ("target", F), ("baseline_cut", D),
                 ("clients", B), ("icd", F), ("open_at_start", B), ("closed", B), ("open", B),
                 ("overdue", B)]
TOTAL_COLS = [("clients", B), ("failures", B), ("score", F), ("score_from", B), ("open", B),
              ("overdue", B)]


def fields_sql():
    return (f"SELECT v.*, v.rule || coalesce(' · ' || v.rule_text, '') AS rule_hover\n"
            f"FROM ({view('v_chart_owner_fields', FIELD_COLS)}) v")


def totals_sql():
    """Per cut and owner, every dataset together: the ranking's rows. The
    filters are its keys, so they apply after the sums as before."""
    score = SCORE.replace("SUM(", "sum(")
    return ("SELECT 'all' AS dataset, cut, owner, owner_group, sum(clients) AS clients,\n"
            f"  sum(failures) AS failures, {score} AS score,\n"
            f"  CAST(least(floor(({score}) / 5) * 5, 95) AS BIGINT) AS score_from,\n"
            "  sum(open) AS open, sum(overdue) AS overdue\n"
            f"FROM ({view('v_chart_owner_score', SCORE_COLS)}) s\n"
            "GROUP BY cut, owner, owner_group")


def cuts_sql():
    """The cut filter's choices: the cuts of the owners' rows the person
    reads. A person who reads none (an owner without a link: Trino's row
    filter leaves them no row) gets the cuts of the owners' datasets'
    runs instead (their grant on `current_run` is by dataset, not by
    owner), else today: the required filter always has a first value,
    so the dashboard loads and its charts show no data. Each source is
    read once (Trino inlines a CTE wherever it is named: naming the owners'
    view three times, over every bucket, went past its 150 stages); the
    first source that gives a cut wins."""
    return ("WITH c AS (SELECT DISTINCT cut, 0 AS pick FROM quality_gold.v_chart_owner_score\n"
            "  UNION ALL SELECT DISTINCT cut, 1 FROM quality_gold.current_run\n"
            "  UNION ALL SELECT current_date, 2 FROM (VALUES 1) AS one (x))\n"
            "SELECT DISTINCT cut FROM (SELECT cut, pick, min(pick) OVER () AS first FROM c) f\n"
            "WHERE pick = first")


TABLES = {
    "score": (view("v_chart_owner_score", SCORE_COLS), None, SCORE_COLS),
    "fields": (fields_sql(), None, FIELD_COLS + [("rule_hover", V)]),
    "timeline": (view("v_chart_owner_timeline", TIMELINE_COLS), "for_cut", TIMELINE_COLS),
    "totals": (totals_sql(), None, TOTAL_COLS),
    "campaign": (view("v_chart_campaign_progress", CAMPAIGN_COLS), None, CAMPAIGN_COLS),
}


def datasets():
    labels = {**COLUMNS, **rec.COLUMNS}
    records = [{"key": f"owner_{k}_{LANG}", "name": f"qd_owner_{k}_{LANG}", "sql": sql,
                "dttm": None, "columns": [(c, ty, labels[c]) for c, ty in KEYS + cols]}
               for k, sql, cols in rec.tables(OWNER, GROUP, NO_OWNER, NO_GROUP)]
    cuts = {"key": f"owner_cuts_{LANG}", "name": f"qd_owner_cuts_{LANG}", "sql": cuts_sql(),
            "dttm": None, "columns": [("cut", D, COLUMNS["cut"])]}
    return [{"key": f"owner_{k}_{LANG}", "name": f"qd_owner_{k}_{LANG}", "sql": sql,
             "dttm": dttm, "columns": [(c, ty, COLUMNS[c]) for c, ty in KEYS + cols]}
            for k, (sql, dttm, cols) in TABLES.items()] + [cuts] + records


def dashboards():
    ds = f"owner_score_{LANG}"
    # The cut's choices never empty (cuts_sql); it applies to every chart by
    # its column, `cut`.
    cuts = f"owner_cuts_{LANG}"
    return [{"lang": LANG, "slug": SLUG, "uuid": DASHBOARD_UUID, "texts": TEXTS,
             "tabs": [("mine", "Mi calidad"), ("fix", "Qué corregir"),
                      ("records", rec.TEXTS["records"]), ("corrections", "Correcciones"), ("owners", "[[Owners]]"),
                      ("campaigns", "Campañas")],
             "label_colors": SERIES_COLOURS,
             "css": rec.CSS,
             # (key, name, column, dataset, required, parent)
             "filters": [("cut", TEXTS["filter_cut"], "cut", cuts, True, None),
                         ("owner_group", TEXTS["filter_group"], "owner_group", ds, False, None),
                         ("owner", TEXTS["filter_owner"], "owner", ds, False, "owner_group"),
                         ("campaign", TEXTS["filter_campaign"], "campaign_name",
                          f"owner_campaign_{LANG}", False, None)] + rec.filters(LANG)}]


def metric(expr, label):
    return {"expressionType": "SQL", "sqlExpression": expr, "label": label,
            "hasCustomLabel": True,
            "optionName": "metric_" + str(uuid.uuid5(uuid.NAMESPACE_URL, expr + label))[:8]}


def where(expr):
    return {"expressionType": "SQL", "sqlExpression": expr, "clause": "WHERE", "isExtra": False,
            "filterOptionName": "filter_" + str(uuid.uuid5(uuid.NAMESPACE_URL, expr))[:8]}


def bands(column):
    def rule(colour, op, **target):
        return {"column": column, "colorScheme": TEXT[colour], "operator": op,
                "useGradient": False, **target}
    return [rule("bad", "<", targetValue=RED_BELOW),
            rule("warn", "≤ x <", targetValueLeft=RED_BELOW, targetValueRight=AMBER_BELOW),
            rule("good", "≥", targetValue=AMBER_BELOW)]


def tile(expr, label, fmt, subtitle="", banded=False):
    p = {"viz_type": "big_number_total", "metric": metric(expr, label), "adhoc_filters": [],
         "header_font_size": 0.4, "subtitle": subtitle, "subtitle_font_size": 0.15,
         "y_axis_format": fmt, "show_metric_name": False, "force_timestamp_formatting": False,
         "time_format": "smart_date", "currency_format": {}}
    if banded:
        p["conditional_formatting"] = bands(label)
    return p


def line(metrics, fmt, bounds=(None, None), legend=False):
    return {"viz_type": "echarts_timeseries_line", "x_axis": "for_cut", "time_grain_sqla": "P1D",
            "metrics": metrics, "groupby": [], "adhoc_filters": [], "row_limit": 10000,
            "x_axis_sort_asc": True, "seriesType": "line", "show_value": False,
            "markerEnabled": True, "markerSize": 8, "show_legend": legend, "legendType": "plain",
            "legendOrientation": "top", "x_axis_title": "", "x_axis_title_margin": 15,
            "y_axis_title": "", "y_axis_title_margin": 15, "y_axis_title_position": "Left",
            "y_axis_format": fmt, "y_axis_bounds": list(bounds), "truncateYAxis": True,
            "x_axis_time_format": "%Y-%m-%d", "rich_tooltip": True,
            "tooltipTimeFormat": "%Y-%m-%d", "truncateXAxis": True, "zoomable": False,
            "comparison_type": "values", "forecastEnabled": False,
            "color_scheme": "supersetColors"}


def bars(category, expr, label, fmt, top, hover=None):
    """Horizontal bars, the most important at the top (`top`: "high" for
    the highest value, "low" for the lowest), the first TOP by that order.
    The x axis is `category` and is never in `groupby` too (Superset
    refuses a label twice): with `hover`, each bar is its own series named
    by it, so the series limit keeps the TOP and the tooltip shows it;
    without it, one series, its rows ordered by the metric and limited to
    the TOP. ECharts draws a horizontal chart's first category at the
    bottom, so the sort is the reverse of the reading order."""
    m = metric(expr, label)
    series = [hover] if hover and hover != category else []
    limit = ({"row_limit": 10000, "series_limit": TOP, "x_axis_sort": "sum"} if series
             else {"row_limit": TOP, "x_axis_sort": label})
    return {"viz_type": "echarts_timeseries_bar", "x_axis": category, "metrics": [m],
            "groupby": series, "adhoc_filters": [], **limit,
            "series_limit_metric": m, "order_desc": top == "high",
            "orientation": "horizontal", "x_axis_sort_asc": top == "high",
            "stack": "Stack", "show_value": True, "only_total": True, "show_legend": False,
            "legendType": "plain", "legendOrientation": "top", "sort_series_type": "name",
            "sort_series_ascending": True, "x_axis_title": "", "x_axis_title_margin": 15,
            "y_axis_title": "", "y_axis_title_margin": 15, "y_axis_title_position": "Left",
            "y_axis_format": fmt, "y_axis_bounds": [0, None], "truncateYAxis": True,
            "xAxisLabelRotation": 0, "truncateXAxis": True, "rich_tooltip": False,
            "zoomable": False, "comparison_type": "values", "forecastEnabled": False,
            "color_scheme": BAR_SCHEME}


def distribution():
    """Vertical bars: owners per 5-point stretch of the score, low to high."""
    return {"viz_type": "echarts_timeseries_bar", "x_axis": "score_from",
            "metrics": [metric("COUNT(*)", "[[Owners]]")], "groupby": [], "adhoc_filters": [],
            "row_limit": 10000, "orientation": "vertical", "x_axis_sort": "score_from",
            "x_axis_sort_asc": True, "show_value": True, "show_legend": False,
            "x_axis_title": COLUMNS["score_from"], "x_axis_title_margin": 30,
            "y_axis_title": "", "y_axis_title_margin": 15, "y_axis_title_position": "Left",
            "y_axis_format": ",d", "y_axis_bounds": [0, None], "truncateYAxis": True,
            "xAxisLabelRotation": 0, "truncateXAxis": True, "rich_tooltip": True,
            "zoomable": False, "comparison_type": "values", "forecastEnabled": False,
            "color_scheme": BAR_SCHEME}


def table(columns, order, formats):
    """Raw rows, in `order` ((column, ascending), …)."""
    return {"viz_type": "table", "query_mode": "raw", "all_columns": columns,
            "order_by_cols": [f'["{c}", {str(asc).lower()}]' for c, asc in order],
            "groupby": [], "metrics": [], "percent_metrics": [], "adhoc_filters": [],
            "row_limit": 10000, "server_page_length": 20, "server_pagination": False,
            "include_search": True, "show_cell_bars": True, "table_timestamp_format": "%Y-%m-%d",
            "column_config": {c: {"d3NumberFormat": f} for c, f in formats.items()}}


def sums(groupby, metrics, formats):
    """`metrics` summed per `groupby`, the first metric's largest first."""
    return {"viz_type": "table", "query_mode": "aggregate", "groupby": groupby,
            "metrics": metrics, "all_columns": [], "percent_metrics": [], "adhoc_filters": [],
            "timeseries_limit_metric": metrics[0], "order_desc": True, "row_limit": 10000,
            "server_page_length": 20, "server_pagination": False, "include_search": False,
            "show_cell_bars": True, "table_timestamp_format": "%Y-%m-%d",
            "column_config": {c: {"d3NumberFormat": f} for c, f in formats.items()}}


def charts(lang=LANG):
    """The dashboard's charts in order, each with its tab, row and size (a
    row is 12 wide; a height unit is 8 px)."""
    t, c = {**TEXTS, **rec.TEXTS}, COLUMNS
    ds = {k: f"owner_{k}_{lang}" for k in list(TABLES) + [k for k, _, _ in rec.tables("", "")]}
    closure = "SUM(closed) / NULLIF(CAST(SUM(open_before) AS DOUBLE), 0)"
    closed_share = "100 * SUM(closed) / NULLIF(CAST(SUM(open_at_start) AS DOUBLE), 0)"
    # Toward the goal: the closed share for a closing goal, else the score.
    progress = f"CASE WHEN MAX(goal) = 'close_percent' THEN {closed_share} ELSE {SCORE} END"
    met = (f"CASE WHEN ({progress}) >= MAX(target) THEN 'Cumplida' "
           "ELSE 'Aún no' END")

    def ch(key, tab, dataset, row, width, height, params, note=None):
        return {"key": key, "title": t[key], "description": note, "tab": tab,
                "dataset": ds[dataset], "row": row, "width": width, "height": height,
                "params": params}

    # The records' tab's last: the other charts keep their places.
    return own_charts(ch, t, c, closure, closed_share, progress, met) + rec.charts(ch, table)


def own_charts(ch, t, c, closure, closed_share, progress, met):
    """The charts of every tab but the records'."""
    return [
        ch("score", "mine", "score", "tiles", 4, 26,
           tile(SCORE, c["score"], ".1f", t["bands"], banded=True), t["score_note"]),
        ch("clients", "mine", "score", "tiles", 2, 26,
           tile("SUM(clients)", c["clients"], ",d", t["clients_sub"])),
        ch("failures", "mine", "score", "tiles", 2, 26,
           tile("SUM(failures)", c["failures"], ",d"), t["failures_note"]),
        ch("open", "mine", "score", "tiles", 2, 26,
           tile("SUM(open)", c["open"], ",d", t["findings_sub"])),
        ch("overdue", "mine", "score", "tiles", 2, 26,
           tile("SUM(overdue)", c["overdue"], ",d", t["findings_sub"]), t["overdue_note"]),
        ch("trend", "mine", "timeline", "trend", 12, 50,
           line([metric(SCORE, c["score"])], ".1f"), t["trend_note"]),
        ch("split", "mine", "score", "split", 12, 40,
           sums(["dataset"], [metric("SUM(clients)", c["clients"]), metric(SCORE, c["score"]),
                              metric("SUM(failures)", c["failures"]),
                              metric("SUM(open)", c["open"]),
                              metric("SUM(overdue)", c["overdue"])],
                {c["score"]: ".1f"}), t["split_note"]),
        ch("fix_rules", "fix", "fields", "bars", 6, 80,
           bars("rule", "SUM(priority)", c["priority"], ",.2f", "high", hover="rule_hover"),
           t["fix_rules_note"]),
        ch("fix_fields", "fix", "fields", "bars", 6, 80,
           bars("field", "SUM(open)", c["open"], ",d", "high")),
        ch("fix_table", "fix", "fields", "table", 12, 60,
           table(["field", "rule", "rule_text", "dimension", "severity", "open", "new",
                  "failures", "priority"], [("priority", False), ("open", False)],
                 {"priority": ",.2f"})),
        ch("timeline", "corrections", "timeline", "timeline", 8, 50,
           line([metric("SUM(open)", "Abiertos"), metric("SUM(opened)", "Nuevos"),
                 metric("SUM(closed)", "Cerrados")], ",d", (0, None), legend=True),
           t["timeline_note"]),
        ch("closure", "corrections", "score", "timeline", 4, 50,
           tile(closure, c["closure_rate"], ".1%", t["closure_sub"]), t["closure_note"]),
        ch("closure_trend", "corrections", "timeline", "closure", 12, 40,
           line([metric(closure, c["closure_rate"])], ".0%", (0, 1))),
        ch("rank_failures", "owners", "totals", "rank", 4, 80,
           bars("owner", "SUM(failures)", c["failures"], ",d", "high")),
        ch("rank_score", "owners", "totals", "rank", 4, 80,
           bars("owner", "MIN(score)", c["score"], ".1f", "low")),
        ch("rank_overdue", "owners", "totals", "rank", 4, 80,
           bars("owner", "SUM(overdue)", c["overdue"], ",d", "high")),
        ch("distribution", "owners", "totals", "distribution", 12, 40, distribution(),
           t["distribution_note"]),
        ch("rank_table", "owners", "totals", "rank_table", 12, 60,
           table(["owner", "owner_group", "clients", "score", "failures", "open", "overdue"],
                 [("score", True), ("owner", True)], {"score": ".1f"})),
        ch("camp_progress", "campaigns", "campaign", "camp_tiles", 4, 26,
           tile(closed_share, c["closed"], ".1f", "%"), t["camp_progress_note"]),
        ch("camp_score", "campaigns", "campaign", "camp_tiles", 4, 26,
           tile(SCORE, c["score"], ".1f", t["bands"], banded=True)),
        ch("camp_start", "campaigns", "campaign", "camp_tiles", 2, 26,
           tile("SUM(open_at_start)", c["open_at_start"], ",d", t["camp_start_sub"])),
        ch("camp_closed", "campaigns", "campaign", "camp_tiles", 2, 26,
           tile("SUM(closed)", c["closed"], ",d", t["camp_closed_sub"])),
        ch("camp_open", "campaigns", "campaign", "camp_counts", 6, 26,
           tile("SUM(open)", c["open"], ",d")),
        ch("camp_overdue", "campaigns", "campaign", "camp_counts", 6, 26,
           tile("SUM(overdue)", c["overdue"], ",d"), t["overdue_note"]),
        ch("camp_lowest", "campaigns", "campaign", "camp_lowest", 12, 60,
           bars("owner", progress, "Avance", ".1f", "low"), t["camp_lowest_note"]),
        ch("camp_table", "campaigns", "campaign", "camp_table", 12, 60,
           sums(["campaign_name", "owner", "owner_group"],
                [metric(progress, "Avance"), metric("MAX(target)", c["target"]),
                 metric(met, "Meta cumplida"), metric("SUM(open_at_start)", c["open_at_start"]),
                 metric("SUM(closed)", c["closed"]), metric("SUM(open)", c["open"]),
                 metric("SUM(overdue)", c["overdue"])],
                {"Avance": ".1f", c["target"]: ".1f"}), t["camp_table_note"]),
    ]
