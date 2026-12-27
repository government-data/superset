"""A source's quality dashboard (quality decision 0116, checked per table):
quality says which sources have tables checked «Tablero de calidad», with
those datasets only (`GET /internal/quality/v1/source-dashboards`, as the
module's machine client, beside `dataset-catalogs`); the
`superset-dashboards` pass (init/superset_dashboards.py) makes Superset
match it, as it does each dataset's own dashboard
(config/qd_dataset_dashboards.py), on the same mechanism.

Each source's dashboard, «Calidad · <fuente>», is a copy of the generic
"Calidad de los datos" (`qd-quality-es`): its layout, css, metadata and
charts (the same charts, none copied, so every tab behaves as the generic
one, "No aplica" included), with the dataset and cut filters pre-filtered
to the source's checked datasets (`adhoc_filters`, the filters' "pre-filter
available values"): the dataset filter lists only them and still opens on
the fullest (`opens_first`), the cut filter's first value is a cut of that
one. Its UUID is `uuid5(<generic's UUID>, "source:" + <source>)`, its slug
`qd-src-<source>`; only those are touched. A source no longer listed (no
table checked, or none still mapped) loses its dashboard: there is none
until a table is checked. A dataset's own
dashboard is independent: a source's covers all its datasets whatever
their own switch.

Who sees one: its role `QD Source <s>` (DASHBOARD_RBAC); a sign-in gives a
person the roles of the sources one of whose datasets Trino lets them read
(gold's `v_run_summary` as the person: quality's row filter per dataset)
and takes away the others. Trino goes on filtering every chart's rows and
masking personal data.

Pure but for `reconcile`, `grant` and `on_sign_in`, which take Superset's
session. Names only in logs: never a row or a token.
"""

import copy
import json
import re
import uuid

import qd_dataset_dashboards as own

PATH = "/internal/quality/v1/source-dashboards"
ROLE_PREFIX = "QD Source "
SLUG_PREFIX = "qd-src-"
# Marks a source's dashboard's metadata with its source and datasets.
MARK = "qd_source"
MARK_DATASETS = "qd_source_datasets"
# The filters pre-filtered to the source's datasets.
CUT_FILTER = "NATIVE_FILTER-cut"
PREFILTERED = (own.GENERIC_FILTER, CUT_FILTER)
# The datasets a person reads, as Trino's row filter decides: every dataset
# with a cut evaluated, rules or not.
MINE_SQL = "SELECT DISTINCT dataset FROM quality_gold.v_run_summary"
_NAME = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
_DATASET = re.compile(r"^[a-z][a-z0-9_]{0,127}$")


def dashboard_uuid(source):
    """The source's dashboard's UUID: stable for the source, never a
    dataset's own one."""
    return uuid.uuid5(uuid.UUID(own.GENERIC_UUID), "source:" + source)


def role_name(source):
    return ROLE_PREFIX + source


def wanted(document):
    """{source: (title, [datasets])} of quality's document: plain names
    only, each source once, its datasets sorted and at least one."""
    out = {}
    for s in (document or {}).get("sources", []):
        name = str(s.get("source") or "")
        datasets = sorted({str(d) for d in s.get("datasets") or [] if _DATASET.match(str(d))})
        if not _NAME.match(name) or not datasets:
            continue
        title = str(s.get("title") or "").strip() or f"Calidad · {name}"
        out[name] = (title, datasets)
    return out


def prefilter(datasets):
    """The filters' pre-filter: column `dataset` among the source's."""
    return [{"clause": "WHERE", "comparator": list(datasets), "expressionType": "SIMPLE",
             "operator": "IN", "subject": "dataset", "isExtra": False, "isNew": False,
             "filterOptionName": "qd_source_datasets"}]


def source_metadata(generic, source, datasets):
    """The generic dashboard's metadata (a dict) with its dataset and cut
    filters pre-filtered to `datasets`, and the marks."""
    meta = copy.deepcopy(generic)
    for f in meta.get("native_filter_configuration", []):
        if f.get("id") in PREFILTERED:
            f["adhoc_filters"] = prefilter(datasets)
    meta[MARK] = source
    meta[MARK_DATASETS] = list(datasets)
    meta.pop("default_filters", None)
    return meta


def reconcile(session, document, generic, find_role, add_role):
    """Makes Superset's source dashboards match quality's `document`: each
    listed source's made or updated from the generic one (layout, css,
    charts, the pre-filtered filters, its title and role); every other
    source dashboard deleted (its charts stay: they are the generic's).
    Returns (made, updated, deleted)."""
    from superset.models.dashboard import Dashboard

    want = wanted(document)
    base = json.loads(generic.json_metadata or "{}")
    ours = {d.uuid: d for d in session.query(Dashboard).filter(Dashboard.slug.like(SLUG_PREFIX + "%"))}
    made = updated = deleted = 0
    for source, (title, datasets) in sorted(want.items()):
        key = dashboard_uuid(source)
        dash = ours.pop(key, None)
        meta = json.dumps(source_metadata(base, source, datasets), sort_keys=True)
        role = find_role(role_name(source)) or add_role(role_name(source))
        if dash is None:
            dash = Dashboard(uuid=key, slug=SLUG_PREFIX + source, published=True)
            session.add(dash)
            made += 1
        elif (dash.dashboard_title, dash.json_metadata, dash.position_json, dash.css) == (
                title, meta, generic.position_json, generic.css) and list(dash.slices) == list(
                generic.slices) and list(dash.roles) == [role]:
            continue
        else:
            updated += 1
        dash.dashboard_title, dash.json_metadata = title, meta
        dash.position_json, dash.css = generic.position_json, generic.css
        dash.slices = list(generic.slices)
        dash.roles = [role]
        dash.owners = list(generic.owners)
    for dash in ours.values():
        dash.slices, dash.roles = [], []
        session.delete(dash)
        deleted += 1
    return made, updated, deleted


def sources_read(by_source, datasets):
    """The sources (of {source: [datasets]}) one of whose datasets is in
    `datasets`, the ones a person reads."""
    mine = set(datasets)
    return sorted(s for s, ds in by_source.items() if mine & set(ds))


def grant(user, sources, find_role):
    """`user`'s `QD Source <s>` roles: those of `sources` that exist, the
    others taken away. Returns whether they changed."""
    keep = [r for r in user.roles if not r.name.startswith(ROLE_PREFIX)]
    roles = [r for r in (find_role(role_name(s)) for s in sorted(set(sources))) if r is not None]
    if {r.name for r in user.roles} == {r.name for r in keep + roles}:
        return False
    user.roles = keep + roles
    return True


def shown(session):
    """{source: [datasets]} of the source dashboards Superset holds now."""
    from superset.models.dashboard import Dashboard

    out = {}
    for d in session.query(Dashboard).filter(Dashboard.slug.like(SLUG_PREFIX + "%")):
        try:
            meta = json.loads(d.json_metadata or "{}")
        except ValueError:
            continue
        if meta.get(MARK):
            out[meta[MARK]] = list(meta.get(MARK_DATASETS) or [])
    return out


def on_sign_in(sm, user, person_trino):
    """At sign-in: `user`'s `QD Source <s>` roles follow the datasets Trino
    lets them read. Admins see every dashboard anyway; Trino not answering
    changes nothing (the roles of the last sign-in stay until the next)."""
    if any(r.name == "Admin" for r in user.roles):
        return
    by_source = shown(sm.session)
    if not by_source and not any(r.name.startswith(ROLE_PREFIX) for r in user.roles):
        return
    datasets = own.readable(person_trino, MINE_SQL)
    if datasets is None:
        return
    if grant(user, sources_read(by_source, datasets), sm.find_role):
        sm.session.commit()


STATE_PATH = PATH + "/state"


def report_body(held, error=None):
    """What quality is told: the sources whose dashboard Superset holds,
    the datasets each shows (`held`, {source: [datasets]}, as `shown`
    reads them) and why the pass failed, if it did."""
    held = held or {}
    return {"held": sorted(held),
            "datasets": {s: sorted(set(ds)) for s, ds in sorted(held.items())},
            "error": (error or None) and str(error)[:200]}


def report(cfg, held, error=None):
    """Tells quality which source dashboards Superset holds after a pass
    and the datasets each shows (`held`, {source: [datasets]}), or why the
    pass failed (`error`, a short cause: no row, no token): the source's and
    each table's page show ready / failed from it. Nothing without a core
    yet."""
    import os

    import requests
    from urllib.parse import urlsplit

    core = os.environ.get("QD_CORE_URL")
    if not core:
        return
    token = cfg._issue({"grant_type": "client_credentials", "audience": "core"})[0]
    parts = urlsplit(core)
    url = f"{parts.scheme}://{parts.netloc}/modules/quality{STATE_PATH}"
    body = report_body(held, error)
    r = requests.put(url, json=body, headers={"Authorization": f"Bearer {token}"},
                     verify=os.environ.get("QD_CORE_CA_FILE") or True,
                     cert=os.environ.get("QD_CORE_CLIENT_CERT") or None, timeout=10)
    r.raise_for_status()


def fetch_document(cfg):
    """Quality's document as the module's machine client; None without a
    core yet."""
    import os

    import qd_catalogs

    core = os.environ.get("QD_CORE_URL")
    if not core:
        return None
    token = cfg._issue({"grant_type": "client_credentials", "audience": "core"})[0]
    return qd_catalogs.fetch(core, token, verify=os.environ.get("QD_CORE_CA_FILE") or True,
                             cert=os.environ.get("QD_CORE_CLIENT_CERT") or None, path=PATH)
