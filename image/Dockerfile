# The bi-superset image (core decision 0089, point 6): Apache Superset 6.1.0,
# pinned by digest, with what it lacks: the Trino driver, the OIDC client
# library and the PostgreSQL driver, each pinned, and the module's
# configuration. Built from the repository's root:
#
#   docker build -f image/Dockerfile -t bi-superset .
FROM apache/superset:6.1.0@sha256:16b50bbef6648912a79e3293d418fefa743ce555d36c5af6b85d859119ed7f88

USER root
# Debian's security fixes the base has not taken (perl-base, libbrotli1, …:
# Trivy, sdk decision 0031), within the base's Debian release; the C
# development headers (libc6-dev, linux-libc-dev, libsasl2-dev) out: nothing
# compiles at run time, and linux-libc-dev carried kernel CVEs (the kernel is
# the host's) some of which Debian has no fix for.
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get -y --no-install-recommends upgrade \
 && apt-get -y purge libc6-dev linux-libc-dev libsasl2-dev \
 && apt-get clean && rm -rf /var/lib/apt/lists/*
# The base's uv (the installer, /usr/local) trusts a compromised CA in its
# bundled store before 0.13.4: a fixed one first, then it installs the rest.
RUN --mount=type=bind,source=image/requirements.txt,target=/tmp/requirements.txt \
    /usr/local/bin/python -m pip install --no-cache-dir --disable-pip-version-check \
      "$(grep -E '^uv==' /tmp/requirements.txt)"
# The pins live in image/requirements.txt (pip-audit and Renovate read it).
RUN --mount=type=bind,source=image/requirements.txt,target=/tmp/requirements.txt \
    grep -vE '^uv==' /tmp/requirements.txt >/tmp/venv-requirements.txt \
 && uv pip install --python /app/.venv/bin/python --no-cache -r /tmp/venv-requirements.txt \
 && rm /tmp/venv-requirements.txt \
 && uv pip check --python /app/.venv/bin/python \
 && uv pip uninstall --python /app/.venv/bin/python orjson \
 && /app/.venv/bin/python -c 'import trino.client, importlib.util as u; assert u.find_spec("orjson") is None'
# orjson out, after the check: the Trino driver (trino 0.340.0) requires it
# but imports it only if present (`try: import orjson as json / except
# ImportError: import json`, trino/client.py), and nothing else in the
# venv imports it. Every orjson release up to 3.13.0, the newest, carries
# CRITICAL CVE-2026-120506 (GHSA-x24x-6cph-g679, no fixed version as of
# 2026-12-23) and three more: without it the driver decodes Trino's answers
# with the standard library's json. Put it back when a fixed orjson exists.
# The Spanish catalogue (core decision 0094): the upstream image ships the
# .po only. The backend's .mo with pybabel; it reports a few malformed
# entries (it skips them and exits non-zero), so the check is that the .mo
# is written. The frontend's pack (messages.json) with image/po2json.py.
# Upstream's "Filters and controls" is fuzzy and reads "Controles
# adicionales": the dashboards' filter bar says "Filtros y controles", the
# fuzzy flag dropped (both the .mo and the pack leave fuzzy entries out, so
# the bar stayed in English), and the pack is checked to carry it.
RUN --mount=type=bind,source=image/po2json.py,target=/tmp/po2json.py \
    cd /app/superset/translations \
 && sed -i -e '/^#, fuzzy$/{N;s/^#, fuzzy\n\(msgid "Filters and controls"\)$/\1/}' \
      -e '/^msgid "Filters and controls"$/{n;s/^msgstr .*/msgstr "Filtros y controles"/}' \
      es/LC_MESSAGES/messages.po \
 && grep -q '^msgstr "Filtros y controles"$' es/LC_MESSAGES/messages.po \
 && { /app/.venv/bin/pybabel compile -d . -l es || true; } \
 && test -s es/LC_MESSAGES/messages.mo \
 && /app/.venv/bin/python /tmp/po2json.py es/LC_MESSAGES/messages.po es/LC_MESSAGES/messages.json es \
 && grep -qF '"Filters and controls": ["Filtros y controles"]' es/LC_MESSAGES/messages.json
# No brand logo in Superset's top bar (image/head_custom_extra.html):
# Superset's hook for a deployment's markup in every page's head.
COPY --chown=root:root --chmod=0444 image/head_custom_extra.html /app/superset/templates/head_custom_extra.html
# Superset's page registers /static/service-worker.js, absent upstream:
# one that does nothing (image/service-worker.js), no 404 on every page.
COPY --chown=root:root --chmod=0444 image/service-worker.js /app/superset/static/service-worker.js
# Superset reads /app/pythonpath/superset_config.py (its PYTHONPATH).
COPY --chown=root:root --chmod=0444 config/superset_config.py /app/pythonpath/superset_config.py
COPY --chown=root:root --chmod=0444 config/qd_limits.py /app/pythonpath/qd_limits.py
COPY --chown=root:root --chmod=0444 config/qd_reads.py /app/pythonpath/qd_reads.py
COPY --chown=root:root --chmod=0444 config/qd_owner_labels.py /app/pythonpath/qd_owner_labels.py
COPY --chown=root:root --chmod=0444 config/qd_dataset_dashboards.py /app/pythonpath/qd_dataset_dashboards.py
COPY --chown=root:root --chmod=0444 config/qd_catalogs.py /app/pythonpath/qd_catalogs.py
COPY --chown=root:root --chmod=0444 config/qd_source_dashboards.py /app/pythonpath/qd_source_dashboards.py
# The folder first: COPY --chmod would give it the file's 0444.
RUN install -d -o root -g root -m 0755 /app/qd
COPY --chown=root:root --chmod=0444 init/superset_init.py /app/qd/superset_init.py
COPY --chown=root:root --chmod=0444 image/gunicorn_conf.py /app/qd/gunicorn_conf.py
COPY --chown=root:root --chmod=0444 init/superset_config_import.py /app/qd/superset_config_import.py
COPY --chown=root:root --chmod=0444 init/shipped_assets.py /app/qd/shipped_assets.py
COPY --chown=root:root --chmod=0444 init/superset_dashboards.py /app/qd/superset_dashboards.py
# The dashboards the module ships (assets/, tools/dashboards/generate.py),
# imported by superset-init; folders 0755, files 0444.
COPY --chown=root:root assets /app/qd/assets
RUN find /app/qd/assets -type d -exec chmod 0755 {} + && find /app/qd/assets -type f -exec chmod 0444 {} +
USER superset
