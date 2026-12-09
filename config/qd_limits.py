"""Superset's rate limits for the bi-superset module (superset_config.py's
RATELIMIT_*; load test of 2026-12-09, finding 19).

Superset's default (flask-limiter, on with SUPERSET_ENV=production as the
image sets it) is 50 requests a second per client address over every
route: an office behind one address (a NAT) shares it, and from 25 people
at once their sign-ins and dashboards were answered 429. Here a signed-in
person is counted by their account; a request without a person (the
sign-in's own steps, a page before it) by the client's address, which
ProxyFix (superset_config.py) takes from the X-Forwarded-For the core's
Traefik writes (it drops a client's own on its public entry point), never
Traefik's. The sign-in's routes keep a limit of their own per client
address (QdSecurityManager.register_views). Each value may be set in the
module's .env, as flask-limiter writes limits.
"""

import os

from flask import request, session

RATE_LIMIT_PERSON = os.environ.get("QD_RATE_LIMIT_PERSON") or "100 per second"
RATE_LIMIT_CLIENT = os.environ.get("QD_RATE_LIMIT_CLIENT") or "200 per second"
RATE_LIMIT_SIGN_IN = os.environ.get("QD_RATE_LIMIT_SIGN_IN") or "50 per second"


def client_address():
    return request.remote_addr or "-"


def signed_in_account():
    """The session's user id when a person signed in (Flask-Login's), read
    from the server-side session: never from anything the client sends."""
    try:
        return session.get("_user_id")
    except Exception:  # noqa: BLE001  no session store: counted by address
        return None


def rate_limit_key():
    account = signed_in_account()
    return f"person:{account}" if account else f"client:{client_address()}"


def rate_limit():
    return RATE_LIMIT_PERSON if signed_in_account() else RATE_LIMIT_CLIENT
