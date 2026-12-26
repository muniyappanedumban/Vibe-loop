import logging
"""Process configuration — everything comes from the environment (see backend/.env.example).

ENV=dev (default): convenient fallbacks (random per-process secrets, local Postgres, demo OTP codes, CORS *).
ENV=prod: the process refuses to start unless every secret is set explicitly and dev conveniences are off."""
import os, secrets

ENV = os.environ.get("ENV", "dev").strip().lower()
if ENV not in ("dev", "prod"): raise RuntimeError(f"ENV must be dev or prod (got {ENV!r})")
IS_PROD = ENV == "prod"

def api_docs_settings(is_prod: bool, override: str | None = None) -> dict:
    """FastAPI docs/schema URLs. DP-04 (decided 27 Nov 2026, owner may override): off in prod (/docs, /redoc,
    /openapi.json return 404) so the full API surface isn't published; on in dev/staging for testers and validate_api.py.
    Owner override: API_DOCS_IN_PROD=1 turns them back on in prod."""
    if is_prod and (override if override is not None else os.environ.get("API_DOCS_IN_PROD", "")) != "1":
        return {"docs_url": None, "redoc_url": None, "openapi_url": None}
    return {}

PROD_REQUIRED = ("DATABASE_URL", "JWT_SECRET", "APPROVAL_SECRET", "OTP_SECRET", "MASTER_KEY", "CORS_ORIGINS", "AI_HASH_KEY", "PII_INDEX_KEY", "MEDIA_LINK_KEY", "HMAC_ROOT_KEY")
MIN_SECRET_LEN = 32

def production_problems(env) -> list[str]:
    """Everything that makes `env` unsafe to run with ENV=prod. Empty list = OK. Pure function (unit tested)."""
    out = [f"{k} must be set" for k in PROD_REQUIRED if not (env.get(k) or "").strip()]
    for k in ("JWT_SECRET", "APPROVAL_SECRET", "OTP_SECRET"):
        v = env.get(k) or ""
        if v and len(v) < MIN_SECRET_LEN: out.append(f"{k} must be at least {MIN_SECRET_LEN} characters")
    if len({env.get(k) for k in ("JWT_SECRET", "APPROVAL_SECRET", "OTP_SECRET") if env.get(k)}) < len([k for k in ("JWT_SECRET", "APPROVAL_SECRET", "OTP_SECRET") if env.get(k)]):
        out.append("JWT_SECRET, APPROVAL_SECRET and OTP_SECRET must all be different")
    ai = env.get("AI_HASH_KEY") or ""   # R104 sweep: the AI hashes (search queries/clicks, Saathi learning) have a key of their own, set once, never rotated
    if ai and len(ai) < MIN_SECRET_LEN: out.append(f"AI_HASH_KEY must be at least {MIN_SECRET_LEN} characters")
    if ai and ai in {env.get(k) for k in ("JWT_SECRET", "APPROVAL_SECRET", "OTP_SECRET", "MASTER_KEY") if env.get(k)}:
        out.append("AI_HASH_KEY must differ from JWT_SECRET, APPROVAL_SECRET, OTP_SECRET and MASTER_KEY")
    pii = env.get("PII_INDEX_KEY") or ""   # R113: the blind index of email/phone (pii.py) has a key of its own, set once, never rotated, never printed
    if pii and len(pii) < MIN_SECRET_LEN: out.append(f"PII_INDEX_KEY must be at least {MIN_SECRET_LEN} characters")
    if pii and pii in {env.get(k) for k in ("JWT_SECRET", "APPROVAL_SECRET", "OTP_SECRET", "MASTER_KEY", "AI_HASH_KEY", "HMAC_ROOT_KEY", "MEDIA_LINK_KEY") if env.get(k)}:
        out.append("PII_INDEX_KEY must differ from every other key (JWT_SECRET, APPROVAL_SECRET, OTP_SECRET, MASTER_KEY, AI_HASH_KEY, HMAC_ROOT_KEY, MEDIA_LINK_KEY)")
    ml = env.get("MEDIA_LINK_KEY") or ""   # R23 LOW-1 (vibeloop5): media links (chat files, group member links, Zaps, scanner, viewer and download links) have a key of their own
    if ml and len(ml) < MIN_SECRET_LEN: out.append(f"MEDIA_LINK_KEY must be at least {MIN_SECRET_LEN} characters")
    if ml and ml in {env.get(k) for k in ("JWT_SECRET", "APPROVAL_SECRET", "OTP_SECRET", "MASTER_KEY", "AI_HASH_KEY") if env.get(k)}:
        out.append("MEDIA_LINK_KEY must differ from JWT_SECRET, APPROVAL_SECRET, OTP_SECRET, MASTER_KEY and AI_HASH_KEY")
    hp = env.get("HMAC_ROOT_KEY_PREVIOUS") or ""
    if hp and (len(hp) < MIN_SECRET_LEN or hp == env.get("HMAC_ROOT_KEY")): out.append(f"HMAC_ROOT_KEY_PREVIOUS must be at least {MIN_SECRET_LEN} characters and differ from HMAC_ROOT_KEY")
    hr = env.get("HMAC_ROOT_KEY") or ""   # vibeloop1 4 Dec: the root of the server's own MACs (app/hmac_keys.py); JWT_SECRET signs sign-ins only
    if hr and len(hr) < MIN_SECRET_LEN: out.append(f"HMAC_ROOT_KEY must be at least {MIN_SECRET_LEN} characters")
    if hr and hr in {env.get(k) for k in ("JWT_SECRET", "APPROVAL_SECRET", "OTP_SECRET", "MASTER_KEY", "AI_HASH_KEY", "MEDIA_LINK_KEY") if env.get(k)}:
        out.append("HMAC_ROOT_KEY must differ from JWT_SECRET, APPROVAL_SECRET, OTP_SECRET, MASTER_KEY, AI_HASH_KEY and MEDIA_LINK_KEY")
    lu = env.get("HMAC_LEGACY_UNTIL") or ""   # the rollover window of app/hmac_keys.py: short, never open-ended (vibeloop5 LOW-1)
    if lu:
        import time as _t
        try: ok = 0 <= float(lu) <= _t.time() + 31 * 86400
        except ValueError: ok = False
        if not ok: out.append("HMAC_LEGACY_UNTIL must be unix seconds at most 31 days from now (the old keys' rollover window)")
        elif float(lu) < _t.time(): logging.getLogger("vibeloop").warning("HMAC_LEGACY_UNTIL is in the past: old keys are no longer accepted (the variable can be removed)")   # a stale value never stops a start
    if env.get("DEMO_OTP", "") != "0": out.append("DEMO_OTP must be 0 (demo codes would be returned in API responses)")
    if env.get("SANDBOX_MONEY", "") == "1": out.append("SANDBOX_MONEY must be 0 (the built-in payment sandbox would accept fake payments)")
    origins = [o.strip() for o in (env.get("CORS_ORIGINS") or "").split(",") if o.strip()]
    if "*" in origins: out.append('CORS_ORIGINS must list explicit origins, not "*"')
    return out

if IS_PROD and (_p := production_problems(os.environ)):
    raise RuntimeError("Refusing to start with ENV=prod:\n  - " + "\n  - ".join(_p))

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg://localhost/vibeloop")
# Secrets come only from the environment. In dev a random secret is generated if unset, so tokens reset on restart.
def _dev_secret(name: str) -> str:
    """Dev only (prod refuses to start without these env vars): keep one random secret per name in backend/.dev_secrets.json
    (gitignored) so restarting the API doesn't sign every device out."""
    import json
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".dev_secrets.json")
    try:
        with open(path) as f: data = json.load(f)
    except (OSError, ValueError): data = {}
    if not data.get(name):
        data[name] = secrets.token_urlsafe(48)
        try:
            with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: json.dump(data, f)
        except OSError: pass
    return data[name]

JWT_SECRET = os.environ.get("JWT_SECRET") or _dev_secret("JWT_SECRET")
APPROVAL_SECRET = os.environ.get("APPROVAL_SECRET") or _dev_secret("APPROVAL_SECRET")
AI_HASH_KEY = os.environ.get("AI_HASH_KEY") or _dev_secret("AI_HASH_KEY")   # prod: required and its own; dev/test: one kept per checkout
PII_INDEX_KEY = os.environ.get("PII_INDEX_KEY") or _dev_secret("PII_INDEX_KEY")   # R113 email/phone blind index: prod required and its own; dev/test: one per checkout
MEDIA_LINK_KEY = os.environ.get("MEDIA_LINK_KEY") or _dev_secret("MEDIA_LINK_KEY")   # prod: required and its own (a sign-in key rotation leaves media links alone; a JWT leak mints none)
HMAC_ROOT_KEY = os.environ.get("HMAC_ROOT_KEY") or _dev_secret("HMAC_ROOT_KEY")   # prod: required and its own (app/hmac_keys.py)
HMAC_ROOT_KEY_PREVIOUS = os.environ.get("HMAC_ROOT_KEY_PREVIOUS") or ""   # R162: during a rotation, what was keyed with the old root still matches (hmac_keys.macs)
OTP_SECRET = (os.environ.get("OTP_SECRET") or _dev_secret("OTP_SECRET")).encode()
DEMO_OTP = os.environ.get("DEMO_OTP", "0" if IS_PROD else "1") == "1"
# Staging/dev money sandbox: with no provider keys configured, payments, refunds and payouts run through a built-in
# simulator (every order is test mode). Prod refuses to start with it on. PUBLIC_API_URL builds absolute sandbox links.
SANDBOX_MONEY = os.environ.get("SANDBOX_MONEY", "0" if IS_PROD else "1") == "1"
PUBLIC_API_URL = os.environ.get("PUBLIC_API_URL", "").rstrip("/")
# Access tokens: 12 h by default, never more than 24 h. Clock-skew leeway for exp/iat checks.
ACCESS_TTL_MIN = max(5, min(int(os.environ.get("ACCESS_TTL_MIN", "720")), 1440))
JWT_LEEWAY_SEC = int(os.environ.get("JWT_LEEWAY_SEC", "30"))
APPROVAL_TTL_SEC = 300
PLATFORM_FEE = float(os.environ.get("PLATFORM_FEE", "0"))
CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "*").split(",") if o.strip()]

# Database pool (per API process). Total connections ≈ replicas × workers × (POOL_SIZE + MAX_OVERFLOW) — keep below Postgres max_connections / PgBouncer.
POOL_SIZE = int(os.environ.get("POOL_SIZE", "10"))
MAX_OVERFLOW = int(os.environ.get("MAX_OVERFLOW", "20"))
POOL_RECYCLE = int(os.environ.get("POOL_RECYCLE", "1800"))
POOL_TIMEOUT = int(os.environ.get("POOL_TIMEOUT", "5"))   # LOAD-1: wait at most 5 s for a DB connection, then shed with 503 (was 30 s → 504 pile-ups)
STATEMENT_TIMEOUT_MS = int(os.environ.get("STATEMENT_TIMEOUT_MS", "15000"))

# Shared rate-limit store. Unset → in-memory (single process only).
REDIS_URL = os.environ.get("REDIS_URL", "").strip() or None
# Set to 1 only when the API sits behind a proxy/load balancer you control that sets X-Forwarded-For.
TRUST_PROXY = os.environ.get("TRUST_PROXY", "0") == "1"
TRUST_PROXY_HOPS = max(1, int(os.environ.get("TRUST_PROXY_HOPS") or 1))      # how many proxies of ours stand before the API: 1 = Caddy (or nginx) alone, 2 = a cloud load balancer before it
# Signed links for private chat attachments (opened outside the app, without the bearer header).
MEDIA_LINK_TTL_SEC = int(os.environ.get("MEDIA_LINK_TTL_SEC", "900"))      # chat files: a link lives at most this long (one window, no grace); 15 min
STORE_LINK_TTL_SEC = int(os.environ.get("STORE_LINK_TTL_SEC", "300"))      # a paid file's link: 5 min

# Optional read replica (streaming replica / PgBouncer pool pointing at it). Unset → reads use the primary.
# Only endpoints that explicitly depend on get_read_db use it; replicas lag, so never read-your-own-writes paths.
DATABASE_READ_URL = os.environ.get("DATABASE_READ_URL", "").strip() or None
# Set to 1 when DATABASE_URL points at PgBouncer in *transaction* pooling mode (disables psycopg server-side prepared statements).
PGBOUNCER = os.environ.get("PGBOUNCER", "0") == "1"
# Seconds the resolved app-config (and its layer inputs) is cached (Redis when REDIS_URL is set, else per process). 0 disables.
CONFIG_CACHE_TTL_SEC = float(os.environ.get("CONFIG_CACHE_TTL_SEC", "5"))
# Wall-clock cap for one HTTP request (uploads, media and WebSockets excluded). 0 disables. Returns 504 if no response started yet.
REQUEST_TIMEOUT_SEC = float(os.environ.get("REQUEST_TIMEOUT_SEC", "30"))
