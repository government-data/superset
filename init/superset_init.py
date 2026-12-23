"""superset-init: run once at install and at every update, before the web
service starts (core decision 0089, point 6). Migrates Superset's metadata
database, makes or updates the Trino connection from the sql-query
provider's endpoint (QD_TRINO_URL), runs `superset init` (which makes the
connection's permission), makes the module's roles and superset-init's own
user, then imports the dashboards the module ships (shipped_assets.py).
Every step can run twice. The connection keeps a fixed UUID, which the
shipped dashboards and an entity's name; superset-config imports an
entity's. Prints names only, never a secret.

    python superset_init.py
"""

import json
import os
import subprocess
import uuid
from urllib.parse import urlsplit

from shipped_assets import import_assets, retire

# Role -> the Superset role it starts from. QD Guest gets no datasource
# permission: a guest reaches a dataset only through a chart of the
# dashboard its token names (decision 0089, V3). The owners' roles read the
# owners' dashboard's datasets only, so it sees that dashboard and no
# other, without SQL Lab, Explore or the connections (core decision 0098,
# ruling 7: OWNER_DENIED).
# A group's supervisor and a supervisor have the owner's permissions in
# roles of their own: the page tells them apart (head_custom_extra.html).
OWNER_ROLES = ("QD Owner", "QD Group Supervisor", "QD Supervisor")
ROLES = {"QD Viewer": "Gamma", "QD Author": "Alpha", "QD Guest": "Gamma",
         **{role: "Gamma" for role in OWNER_ROLES}}
# The advisors' roles before quality decision 0112 named them owners'
# (QD Owner, QD Group Supervisor, QD Owner Delegate): deleted, so no one
# keeps one; a sign-in gives the new ones.
RETIRED_ROLES = ("QD Advisor", "QD Office Supervisor", "QD Advisor Delegate")
# The owners' dashboard's datasets (tools/dashboards/owners.py).
OWNER_DATASETS = "qd_owner_"
# What Gamma has and an owner does not: Explore (a chart opened apart, a
# new one), the connections and datasets (lists, metadata), SQL Lab's
# export and saved queries, exporting a chart or dashboard (its export
# carries the connection), and making or changing charts, dashboards and
# tags. What viewing the dashboard needs stays: the dashboard, its charts'
# data, its filters' state, its permalinks, CSV of a chart, the person's
# own profile. tools/verify/owner-role.sh checks both sides.
OWNER_DENIED = {
    ("can_explore", "Superset"), ("can_explore_json", "Superset"), ("can_slice", "Superset"),
    ("can_read", "Explore"), ("can_read", "ExploreFormDataRestApi"),
    ("can_write", "ExploreFormDataRestApi"), ("can_read", "ExplorePermalinkRestApi"),
    ("can_write", "ExplorePermalinkRestApi"),
    ("can_read", "Database"), ("menu_access", "Databases"), ("menu_access", "Data"),
    ("can_read", "Dataset"), ("menu_access", "Datasets"), ("can_get", "Datasource"),
    ("can_external_metadata", "Datasource"), ("can_external_metadata_by_name", "Datasource"),
    ("can_fetch_datasource_metadata", "Superset"),
    ("can_export_streaming_csv", "SQLLab"), ("can_list", "SavedQuery"),
    ("can_write", "Chart"), ("can_write", "Dashboard"), ("menu_access", "Charts"),
    ("can_export", "Chart"), ("can_export", "Dashboard"), ("can_export_as_example", "Dashboard"),
    ("can_tag", "Chart"), ("can_tag", "Dashboard"), ("can_write", "Tag"), ("can_bulk_create", "Tag"),
}
INIT_USER = "bi-superset-init"
# The one data source: Trino's gold catalogs, read-only (core decision 0089,
# point 3). Each statement runs as the person (superset_config's mutator).
# Its own catalog is qd-lake's (`gold_qd_lake`, named after its bucket as
# every layers bucket's is: core decision 0112, 2026-12-23); SQL Lab lists
# every bucket's (`allow_multi_catalog`), each person seeing the rows Trino
# lets them read.
DATABASE = "Quality results"
CATALOG = "gold_qd_lake"
# Its fixed UUID: the dashboards an entity ships name it (quality-sdk
# decision 0024); superset-config points every dataset at it.
DATABASE_UUID = "4cb5b7e6-1e14-53af-be23-5e3590f0bf3a"


def trino_uri(url):
    """The SQLAlchemy URI of the provider's endpoint: https://<host>[:port]
    becomes trino://<host>:<port>/gold_qd_lake; anything else is refused."""
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.query:
        raise SystemExit(f"QD_TRINO_URL {url!r} is not the https:// endpoint of a sql-query provider")
    return f"trino://{parts.hostname}:{parts.port or 443}/{CATALOG}"


def trino_database(db, uri):
    """The Trino connection, made once and set to the endpoint each run: no
    DML, no CTAS, no upload, no async (no Celery)."""
    from superset.models.core import Database

    found = db.session.query(Database).filter_by(database_name=DATABASE).one_or_none()
    if found is None:
        found = Database(database_name=DATABASE)
        db.session.add(found)
    found.set_sqlalchemy_uri(uri)
    found.uuid = uuid.UUID(DATABASE_UUID)
    found.expose_in_sqllab = True
    extra = json.loads(found.extra or "{}")
    extra["allow_multi_catalog"] = True
    found.extra = json.dumps(extra)
    for flag in ("allow_dml", "allow_ctas", "allow_cvas", "allow_file_upload", "allow_run_async",
                 "impersonate_user"):
        setattr(found, flag, False)
    print("database:", DATABASE, uri)


def trino_database_perm(db):
    from superset.models.core import Database

    return db.session.query(Database).filter_by(database_name=DATABASE).one().perm


def retire_roles(db, sm):
    for name in RETIRED_ROLES:
        role = sm.find_role(name)
        if role is not None:
            print(f"role {name} retired, people={len(role.user)}")
            role.user = []
            role.permissions = []
            db.session.delete(role)


def roles(sm, database_perm):
    for role, base in ROLES.items():
        sm.copy_role(base, role, merge=False)
    every = sm.find_permission_view_menu("all_datasource_access", "all_datasource_access")
    # Authors query the connection in SQL Lab; viewers read through datasets.
    connection = sm.find_permission_view_menu("database_access", database_perm)
    # A viewer's datasets are their own role's, checked against Trino at each
    # sign-in (superset_config.py, _grant_readable_datasets): not every one.
    for role in ("QD Viewer", "QD Author"):
        r = sm.find_role(role)
        author = role == "QD Author"
        add = [every, connection] + list(sm.find_role("sql_lab").permissions) if author else []
        for pvm in add:
            if pvm and pvm not in r.permissions:
                r.permissions.append(pvm)


def owner_role(db, sm):
    """The owners' roles read the owners' dashboard's datasets and
    nothing else: Gamma's permissions without OWNER_DENIED, plus those
    datasets. Run after the import, which makes them."""
    from superset.connectors.sqla.models import SqlaTable

    tables = db.session.query(SqlaTable).filter(SqlaTable.table_name.like(OWNER_DATASETS + "%")).all()
    for name in OWNER_ROLES:
        role = sm.find_role(name)
        role.permissions = [p for p in role.permissions
                            if (p.permission.name, p.view_menu.name) not in OWNER_DENIED]
        for table in tables:
            pvm = sm.add_permission_view_menu("datasource_access", table.get_perm())
            if pvm not in role.permissions:
                role.permissions.append(pvm)
    print("owner datasets:", len(tables))


def init_user(sm):
    """The importers make the current user the owner of what they import:
    superset-init's own user, an Admin that cannot sign in."""
    user = sm.find_user(username=INIT_USER)
    if user is None:
        user = sm.add_user(INIT_USER, "superset-init", "bi-superset", "bi-superset-init@invalid.example",
                           [sm.find_role("Admin")], password=os.urandom(24).hex())
    user.active = False


def main():
    uri = trino_uri(os.environ.get("QD_TRINO_URL", ""))
    subprocess.run(["superset", "db", "upgrade"], check=True)
    from superset.app import create_app

    with create_app().app_context():
        from superset import db, security_manager as sm

        trino_database(db, uri)
        db.session.commit()
        # Its own process, as before: makes the connection's database_access.
        subprocess.run(["superset", "init"], check=True)
        db.session.expire_all()
        roles(sm, trino_database_perm(db))
        retire_roles(db, sm)
        init_user(sm)
        db.session.commit()
        print("roles:", ", ".join(sorted(r.name for r in sm.get_all_roles())))
        import_assets(db, sm.find_user(username=INIT_USER), DATABASE_UUID)
        retire(db)
        owner_role(db, sm)
        db.session.commit()


if __name__ == "__main__":
    main()
