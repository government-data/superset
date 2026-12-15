# bi-superset

The BI module of Government Data: Apache Superset draws the quality indicators,
read from the lake's gold layer through Trino as the person who looks at
them. Installed and updated by `quality-sdk` (`qd module add bi-superset`).

Work in progress: the image, its configuration, the services and the
manifest come in the next changes.

## Shipped dashboards

`assets/` holds the dashboards every installation gets, in Superset's
assets export format (unpacked, sorted keys, a fixed timestamp, fixed
UUIDs, no connection: every dataset names "Quality results" by its UUID).
They are written from one definition by `python3 tools/dashboards/generate.py`
(`--check` in `tools/check.sh`) and imported by `superset-init` at install
and every update, with overwrite, matched by UUID.

So far: the quality dimensions, `qd-dimensions-es` ("Dimensiones de
calidad") and `qd-dimensions-en` ("Quality dimensions"), over gold's
`v_chart_dimensions_by_field` and `v_chart_dimensions_by_cut`: a heatmap
field x dimension with the counts beneath, and the last twelve cuts per
dimension; completeness, a share missing, on its own panels with its
colours reversed and "lower is better"; filters by dataset and cut.

Also `qd-advisor-es` ("Calidad por asesor", core decision 0098), over
gold's `v_chart_advisor_score`, `v_chart_advisor_fields`,
`v_chart_advisor_timeline` and `v_advisor_office`
(`tools/dashboards/advisors.py`): one dashboard for every advisor, in the
tabs Mi calidad, Qué corregir, Correcciones and Asesores (the
supervisors' ranking), with a cut filter and optional office and advisor
filters over every chart.

## Verification

Scripts in `tools/verify/` check external behaviour against the pinned
images; each runs alone and removes its `qs-verify-…` containers on exit.

- `app-root-login.sh` (2026-11-30, Superset 6.1.0, Flask-AppBuilder 5.0.2,
  Traefik v3.7): the sign-in under `/bi`. Superset's own login page links
  its provider button to `/login/<provider>` without `SUPERSET_APP_ROOT`
  (its React page builds the path; the server's redirects and the OAuth
  `redirect_uri` already carry `/bi`). The module replaces `/login/` with a
  view that goes straight to the only provider (`/bi/login/qd`), and shows
  Flask-AppBuilder's page, whose link keeps `/bi`, when a sign-in error is
  to be shown. Found: 11 checks pass; `redirect_uri` is
  `https://<host>/bi/oauth-authorized/qd`, as `module.yaml` registers.
- `advisor-role.sh`: the QD Advisor role sees the advisors' dashboard, its
  charts and filters, and nothing else (Explore, SQL Lab, datasets refused).
- `chart-query-context.sh`: every shipped chart answers Superset's chart
  API from its saved `query_context` (load test of 2026-12-09, finding 12).
- `framed-sign-in.sh`: Superset framed in the core's shell only by the same
  origin, and its sign-in with the core completes inside the frame.
- `framed-standin.mjs`: the core's stand-in for `framed-sign-in.sh` (OIDC
  provider, shell page, headless Chromium).
- `rate-limit.sh`: rate limits per signed-in person, the sign-in's routes
  per client address, behind one address (load test finding 19).
- `reads-batched.sh`: `config/qd_reads.py`'s batched readable-tables check
  gives each table its one-table answer, in few statements (Trino 484).
