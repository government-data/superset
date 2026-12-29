"""Which of the datasets' tables Trino lets a person read, asked in as few
statements as can be (load test of 2026-12-09: one statement per table and
sign-in, 31 per person, took the Trino coordinator to 513 % of CPU with 100
people signing in, waiting in BI's queue).

Every table is validated as the person with `SELECT *` (a table with a
column they may not read counts as refused): `EXPLAIN (TYPE VALIDATE)` of
their cross join checks access to every table and column without running
anything. The tables are split into WORKERS groups asked side by side
(permissions cycle of 2026-12-25: one statement of all 32 tables took
Trino 6-17 s, as long as the tables one after another, since each gold
view is analysed in full; the same tables in 8 groups at once, ~2 s). A
group Trino accepts is theirs (a person who reads them all, the common
case: WORKERS statements, one round). A refused group is asked again in
groups of GROUP, and a refused group of those one table at a time, so
each table's answer is the one its own statement would give. A statement Trino did not answer
(busy, failing, a dropped connection) leaves its tables unanswered (None):
never taken as a refusal nor as a grant.

Pure but for the statements, which the caller's `connect` runs; nothing
here logs a token or a row.
"""

from concurrent.futures import ThreadPoolExecutor

# A refused group of more tables than this is split into groups of it.
GROUP = 5
# Statements at once, on connections of their own.
WORKERS = 8


def _name(parts):
    """A table's name, its parts quoted; the catalog only when it has one."""
    return ".".join('"' + str(p).replace('"', '""') + '"' for p in parts if p)


def statement(tables):
    """The validation of `tables` ((catalog, schema, table) triples, the
    catalog None for the connection's own) as one statement."""
    return "EXPLAIN (TYPE VALIDATE) SELECT * FROM " + " CROSS JOIN ".join(_name(t) for t in tables)


def tables_of(sql, schema, name, catalog=None):
    """The tables a dataset reads, as (catalog, schema, table): a physical
    dataset (no SQL) its own; a virtual one those its query names (a
    `gold_<bucket>` catalog kept, as qd_catalogs resolved it), none of its
    CTEs. None when the query does not parse (then it is not granted)."""
    import re

    import sqlglot
    from sqlglot import exp

    if not (sql or "").strip():
        return {(catalog or None, schema, name)}
    # A dataset's Jinja tags out: what is left reads the same tables.
    sql = re.sub(r"\{%.*?%\}|\{\{.*?\}\}|\{#.*?#\}", " ", sql, flags=re.S)
    try:
        tree = sqlglot.parse_one(sql, read="trino")
    except Exception:  # noqa: BLE001
        return None
    ctes = {c.alias_or_name for c in tree.find_all(exp.CTE)}
    return {(t.catalog or None, t.db or schema, t.name) for t in tree.find_all(exp.Table)
            if not (not t.db and t.name in ctes)}


def asker(connect, user_error):
    """ask(tables): True (Trino accepts reading them all), False (it refuses
    the statement as the person's: access denied, no such table) or None
    (no answer). `connect()` gives a DB-API connection as the person;
    `user_error`, the driver's exception for a refused statement."""

    def ask(tables):
        try:
            conn = connect()
        except Exception:  # noqa: BLE001
            return None
        try:
            cursor = conn.cursor()
            cursor.execute(statement(tables))
            cursor.fetchall()
            return True
        except user_error:
            return False
        except Exception:  # noqa: BLE001  no answer about the tables
            return None
        finally:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass

    return ask


def readable(tables, ask, group=GROUP, workers=WORKERS):
    """{table: True | False | None} for every table of `tables`, asking
    `ask` for groups of them (all at once first, then smaller groups of the
    refused ones). Also returns how many statements were asked."""
    answers, asked = {}, 0
    every = sorted(set(tables), key=str)
    size = -(-len(every) // workers) if every else 1
    groups = [every[i:i + size] for i in range(0, len(every), size)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while groups:
            verdicts = list(pool.map(ask, groups))
            asked += len(groups)
            following = []
            for tables_, verdict in zip(groups, verdicts):
                if verdict is not False or len(tables_) == 1:
                    answers.update(dict.fromkeys(tables_, verdict))
                elif len(tables_) <= group:
                    following += [[t] for t in tables_]
                else:
                    following += [tables_[i:i + group] for i in range(0, len(tables_), group)]
            groups = following
    return answers, asked
