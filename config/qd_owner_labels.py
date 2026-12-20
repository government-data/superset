"""The owners' dashboard in the entity's words (quality decision 0112):
its texts name owners, groups and records with tokens (`[[owner]]`,
`[[Groups]]`…, tools/dashboards/owners.py) that superset-init puts the
default words in (responsable / grupo / registro). The entity's words
(Confiar's asesor / oficina / cliente) are its owners' directory's, which
quality writes into gold (`v_owner_labels`); a sign-in reads them as the
person, at most once every CHECK_SECONDS for the whole installation, and
when they are not the ones the dashboard carries the shipped assets are
imported again with them (one process at a time, a Valkey lock). A
person who reads no words (no owners' dataset) changes nothing.

Nothing here logs a token or a row; the words are the entity's names.
"""

import json
import logging
import sys

log = logging.getLogger(__name__)

# The dashboards are Spanish only (the user's ruling of 2026-12-01).
LOCALE = "es"
DEFAULTS = {"owner": "responsable", "owners": "responsables", "group": "grupo",
            "groups": "grupos", "record": "registro", "records": "registros"}
DASHBOARD = "qd-owners-es"
# How often a sign-in asks Trino for the words, for the whole installation.
CHECK_SECONDS = 600
CHECKED_KEY = "qd:owner-words:checked"
LOCK_KEY = "qd:owner-words:import"
# The image's superset-init folder: the shipped assets and their importer.
INIT_PATH = "/app/qd"


def words_of(rows):
    """The entity's words among `rows` (word, value), the known words only,
    each a short printable text."""
    out = {}
    for word, value in rows:
        v = (value or "").strip()
        if word in DEFAULTS and v and len(v) <= 40 and not any(c in v for c in "<>{}&\"`[]"):
            out[word] = v
    return out


def read_words(cursor):
    """The words gold carries for the dashboards' language, as the person
    reads them (none when they read no owners' dataset)."""
    cursor.execute("SELECT word, max(value) FROM v_owner_labels WHERE locale = '%s' "
                   "GROUP BY word" % LOCALE)
    return words_of(cursor.fetchall())


def wanted(words):
    return {**DEFAULTS, **words}


def carried(db):
    """The words the owners' dashboard carries now; None without it."""
    from superset.models.dashboard import Dashboard

    d = db.session.query(Dashboard).filter_by(slug=DASHBOARD).one_or_none()
    if d is None:
        return None
    return json.loads(d.json_metadata or "{}").get("qd_owner_words") or {}


def relabel(words, redis):
    """Imports the shipped assets again in `words` when the owners'
    dashboard carries others. Returns whether it did."""
    from superset import db, security_manager as sm

    want = wanted(words)
    now = carried(db)
    if now is None or now == want:
        return False
    lock = redis.lock(LOCK_KEY, timeout=300)
    if not lock.acquire(blocking=False):
        return False
    try:
        db.session.expire_all()
        if carried(db) == want:
            return False
        if INIT_PATH not in sys.path:
            sys.path.insert(0, INIT_PATH)
        import shipped_assets
        from superset_init import DATABASE_UUID, INIT_USER

        shipped_assets.import_assets(db, sm.find_user(username=INIT_USER), DATABASE_UUID, words=want)
        log.info("owners' dashboard: the entity's words put in (%d words)", len(words))
        return True
    finally:
        try:
            lock.release()
        except Exception:  # noqa: BLE001 (expired)
            pass


def check(connect, redis):
    """At a sign-in: asks Trino for the words (`connect()`, a DB-API
    connection as the person) unless another sign-in did within
    CHECK_SECONDS, and relabels when they changed. Never fails a sign-in."""
    try:
        if not redis.set(CHECKED_KEY, "1", nx=True, ex=CHECK_SECONDS):
            return
        conn = connect()
        if conn is None:
            return
        try:
            words = read_words(conn.cursor())
        finally:
            conn.close()
        if words:
            relabel(words, redis)
        else:
            # Nobody's words read: let the next sign-in ask again.
            redis.delete(CHECKED_KEY)
    except Exception as e:  # noqa: BLE001
        log.warning("owners' words not checked: %s", e)
