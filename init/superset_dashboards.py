"""superset-dashboards: keeps each dataset's own dashboard as quality's
gold says (quality decision 0111, point 5; config/qd_dataset_dashboards.py),
each source's quality dashboard as quality says (decision 0116;
config/qd_source_dashboards.py),
and every dataset's tables in the catalog quality says each dataset's
layers are in (config/qd_catalogs.py: a dataset gets its layers bucket
after a release's dashboards were imported).
Every QD_DASHBOARDS_EVERY seconds (60) it reads `v_dataset_dashboards` as
the module's own client (its Trino user reads gold's quality_gold) and
makes, updates or deletes the own dashboards. A pass that cannot read
gold, or finds no generic dashboard yet (superset-init imports it),
changes nothing and waits for the next. Prints counts and names only.

    python superset_dashboards.py [--once]
"""

import os
import sys
import time
import uuid

EVERY = int(os.environ.get("QD_DASHBOARDS_EVERY", "60"))


def gold_rows(cfg, sql):
    """The rows of `sql` on gold as the module's client; None without the
    connection superset-init makes."""
    import jwt
    import requests
    import trino
    from sqlalchemy.engine.url import make_url
    from superset import db
    from superset.models.core import Database
    from trino.auth import JWTAuthentication

    database = db.session.query(Database).filter_by(database_name=cfg.READS_DATABASE).one_or_none()
    if database is None:
        return None
    url = make_url(database.sqlalchemy_uri_decrypted)
    token = cfg._trino_token(None)
    user = jwt.decode(token, options={"verify_signature": False})["sub"]
    http = requests.Session()
    http.verify = os.environ.get("QD_TRINO_CA_FILE") or cfg.required("QD_DB_CA_FILE")
    if os.environ.get("QD_MACHINE_CERT_FILE"):
        http.cert = (os.environ["QD_MACHINE_CERT_FILE"], cfg.required("QD_MACHINE_KEY_FILE"))
    conn = trino.dbapi.connect(host=url.host, port=url.port or 443, user=user, http_scheme="https",
                               auth=JWTAuthentication(token), http_session=http,
                               catalog=(url.database or "").split("/")[0] or None, schema="quality_gold")
    try:
        cursor = conn.cursor()
        cursor.execute(sql)
        return cursor.fetchall()
    finally:
        conn.close()


def resolve_catalogs(cfg, db):
    """Each dataset's tables read from the catalog quality says
    (config/qd_catalogs.py); a pass that cannot ask quality changes
    nothing."""
    import qd_catalogs

    try:
        changed = qd_catalogs.resolve_all(cfg, db.session)
    except Exception as e:  # noqa: BLE001  asked again next pass
        print(f"catalogs not resolved ({type(e).__name__}): nothing changed", flush=True)
        db.session.rollback()
        return
    db.session.commit()
    if changed:
        print(f"catalogs resolved: {', '.join(sorted(changed))}", flush=True)


def one_pass():
    import qd_dataset_dashboards as own
    import superset_config as cfg
    from superset import db, security_manager as sm
    from superset.models.dashboard import Dashboard

    resolve_catalogs(cfg, db)
    generic = db.session.query(Dashboard).filter_by(uuid=uuid.UUID(own.GENERIC_UUID)).one_or_none()
    if generic is None:
        print("no generic dashboard yet: nothing changed", flush=True)
        tell(cfg, db, error="no_generic")
        return
    source_pass(cfg, db, sm, generic)
    try:
        rows = gold_rows(cfg, own.ROWS_SQL)
    except Exception as e:  # noqa: BLE001  a pass that cannot read gold changes nothing
        print(f"gold not read ({type(e).__name__}): nothing changed", flush=True)
        db.session.rollback()
        return
    if rows is None:
        return
    made, updated, deleted = own.reconcile(db.session, rows, generic, sm.find_role, sm.add_role)
    db.session.commit()
    if made or updated or deleted:
        print(f"own dashboards: made={made} updated={updated} deleted={deleted}", flush=True)


def source_pass(cfg, db, sm, generic):
    """Each source's quality dashboard as quality says (quality decision
    0116, config/qd_source_dashboards.py); a pass that cannot ask quality
    changes nothing."""
    import qd_source_dashboards as src

    try:
        document = src.fetch_document(cfg)
    except Exception as e:  # noqa: BLE001  asked again next pass
        print(f"source dashboards not read ({type(e).__name__}): nothing changed", flush=True)
        db.session.rollback()
        return
    if document is None:
        return
    try:
        made, updated, deleted = src.reconcile(db.session, document, generic, sm.find_role,
                                               sm.add_role)
        db.session.commit()
    except Exception as e:  # noqa: BLE001  told to quality, tried again next pass
        db.session.rollback()
        print(f"source dashboards not made ({type(e).__name__})", flush=True)
        tell(cfg, db, error=f"reconcile_failed:{type(e).__name__}")
        return
    if made or updated or deleted:
        print(f"source dashboards: made={made} updated={updated} deleted={deleted}", flush=True)
    tell(cfg, db)


def tell(cfg, db, error=None):
    """Quality is told which source dashboards Superset holds now, or why
    this pass did not make them; a quality that does not answer is told
    next pass."""
    import qd_source_dashboards as src

    try:
        src.report(cfg, src.shown(db.session), error)
    except Exception as e:  # noqa: BLE001  told again next pass
        print(f"source dashboards' state not told ({type(e).__name__})", flush=True)


def main():
    from superset.app import create_app

    once = "--once" in sys.argv[1:]
    with create_app().app_context():
        while True:
            one_pass()
            if once:
                return
            time.sleep(EVERY)


if __name__ == "__main__":
    main()
