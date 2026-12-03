#!/bin/bash
# The QD Advisor role (core decision 0098, ruling 7): it views the
# advisors' dashboard and nothing else. Runs the pinned Superset image
# alone, with a throwaway SQLite metadata database and a SQLite connection
# named as the module's, makes the roles as superset-init does
# (init/superset_init.py: roles, then advisor_role) over a stand-in
# `qd_advisor_score_es` dataset, a table chart and the dashboard
# `qd-advisor-es`, and signs in as an advisor. Checks that the dashboard,
# its charts, datasets, chart data, filter state and permalink answer, and
# that Explore, SQL Lab, the connections, the datasets and exports do
# not. Prints paths and statuses only. The container is removed on exit,
# also on failure. Run alone (AGENTS.md), from the repository's root:
#
#   bash tools/verify/advisor-role.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
P=qs-verify-bi-advisor-role
IMAGE=apache/superset:6.1.0@sha256:16b50bbef6648912a79e3293d418fefa743ce555d36c5af6b85d859119ed7f88
D=$(mktemp -d)
# A leftover of an earlier run first; this run's on exit.
docker rm -f "$P" >/dev/null 2>&1
trap 'docker rm -f "$P" >/dev/null 2>&1; rm -rf "$D"' EXIT

cat >"$D/config.py" <<'PY'
import os
SECRET_KEY = os.urandom(32).hex()
SQLALCHEMY_DATABASE_URI = "sqlite:////tmp/meta.db"
WTF_CSRF_ENABLED = False
PY

cat >"$D/check.py" <<'PY'
"""Makes the stand-in dashboard and the roles, then asks as an advisor."""
import json
import sqlite3
import sys

sys.path.insert(0, "/init")
import superset_init  # noqa: E402

DATA = "/tmp/data.db"
with sqlite3.connect(DATA) as c:
    c.execute("CREATE TABLE IF NOT EXISTS score (cut TEXT, advisor TEXT, clients INT)")
    c.execute("INSERT INTO score VALUES ('2026-11-30', '5001', 10)")

from superset.app import create_app  # noqa: E402

app = create_app()
with app.app_context():
    from superset import db, security_manager as sm
    from superset.connectors.sqla.models import SqlaTable, TableColumn
    from superset.models.core import Database
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice

    database = Database(database_name=superset_init.DATABASE, sqlalchemy_uri=f"sqlite:///{DATA}")
    db.session.add(database)
    db.session.commit()
    table = SqlaTable(table_name="qd_advisor_score_es", database=database,
                      sql="SELECT cut, advisor, clients FROM score")
    table.columns = [TableColumn(column_name=n, type=t) for n, t in
                     (("cut", "TEXT"), ("advisor", "TEXT"), ("clients", "INT"))]
    db.session.add(table)
    db.session.commit()
    params = {"viz_type": "table", "query_mode": "raw", "all_columns": ["advisor", "clients"],
              "datasource": f"{table.id}__table"}
    chart = Slice(slice_name="score", viz_type="table", datasource_type="table",
                  datasource_id=table.id, params=json.dumps(params))
    board = Dashboard(dashboard_title="Calidad por asesor", slug="qd-advisor-es", published=True,
                      slices=[chart])
    db.session.add_all([chart, board])
    db.session.commit()
    superset_init.roles(sm, database.perm)
    superset_init.advisor_role(db, sm)
    sm.add_user("advisor", "a", "b", "advisor@example.com", [sm.find_role("QD Advisor")],
                password="advisor-pass")
    db.session.commit()
    chart_id, board_id, table_id = chart.id, board.id, table.id

failed = 0
client = app.test_client()
r = client.post("/login/", data={"username": "advisor", "password": "advisor-pass"})
print("sign-in", r.status_code)


def expect(method, path, ok, body=None):
    global failed
    r = client.open(path, method=method, json=body)
    good = (r.status_code in (200, 201)) if ok else (r.status_code in (302, 401, 403, 404))
    print("[PASS]" if good else "[FAIL]", method, path, r.status_code)
    failed += not good


data = {"datasource": {"id": table_id, "type": "table"}, "force": False,
        "queries": [{"columns": ["advisor", "clients"], "metrics": [], "row_limit": 10}],
        "result_format": "json", "result_type": "full"}
for path in ("/superset/dashboard/qd-advisor-es/", "/api/v1/dashboard/qd-advisor-es",
             "/api/v1/dashboard/qd-advisor-es/charts", "/api/v1/dashboard/qd-advisor-es/datasets",
             "/api/v1/me/", "/api/v1/me/roles/"):
    expect("GET", path, True)
expect("POST", "/api/v1/chart/data", True, data)
expect("POST", f"/api/v1/dashboard/{board_id}/filter_state", True, {"value": "{}"})
expect("POST", f"/api/v1/dashboard/{board_id}/permalink", True,
       {"dataMask": {}, "activeTabs": [], "anchor": "", "urlParams": []})
for method, path in (("GET", "/explore/"), ("GET", f"/explore/?slice_id={chart_id}"),
                     ("GET", f"/superset/explore/table/{table_id}/"),
                     ("GET", f"/api/v1/explore/?slice_id={chart_id}"),
                     ("GET", "/sqllab/"), ("GET", "/api/v1/database/"),
                     ("GET", "/api/v1/dataset/"), ("GET", f"/api/v1/dataset/{table_id}"),
                     ("GET", "/api/v1/chart/export/?q=!(%d)" % chart_id),
                     ("GET", "/api/v1/dashboard/export/?q=!(%d)" % board_id),
                     ("POST", "/api/v1/chart/"), ("POST", "/api/v1/dashboard/")):
    expect(method, path, False, {} if method == "POST" else None)
print("advisor role:", "OK" if failed == 0 else f"{failed} FAILED")
sys.exit(1 if failed else 0)
PY

docker run -d --name "$P" --entrypoint sleep -v "$D:/w:ro" -v "$PWD/init:/init:ro" \
  -e SUPERSET_CONFIG_PATH=/w/config.py "$IMAGE" infinity >/dev/null || exit 1
docker exec "$P" sh -c 'superset db upgrade >/dev/null 2>&1 && superset init >/dev/null 2>&1' \
  || { echo "[FAIL] superset db upgrade / init"; exit 1; }
docker exec "$P" python /w/check.py 2>/dev/null | grep -v "^Loaded your LOCAL"
exit "${PIPESTATUS[0]}"
