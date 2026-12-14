#!/bin/bash
# Superset's rate limits behind one client address (load test of
# 2026-12-09, finding 19): an office behind a NAT reaches Superset from one
# address, and Superset's default (flask-limiter, 50 requests a second per
# address over every route) answered its people 429. The module counts a
# signed-in person by their account, a request without a person by the
# client's address as the core's Traefik forwards it (ProxyFix), and keeps
# a limit of its own on the sign-in's routes per client address.
#
# Runs the module's image, built from this checkout, with its real
# configuration behind a Traefik v3.7 stand-in of the core's route
# (`PathPrefix(/bi/)`, TLS, no forwarded header trusted, as the core's
# public entry point), PostgreSQL 16 and Valkey; a discovery-only provider.
# People's sessions are written with Superset's own session store (no
# provider needed: the limit reads the server-side session). Bursts come
# from containers on the network (one address each), with Python threads.
# Prints counts of statuses, never a secret (throwaway ones, in a
# temporary folder). Containers, the image and the network
# qs-verify-bi-ratelimit-…, removed on exit, also on failure. Run alone
# (AGENTS.md), from the repository's root:
#
#   bash tools/verify/rate-limit.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
P=qs-verify-bi-ratelimit
APP=qd.verify.example
IMAGE=$P:image
POSTGRES=postgres:16-alpine
VALKEY=valkey/valkey:9.2.2-alpine
TRAEFIK=traefik:v3.7
D=$(mktemp -d)
PASSED=0
FAILED=0

cleanup() {
  docker ps -aq --filter "name=^$P-" | xargs -r docker rm -f >/dev/null 2>&1
  docker network rm "$P" >/dev/null 2>&1
  docker image rm "$IMAGE" >/dev/null 2>&1
  rm -rf "$D"
}
trap cleanup EXIT

expect() { # WHAT WANT GOT
  if [ "$2" = "$3" ]; then printf '[OK  ] %s\n' "$1"; PASSED=$((PASSED + 1))
  else printf '[FAIL] %s\n       want: %s\n       got:  %s\n' "$1" "$2" "$3"; FAILED=$((FAILED + 1)); fi
}

for c in rustc cc1plus; do
  pgrep -x "$c" >/dev/null && { echo "a compiler ($c) is running: run this alone"; exit 1; }
done

docker build -q -f image/Dockerfile -t "$IMAGE" . >/dev/null || exit 1
mkdir -p "$D/s" "$D/issuer/.well-known" "$D/dyn"
for s in secret-key database-password oidc-people-secret oidc-machine-secret valkey-password; do
  openssl rand -hex 24 >"$D/s/$s"
done
cat >"$D/issuer/.well-known/openid-configuration" <<JSON
{"issuer": "http://issuer:8000", "authorization_endpoint": "https://$APP/api/oauth/authorize",
 "token_endpoint": "http://issuer:8000/token", "jwks_uri": "http://issuer:8000/jwks"}
JSON
cat >"$D/dyn/routes.yml" <<YML
http:
  routers:
    bi: { rule: "Host(\`$APP\`) && PathPrefix(\`/bi/\`)", entryPoints: [websecure], tls: {}, service: superset }
  services:
    superset: { loadBalancer: { servers: [{ url: "http://superset:8088" }] } }
YML
# The burst: N threads, each a GET of PATH with its cookie (none: "-"),
# started together; prints "<status> <count>" lines, sorted.
cat >"$D/burst.py" <<'PY'
import collections, sys, threading
import requests, urllib3
urllib3.disable_warnings()
url, path, cookies = sys.argv[1], sys.argv[2], sys.argv[3:]
start, got, lock = threading.Barrier(len(cookies)), collections.Counter(), threading.Lock()
extra = {"X-Forwarded-For": "203.0.113.7"}  # a client's own: Traefik must drop it
def one(cookie):
    s = requests.Session()
    if cookie != "-":
        s.cookies.set("session", cookie)
    start.wait()
    try:
        code = s.get(url + path, verify=False, allow_redirects=False, headers=extra, timeout=60).status_code
    except Exception:
        code = "error"
    with lock:
        got[code] += 1
threads = [threading.Thread(target=one, args=(c,)) for c in cookies]
for t in threads: t.start()
for t in threads: t.join()
for k in sorted(got, key=str): print(k, got[k])
PY
chmod -R a+rX "$D"

docker network create "$P" >/dev/null || exit 1
docker run -d --name "$P-postgres" --network "$P" --network-alias postgres -e POSTGRES_USER=bi_superset \
  -e POSTGRES_PASSWORD="$(cat "$D/s/database-password")" -e POSTGRES_DB=bi_superset "$POSTGRES" >/dev/null
docker run -d --name "$P-valkey" --network "$P" --network-alias valkey -v "$D/s:/s:ro" --user 1000:1000 \
  --entrypoint sh "$VALKEY" -c 'exec valkey-server --requirepass "$(cat /s/valkey-password)" --save ""' >/dev/null
docker run -d --name "$P-issuer" --network "$P" --network-alias issuer -v "$D/issuer:/srv:ro" \
  --entrypoint /app/.venv/bin/python "$IMAGE" -I -m http.server -d /srv 8000 >/dev/null
docker run -d --name "$P-traefik" --network "$P" --network-alias "$APP" -v "$D/dyn:/dyn:ro" "$TRAEFIK" \
  --entryPoints.websecure.address=:443 --providers.file.directory=/dyn --log.level=ERROR >/dev/null

superset() { # RUN-ARGS -- COMMAND: the module's image as compose.yml runs it
  local args=()
  while [ "$1" != -- ]; do args+=("$1"); shift; done
  shift
  docker run "${args[@]}" --network "$P" --user 1000:1000 --read-only --tmpfs /tmp --tmpfs /app/superset_home \
    -v "$D/s:/run/secrets:ro" -e SUPERSET_APP_ROOT=/bi -e QD_OIDC_ISSUER=http://issuer:8000 \
    -e QD_OIDC_PEOPLE_CLIENT_ID=bi-superset -e QD_OIDC_MACHINE_CLIENT_ID=bi-superset-machine \
    -e QD_DB_HOST=postgres -e QD_DB_USER=bi_superset -e QD_DB_NAME=bi_superset -e QD_DB_SSLMODE=disable \
    -e QD_TRINO_URL=https://trino.invalid:8443 "$IMAGE" "$@"
}
for _ in $(seq 30); do docker exec "$P-postgres" pg_isready -q -U bi_superset && break; sleep 2; done
superset --rm --entrypoint /app/.venv/bin/superset -- db upgrade >"$D/upgrade.log" 2>&1 ||
  { echo "superset db upgrade failed"; tail -20 "$D/upgrade.log"; exit 1; }
superset -d --name "$P-superset" --network-alias superset --entrypoint /app/.venv/bin/gunicorn -- \
  --workers 2 --threads 32 --worker-class gthread --bind 0.0.0.0:8088 "superset.app:create_app()" >/dev/null
for _ in $(seq 60); do
  docker exec "$P-superset" curl -fsS -o /dev/null http://127.0.0.1:8088/bi/health 2>/dev/null && break
  sleep 3
done

# sessions N: N people's session ids (user ids 1..N), one per line, written
# to Valkey by Superset's own session store.
sessions() {
  docker exec -e SUPERSET_APP_ROOT=/bi "$P-superset" /app/.venv/bin/python -c 'import sys
from superset.app import create_app
app = create_app()
for i in range(1, int(sys.argv[1]) + 1):
    with app.test_request_context("/bi/"):
        from flask import request
        s = app.session_interface.open_session(app, request)
        s["_user_id"], s["_fresh"] = str(i), True
        r = app.response_class()
        app.session_interface.save_session(app, s, r)
        print(r.headers["Set-Cookie"].split(";")[0].split("=", 1)[1])' "$1" 2>/dev/null | tail -n "$1"
}
# burst CLIENT PATH COOKIE...: from the container CLIENT (its own address).
burst() {
  local client=$1; shift
  docker exec "$P-$client" /app/.venv/bin/python -I /d/burst.py "https://$APP" "$@" | tr '\n' ' ' | sed 's/ $//'
}
count() { # STATUS LINE: how many answers had STATUS
  awk -v s="$1" '{for (i = 1; i < NF; i += 2) if ($i == s) n += $(i + 1)} END {print n + 0}' <<<"$2"
}
for c in office other; do
  superset -d --name "$P-$c" -v "$D:/d:ro" --entrypoint sleep -- infinity >/dev/null
done

mapfile -t PEOPLE < <(sessions 40)
expect "40 sessions written" 40 "${#PEOPLE[@]}"

echo "== 40 people behind one address, 10 requests each at once (400): none refused"
COOKIES=()
for p in "${PEOPLE[@]}"; do for _ in $(seq 10); do COOKIES+=("$p"); done; done
R=$(burst office /bi/health "${COOKIES[@]}")
echo "       $R"
expect "no 429 for people sharing one address" 0 "$(count 429 "$R")"

echo "== One person, 300 requests at once: over their own limit (100 a second)"
COOKIES=()
for _ in $(seq 300); do COOKIES+=("${PEOPLE[0]}"); done
sleep 1
R=$(burst office /bi/health "${COOKIES[@]}")
echo "       $R"
N=$(count 429 "$R")
expect "some 429 for one person past the limit" yes "$([ "$N" -gt 0 ] && echo yes || echo "no ($N)")"

echo "== The sign-in's route, 150 at once from one address: limited per address (50 a second)"
COOKIES=()
for _ in $(seq 150); do COOKIES+=(-); done
sleep 1
R=$(burst office /bi/login/ "${COOKIES[@]}")
echo "       $R"
N=$(count 429 "$R")
expect "some 429 on /bi/login/ from that address (its X-Forwarded-For ignored)" yes \
  "$([ "$N" -gt 0 ] && echo yes || echo "no ($N)")"
R=$(burst other /bi/login/ - - - - -)
expect "another address at once: not refused" 0 "$(count 429 "$R")"
R=$(burst office /bi/health "${PEOPLE[1]}" "${PEOPLE[2]}" "${PEOPLE[3]}")
expect "people behind the first address at once: not refused" 0 "$(count 429 "$R")"

echo "== The address the limit counts: the client's, as Traefik forwards it"
# flask-limiter logs each refusal with its key: "ratelimit … (<key>) exceeded".
KEYS=$(docker logs "$P-superset" 2>&1 | sed -n 's/.*ratelimit .* (\([^)]*\)) exceeded.*/\1/p' | sort | uniq -c)
echo "$KEYS" | sed 's/person:[0-9]*/person:<id>/; s/^/       /'
IP=$(docker inspect -f "{{(index .NetworkSettings.Networks \"$P\").IPAddress}}" "$P-office")
TR=$(docker inspect -f "{{(index .NetworkSettings.Networks \"$P\").IPAddress}}" "$P-traefik")
has() { grep -q -- "$1" <<<"$KEYS" && echo yes || echo no; }
expect "refusals keyed by the person, and by the client's address (not Traefik's, not the forged one)" \
  "yes yes no no" "$(has 'person:1$') $(has " $IP\$") $(has " $TR\$") $(has 203.0.113.7)"

echo
echo "passed $PASSED, failed $FAILED"
[ "$FAILED" = 0 ] && echo "ALL OK" || exit 1
