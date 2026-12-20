"""The dashboards the module ships (core decision 0089, point 7.5),
imported by superset-init at install and every update: the image's
`assets/` (Superset's assets export, unpacked, written by
tools/dashboards/generate.py), imported with overwrite, matched by UUID,
so an update replaces what an earlier one installed and an author's copy
saved under another UUID is kept.

The assets carry no connection: every dataset names "Quality results" by
its UUID, which superset-init has just made (a sparse import resolves it
among the installed connections, so the import neither changes nor
connects to it). Prints names and counts only.
"""

import os
from pathlib import Path

ASSETS = Path(os.environ.get("QD_ASSETS_PATH", "/app/qd/assets"))
FOLDERS = ("dashboards", "charts", "datasets")
# Dashboards an earlier version shipped and this one does not: removed at
# import with the charts only they placed (the user's rulings of
# 2026-12-01 and 2026-12-02: Spanish only, the dimensions a tab of the
# data quality dashboard).
RETIRED = {"ee42502e-e1dc-4396-aa25-509e6944c6a8": "qd-dimensions-es",
           "d0ef0d4a-7422-4c74-a424-622a795950cd": "qd-dimensions-en"}
# The advisors' datasets before quality decision 0112 named them the
# owners': deleted at import with the charts drawn from them.
RETIRED_DATASETS = "qd_advisor_"
# The words the owners' dashboard's tokens take (`[[owner]]`, `[[Owner]]`
# capitalised): these by default, the entity's when a sign-in finds them
# in gold (config/qd_owner_labels.py), carried in the dashboard's metadata
# as `qd_owner_words`.
DEFAULT_WORDS = {"owner": "responsable", "owners": "responsables", "group": "grupo",
                 "groups": "grupos", "record": "registro", "records": "registros"}
WORDS_KEY = "qd_owner_words"


def render(contents, words):
    """The assets' texts with each `[[word]]` of `words` put in, `[[Word]]`
    capitalised."""
    out = {}
    for rel, text in contents.items():
        for word, value in words.items():
            text = text.replace(f"[[{word}]]", value)
            text = text.replace(f"[[{word[0].upper()}{word[1:]}]]", value[:1].upper() + value[1:])
        out[rel] = text
    return out


def read_assets(root):
    """The assets' files by their path under the root; nothing else."""
    contents = {}
    for path in sorted(root.rglob("*")):
        if path.is_dir():
            continue
        rel = path.relative_to(root).as_posix()
        if path.is_symlink() or not rel.endswith(".yaml"):
            raise SystemExit(f"assets/{rel}: only .yaml files are shipped")
        if rel != "metadata.yaml" and rel.split("/")[0] not in FOLDERS:
            raise SystemExit(f"assets/{rel}: not a dashboards, charts or datasets file")
        contents[rel] = path.read_text(encoding="utf-8")
    if contents and "metadata.yaml" not in contents:
        raise SystemExit("assets/metadata.yaml: missing")
    return contents


def check_connection(contents, database_uuid):
    import yaml

    for k in [k for k in contents if k.startswith("datasets/")]:
        if yaml.safe_load(contents[k]).get("database_uuid") != database_uuid:
            raise SystemExit(f"assets/{k}: does not name the module's connection")


def scope_filters(dashboard, ids):
    """Every native filter of the dashboard over every chart and every tab
    of it: the export's `chartsInScope` holds chart ids, which the importer
    does not remap, and the dashboard applies a filter only to the charts
    listed there; `tabsInScope`, the tabs of its layout, keeps the filter
    in the bar on every tab. Returns whether the metadata changed."""
    import json

    meta = json.loads(dashboard.json_metadata or "{}")
    layout = json.loads(dashboard.position_json or "{}")
    ids = sorted(ids)
    tabs = sorted(k for k, v in layout.items() if isinstance(v, dict) and v.get("type") == "TAB")
    changed = False
    for f in meta.get("native_filter_configuration", []):
        if f.get("chartsInScope") != ids or f.get("tabsInScope") != tabs:
            f["chartsInScope"], f["tabsInScope"] = ids, tabs
            changed = True
    if changed:
        dashboard.json_metadata = json.dumps(meta, sort_keys=True)
    return changed


def retire(db):
    """Deletes the retired dashboards and every chart they placed that no
    other dashboard places (an author's chart on another dashboard stays).
    Returns how many dashboards were deleted."""
    from uuid import UUID

    from superset.connectors.sqla.models import SqlaTable
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice

    gone = db.session.query(Dashboard).filter(
        Dashboard.uuid.in_([UUID(u) for u in RETIRED])).all()
    for d in gone:
        only = [c for c in d.slices if all(o.id == d.id for o in c.dashboards)]
        print(f"dashboard {d.uuid} {d.slug} retired, charts={len(only)}")
        d.slices = []
        db.session.delete(d)
        for c in only:
            db.session.delete(c)
    old = db.session.query(SqlaTable).filter(SqlaTable.table_name.like(RETIRED_DATASETS + "%")).all()
    for t in old:
        charts = db.session.query(Slice).filter(Slice.datasource_type == "table",
                                                 Slice.datasource_id == t.id).all()
        print(f"dataset {t.table_name} retired, charts={len(charts)}")
        for c in charts:
            c.dashboards = []
            db.session.delete(c)
        db.session.delete(t)
    db.session.commit()
    return len(gone)


def import_assets(db, owner, database_uuid, words=None):
    """Imports the shipped assets as `owner`, their tokens in `words` (the
    defaults by default); every dashboard published and owned by it, the
    words in its metadata. Returns how many dashboards were imported."""
    import json

    import yaml
    from superset.commands.importers.v1.assets import ImportAssetsCommand
    from superset.connectors.sqla.models import SqlaTable
    from sqlalchemy import select
    from superset.models.dashboard import Dashboard, dashboard_slices
    from superset.models.slice import Slice
    from superset.utils.core import override_user

    contents = read_assets(ASSETS) if ASSETS.is_dir() else {}
    if not contents:
        print("assets: none shipped")
        return 0
    check_connection(contents, database_uuid)
    words = {**DEFAULT_WORDS, **(words or {})}
    contents = render(contents, words)
    uuids = {yaml.safe_load(v)["uuid"] for k, v in contents.items() if k.split("/")[0] in FOLDERS}
    with override_user(owner):
        ImportAssetsCommand(contents, sparse=True).run()
    dashes = db.session.query(Dashboard).filter(Dashboard.uuid.in_(uuids)).all()
    charts = db.session.query(Slice).filter(Slice.uuid.in_(uuids)).all()
    sets = db.session.query(SqlaTable).filter(SqlaTable.uuid.in_(uuids)).all()
    for obj in dashes + charts + sets:
        if owner not in obj.owners:
            obj.owners.append(owner)
    for d in dashes:
        d.published = True
        on_it = db.session.execute(select(dashboard_slices.c.slice_id)
                                   .where(dashboard_slices.c.dashboard_id == d.id))
        scope_filters(d, [row[0] for row in on_it])
        meta = json.loads(d.json_metadata or "{}")
        meta[WORDS_KEY] = words
        d.json_metadata = json.dumps(meta, sort_keys=True)
    db.session.commit()
    for d in sorted(dashes, key=lambda d: d.slug or ""):
        print(f"dashboard {d.uuid} {d.slug} charts={len(d.slices)}")
    print(f"assets: dashboards={len(dashes)} charts={len(charts)} datasets={len(sets)}")
    return len(dashes)
