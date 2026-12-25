#!/bin/bash
# The repository's checks, run by CI and before every commit (AGENTS.md):
# shell scripts with shellcheck, Python files compiled, YAML parsed, and
# the size limits (a Python file at most 800 lines, a shell script 600, a
# function 100), and the shipped dashboards against their definition.
# Needs bash, python3, yq and shellcheck (CI installs it; locally it is
# skipped with a note when absent).
set -u
cd "$(dirname "$0")/.." || exit 1
FAILED=0
fail() { printf '[FAIL] %s\n' "$*"; FAILED=1; }

mapfile -t SH < <(git ls-files '*.sh')
mapfile -t PY < <(git ls-files '*.py')
mapfile -t YML < <(git ls-files '*.yml' '*.yaml')

if command -v shellcheck >/dev/null; then
  [ "${#SH[@]}" -eq 0 ] || shellcheck -x "${SH[@]}" || fail "shellcheck"
else
  echo "[NOTE] shellcheck not installed: skipped"
fi
for f in "${PY[@]}"; do
  python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read(), sys.argv[1])' "$f" || fail "$f does not parse"
done
for f in "${YML[@]}"; do
  yq -e '.' "$f" >/dev/null || fail "$f is not valid YAML"
done

# Sizes: files, then Python functions (a def to the next line at its indent or less).
for f in "${PY[@]}"; do
  n=$(wc -l <"$f"); [ "$n" -le 800 ] || fail "$f: $n lines (hard limit 800)"
  python3 - "$f" <<'PY' || fail "$f: a function over 100 lines"
import ast, sys
tree = ast.parse(open(sys.argv[1]).read())
long = [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        and n.end_lineno - n.lineno + 1 > 100]
sys.exit(1 if long else 0)
PY
done
for f in "${SH[@]}"; do
  n=$(wc -l <"$f"); [ "$n" -le 600 ] || fail "$f: $n lines (hard limit 600)"
done

# The image's build context: every file image/Dockerfile copies is let in
# by .dockerignore (which shuts out all else), and every /app/qd file
# compose.yml runs is one the Dockerfile copies. A file left out built an
# image without it (superset-dashboards, quality decision 0111).
python3 - <<'PY' || fail "the image's files: .dockerignore, image/Dockerfile and compose.yml disagree"
import re, sys
allowed = [l[1:].strip().rstrip("/") for l in open(".dockerignore") if l.startswith("!")]
copied, bad = [], []
for line in open("image/Dockerfile"):
    words = line.split()
    if not words or words[0] != "COPY" or any(w.startswith("--from") for w in words):
        continue
    src, dest = [w for w in words[1:] if not w.startswith("--")][:2]
    copied.append(dest)
    if not any(src == a or src.startswith(a + "/") for a in allowed):
        bad.append(f"image/Dockerfile copies {src}, which .dockerignore leaves out")
for path in sorted(set(re.findall(r"/app/qd/[\w./-]+", open("compose.yml").read()))):
    if path not in copied and not any(path.startswith(d.rstrip("/") + "/") for d in copied):
        bad.append(f"compose.yml runs {path}, which image/Dockerfile does not copy")
print("\n".join(bad), file=sys.stderr)
sys.exit(1 if bad else 0)
PY

# A dataset's own dashboard's pure parts (quality decision 0111).
python3 tools/verify/dataset_dashboards.py || fail "the own dashboards' checks"
python3 tools/verify/source_dashboards.py || fail "the source dashboards' checks"

# The dataset catalogs' pure parts (quality's layers per bucket).
python3 tools/verify/catalogs.py || fail "the dataset catalogs' checks"

# The shipped dashboards: assets/ is what their definition gives, and it holds.
python3 tools/dashboards/generate.py --check || fail "assets/ is not what tools/dashboards gives"

[ "$FAILED" = 0 ] && echo "checks: OK" || exit 1
