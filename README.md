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

Also `qd-owners-es` (the owners' dashboard, core decision 0098, quality
decision 0112), over gold's `v_chart_owner_score`, `v_chart_owner_fields`,
`v_chart_owner_timeline`, `v_chart_owner_records` and `v_owner_group`
(`tools/dashboards/owners.py`): one dashboard for every owner of records,
in the tabs Mi calidad, Qué corregir, Registros por corregir,
Correcciones, the owners' ranking and Campañas, with a cut filter and
optional group and owner filters over every chart. Its texts name owners,
groups and records with tokens (`[[owner]]`, `[[Groups]]`…): superset-init
puts the defaults in (responsable / grupo / registro) and a sign-in the
entity's own words from gold's `v_owner_labels` (Confiar: asesor /
oficina / cliente; `config/qd_owner_labels.py`). People whose every
action is an owner's land on it (`menu.landing`).

Each dataset whose mapping registers its dashboard (quality decision 0111,
`dashboard: true`, the default) gets one of its own, «Quality · <Tabla>»
(` (<dataset>)` added when two tables share a name): a copy of "Calidad
de los datos" with its charts, its dataset filter fixed and hidden. The
`superset-dashboards` service reads quality's gold
(`v_dataset_dashboards`) every minute and makes, updates or deletes them
(`config/qd_dataset_dashboards.py`, `init/superset_dashboards.py`); only
the role `QD Dataset <d>` sees one (`DASHBOARD_RBAC`), given at sign-in to
whoever Trino lets read that dataset's row.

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
- `owner-role.sh`: the QD Owner role sees the owners' dashboard, its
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
