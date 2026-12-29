"""superset-config: imports the dashboards of an entity's configuration
release (quality-sdk decision 0024, point 14). The agent runs it once per
release (`docker compose run --rm superset-config`), with the release's
`dashboards/` (Superset's export format, unpacked) mounted read-only at
QD_CONFIGURATION_PATH and a backup folder at QD_CONFIGURATION_BACKUP.

- A `databases/` entry is refused: every dataset is pointed at the
  module's "Quality results" connection, by its UUID.
- What the release will overwrite (its dashboards, matched by UUID) is
  exported first to the backup folder, as `before.zip`.
- The import overwrites by UUID, as superset-init's own; the dashboards
  are published and owned by superset-init's user.
- The release writes neutral names (`gold`'s); each dataset's tables are
  then read from the catalog quality says its layers are in
  (config/qd_catalogs.py). When quality cannot be asked now,
  superset-dashboards does it within a minute.
- The last line on standard output is `{"uuids": [...]}`, what was
  imported, for the agent. Names and counts only, never a secret.

    python superset_config_import.py
"""

import io
import json
import os
import sys
import zipfile
from pathlib import Path

import yaml

# The release's parts superset-config imports; anything else is refused.
FOLDERS = ("dashboards", "charts", "datasets")
INIT_USER = "bi-superset-init"


def read_release(root):
    """The release's files as Superset's importer takes them, by their path
    under the bundle's root."""
    contents = {}
    for path in sorted(root.rglob("*")):
        if path.is_dir():
            continue
        rel = path.relative_to(root).as_posix()
        top = rel.split("/")[0]
        if path.is_symlink() or not rel.endswith(".yaml"):
            raise SystemExit(f"{rel}: only .yaml files are imported")
        if top == "databases":
            raise SystemExit(f"{rel}: a release never carries a database; it uses the module's connection")
        if rel != "metadata.yaml" and top not in FOLDERS:
            raise SystemExit(f"{rel}: not a dashboards, charts or datasets file")
        contents[rel] = path.read_text(encoding="utf-8")
    if "metadata.yaml" not in contents:
        raise SystemExit("metadata.yaml: missing")
    return contents


def uuids_of(contents):
    """The UUID of every dashboard, chart and dataset of the release."""
    return {yaml.safe_load(v)["uuid"] for k, v in contents.items() if k.split("/")[0] in FOLDERS}


def point_at(contents, database_uuid):
    """Every dataset reads the module's connection."""
    for k in [k for k in contents if k.startswith("datasets/")]:
        config = yaml.safe_load(contents[k])
        config["database_uuid"] = str(database_uuid)
        contents[k] = yaml.safe_dump(config, sort_keys=True, allow_unicode=True)


def backup(dashboards, folder):
    """Superset's own export of the dashboards the release overwrites."""
    from superset.commands.dashboard.export import ExportDashboardsCommand

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        if dashboards:
            for name, body in ExportDashboardsCommand([d.id for d in dashboards]).run():
                z.writestr(f"before/{name}", body())
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "before.zip").write_bytes(buf.getvalue())
    print(f"backup: {len(dashboards)} dashboards")


def resolved(db):
    """The release's datasets (and every other of the connection) read from
    the catalogs quality says; names and counts only."""
    import qd_catalogs
    import superset_config as cfg

    try:
        changed = qd_catalogs.resolve_all(cfg, db.session)
        db.session.commit()
    except Exception as e:  # noqa: BLE001  superset-dashboards does it later
        db.session.rollback()
        print(f"catalogs: not resolved now ({type(e).__name__}); the dashboards service does it")
        return
    print(f"catalogs: {len(changed or [])} datasets resolved")


def main():
    root = Path(os.environ.get("QD_CONFIGURATION_PATH", ""))
    backup_dir = Path(os.environ.get("QD_CONFIGURATION_BACKUP", ""))
    if not root.is_dir() or not str(backup_dir):
        raise SystemExit("QD_CONFIGURATION_PATH and QD_CONFIGURATION_BACKUP are needed")
    contents = read_release(root)
    uuids = uuids_of(contents)

    from superset.app import create_app

    with create_app().app_context():
        from superset import db, security_manager as sm
        from superset.commands.database.export import ExportDatabasesCommand
        from superset.commands.dashboard.importers.dispatcher import ImportDashboardsCommand
        from superset.connectors.sqla.models import SqlaTable
        from superset.models.core import Database
        from superset.models.dashboard import Dashboard
        from superset.models.slice import Slice
        from superset.utils.core import override_user

        owner = sm.find_user(username=INIT_USER)
        if owner is None:
            raise SystemExit(f"{INIT_USER}: missing; superset-init runs first")
        live = db.session.query(Database).filter_by(database_name="Quality results").one()
        point_at(contents, live.uuid)
        with override_user(owner):
            # The connection as Superset exports it (no password): the
            # importer needs it to place the datasets; it exists, so it is
            # not changed.
            for name, body in ExportDatabasesCommand([live.id], export_related=False).run():
                if name.startswith("databases/"):
                    contents[name] = body()
            existing = db.session.query(Dashboard).filter(Dashboard.uuid.in_(uuids)).all()
            backup(existing, backup_dir)
            ImportDashboardsCommand(contents, overwrite=True).run()

        dashes = db.session.query(Dashboard).filter(Dashboard.uuid.in_(uuids)).all()
        charts = db.session.query(Slice).filter(Slice.uuid.in_(uuids)).all()
        sets = db.session.query(SqlaTable).filter(SqlaTable.uuid.in_(uuids)).all()
        for obj in dashes + charts + sets:
            if owner not in obj.owners:
                obj.owners.append(owner)
        for d in dashes:
            d.published = True
        db.session.commit()
        resolved(db)
        for d in dashes:
            print(f"dashboard {d.uuid} charts={len(d.slices)}")
        print(f"imported dashboards={len(dashes)} charts={len(charts)} datasets={len(sets)}")
        done = sorted(str(o.uuid) for o in dashes + charts + sets)
    sys.stdout.write(json.dumps({"uuids": done}) + "\n")


if __name__ == "__main__":
    main()
