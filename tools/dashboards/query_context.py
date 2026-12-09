"""A shipped chart's `query_context`, as Superset 6.1's Explore saves it with
the chart: the queries its frontend builds from the chart's params
(superset-ui's buildQueryObject and each plugin's buildQuery, for the viz
types the dashboards use). Superset's chart API (`GET
/api/v1/chart/<id>/data`) replays a chart from it; without it the API
cannot (load test of 2026-12-09, finding 12). The importer puts the
installation's dataset id in place of the 0 written here.

Checked against the queries a browser sent for the advisors' dashboard
(every chart of its tabs, filters aside): the same queries.
"""

import json

# The query object's fields every viz type gets (buildQueryObject).
VIZ_TYPES = ("big_number_total", "table", "pivot_table_v2", "echarts_timeseries_bar",
             "echarts_timeseries_line", "bubble_v2")


def label(metric_or_column):
    """getMetricLabel / getColumnLabel: a saved name, or an adhoc's label."""
    if isinstance(metric_or_column, str):
        return metric_or_column
    return metric_or_column.get("label") or metric_or_column.get("sqlExpression")


def unique(items):
    """removeDuplicates by label, first kept."""
    seen, out = set(), []
    for item in items:
        if label(item) not in seen:
            seen.add(label(item))
            out.append(item)
    return out


def listed(value):
    return [] if value is None else value if isinstance(value, list) else [value]


def filters_and_extras(p):
    """processFilters and extractExtras: SQL adhoc filters joined into
    extras' where/having, simple ones as filters."""
    where, having, simple = [], [], []
    for f in p.get("adhoc_filters") or []:
        if f.get("expressionType") == "SIMPLE":
            if f["clause"] == "WHERE":
                simple.append({"col": f["subject"], "op": f["operator"], "val": f.get("comparator")})
        else:
            (where if f["clause"] == "WHERE" else having).append(f["sqlExpression"])

    def clause(exps):
        return " AND ".join(f"({e}\n)" if "--" in e else f"({e})" for e in exps)

    extras = {"having": clause(having), "where": clause(where)}
    if p.get("time_grain_sqla"):
        extras = {"time_grain_sqla": p["time_grain_sqla"], **extras}
    return simple, extras


def base_query(p):
    """buildQueryObject: the fields every query of the chart starts with."""
    metrics = unique(listed(p.get("metrics")) + listed(p.get("metric"))
                     + listed(p.get("x")) + listed(p.get("y")) + listed(p.get("size")))
    columns = unique(listed(p.get("columns")) + listed(p.get("groupby")) + listed(p.get("all_columns"))
                     + listed(p.get("series")))
    orderby = [json.loads(o) for o in p.get("order_by_cols") or []]
    filters, extras = filters_and_extras(p)
    q = {"time_range": p.get("time_range") or None, "filters": filters, "extras": extras,
         "applied_time_extras": {}, "columns": columns,
         "metrics": metrics or None, "orderby": orderby or None,
         "annotation_layers": p.get("annotation_layers") or [],
         "row_limit": int(p["row_limit"]) if p.get("row_limit") is not None else None,
         "series_columns": p.get("series_columns"),
         "series_limit": p.get("series_limit", 0),
         "series_limit_metric": p.get("timeseries_limit_metric") or p.get("series_limit_metric") or None,
         "group_others_when_limit_reached": p.get("group_others_when_limit_reached", False),
         "order_desc": p.get("order_desc", True), "url_params": p.get("url_params") or {},
         "custom_params": {}, "custom_form_data": {}}
    return q


def table(p, q):
    if p.get("query_mode") == "raw":
        q.update(columns=listed(p.get("all_columns")), metrics=None, series_limit_metric=None)
    else:
        q["columns"] = listed(p.get("groupby"))
        metrics = q["metrics"] or []
        q["metrics"] = metrics
        by = p.get("timeseries_limit_metric")
        q["orderby"] = [[by, not p.get("order_desc", True)]] if by else [[metrics[0], False]] if metrics else None
    q.update(post_processing=[], time_offsets=[])
    return [q]


def pivot(p, q):
    lookup = p.get("temporal_columns_lookup") or {}
    grain = p.get("time_grain_sqla")
    columns = []
    for c in listed(p.get("groupbyColumns")) + listed(p.get("groupbyRows")):
        if isinstance(c, str) and grain and lookup.get(c):
            c = {"timeGrain": grain, "columnType": "BASE_AXIS", "sqlExpression": c, "label": c,
                 "expressionType": "SQL"}
        columns.append(c)
    by = p.get("series_limit_metric") or (q["metrics"] or [None])[0]
    q.update(columns=columns, orderby=[[by, not p.get("order_desc", True)]] if by else None)
    return [q]


def timeseries(p, q):
    """The ECharts timeseries' (bar and line) query: the x axis as a base
    axis, groupby as series, its pivot, rename, sort and flatten."""
    x = p["x_axis"]
    axis = {"columnType": "BASE_AXIS", "sqlExpression": x, "label": x, "expressionType": "SQL",
            "isColumnReference": True}
    if p.get("time_grain_sqla"):
        axis = {"timeGrain": p["time_grain_sqla"], **axis}
    groupby = listed(p.get("groupby"))
    metrics = q["metrics"] or []
    by = q["series_limit_metric"] or (metrics[0] if metrics else None)
    q.update(columns=[axis] + groupby, series_columns=groupby,
             orderby=[[by, not q["order_desc"]]] if by else None, time_offsets=[])
    labels = [label(m) for m in metrics]
    steps = [{"operation": "pivot", "options": {
        "index": [x], "columns": [label(c) for c in groupby],
        "aggregates": {m: {"operator": "mean"} for m in labels},
        "drop_missing_columns": not p.get("show_empty_columns", True)}}]
    if len(metrics) == 1 and groupby and p.get("truncate_metric", True):
        steps.append({"operation": "rename", "options": {"columns": {labels[0]: None}, "level": 0,
                                                         "inplace": True}})
    sort = p.get("x_axis_sort")
    if sort and "x_axis_sort_asc" in p and not groupby and sort in [x] + labels:
        steps.append({"operation": "sort", "options": {"is_sort_index": True, "ascending": p["x_axis_sort_asc"]}
                      if sort == x else {"by": sort, "ascending": p["x_axis_sort_asc"]}})
    steps.append({"operation": "flatten"})
    q["post_processing"] = steps
    return [q]


def bubble(p, q):
    q["columns"] = listed(p.get("entity")) + listed(p.get("series"))
    q["orderby"] = [[q["orderby"][0], not q["order_desc"]]] if q["orderby"] else None
    return [q]


BUILD = {"big_number_total": lambda p, q: [q], "table": table, "pivot_table_v2": pivot,
         "echarts_timeseries_bar": timeseries, "echarts_timeseries_line": timeseries,
         "bubble_v2": bubble}


def query_context(params):
    """The chart's query_context as Superset stores it: a JSON string. Its
    dataset id (0 here) is the importer's to set."""
    viz = params["viz_type"]
    if viz not in BUILD:
        raise ValueError(f"no query for viz type {viz}: add it to tools/dashboards/query_context.py")
    queries = [{k: v for k, v in q.items() if v is not None} for q in BUILD[viz](params, base_query(params))]
    form_data = {**params, "force": False, "result_format": "json", "result_type": "full"}
    return json.dumps({"datasource": {"id": 0, "type": "table"}, "force": False, "queries": queries,
                       "form_data": form_data, "result_format": "json", "result_type": "full"},
                      ensure_ascii=False, sort_keys=True)
