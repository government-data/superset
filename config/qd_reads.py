"""Which of the datasets' tables Trino lets a person read, asked in as few
statements as can be (load test of 2026-12-09: one statement per table and
sign-in, 31 per person, took the Trino coordinator to 513 % of CPU with 100
people signing in, waiting in BI's queue).

Every table is validated as the person with `SELECT *` (a table with a
column they may not read counts as refused), all of them in one statement
first: `EXPLAIN (TYPE VALIDATE)` of their cross join checks access to every
table and column without running anything. When Trino accepts it, every
table is theirs (a person who reads them all, the common case: one
statement). When it refuses it, the tables are asked again in groups of
GROUP, and a refused group one table at a time, so each table's answer is
the one its own statement would give. A statement Trino did not answer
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


def statement(tables):
    """The validation of `tables` ((schema, table) pairs) as one statement."""
    return "EXPLAIN (TYPE VALIDATE) SELECT * FROM " + " CROSS JOIN ".join(
        f'"{schema}"."{name}"' for schema, name in tables)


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
    groups = [sorted(set(tables), key=str)] if tables else []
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
