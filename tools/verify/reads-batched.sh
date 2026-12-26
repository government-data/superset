#!/bin/bash
# The sign-in's readable-datasets check in few statements (load test of
# 2026-12-09: one EXPLAIN per table and sign-in took the Trino coordinator
# to 513 % of CPU with 100 people signing in): config/qd_reads.py asks the
# tables in WORKERS groups side by side, then smaller groups of the refused.
# Its answer must be, for every table, the one-table statement's answer.
#
# Runs Trino 484 (memory catalog, file-based access control as the module's
# Trino has it: people's table rules, a column refused) and the module's
# image, built from this checkout, as the client. Three people: one reads
# every table, one some (and a table with a refused column), one none; a
# table that does not exist is asked too. Compares qd_reads.readable with
# the one-table answers and counts the statements. Container, image and
# network qs-verify-bi-reads-…, removed on exit, also on failure. Run
# alone (AGENTS.md), from the repository's root:
#
#   bash tools/verify/reads-batched.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
P=qs-verify-bi-reads
IMAGE=$P:image
TRINO=trinodb/trino:484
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
mkdir -p "$D/etc/catalog"
cat >"$D/etc/catalog/memory.properties" <<'EOF'
connector.name=memory
EOF
cat >"$D/etc/access-control.properties" <<'EOF'
access-control.name=file
security.config-file=/etc/trino/rules.json
EOF
cat >"$D/etc/rules.json" <<'EOF'
{"catalogs": [{"allow": "all"}],
 "schemas": [{"user": "admin", "owner": true}],
 "tables": [
   {"user": "admin", "privileges": ["SELECT", "INSERT", "DELETE", "OWNERSHIP"]},
   {"user": "every", "schema": "g|h", "privileges": ["SELECT"]},
   {"user": "some", "schema": "g", "table": "t0[1-5]|t1[0-2]", "privileges": ["SELECT"]},
   {"user": "some", "schema": "g", "table": "t09", "privileges": ["SELECT"],
    "columns": [{"name": "secret", "allow": false}]},
   {"user": "some", "schema": "h", "privileges": ["SELECT"]}
 ]}
EOF
cat >"$D/check.py" <<'PY'
import sys
import trino
import qd_reads
from trino.exceptions import TrinoUserError

def connect(user):
    return lambda: trino.dbapi.connect(host="trino", port=8080, user=user, catalog="memory")

admin = connect("admin")().cursor()
admin.execute("CREATE SCHEMA memory.g"); admin.fetchall()
admin.execute("CREATE SCHEMA memory.h"); admin.fetchall()
tables = [("g", f"t{i:02d}") for i in range(1, 25)] + [("h", "x1"), ("h", "x2")]
for s, t in tables:
    admin.execute(f'CREATE TABLE memory.{s}.{t} (id bigint, secret varchar, value double)'); admin.fetchall()
failed = 0
# Who reads every table asks one round (WORKERS statements at most); the others also ask for a
# table that does not exist.
for user in ("every", "some", "none"):
    asked = tables if user == "every" else tables + [("g", "gone")]
    counted = []
    ask = qd_reads.asker(connect(user), TrinoUserError)
    def counting(group, ask=ask):
        counted.append(len(group))
        return ask(group)
    got, n = qd_reads.readable(asked, counting)
    want = {t: ask([t]) for t in asked}
    ok = got == want and n == len(counted) and (user != "every" or n <= qd_reads.WORKERS)
    failed += not ok
    print(f"[{'OK  ' if ok else 'FAIL'}] {user}: {sum(1 for v in got.values() if v)} of {len(asked)} readable, "
          f"{n} statements (one per table: {len(asked)}), same answers as one table at a time: {got == want}")
    if None in got.values():
        print("       unanswered:", sorted(t for t, v in got.items() if v is None)); failed += 1
# A Trino that does not answer: every table unanswered, none refused.
got, _ = qd_reads.readable(tables, qd_reads.asker(lambda: trino.dbapi.connect(
    host="nowhere.invalid", port=8080, user="every"), TrinoUserError))
ok = set(got.values()) == {None}
failed += not ok
print(f"[{'OK  ' if ok else 'FAIL'}] no answer from Trino: every table unanswered (None), none refused")
sys.exit(1 if failed else 0)
PY
chmod -R a+rX "$D"

docker network create "$P" >/dev/null || exit 1
docker run -d --name "$P-trino" --network "$P" --network-alias trino \
  -v "$D/etc/catalog:/etc/trino/catalog:ro" -v "$D/etc/access-control.properties:/etc/trino/access-control.properties:ro" \
  -v "$D/etc/rules.json:/etc/trino/rules.json:ro" "$TRINO" >/dev/null || exit 1
for _ in $(seq 90); do
  docker exec "$P-trino" trino --execute 'SELECT 1' >/dev/null 2>&1 && break
  sleep 2
done
docker run --rm --network "$P" -v "$D:/d:ro" --entrypoint /app/.venv/bin/python "$IMAGE" /d/check.py \
  && echo "ALL OK"
