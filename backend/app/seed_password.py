"""Passwords for seeded (demo) accounts. None is written in this repository, printed or logged. Imports nothing from the app at the top: security.py and
scripts/check_old_secrets.py read RETIRED from here.

SEED_PASSWORD set   → every seeded account uses it (tests and local work; CI makes a new one per run). No fallback value.
SEED_PASSWORD unset → each account gets its own random password that nobody sees; set one with `python -m app.set_password @handle`.
Demo accounts are only added to a database that is clearly on this machine (app/db_address.py), whatever ENV says: staging runs with ENV=dev."""
import hashlib, os, re, secrets

MIN_LEN = 14
# SHA-256 of passwords that stood in the repository → their length. The values themselves must not come back (scripts/check_old_secrets.py).
RETIRED = {"5ba7b91dcb16111cbe33a108fc900ea8fcebb8ba94a85267a8fcccd764588a67": 12}

def problem(pw: str) -> str | None:
    if not pw or not pw.strip(): return "a password is required"
    if hashlib.sha256(pw.encode()).hexdigest() in RETIRED: return "this password was published and can't be used again"
    if len(pw) < MIN_LEN: return f"use at least {MIN_LEN} characters"
    if len(set(pw)) < 6: return "use more different characters"
    return None

def generate() -> str: return "Aa1" + secrets.token_urlsafe(24)
def from_env() -> str: return os.environ.get("SEED_PASSWORD", "")

def refusal(env, engine_url, reset: bool) -> str | None:
    """Why this database may not be seeded (or emptied, with reset). None: it is clearly a local one. The reason holds no part of the address."""
    from . import db_address as A
    if engine_url is not None and engine_url.get_backend_name() == "sqlite": return None      # a file or memory, always here
    if (env.get("ENV") or "dev").strip().lower() not in ("dev", "test", "local") or (env.get("PUBLIC_API_URL") or "").strip().lower().startswith("https://"): why = "this looks like a server"
    elif engine_url is None: why = "the open connection can't be checked"
    else:
        raw = env.get("DATABASE_URL"); u, why = A.local(raw, env)
        if not why: why = A.same(raw, env, engine_url)
        if not why and u.port == 5432:      # this machine's own Postgres can hold other projects
            if not re.search(r"(?:^|[_-])(?:test|e2e|dev)", u.database.lower()): why = "port 5432 is this machine's own Postgres and the name isn't a test, e2e or dev database"
            elif reset and env.get("VIBELOOP_TEST_DB_OK") != "1" and env.get("VIBELOOP_RESET_OK") != u.database: why = "port 5432 is this machine's own Postgres: set VIBELOOP_RESET_OK to the exact database name"
    if why and (env.get("ENV") or "").strip().lower() == "prod": return "production never gets made-up people"      # R151: also not with SEED_DEMO_ON_SERVER
    if not why or (not reset and env.get("SEED_DEMO_ON_SERVER") == "yes"): return None
    return why
