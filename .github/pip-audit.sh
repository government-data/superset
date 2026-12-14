#!/usr/bin/env bash
# The Python pins' audit in CI (sdk decision 0031): pip-audit on
# image/requirements.txt, with the exceptions of pip-audit-ignore.txt (one
# advisory per line: ID, expiry YYYY-MM-DD, why). A line without an expiry
# or a reason, or past its expiry, fails before the audit; an advisory not
# listed fails the audit.
#
#   .github/pip-audit.sh [IGNOREFILE]
set -euo pipefail

PIP_AUDIT=pip-audit==2.9.0
IGNORE=${1:-pip-audit-ignore.txt}
today=$(date -u +%F)
args=()
bad=0
while read -r id expiry reason; do
  [[ -z "$id" || "$id" == \#* ]] && continue
  if [[ ! "$expiry" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ || -z "$reason" ]]; then
    echo "$IGNORE: $id needs an expiry (YYYY-MM-DD) and a reason" >&2; bad=1; continue
  fi
  if [[ "$expiry" < "$today" ]]; then
    echo "$IGNORE: $id expired on $expiry: upgrade or renew it with a new reason" >&2; bad=1; continue
  fi
  args+=(--ignore-vuln "$id")
done <"$IGNORE"
[[ $bad -eq 0 ]] || exit 1
echo "$(( ${#args[@]} / 2 )) exception(s) from $IGNORE, none expired"
pipx run "$PIP_AUDIT" -r image/requirements.txt "${args[@]}"
