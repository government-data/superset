"""The bi-superset module's Superset configuration (core decision 0089).

Sign-in with the core's OIDC provider, Superset roles from its `bi_roles`
claim, every query to Trino as the person (the connection mutator exchanges
the person's token for a Trino token), caches per person in Valkey, served
under SUPERSET_APP_ROOT (`/bi`). Secrets come from the files the
installation's agent writes (`/run/secrets/<name>`, quality-sdk decision
0009); the other settings from its `.env` (`QD_*`). Nothing here logs a
token or a secret.
"""

import hashlib
import logging
import os
import re
import secrets
import threading
import time
from urllib.parse import quote

import requests
from flask import current_app, g, has_request_context, jsonify, redirect, request, session, url_for
from flask_appbuilder import expose
from flask_appbuilder.const import FLAMSG_ERR_SEC_ACCESS_DENIED
from flask_appbuilder.security.manager import AUTH_OAUTH
from flask_appbuilder.security.views import AuthOAuthView
from superset.security import SupersetSecurityManager

from qd_limits import RATE_LIMIT_SIGN_IN, client_address, rate_limit, rate_limit_key

E = os.environ.get
SECRETS = E("QD_SECRETS_PATH", "/run/secrets")


def secret(name):
    with open(os.path.join(SECRETS, name)) as f:
        return f.read().strip()


def required(name):
    value = E(name)
    if not value:
        raise RuntimeError(f"{name} is not set")
    return value


# --- The application: its key, its metadata database, behind Traefik ----------
SECRET_KEY = secret("secret-key")
_DB = (f"postgresql+psycopg2://{quote(required('QD_DB_USER'))}:{quote(secret('database-password'), safe='')}"
       f"@{required('QD_DB_HOST')}:{E('QD_DB_PORT', '5432')}/{required('QD_DB_NAME')}")
# verify-full by the installation's CA; QD_DB_SSLMODE=disable only for a
# test installation whose PostgreSQL has no TLS (quality-sdk's harness).
if E("QD_DB_SSLMODE", "verify-full") == "disable":
    SQLALCHEMY_DATABASE_URI = _DB + "?sslmode=disable"
else:
    SQLALCHEMY_DATABASE_URI = _DB + f"?sslmode=verify-full&sslrootcert={quote(required('QD_DB_CA_FILE'))}"
# The web entry point's CA, when its certificate is not publicly trusted:
# the provider's discovery and token calls verify it.
_WEB_CA = "/run/qd/web-ca.crt"
if os.path.isfile(_WEB_CA) and os.path.getsize(_WEB_CA) > 0:
    os.environ["REQUESTS_CA_BUNDLE"] = _WEB_CA
ENABLE_PROXY_FIX = True
PROXY_FIX_CONFIG = {"x_for": 1, "x_proto": 1, "x_host": 1, "x_port": 1, "x_prefix": 0}
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
WTF_CSRF_ENABLED = True

# Superset's own Content-Security-Policy, kept under /bi (the route's
# middleware sets none) and framed by the application only (decision 0089,
# point 4.1 as ruled): no third-party origin, a nonce for scripts.
TALISMAN_ENABLED = True
TALISMAN_CONFIG = {
    "content_security_policy": {
        "base-uri": ["'self'"],
        "default-src": ["'self'"],
        "img-src": ["'self'", "blob:", "data:"],
        "worker-src": ["'self'", "blob:"],
        "connect-src": ["'self'"],
        "object-src": "'none'",
        "style-src": ["'self'", "'unsafe-inline'"],
        "font-src": ["'self'"],
        "script-src": ["'self'", "'strict-dynamic'"],
        "frame-ancestors": ["'self'"],
    },
    "content_security_policy_nonce_in": ["script-src"],
    "frame_options": "SAMEORIGIN",
    "force_https": False,
    "session_cookie_secure": True,
}

# --- Languages: the shell's two (core decision 0094) ----------------------------
# The shell sets the session's language with GET /lang/<locale>; the image
# compiles the Spanish catalogue (image/Dockerfile). English stays the
# default until the shell's first call.
LANGUAGES = {
    "en": {"flag": "us", "name": "English"},
    "es": {"flag": "es", "name": "Spanish"},
}

# --- Page assets under /bi -------------------------------------------------------
# Superset 6.1 prefixes an APP_ICON that starts with /static/ with the app
# root, and its menu prefixes it again (/bi/bi/static/..., a 404 on every
# page). Without the leading slash only the menu prefixes it. The logo stays
# hidden (image/head_custom_extra.html); its name keeps "superset-logo-horiz",
# which Superset reads to leave out its watermark.
APP_ICON = "static/assets/images/superset-logo-horiz.png"

# The first paint's spinner: with no theme spinner Superset reads its default
# SVG from the frontend's sources, absent from the image, and warns on every
# page. An SVG of its own, drawn inline (no script: the CSP allows it).
_SPINNER = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 50 50" width="48" height="48">'
    '<circle cx="25" cy="25" r="20" fill="none" stroke="#2893B3" stroke-width="4" '
    'stroke-linecap="round" stroke-dasharray="90 150">'
    '<animateTransform attributeName="transform" type="rotate" from="0 25 25" '
    'to="360 25 25" dur="1s" repeatCount="indefinite"/></circle></svg>'
)
from superset.config import THEME_DARK, THEME_DEFAULT  # noqa: E402  Superset's own, loading us

THEME_DEFAULT = {**THEME_DEFAULT, "token": {**THEME_DEFAULT["token"], "brandSpinnerSvg": _SPINNER}}
if THEME_DARK:
    THEME_DARK = {**THEME_DARK, "token": {**THEME_DARK["token"], "brandSpinnerSvg": _SPINNER}}

# --- Sign-in: the core's provider, the only one; roles from bi_roles -----------
ISSUER = required("QD_OIDC_ISSUER").rstrip("/")
AUTH_TYPE = AUTH_OAUTH
AUTH_USER_REGISTRATION = True
AUTH_USER_REGISTRATION_ROLE = None
AUTH_ROLES_SYNC_AT_LOGIN = True
# The owners' roles (core decision 0098) read the owners' dashboard only;
# Trino's row filter keeps each to the owners they may read. One Superset
# role each, the same permissions (superset_init.py, OWNER_ROLES): the
# page hides the filters a role has one value in (head_custom_extra.html).
AUTH_ROLES_MAPPING = {"viewer": ["QD Viewer"], "author": ["QD Author"], "admin": ["Admin"],
                      "owner": ["QD Owner"], "group_supervisor": ["QD Group Supervisor"],
                      "supervisor": ["QD Supervisor"]}
ROLE_CLAIM = "bi_roles"
OAUTH_PROVIDERS = [{
    "name": "qd", "icon": "fa-key", "token_key": "access_token",
    "remote_app": {
        "client_id": required("QD_OIDC_PEOPLE_CLIENT_ID"), "client_secret": secret("oidc-people-secret"),
        "server_metadata_url": ISSUER + "/.well-known/openid-configuration",
        "client_kwargs": {"scope": "openid email profile", "code_challenge_method": "S256"},
    },
}]


def _only_access_denied():
    """Whether every flashed message is Flask-AppBuilder's "Access is Denied",
    which `has_access` flashes for any page asked for without a session: not
    a sign-in error."""
    denied = {"Access is Denied", str(FLAMSG_ERR_SEC_ACCESS_DENIED)}
    return all(category == "danger" and str(message) in denied
               for category, message in session.get("_flashes") or [])


class QdAuthOAuthView(AuthOAuthView):
    """/login/ goes straight to the core's provider, under the application
    root, keeping `next`. Superset 6.1's own login page links its provider
    button to `/login/<provider>` without SUPERSET_APP_ROOT, which under /bi
    lands outside the module (tools/verify/app-root-login.sh). An anonymous
    page (a dashboard from the core's landing or a campaign e-mail) arrives
    with "Access is Denied" flashed: dropped, so it signs in too. With a
    sign-in error to show (any other flashed message), Flask-AppBuilder's
    page is rendered instead, whose button keeps the root: redirecting again
    would loop."""

    @expose("/login/")
    @expose("/login/<provider>")
    def login(self, provider=None):
        providers = self.appbuilder.sm.oauth_providers
        signed_in = g.user is not None and g.user.is_authenticated
        if provider is None and len(providers) == 1 and not signed_in and _only_access_denied():
            session.pop("_flashes", None)
            return redirect(url_for(".login", provider=providers[0]["name"], **request.args.to_dict()))
        return super().login(provider)

    # --- Renewal: Superset's session follows the core's ----------------------
    # The core gives a module a 15-minute access token and no refresh token:
    # an application asks again with prompt=none, answered without a screen
    # while the person's core session lives (the core's provider). The page
    # (head_custom_extra.html) calls /oauth-renew/ with fetch before the
    # token expires, when the person was active, and when a call of the page
    # is answered 401; fetch follows the redirects (all on the installation's
    # origin) and reads this view's JSON at the end. A renewal signs the
    # person in again as a sign-in does (roles from the claim, the datasets
    # Trino lets them read), so a person who lost access is refused here.

    @expose("/oauth-renew/")
    def renew(self):
        providers = self.appbuilder.sm.oauth_providers
        if len(providers) != 1:
            return jsonify(renewed=False, reason="no_provider"), 400
        state = secrets.token_urlsafe(24)
        session["qd_renew"] = state
        return self.appbuilder.sm.oauth_remotes[providers[0]["name"]].authorize_redirect(
            redirect_uri=url_for(".oauth_authorized", provider=providers[0]["name"], _external=True),
            state=state, prompt="none")

    @expose("/oauth-authorized/<provider>")
    def oauth_authorized(self, provider):
        expected = session.get("qd_renew")
        if expected and request.args.get("state") == expected:
            session.pop("qd_renew", None)
            return self._renewed(provider)
        return super().oauth_authorized(provider)

    def _renewed(self, provider):
        """The end of a renewal: the person signed in again, or Superset's
        session ended (the core's session gone, access refused, or the
        person no longer mapped to a role), answered as JSON."""
        from flask_login import login_user

        sm = self.appbuilder.sm
        reason, user = request.args.get("error"), None
        if not reason:
            try:
                resp = sm.oauth_remotes[provider].authorize_access_token()
                sm.set_oauth_session(provider, resp)
                user = sm.auth_user_oauth(sm.oauth_user_info(provider, resp))
            except Exception as e:  # noqa: BLE001
                logging.getLogger(__name__).warning("session renewal failed: %s", type(e).__name__)
                reason = "token"
            else:
                reason = None if user is not None else "no_access"
        if user is None:
            logging.getLogger(__name__).info("session renewal refused: %s", reason)
            _end_session()
            return jsonify(renewed=False, reason=reason)
        login_user(user)
        return jsonify(renewed=True, account=user.username, left=_token_left())


# The core's account ids, the username of every person's Superset user.
_ACCOUNT_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


class QdSecurityManager(SupersetSecurityManager):
    """The username is the account id; no role claim, no entry."""

    # Superset's login page would take /login/ first (QdAuthOAuthView).
    register_superset_auth_view = False
    authoauthview = QdAuthOAuthView

    def register_views(self):
        """The sign-in's routes (/login/, /oauth-authorized/, /oauth-renew/,
        every method) limited per client address: Flask-AppBuilder limits
        only their POST, which the provider's sign-in never makes."""
        super().register_views()
        if current_app.config.get("RATELIMIT_ENABLED"):
            self.limiter.limit(RATE_LIMIT_SIGN_IN, key_func=client_address)(self.auth_view.blueprint)

    def oauth_user_info(self, provider, response=None):
        claims = (response or {}).get("userinfo") or {}
        # The person's access token, for the Trino check of what they may
        # read (auth_user_oauth), before the session holds it.
        g.qd_login_subject = (response or {}).get("access_token")
        roles = claims.get(ROLE_CLAIM) or []
        # Flask-AppBuilder would register a person with no mapped role as a
        # user with no role: no username refuses the sign-in instead.
        if not roles:
            return {"username": None}
        return {"username": claims["sub"], "email": claims.get("email", ""),
                "first_name": claims.get("name", ""), "last_name": "", "role_keys": roles}

    def auth_user_oauth(self, userinfo):
        """One sign-in (or renewal) of a person at a time, across Superset's
        processes (a Valkey lock per account): two at once both wrote the
        person's roles and one failed on ab_user_role's unique key (a 500 on
        the sign-in's return). A sign-in that still meets a conflict is made
        again once on a clean transaction."""
        from sqlalchemy.exc import IntegrityError

        # The other sign-in may be waiting on Trino (the readable datasets):
        # past the wait this one goes on unlocked, the retry still covering it.
        lock = SESSION_REDIS.lock(f"qd:sign-in:{userinfo.get('username') or '-'}", timeout=120)
        held = lock.acquire(blocking_timeout=60)
        try:
            try:
                return self._auth_user_oauth(userinfo)
            except IntegrityError:
                self.session.rollback()
                return self._auth_user_oauth(userinfo)
        finally:
            if held:
                try:
                    lock.release()
                except Exception:  # noqa: BLE001 (expired: another took it)
                    pass

    def _auth_user_oauth(self, userinfo):
        self._release_stale_email(userinfo.get("username"), userinfo.get("email"))
        user = super().auth_user_oauth(userinfo)
        if user is not None:
            self._grant_readable_datasets(user)
            self._mark_delegate(user)
            # The owners' dashboard in the entity's words (quality decision
            # 0112); each dataset's own dashboard by its role (0111).
            import qd_dataset_dashboards
            import qd_owner_labels

            qd_owner_labels.check(_person_trino, SESSION_REDIS)
            qd_dataset_dashboards.on_sign_in(self, user, _person_trino)
        return user

    def _mark_delegate(self, user):
        """An owner someone delegated codes to (quality's delegations: they
        read those codes' rows) holds DELEGATE_ROLE, no permission of its
        own: head_custom_extra.html then shows them the owner filter, as
        they read several owners. Asked of Trino as the person at sign-in
        (the codes they read), kept READS_CACHE_SECONDS; when Trino cannot
        be asked, one code is assumed (the filter stays hidden)."""
        names = {r.name for r in user.roles}
        if "QD Owner" not in names:
            return
        role = self.find_role(DELEGATE_ROLE) or self.add_role(DELEGATE_ROLE)
        several = _cached_codes(user.username) > 1
        if several and role not in user.roles:
            user.roles.append(role)
        elif not several and role in user.roles:
            user.roles.remove(role)
        self.session.commit()

    def _grant_readable_datasets(self, user):
        """A viewer reads the datasets Trino lets them read, and only those:
        each dataset's query is validated as the person (EXPLAIN (TYPE
        VALIDATE)), and their role `QD Reads <account id>` gets
        `datasource_access` on those that pass (Trino goes on filtering rows
        and columns). Admins and authors keep every dataset; owners keep
        theirs. Kept READS_CACHE_SECONDS per person (each 15-minute module
        token is a sign-in). Trino not answering leaves the role empty."""
        names = {r.name for r in user.roles}
        if "Admin" in names or "QD Author" in names or "QD Viewer" not in names:
            return
        role_name = f"QD Reads {user.username}"
        role = self.find_role(role_name) or self.add_role(role_name)
        readable = _cached_readable(user.username)
        perms = [self.add_permission_view_menu("datasource_access", t.get_perm()) for t in readable]
        role.permissions = [p for p in perms if p is not None]
        if role not in user.roles:
            user.roles.append(role)
        self.session.commit()

    def _release_stale_email(self, account, email):
        """Frees an e-mail a new account needs from the Superset user of
        another account id. Superset's e-mails are unique and it never
        forgets a user, so an account re-created with a deleted account's
        e-mail would be refused. The row is never handed over: the e-mail it
        holds is a snapshot of its account's last sign-in, and that account
        may still be live with a changed address, so taking its row could
        merge two people. The core keeps e-mails unique among live accounts
        now, so the signing-in account's claim is the address's owner: the
        other row keeps its username, roles and objects and gets a reserved
        `<account id>@released.invalid`; its own account, if live, signs in
        to it as before. A user whose username is not an account id (a
        local administrator) is never touched."""
        if not account or not email or self.find_user(username=account) is not None:
            return
        stale = self.session.query(self.user_model).filter_by(email=email).one_or_none()
        if stale is None or stale.username == account or not _ACCOUNT_ID.fullmatch(stale.username or ""):
            return
        stale.email = f"{stale.username}@released.invalid"
        self.session.commit()


CUSTOM_SECURITY_MANAGER = QdSecurityManager

_LOCK = threading.Lock()
_BY_USER = {}  # account id -> the person's latest access token: this process's memory only


def _session_token():
    """The person's access token, where Flask-AppBuilder keeps it."""
    pair = session.get("oauth")
    return pair[0] if pair else None


def _token_exp(token):
    import jwt

    try:
        return jwt.decode(token, options={"verify_signature": False})["exp"]
    except Exception:  # noqa: BLE001
        return None


def _token_left():
    """Seconds the session's access token has left, or None without one."""
    token = _session_token()
    exp = _token_exp(token) if token else None
    return None if exp is None else max(0, int(exp - time.time()))


def _end_session():
    """Signs the person out of Superset. The language survives (the shell
    set it, core decision 0094, and does not set it again after a sign-in
    that follows an expiry) and so does the CSRF secret, which the page's
    calls carry: a silent renewal then goes on with the same page. A
    renewal under way (its state, Authlib's `_state_*`) is kept too: the
    token may expire between its start and its end."""
    from flask_login import logout_user

    kept = {k: session[k] for k in list(session.keys())
            if k in ("locale", "csrf_token", "qd_renew", "qd_person") or k.startswith("_state_")}
    logout_user()
    session.clear()
    session.update(kept)


_SIGN_IN_STEPS = ("/oauth-renew/", "/oauth-authorized/", "/login", "/logout", "/lang/")


def _before_request():
    """Ends Superset's session once the provider's token has expired (Flask
    refreshes the session on every request, so its lifetime alone does not;
    the page renews it before, head_custom_extra.html), and remembers a
    signed-in person's token by account id for SQL Lab, which runs in a
    request context of its own with no session.

    Only a page (a navigation), a sign-in step or the shell's /lang/ changes
    the session here. A call of a page (fetch, a beacon such as /superset/log/)
    of a browser that had a person signed in, made with the token expired or
    with no token, is answered 401 and the session left as it is: the page
    renews (head_custom_extra.html) and calls again. Otherwise such calls,
    sent while a renewal was under way, were sent to the sign-in themselves
    (a second sign-in at once) or wrote over the renewal's steps."""
    if request.path.startswith(_SIGN_IN_STEPS):
        return None
    call = request.headers.get("Sec-Fetch-Mode", "navigate") != "navigate"
    token = _session_token()
    if token is None:
        if call and session.get("qd_person") and not request.headers.get("X-GuestToken"):
            return jsonify(message="Not signed in"), 401
        return None
    exp = _token_exp(token)
    if exp is not None and exp <= time.time():
        if call:
            return jsonify(message="The session's token has expired"), 401
        _end_session()
        return None
    from flask_login import current_user

    if getattr(current_user, "is_authenticated", False) and not getattr(current_user, "is_guest_user", False):
        if not session.get("qd_person"):
            session["qd_person"] = True
        with _LOCK:
            _BY_USER[current_user.username] = token
    return None


def _root_once():
    """An address with the application root twice (/bi/bi/sqllab) goes to
    the root's once (/bi/sqllab), query kept. Superset 6.1.0's router puts
    the root before paths some of its own buttons already carry it in (the
    "Query" button of Saved queries, the home page's "SQL query", a saved
    query's link); the shell's address mirrored that, so a reload or a
    bookmark asked for a page Superset does not have and got its 404, a page
    without head_custom_extra.html (which mends the address in the browser,
    without a load). No page of Superset lives under /bi/bi/."""
    root = request.script_root
    if not root or not (request.path == root or request.path.startswith(root + "/")):
        return None
    query = request.query_string.decode("latin-1")
    return redirect(root + request.path[len(root):] + ("?" + query if query else ""), 308)


def FLASK_APP_MUTATOR(app):  # noqa: N802
    app.before_request(_root_once)
    app.before_request(_before_request)
    # The page's renewal (head_custom_extra.html) starts from the time left.
    app.context_processor(lambda: {"qd_token_left": _token_left})


# --- Caches: Valkey, per person; no async queries, no Celery -------------------
_VALKEY = f"redis://:{quote(secret('valkey-password'), safe='')}@{E('QD_VALKEY_HOST', 'valkey')}:6379"
DATA_CACHE_SECONDS = 60  # decision 0089 point 3.6 as ruled: a withdrawn permission within a minute
CACHE_CONFIG = {"CACHE_TYPE": "RedisCache", "CACHE_DEFAULT_TIMEOUT": 300, "CACHE_KEY_PREFIX": "superset_",
                "CACHE_REDIS_URL": _VALKEY + "/0"}
DATA_CACHE_CONFIG = {"CACHE_TYPE": "RedisCache", "CACHE_DEFAULT_TIMEOUT": DATA_CACHE_SECONDS,
                     "CACHE_KEY_PREFIX": "data_", "CACHE_REDIS_URL": _VALKEY + "/1"}
FILTER_STATE_CACHE_CONFIG = dict(CACHE_CONFIG, CACHE_KEY_PREFIX="filter_")
EXPLORE_FORM_DATA_CACHE_CONFIG = dict(CACHE_CONFIG, CACHE_KEY_PREFIX="explore_")
RATELIMIT_STORAGE_URI = _VALKEY + "/2"

# --- Rate limits: per person, the sign-in per client address (qd_limits) --------
RATELIMIT_KEY_FUNC = rate_limit_key
RATELIMIT_APPLICATION = rate_limit

# Sessions server-side in Valkey (decision 0089, point 5 as ruled): the
# cookie holds a session id; the person's access token never travels in it.
SESSION_SERVER_SIDE = True
SESSION_TYPE = "redis"
# Stored only when a request changes it. Flask's default writes the whole
# session back at the end of every request, so a call that read it before
# a sign-in step (the provider's state, a renewed token) and ended after
# put the old one back: a dashboard's calls in flight undid a sign-in
# ("mismatching_state", "The request to sign in was denied").
SESSION_REFRESH_EACH_REQUEST = False


def _session_store():
    from redis import Redis

    return Redis.from_url(_VALKEY + "/3")


SESSION_REDIS = _session_store()

FEATURE_FLAGS = {
    "EMBEDDED_SUPERSET": True,
    "CACHE_QUERY_BY_USER": True,
    "GLOBAL_ASYNC_QUERIES": False,
    "ALERT_REPORTS": False,
    # The owners' "Datos del cliente" reads its filters in its dataset's
    # SQL (tools/dashboards/owner_records.py): Jinja, rendered as the
    # person, whose query Trino still filters.
    "ENABLE_TEMPLATE_PROCESSING": True,
    # A dataset's own dashboard: its role only (qd_dataset_dashboards.py).
    "DASHBOARD_RBAC": True,
}

# The shipped dashboards' colour ramps (tools/dashboards): a value where
# higher is better runs red to green; completeness, a share missing, runs
# the other way, green at 0 % (core decision 0095, point 3.5).
_RAMP = ["#d73027", "#fc8d59", "#fee08b", "#d9ef8b", "#91cf60", "#1a9850"]
EXTRA_SEQUENTIAL_COLOR_SCHEMES = [
    {"id": "qd_red_green", "label": "Quality: higher is better", "isDiverging": False, "colors": _RAMP},
    {"id": "qd_green_red", "label": "Quality: lower is better", "isDiverging": False,
     "colors": _RAMP[::-1]},
]

# One colour for bars whose series carry only their tooltip's text (the
# rules' conformity in tools/dashboards/quality.py): every bar the same blue.
EXTRA_CATEGORICAL_COLOR_SCHEMES = [
    {"id": "qd_one_blue", "label": "Quality: one blue", "colors": ["#257de0"]},
]

# --- Embedded: the core signs guest tokens (ES256); Superset holds its public key
if E("QD_GUEST_PUBLIC_KEY_FILE"):
    with open(E("QD_GUEST_PUBLIC_KEY_FILE")) as _f:
        GUEST_TOKEN_JWT_SECRET = _f.read()
    GUEST_TOKEN_JWT_ALGO = "ES256"
    GUEST_TOKEN_JWT_AUDIENCE = required("QD_OIDC_PEOPLE_CLIENT_ID")
    GUEST_ROLE_NAME = "QD Guest"  # no datasource permission: a guest reads through its dashboard only

# --- The connection mutator: each statement with the person's own Trino token ---
_TRINO = {}  # sha256(subject token) -> (Trino token, exp): this process's memory only
_AUDIENCE = E("QD_TRINO_AUDIENCE") or "trino"  # the provider's token-audience
_TOKEN_URL = []


def _token_url():
    if not _TOKEN_URL:
        meta = requests.get(ISSUER + "/.well-known/openid-configuration", timeout=10)
        meta.raise_for_status()
        _TOKEN_URL.append(meta.json()["token_endpoint"])
    return _TOKEN_URL[0]


def _issue(data):
    auth = (required("QD_OIDC_MACHINE_CLIENT_ID"), secret("oidc-machine-secret"))
    r = requests.post(_token_url(), data=data, auth=auth, timeout=10)
    r.raise_for_status()
    body = r.json()
    return body["access_token"], time.time() + body["expires_in"]


def _trino_token(subject):
    key = hashlib.sha256((subject or "client").encode()).hexdigest()
    with _LOCK:
        hit = _TRINO.get(key)
    if hit and hit[1] - 30 > time.time():
        return hit[0]
    if subject:
        tok = _issue({"grant_type": "urn:ietf:params:oauth:grant-type:token-exchange", "audience": _AUDIENCE,
                      "subject_token": subject,
                      "subject_token_type": "urn:ietf:params:oauth:token-type:access_token"})
    else:
        tok = _issue({"grant_type": "client_credentials", "audience": _AUDIENCE})
    with _LOCK:
        _TRINO[key] = tok
    return tok[0]


def _readable_datasets():
    """The datasets of the Trino connection that the person signing in may
    read, as Trino decides it for their token (g.qd_login_subject): every
    table the datasets read is validated as them (`SELECT *`, so a table
    with a column they may not read counts as refused), all in one
    statement first and in smaller groups only when Trino refuses it
    (qd_reads), and a dataset is theirs when Trino lets them read all of
    its tables.

    Only Trino's answer about the table counts: a refusal or no such table
    (a user error) is a no; a busy or failing Trino (queue full, time out,
    the rules endpoint down, a dropped connection) is asked again, and a
    table still unanswered is left out of this sign-in only: the second
    value is False then, and the caller does not remember the result."""
    import jwt
    import qd_reads
    import trino
    from sqlalchemy.engine.url import make_url
    from superset import db
    from superset.connectors.sqla.models import SqlaTable
    from superset.models.core import Database
    from trino.auth import JWTAuthentication
    from trino.exceptions import TrinoUserError

    database = db.session.query(Database).filter_by(database_name=READS_DATABASE).one_or_none()
    if database is None:
        return [], False
    tables = db.session.query(SqlaTable).filter_by(database_id=database.id).all()
    url = make_url(database.sqlalchemy_uri_decrypted)
    token = _trino_token(g.qd_login_subject)
    user = jwt.decode(token, options={"verify_signature": False})["sub"]

    def connect():
        http = requests.Session()
        http.verify = E("QD_TRINO_CA_FILE") or required("QD_DB_CA_FILE")
        if E("QD_MACHINE_CERT_FILE"):
            http.cert = (E("QD_MACHINE_CERT_FILE"), required("QD_MACHINE_KEY_FILE"))
        return trino.dbapi.connect(host=url.host, port=url.port or 443, user=user, http_scheme="https",
                                   auth=JWTAuthentication(token), http_session=http,
                                   catalog=(url.database or "").split("/")[0] or None)

    def read_tables(table):
        """The tables a dataset reads, as (schema, table); None when its
        query does not parse (then it is not granted)."""
        import sqlglot
        from sqlglot import exp

        if not (table.sql or "").strip():
            return {(table.schema, table.table_name)}
        # A dataset's Jinja tags out: what is left reads the same tables.
        sql = re.sub(r"\{%.*?%\}|\{\{.*?\}\}|\{#.*?#\}", " ", table.sql, flags=re.S)
        try:
            tree = sqlglot.parse_one(sql, read="trino")
        except Exception:  # noqa: BLE001
            return None
        ctes = {c.alias_or_name for c in tree.find_all(exp.CTE)}
        return {(t.db or table.schema, t.name) for t in tree.find_all(exp.Table)
                if not (not t.db and t.name in ctes)}

    started = time.time()
    reads = {t.id: read_tables(t) for t in tables}
    distinct = sorted({pair for r in reads.values() if r for pair in r}, key=str)
    ask = qd_reads.asker(connect, TrinoUserError)
    allowed, unknown, statements = set(), distinct, 0
    for attempt, pause in enumerate(READS_RETRY_PAUSES + (None,)):
        answers, asked = qd_reads.readable(unknown, ask)
        statements += asked
        allowed |= {pair for pair, ok in answers.items() if ok}
        unknown = [pair for pair, ok in answers.items() if ok is None]
        if not unknown or pause is None:
            break
        time.sleep(pause)
    log = logging.getLogger(__name__)
    log.info("readable datasets: %d of %d tables in %.1fs, %d statements", len(allowed), len(distinct),
             time.time() - started, statements)
    if unknown:
        log.warning("readable datasets: %d of %d tables unanswered by Trino after %d tries, left out of this "
                    "sign-in and not remembered", len(unknown), len(distinct), attempt + 1)
    return [t for t in tables if reads[t.id] and reads[t.id] <= allowed], not unknown


def _person_trino():
    """A DB-API connection to Trino as the person signing in (their token),
    on gold; None without the connection superset-init makes."""
    import jwt
    import trino
    from sqlalchemy.engine.url import make_url
    from superset import db
    from superset.models.core import Database
    from trino.auth import JWTAuthentication

    database = db.session.query(Database).filter_by(database_name=READS_DATABASE).one_or_none()
    if database is None:
        return None
    url = make_url(database.sqlalchemy_uri_decrypted)
    token = _trino_token(g.qd_login_subject)
    user = jwt.decode(token, options={"verify_signature": False})["sub"]
    http = requests.Session()
    http.verify = E("QD_TRINO_CA_FILE") or required("QD_DB_CA_FILE")
    if E("QD_MACHINE_CERT_FILE"):
        http.cert = (E("QD_MACHINE_CERT_FILE"), required("QD_MACHINE_KEY_FILE"))
    conn = trino.dbapi.connect(host=url.host, port=url.port or 443, user=user, http_scheme="https",
                               auth=JWTAuthentication(token), http_session=http,
                               catalog=(url.database or "").split("/")[0] or None, schema="quality_gold")
    return conn


def _owner_codes():
    """How many owner codes the person signing in reads, as Trino's row
    filter on gold's owners' rows decides it for their token."""
    conn = _person_trino()
    if conn is None:
        return 0
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT count(DISTINCT owner) FROM v_owner_group")
        return int(cursor.fetchall()[0][0] or 0)
    finally:
        conn.close()


def _cached_codes(account):
    """_owner_codes, remembered per account for READS_CACHE_SECONDS in
    Valkey; 0 when Trino cannot be asked."""
    key = f"qd_codes:{account}"
    try:
        hit = SESSION_REDIS.get(key)
    except Exception:  # noqa: BLE001
        hit = None
    if hit is not None:
        return int(hit)
    try:
        n = _owner_codes()
    except Exception as e:  # noqa: BLE001
        logging.getLogger(__name__).warning("owner codes not checked: %s", e)
        return 0
    try:
        SESSION_REDIS.setex(key, READS_CACHE_SECONDS, str(n))
    except Exception:  # noqa: BLE001
        pass
    return n


# An owner who reads several owners' codes (delegated to them): the
# dashboard shows them the owner filter (head_custom_extra.html).
DELEGATE_ROLE = "QD Owner Delegate"

# The Trino connection superset-init makes (init/superset_init.py's DATABASE).
READS_DATABASE = "Quality results"
READS_CACHE_SECONDS = 600
# The pauses before asking Trino again about tables it did not answer.
READS_RETRY_PAUSES = (1.0, 3.0)


def _cached_readable(account):
    """_readable_datasets, remembered per account for READS_CACHE_SECONDS in
    Valkey (dataset ids only)."""
    import json

    from superset import db
    from superset.connectors.sqla.models import SqlaTable

    key = f"qd_reads:{account}"
    try:
        hit = SESSION_REDIS.get(key)
    except Exception:  # noqa: BLE001
        hit = None
    if hit is not None:
        ids = json.loads(hit)
        return db.session.query(SqlaTable).filter(SqlaTable.id.in_(ids)).all() if ids else []
    try:
        readable, complete = _readable_datasets()
    except Exception as e:  # noqa: BLE001
        logging.getLogger(__name__).warning("readable datasets not checked: %s", e)
        return []
    if not complete:
        return readable
    try:
        SESSION_REDIS.setex(key, READS_CACHE_SECONDS, json.dumps([t.id for t in readable]))
    except Exception:  # noqa: BLE001
        pass
    return readable


def _subject():
    """The subject token of this connection: the guest token, the session's,
    or the person's remembered by account id; None for no person."""
    if not has_request_context():
        return None
    login = getattr(g, "qd_login_subject", None)
    if login:
        return login
    user = getattr(g, "user", None)
    if getattr(user, "is_guest_user", False):
        return request.headers.get("X-GuestToken") or request.form.get("guest_token")
    token = _session_token()
    if token:
        return token
    with _LOCK:
        return _BY_USER.get(getattr(user, "username", None))


def DB_CONNECTION_MUTATOR(uri, params, username, security_manager, source):  # noqa: N802
    import jwt
    from trino.auth import JWTAuthentication

    token = _trino_token(_subject())
    trino_user = jwt.decode(token, options={"verify_signature": False})["sub"]
    http = requests.Session()
    http.verify = E("QD_TRINO_CA_FILE") or required("QD_DB_CA_FILE")
    if E("QD_MACHINE_CERT_FILE"):
        http.cert = (E("QD_MACHINE_CERT_FILE"), required("QD_MACHINE_KEY_FILE"))
    args = params.setdefault("connect_args", {})
    args.update({"http_scheme": "https", "auth": JWTAuthentication(token), "http_session": http})
    return uri.set(username=trino_user, password=None), params
