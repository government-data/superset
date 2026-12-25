"""A dataset's own dashboard (quality decision 0111, point 5): quality
writes in gold (`quality_gold.v_dataset_dashboards`) whether each dataset
registers it and its title, «Quality · <Tabla>»; the `superset-dashboards`
service (init/superset_dashboards.py) makes Superset match it.

Each own dashboard is a copy of the generic "Calidad de los datos"
(`qd-quality-es`): its layout, metadata and charts (the same charts, none
copied), with the dataset filter fixed to its dataset and hidden
(`NATIVE_FILTER-dataset_fixed`, head_custom_extra.html), under the UUID
`uuid5(<generic's UUID>, <dataset>)`, so a pass finds it again. Only those
UUIDs are touched: a dashboard an author made is never changed. Two shown
datasets whose tables give the same title take ` (<dataset>)` each.

Who sees one: the dashboard's role `QD Dataset <d>` (DASHBOARD_RBAC); a
sign-in gives a person the roles of the datasets Trino lets them read in
`v_dataset_dashboards` (its row filter is quality's per dataset), and
takes away the others. Trino goes on filtering every chart's rows.

Pure but for `reconcile` and `grant`, which take Superset's session.
Nothing here logs a token or a row; dataset names and titles only.
"""

import copy
import json
import uuid

# The generic dashboard (assets/dashboards/qd-quality-es.yaml).
GENERIC_UUID = "6f0f5c2e-3b8e-4d61-9a57-2f1c8d7e4b10"
GENERIC_FILTER = "NATIVE_FILTER-dataset"
# The fixed filter's id: hidden on every page (head_custom_extra.html).
FIXED_FILTER = "NATIVE_FILTER-dataset_fixed"
ROLE_PREFIX = "QD Dataset "
SLUG_PREFIX = "qd-ds-"
# Marks an own dashboard's metadata with its dataset.
MARK = "qd_dataset"
ROWS_SQL = 'SELECT dataset, "shown", "title" FROM quality_gold.v_dataset_dashboards'
MINE_SQL = 'SELECT DISTINCT dataset FROM quality_gold.v_dataset_dashboards WHERE "shown"'


def dashboard_uuid(dataset):
    """The own dashboard's UUID: stable for the dataset."""
    return uuid.uuid5(uuid.UUID(GENERIC_UUID), dataset)


def role_name(dataset):
    return ROLE_PREFIX + dataset


def wanted(rows):
    """{dataset: title} of the shown datasets among `rows` (dataset,
    shown, title); a title two of them share takes ` (<dataset>)`."""
    shown = {}
    for dataset, on, title in rows:
        if dataset and on:
            shown[dataset] = (title or "").strip() or f"Quality · {dataset}"
    count = {}
    for title in shown.values():
        count[title] = count.get(title, 0) + 1
    return {d: (f"{t} ({d})" if count[t] > 1 else t) for d, t in shown.items()}


def fixed_metadata(generic, dataset):
    """The generic dashboard's metadata (a dict) with its dataset filter
    fixed to `dataset`, renamed FIXED_FILTER, its children cascading from
    it, and the mark."""
    meta = copy.deepcopy(generic)
    selected = {"filters": [{"col": "dataset", "op": "IN", "val": [dataset]}]}
    for f in meta.get("native_filter_configuration", []):
        if f.get("id") == GENERIC_FILTER:
            f["id"] = FIXED_FILTER
            f["controlValues"] = {**f.get("controlValues", {}), "defaultToFirstItem": False}
            f["defaultDataMask"] = {"extraFormData": selected, "filterState": {"value": [dataset]},
                                    "ownState": {}}
        f["cascadeParentIds"] = [FIXED_FILTER if p == GENERIC_FILTER else p
                                 for p in f.get("cascadeParentIds", [])]
    meta[MARK] = dataset
    meta.pop("default_filters", None)
    return meta


def reconcile(session, rows, generic, find_role, add_role):
    """Makes Superset's own dashboards match `rows` read from gold: each
    shown dataset's made or updated from the generic one (layout, css,
    charts, the fixed filter, its title and role); every other own
    dashboard deleted (its charts stay: they are the generic's). Returns
    (made, updated, deleted)."""
    from superset.models.dashboard import Dashboard

    want = wanted(rows)
    base = json.loads(generic.json_metadata or "{}")
    ours = {d.uuid: d for d in session.query(Dashboard).filter(Dashboard.slug.like(SLUG_PREFIX + "%"))}
    made = updated = deleted = 0
    for dataset, title in sorted(want.items()):
        key = dashboard_uuid(dataset)
        dash = ours.pop(key, None)
        meta = json.dumps(fixed_metadata(base, dataset), sort_keys=True)
        role = find_role(role_name(dataset)) or add_role(role_name(dataset))
        if dash is None:
            dash = Dashboard(uuid=key, slug=SLUG_PREFIX + dataset, published=True)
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


def grant(user, datasets, find_role):
    """`user`'s `QD Dataset <d>` roles: those of `datasets` that exist,
    the others taken away. Returns whether they changed."""
    keep = [r for r in user.roles if not r.name.startswith(ROLE_PREFIX)]
    roles = [r for r in (find_role(role_name(d)) for d in sorted(set(datasets))) if r is not None]
    if {r.name for r in user.roles} == {r.name for r in keep + roles}:
        return False
    user.roles = keep + roles
    return True


def readable(person_trino, sql=MINE_SQL):
    """The datasets of `sql` (by default those with an own dashboard) the
    person signing in reads, as Trino's row filter on gold decides it; None
    when Trino did not answer."""
    try:
        conn = person_trino()
    except Exception:  # noqa: BLE001
        return None
    if conn is None:
        return None
    try:
        cursor = conn.cursor()
        cursor.execute(sql)
        return [row[0] for row in cursor.fetchall()]
    except Exception:  # noqa: BLE001  no answer: nothing granted nor taken
        return None
    finally:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass


def on_sign_in(sm, user, person_trino):
    """At sign-in: `user`'s `QD Dataset <d>` roles follow what Trino lets
    them read. Admins see every dashboard anyway; Trino not answering
    changes nothing (the roles of the last sign-in stay until the next)."""
    if any(r.name == "Admin" for r in user.roles):
        return
    datasets = readable(person_trino)
    if datasets is None:
        return
    if grant(user, datasets, sm.find_role):
        sm.session.commit()
