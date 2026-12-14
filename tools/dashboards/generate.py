#!/usr/bin/env python3
"""The dashboards the module ships (core decision 0089, point 7), from one
definition, in Superset's assets export format, unpacked under `assets/`:
sorted keys, a fixed timestamp, fixed UUIDs, no database (every dataset
names the "Quality results" connection by its UUID, which superset-init
makes). JSON is YAML: Superset's importer reads the files as written.

In Spanish only (the user's ruling of 2026-12-01): one dashboard, the
data quality's (tools/dashboards/quality.py), in tabs: its summary, the
quality dimensions (core decision 0095, step 6; their datasets and
charts in tools/dashboards/dimensions.py), the rule charts, the entity's,
the SFC's and the groups' and queues' (tools/dashboards/entity.py, sfc.py
and groups.py) and the checked e-mail domains (emails.py, core decision
0097), over gold's `v_chart_<id>`; its filters and the charts that apply to a dataset
from tools/dashboards/applies.py.

    python3 tools/dashboards/generate.py            # write assets/
    python3 tools/dashboards/generate.py --check    # assets/ is what the definition gives
"""

import argparse
import json
import shutil
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advisors  # noqa: E402  (the definitions, beside this file)
import applies  # noqa: E402
import dimensions  # noqa: E402
import emails  # noqa: E402
import entity  # noqa: E402
import groups  # noqa: E402
import quality  # noqa: E402
from query_context import query_context  # noqa: E402
import sfc  # noqa: E402

DEFINITIONS = (dimensions, quality, entity, sfc, groups, emails, applies, advisors)
# The definitions that ship dashboards (their charts and filters).
BOARDS = (quality, advisors)

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
# The export's timestamp: the same each run, so the files change only when
# the dashboards do.
FIXED_TIMESTAMP = "2000-01-01T00:00:00+00:00"
# superset-init's connection (init/superset_init.py, DATABASE_UUID).
DATABASE_UUID = "4cb5b7e6-1e14-53af-be23-5e3590f0bf3a"
# The namespace of every UUID derived from a name below; never changed.
NS = uuid.UUID("cab9afad-9d17-46de-aad5-05f6cc3c41af")


def uid(name):
    return str(uuid.uuid5(NS, name))


def dataset_file(ds):
    """A virtual dataset over gold, as Superset's export writes one."""
    return {
        "table_name": ds["name"], "main_dttm_col": ds.get("dttm"), "description": None,
        "default_endpoint": None, "offset": 0, "cache_timeout": None, "catalog": None,
        "schema": "quality_gold", "sql": ds["sql"], "params": None, "template_params": None,
        "filter_select_enabled": True, "fetch_values_predicate": None, "extra": None,
        "normalize_columns": False, "always_filter_main_dttm": False,
        "uuid": uid("dataset-" + ds["name"]), "version": "1.0.0",
        "database_uuid": DATABASE_UUID,
        "metrics": [{"metric_name": "count", "verbose_name": "COUNT(*)", "metric_type": "count",
                     "expression": "COUNT(*)", "description": None, "d3format": None,
                     "currency": None, "extra": {"warning_markdown": None},
                     "warning_text": None}]
        + [{"metric_type": None, "description": None, "d3format": None, "currency": None,
            "extra": {"warning_markdown": None}, "warning_text": None, **m}
           for m in ds.get("metrics", [])],
        "columns": [{"column_name": name, "verbose_name": label, "is_dttm": name == ds.get("dttm"),
                     "is_active": True, "type": ty, "advanced_data_type": None, "groupby": True,
                     "filterable": True, "expression": None, "description": None,
                     "python_date_format": None, "extra": {}}
                    for name, ty, label in sorted(ds["columns"])],
    }


def position(title, charts, tabs=None):
    """The layout: rows of charts, under one tab each when `tabs` (key,
    title) are given, in their order. Superset draws only the open tab's
    charts (its default)."""
    pos = {"DASHBOARD_VERSION_KEY": "v2",
           "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": []},
           "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": title}}}
    parents = {}
    # An empty GRID_ID stays beside top-level tabs, as Superset's own
    # tabbed example (examples/sales_dashboard) keeps it.
    pos["GRID_ID"] = {"type": "GRID", "id": "GRID_ID", "children": [], "parents": ["ROOT_ID"]}
    if tabs:
        pos["ROOT_ID"]["children"] = ["TABS-main"]
        pos["TABS-main"] = {"type": "TABS", "id": "TABS-main", "children": [],
                            "parents": ["ROOT_ID"], "meta": {}}
        for key, text in tabs:
            tid = f"TAB-{key}"
            pos["TABS-main"]["children"].append(tid)
            pos[tid] = {"type": "TAB", "id": tid, "children": [],
                        "parents": ["ROOT_ID", "TABS-main"],
                        "meta": {"text": text}}
            parents[key] = ["ROOT_ID", "TABS-main", tid]
    else:
        pos["ROOT_ID"]["children"] = ["GRID_ID"]
    rows = {}
    for n, ch in enumerate(charts, 1):
        up = parents[ch["tab"]] if tabs else ["ROOT_ID", "GRID_ID"]
        row = f"ROW-{ch['tab']}-{ch['row']}" if tabs else f"ROW-{ch['row']}"
        if row not in rows:
            rows[row] = {"type": "ROW", "id": row, "children": [], "parents": up,
                         "meta": {"background": "BACKGROUND_TRANSPARENT"}}
            pos[up[-1]]["children"].append(row)
        cid = f"CHART-{ch['key']}"
        rows[row]["children"].append(cid)
        # chartId: numbered by the chart's place, as the normaliser does;
        # the importer replaces it with the installation's id.
        pos[cid] = {"type": "CHART", "id": cid, "children": [], "parents": up + [row],
                    "meta": {"width": ch["width"], "height": ch["height"], "chartId": n,
                             "uuid": ch["uuid"], "sliceName": ch["title"]}}
    pos.update(rows)
    return pos


def native_filter(key, name, column, dataset_uuid, parent=None, required=True, sort_metric=None,
                  multi=False):
    """A required single choice that starts on its first value (the newest
    cut: values sorted descending), over the whole dashboard; not
    `required`, an optional single choice that starts empty. `requiredFirst`
    makes the dashboard wait for that first value and apply it before the
    charts load: without it the charts load unfiltered (every dataset and
    cut together) until a person presses Apply. No
    `chartsInScope`: it holds chart ids, which the importer does not
    remap; superset-init writes it after the import (init/shipped_assets.py).
    `sort_metric`: the values listed by that metric of the dataset, the
    highest first, so the first value is the highest's. `multi`: several
    values at once (optional filters only)."""
    return {"id": f"NATIVE_FILTER-{key}", "name": name, "filterType": "filter_select",
            "type": "NATIVE_FILTER", "targets": [{"datasetUuid": dataset_uuid, "column": {"name": column}}],
            "controlValues": {"enableEmptyFilter": required, "defaultToFirstItem": required,
                              "multiSelect": multi, "searchAllOptions": False,
                              "inverseSelection": False,
                              "sortAscending": column != "cut" and not sort_metric,
                              **({"sortMetric": sort_metric} if sort_metric else {})},
            **({"sortMetric": sort_metric} if sort_metric else {}),
            "defaultDataMask": {"extraFormData": {}, "filterState": {}, "ownState": {}},
            "cascadeParentIds": [f"NATIVE_FILTER-{parent}"] if parent else [],
            "scope": {"rootPath": ["ROOT_ID"], "excluded": []}, "description": "",
            "requiredFirst": required}


def dashboard_file(board, charts, datasets):
    t = board["texts"]
    if "filters" in board:
        # (key, name, column, dataset key, required, parent[, multi])
        filters = [native_filter(k, name, col, datasets[ds]["uuid"], parent, required,
                                 multi=bool(rest and rest[0]))
                   for k, name, col, ds, required, parent, *rest in board["filters"]]
    else:
        by_field = datasets[board["filter_dataset"]]["uuid"]
        filters = [native_filter("dataset", t["filter_dataset"], "dataset", by_field,
                                 sort_metric=board.get("filter_sort_metric")),
                   native_filter("cut", t["filter_cut"], "cut", by_field, parent="dataset",
                                 sort_metric=board.get("filter_cut_sort_metric"))]
    return {"dashboard_title": t["title"], "description": None, "css": board.get("css", ""), "slug": board["slug"],
            "certified_by": None, "certification_details": None, "published": True,
            "uuid": board["uuid"], "position": position(t["title"], charts, board.get("tabs")),
            "metadata": {"color_scheme": "supersetColors",
                         "label_colors": board.get("label_colors", {}),
                         "shared_label_colors": [], "color_scheme_domain": [],
                         "cross_filters_enabled": False, "native_filter_configuration": filters,
                         "chart_configuration": {}, "refresh_frequency": 0,
                         "timed_refresh_immune_slices": [], "expanded_slices": {},
                         "default_filters": "{}"},
            "version": "1.0.0"}


def files():
    """Every file of the assets, by its path under assets/, as values."""
    out = {"metadata.yaml": {"version": "1.0.0", "type": "assets", "timestamp": FIXED_TIMESTAMP}}
    datasets = {}
    for ds in (d for m in DEFINITIONS for d in m.datasets()):
        f = dataset_file(ds)
        datasets[ds["key"]] = f
        out[f"datasets/{ds['name']}.yaml"] = f
    for m, board in ((m, b) for m in BOARDS for b in m.dashboards()):
        charts = []
        keys = [ch["key"] for ch in m.charts(board["lang"])]
        assert len(keys) == len(set(keys)), f"{board['slug']}: two charts share a key"
        for ch in m.charts(board["lang"]):
            ch = {**ch, "uuid": uid(f"chart-{board['slug']}-{ch['key']}")}
            charts.append(ch)
            params = {**ch["params"], "datasource": "0__table", "annotation_layers": [],
                      "time_range": "No filter", "extra_form_data": {}, "dashboards": []}
            out[f"charts/{board['slug']}_{ch['key']}.yaml"] = {
                "slice_name": ch["title"], "description": ch.get("description"),
                "certified_by": None, "certification_details": None,
                "viz_type": params["viz_type"], "params": params,
                "query_context": query_context(params),
                "cache_timeout": None, "uuid": ch["uuid"], "version": "1.0.0",
                "dataset_uuid": datasets[ch["dataset"]]["uuid"]}
        out[f"dashboards/{board['slug']}.yaml"] = dashboard_file(board, charts, datasets)
    return out


def render(body):
    return json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def validate(out):
    """What the importer needs and the decision asks: every chart a
    dashboard places exists, every chart's dataset is shipped and its x
    axis is not also a series (`groupby`), both
    languages of a dashboard place the same charts, no connection is
    shipped."""
    uuids = {v["uuid"] for k, v in out.items() if k.startswith(("charts/", "datasets/"))}
    sets = {v["uuid"] for k, v in out.items() if k.startswith("datasets/")}
    counts = {}
    for k, v in out.items():
        assert not k.startswith("databases/"), f"{k}: the module's connection is never shipped"
        if k.startswith("charts/"):
            assert v["dataset_uuid"] in sets, f"{k}: its dataset is not shipped"
            axis = v["params"].get("x_axis")
            assert axis is None or axis not in v["params"].get("groupby", []), \
                f"{k}: its x axis is in groupby too (Superset refuses a label twice)"
        if k.startswith("dashboards/"):
            placed = [m["meta"]["uuid"] for m in v["position"].values()
                      if isinstance(m, dict) and m.get("type") == "CHART"]
            assert len(placed) == len(set(placed)), f"{k}: a chart placed twice"
            assert set(placed) <= uuids, f"{k}: places a chart not shipped"
            for f in v["metadata"]["native_filter_configuration"]:
                assert all(t["datasetUuid"] in sets for t in f["targets"]), f"{k}: a filter's dataset"
                assert "chartsInScope" not in f, f"{k}: a filter names chart ids"
                first = f["controlValues"]["defaultToFirstItem"]
                assert f.get("requiredFirst") == first, f"{k}: a filter does not apply before the charts"
            counts.setdefault(v["slug"].rsplit("-", 1)[0], set()).add(len(placed))
    assert counts, "no dashboard"
    for family, n in counts.items():
        assert len(n) == 1, f"{family}: the languages place different charts: {n}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="fail if assets/ differs from the definition")
    a = ap.parse_args()
    out = files()
    validate(out)
    if a.check:
        have = {p.relative_to(ASSETS).as_posix(): p.read_text(encoding="utf-8")
                for p in ASSETS.rglob("*.yaml")} if ASSETS.is_dir() else {}
        want = {k: render(v) for k, v in out.items()}
        diff = sorted(k for k in set(have) | set(want) if have.get(k) != want.get(k))
        if diff:
            sys.exit("assets/ differs from the definition (run tools/dashboards/generate.py): "
                     + ", ".join(diff))
        print(f"assets: {len(want)} files as the definition gives")
        return
    shutil.rmtree(ASSETS, ignore_errors=True)
    for name, body in sorted(out.items()):
        path = ASSETS / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(body), encoding="utf-8")
    print(f"wrote {ASSETS.relative_to(ROOT)}: {len(out)} files")


if __name__ == "__main__":
    main()
