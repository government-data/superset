#!/bin/bash
# Every shipped chart can be replayed by Superset's chart API (load test of
# 2026-12-09, finding 12: the charts had no saved query_context, so `GET
# /api/v1/chart/<id>/data` answered 400 and the test had to capture a
# browser's queries). tools/dashboards/query_context.py writes each chart's
# query_context with the assets.
#
# Runs the module's image, built from this checkout: superset-init against
# PostgreSQL 16 and Valkey (the Trino connection named, never reached), so
# the assets are imported as on an installation; then, as an Admin,
# asks the chart API for every chart's query (`type=query`: Superset
# builds the SQL from the saved query_context and stops before Trino; the
# connection's token exchange is stubbed for that). Every chart must answer
# 200 with its SQL. Prints counts and chart names, never a secret
# (throwaway ones, in a temporary folder). Containers, the image and the
# network qs-verify-bi-qc-…, removed on exit, also on failure. Run alone
# (AGENTS.md), from the repository's root:
#
#   bash tools/verify/chart-query-context.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
P=qs-verify-bi-qc
IMAGE=$P:image
POSTGRES=postgres:16-alpine
VALKEY=valkey/valkey:9.0.8-alpine
D=$(mktemp -d)

cleanup() {
  docker ps -aq --filter "name=^$P-" | xargs -r docker rm -f >/dev/null 2>&1
  docker network rm "$P" >/dev/null 2>&1
  docker image rm "$IMAGE" >/dev/null 2>&1
  rm -rf "$D"
}
trap cleanup EXIT

for c in rustc cc1plus; do
  pgrep -x "$c" >/dev/null && { echo "a compiler ($c) is running: run this alone"; exit 1; }
done

docker build -q -f image/Dockerfile -t "$IMAGE" . >/dev/null || exit 1
mkdir -p "$D/s" "$D/issuer/.well-known"
for s in secret-key database-password oidc-people-secret oidc-machine-secret valkey-password; do
  openssl rand -hex 24 >"$D/s/$s"
done
echo '{"issuer": "http://issuer:8000", "token_endpoint": "http://issuer:8000/token"}' \
  >"$D/issuer/.well-known/openid-configuration"
cat >"$D/replay.py" <<'PY'
import json
from superset.app import create_app

app = create_app()
# The Trino connection's token exchange (superset_config's mutator) stubbed:
# a query is built, never sent.
app.config["DB_CONNECTION_MUTATOR"] = lambda uri, params, *a, **k: (uri, params)
with app.app_context():
    from superset import db, security_manager as sm
    from superset.models.slice import Slice

    import os
    admin = sm.find_user(username="qc-check") or sm.add_user(
        "qc-check", "qc", "check", "qc-check@invalid.example", [sm.find_role("Admin")],
        password=os.urandom(16).hex())
    db.session.commit()
    admin_id = admin.id
    charts = db.session.query(Slice).order_by(Slice.slice_name).all()
    ids = [(c.id, c.slice_name, c.viz_type, c.query_context is not None) for c in charts]
client = app.test_client()
with client.session_transaction() as s:
    s["_user_id"], s["_fresh"] = str(admin_id), True
answered, failed = 0, []
for cid, name, viz, saved in ids:
    r = client.get(f"/bi/api/v1/chart/{cid}/data/?type=query&format=json")
    body = r.get_json(silent=True) or {}
    sql = ((body.get("result") or [{}])[0] or {}).get("query") or ""
    if r.status_code == 200 and sql.lstrip().upper().startswith(("SELECT", "WITH")):
        answered += 1
    else:
        failed.append(f"{name} ({viz}, query_context {'saved' if saved else 'none'}): {r.status_code} "
                      f"{str(body.get('message') or body)[:160]}")
print(f"charts: {len(ids)}, with a saved query_context: {sum(1 for i in ids if i[3])}, "
      f"replayed by the chart API: {answered}")
for f in failed:
    print("  FAIL", f)
raise SystemExit(1 if failed or not ids else 0)
PY
chmod -R a+rX "$D"

docker network create "$P" >/dev/null || exit 1
docker run -d --name "$P-postgres" --network "$P" --network-alias postgres -e POSTGRES_USER=bi_superset \
  -e POSTGRES_PASSWORD="$(cat "$D/s/database-password")" -e POSTGRES_DB=bi_superset "$POSTGRES" >/dev/null
docker run -d --name "$P-valkey" --network "$P" --network-alias valkey -v "$D/s:/s:ro" --user 1000:1000 \
  --entrypoint sh "$VALKEY" -c 'exec valkey-server --requirepass "$(cat /s/valkey-password)" --save ""' >/dev/null
docker run -d --name "$P-issuer" --network "$P" --network-alias issuer -v "$D/issuer:/srv:ro" \
  --entrypoint /app/.venv/bin/python "$IMAGE" -I -m http.server -d /srv 8000 >/dev/null

superset() { # RUN-ARGS -- COMMAND: the module's image as compose.yml runs it
  local args=()
  while [ "$1" != -- ]; do args+=("$1"); shift; done
  shift
  docker run "${args[@]}" --network "$P" --user 1000:1000 --read-only --tmpfs /tmp --tmpfs /app/superset_home \
    -v "$D/s:/run/secrets:ro" -e SUPERSET_APP_ROOT=/bi -e QD_OIDC_ISSUER=http://issuer:8000 \
    -e QD_OIDC_PEOPLE_CLIENT_ID=bi-superset -e QD_OIDC_MACHINE_CLIENT_ID=bi-superset-machine \
    -e QD_DB_HOST=postgres -e QD_DB_USER=bi_superset -e QD_DB_NAME=bi_superset -e QD_DB_SSLMODE=disable \
    -e QD_TRINO_URL=https://trino.invalid:8443 -e QD_TRINO_CA_FILE=/dev/null "$IMAGE" "$@"
}
for _ in $(seq 30); do docker exec "$P-postgres" pg_isready -q -U bi_superset && break; sleep 2; done
superset --rm --entrypoint /app/.venv/bin/python -- /app/qd/superset_init.py >"$D/init.log" 2>&1 ||
  { echo "superset-init failed"; tail -20 "$D/init.log"; exit 1; }
grep -E '^(assets|dashboard) ' "$D/init.log"
superset --rm -v "$D/replay.py:/d/replay.py:ro" --entrypoint /app/.venv/bin/python -- /d/replay.py 2>/dev/null |
  grep -E '^(charts|  FAIL)'
RC=${PIPESTATUS[0]}
if [ "$RC" = 0 ]; then echo "ALL OK"; else echo "FAILED"; exit 1; fi
