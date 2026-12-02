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
    """Every native filter of the dashboard over every chart on it: the
    export's `chartsInScope` holds chart ids, which the importer does not
    remap, and the dashboard applies a filter only to the charts listed
    there. Returns whether the metadata changed."""
    import json

    meta = json.loads(dashboard.json_metadata or "{}")
    ids = sorted(ids)
    changed = False
    for f in meta.get("native_filter_configuration", []):
        if f.get("chartsInScope") != ids or f.get("tabsInScope") != []:
            f["chartsInScope"], f["tabsInScope"] = ids, []
            changed = True
    if changed:
        dashboard.json_metadata = json.dumps(meta, sort_keys=True)
    return changed


def import_assets(db, owner, database_uuid):
    """Imports the shipped assets as `owner`; every dashboard published and
    owned by it. Returns how many dashboards were imported."""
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
    db.session.commit()
    for d in sorted(dashes, key=lambda d: d.slug or ""):
        print(f"dashboard {d.uuid} {d.slug} charts={len(d.slices)}")
    print(f"assets: dashboards={len(dashes)} charts={len(charts)} datasets={len(sets)}")
    return len(dashes)
