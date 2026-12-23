"""Each dataset's tables read from the catalog quality says (quality's
layers per bucket, the user's rulings of 2026-12-23: no bucket goes
unnamed). A dataset's layers are in its bucket's gold catalog
(`gold_<bucket>`, `qd-lake`'s `gold_qd_lake` too); there is no catalog
`gold` any more. A configuration release's datasets keep writing neutral
names (`"clientes_silver"."clientes"`); quality answers where each
dataset's layer schemas are (`GET /internal/quality/v1/dataset-catalogs`)
and every Superset dataset of the "Quality results" connection is resolved
to it: at a release's import (superset-config) and on each pass of
superset-dashboards (a dataset gets its bucket when first mapped or
prepared, after the release was imported).

The rule, per table name of a dataset's SQL, outside literals, comments and
Jinja tags:

- `schema.table` whose schema is a layer schema quality listed: prefixed
  with its catalog, whichever bucket it is (`qd-lake`'s included);
- `catalog.schema.table` whose catalog is `gold` or `gold_…` and whose
  schema is listed: the catalog replaced by the listed one when it differs;
- `gold.schema.table` of any other schema (an installation of 1.4.x named
  `qd-lake`'s gold catalog `gold`): `gold` replaced by `gold_qd_lake`.

Anything else is left as written: quality's own `quality_gold` views, read
on the connection's catalog (`gold_qd_lake`), are the same in every
bucket's gold (each unions every bucket's rows), and a name of another
catalog. The rule is idempotent: a resolved SQL resolved again is the same.
A query reading datasets of several buckets reads each table from its own
catalog in the one statement (Trino reads across catalogs); people's row
filters and masks are Trino's, per catalog, as before.

Pure but for `fetch` (quality's document over the core's internal entry
point, as the module's machine client) and `reconcile` (Superset's
session). Names only: never a row, a token or a secret in a log.
"""

import re

# `qd-lake`'s gold catalog: the connection's own (superset_init.CATALOG).
PLATFORM = "gold_qd_lake"
# The name 1.4.x gave it: no catalog has it any more.
OLD = "gold"
PATH = "/internal/quality/v1/dataset-catalogs"
_BARE = re.compile(r"[A-Za-z_][A-Za-z0-9_$]*")
_SAFE_CATALOG = re.compile(r"^[a-z][a-z0-9_]{0,127}$")


def places(document):
    """{layer schema (lower case): catalog} of quality's document; a
    catalog that is no plain name is left out (never so written)."""
    out = {}
    for d in (document or {}).get("datasets", []):
        catalog = str(d.get("catalog") or "")
        if not _SAFE_CATALOG.match(catalog):
            continue
        for schema in d.get("schemas") or []:
            out[str(schema).lower()] = catalog
    return out


def _gold_family(name):
    return name == OLD or name.startswith(OLD + "_")


def _skip_to(sql, i, end):
    """The index after `end` from `i` (or the end of `sql`)."""
    at = sql.find(end, i)
    return len(sql) if at < 0 else at + len(end)


def _quoted(sql, i, quote):
    """The index after the quoted text at `i` (a doubled quote inside)."""
    j = i + 1
    while j < len(sql):
        if sql[j] == quote:
            if j + 1 < len(sql) and sql[j + 1] == quote:
                j += 2
                continue
            return j + 1
        j += 1
    return len(sql)


def _identifier(sql, i):
    """(name in lower case, end) of the identifier at `i`, or None."""
    if i < len(sql) and sql[i] == '"':
        end = _quoted(sql, i, '"')
        if end > len(sql) or sql[end - 1] != '"' or end - i < 3:
            return None
        return sql[i + 1:end - 1].replace('""', '"').lower(), end
    m = _BARE.match(sql, i)
    return (m.group(0).lower(), m.end()) if m else None


def _chain(sql, i):
    """The dotted names starting at `i`: [(name, start, end)]."""
    parts = []
    while True:
        got = _identifier(sql, i)
        if not got:
            break
        parts.append((got[0], i, got[1]))
        i = got[1]
        if i < len(sql) and sql[i] == "." and i + 1 < len(sql) and (sql[i + 1] == '"' or _BARE.match(sql, i + 1)):
            i += 1
            continue
        break
    return parts


def _edit(parts, where):
    """(start, end, text) for a chain, or None when it is left as written."""
    if len(parts) >= 3 and _gold_family(parts[0][0]) and parts[1][0] in where:
        target = where[parts[1][0]]
        if parts[0][0] != target:
            return parts[0][1], parts[0][2], f'"{target}"'
        return None
    if len(parts) >= 3 and parts[0][0] == OLD:
        return parts[0][1], parts[0][2], f'"{PLATFORM}"'
    if len(parts) >= 2 and parts[0][0] in where:
        return parts[0][1], parts[0][1], f'"{where[parts[0][0]]}".'
    return None


def resolve(sql, where):
    """(`sql` with each listed layer schema's tables read from their
    catalog, how many names changed). `where`: `places(...)`."""
    if not sql or not (any(s in sql.lower() for s in where) or OLD in sql.lower()):
        return sql, 0
    edits, i, n = [], 0, len(sql)
    while i < n:
        c, two = sql[i], sql[i:i + 2]
        if c == "'":
            i = _quoted(sql, i, "'")
        elif two == "--":
            i = _skip_to(sql, i, "\n")
        elif two == "/*":
            i = _skip_to(sql, i + 2, "*/")
        elif two in ("{{", "{%", "{#"):
            i = _skip_to(sql, i + 2, {"{{": "}}", "{%": "%}", "{#": "#}"}[two])
        elif c.isdigit():
            while i < n and (sql[i].isalnum() or sql[i] in "._"):
                i += 1
        elif c == '"' or _BARE.match(sql, i):
            if i > 0 and (sql[i - 1] == "." or sql[i - 1].isalnum() or sql[i - 1] in "_$"):
                i = (_identifier(sql, i) or ("", i + 1))[1]
                continue
            parts = _chain(sql, i)
            if not parts:
                i += 1
                continue
            edit = _edit(parts, where)
            if edit:
                edits.append(edit)
            i = parts[-1][2]
        else:
            i += 1
    out, last = [], 0
    for start, end, text in edits:
        out.append(sql[last:start])
        out.append(text)
        last = end
    out.append(sql[last:])
    return "".join(out), len(edits)


def physical(schema, catalog, where):
    """The catalog a physical dataset (no SQL) on `schema` reads, or the
    one it has when its schema is not listed (`gold` of 1.4.x renamed)."""
    target = where.get((schema or "").lower())
    if target is None or not (catalog is None or _gold_family(catalog)):
        return PLATFORM if catalog == OLD else catalog
    return target


def fetch(core_url, token, verify, cert, timeout=10):
    """Quality's document, asked over the core's internal entry point
    (`QD_CORE_URL`'s host, `/modules/quality`) with the module's machine
    token of the core's audience and the machine certificate."""
    import requests
    from urllib.parse import urlsplit

    parts = urlsplit(core_url)
    url = f"{parts.scheme}://{parts.netloc}/modules/quality{PATH}"
    r = requests.get(url, headers={"Authorization": f"Bearer {token}"}, verify=verify, cert=cert,
                     timeout=timeout)
    r.raise_for_status()
    return r.json()


def reconcile(session, database_id, where):
    """Every dataset of the connection resolved (`resolve`, `physical`);
    the names of the datasets changed. The caller commits."""
    from superset.connectors.sqla.models import SqlaTable

    changed = []
    for t in session.query(SqlaTable).filter_by(database_id=database_id).all():
        if (t.sql or "").strip():
            new, edits = resolve(t.sql, where)
            if edits and new != t.sql:
                t.sql = new
                changed.append(t.table_name)
        else:
            catalog = physical(t.schema, t.catalog, where)
            if catalog != t.catalog:
                t.catalog = catalog
                changed.append(t.table_name)
    return changed


def resolve_all(cfg, session):
    """One pass: quality asked, every dataset of the connection resolved;
    the names changed (the caller commits), or None when there is no
    connection or no core yet. A person's remembered readable datasets are
    forgotten when one changed: their next sign-in (or renewal) asks Trino
    about the resolved tables."""
    import os

    from superset.models.core import Database

    database = session.query(Database).filter_by(database_name=cfg.READS_DATABASE).one_or_none()
    core = os.environ.get("QD_CORE_URL")
    if database is None or not core:
        return None
    token = cfg._issue({"grant_type": "client_credentials", "audience": "core"})[0]
    document = fetch(core, token, verify=os.environ.get("QD_CORE_CA_FILE") or True,
                     cert=os.environ.get("QD_CORE_CLIENT_CERT") or None)
    changed = reconcile(session, database.id, places(document))
    if changed:
        try:
            for key in cfg.SESSION_REDIS.scan_iter(match="qd_reads:*"):
                cfg.SESSION_REDIS.delete(key)
        except Exception:  # noqa: BLE001  remembered for 10 minutes at most
            pass
    return changed


def accessible_catalogs(sm, database, catalogs, hierarchical=True):
    """The connection's catalogs a person may list (SQL Lab's catalog
    picker, `/api/v1/database/<id>/catalogs/`): Superset 6.1's own rule
    (`get_catalogs_accessible_by_user`), whose datasets' part selected
    only the schema and then read `table.catalog` (an AttributeError, a
    500 for anyone holding `datasource_access`, our viewers). Here the
    datasets' catalogs are read; a dataset with none is on the
    connection's own catalog."""
    from sqlalchemy import or_
    from superset.connectors.sqla.models import SqlaTable

    if hierarchical and sm.can_access_database(database):
        return catalogs
    default = database.get_default_catalog()
    out = set()
    for perm in sm.user_view_menu_names("catalog_access"):
        parts = [p[1:-1] for p in perm.split(".")]
        if parts[0] == database.database_name and len(parts) > 1:
            out.add(parts[1])
    for perm in sm.user_view_menu_names("schema_access"):
        parts = [p[1:-1] for p in perm.split(".")]
        if parts[0] != database.database_name:
            continue
        if len(parts) == 2 and default:
            out.add(default)
        elif len(parts) == 3:
            out.add(parts[1])
    perms = sm.user_view_menu_names("datasource_access")
    if perms:
        rows = (sm.session.query(SqlaTable.catalog)
                .filter(SqlaTable.database_id == database.id)
                .filter(or_(SqlaTable.perm.in_(perms)))
                .distinct())
        out.update(c for (c,) in rows for c in [c or default] if c)
    return catalogs & out
