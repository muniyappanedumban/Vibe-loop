"""Passwords for seeded accounts. None is written in this repository, printed or logged.

SEED_PASSWORD set  → every seeded account uses it (tests and local work only; must pass problem()).
SEED_PASSWORD unset → each account gets its own random password that nobody sees; set one with `python -m app.set_password`.
On a server (ENV=prod, or PUBLIC_API_URL is https) seeding never drops tables, and prod must set SEED_PASSWORD.
Seeding never touches an account that already exists."""
import hashlib, os, secrets

MIN_LEN = 14
# SHA-256 of passwords that were ever committed. The values themselves must not come back (scripts/check_old_secrets.py).
RETIRED = {"5ba7b91dcb16111cbe33a108fc900ea8fcebb8ba94a85267a8fcccd764588a67": 12}

def retired(pw: str) -> bool: return hashlib.sha256(pw.encode()).hexdigest() in RETIRED

def problem(pw: str) -> str | None:
    if not pw or not pw.strip(): return "a password is required"
    if retired(pw): return "this password was published and can't be used again"
    if len(pw) < MIN_LEN: return f"use at least {MIN_LEN} characters"
    if len(set(pw)) < 6: return "use more different characters"
    return None

def generate() -> str: return secrets.token_urlsafe(24)
def from_env() -> str: return os.environ.get("SEED_PASSWORD", "")

def is_server(env=None) -> bool:
    env = os.environ if env is None else env
    return (env.get("ENV") or "dev").strip().lower() not in ("dev", "test", "local") or (env.get("PUBLIC_API_URL") or "").startswith("https://")

def reset_problem(env, engine_url) -> str | None:
    """Why every table may NOT be dropped. Port 5432 is this computer's own Postgres, which can hold other projects: it needs the exact database
    name in VIBELOOP_RESET_OK, and only for a name with a word starting test, e2e or dev."""
    from . import db_address as A
    raw = env.get("DATABASE_URL"); u, why = A.local(raw, env)
    if why: return why
    if why := A.same(raw, env, engine_url): return why
    if u.port == 5432:
        import re
        if not re.search(r"(?:^|[_-])(?:test|e2e|dev)", u.database.lower()): return "port 5432 is this computer's own Postgres and that name isn't a test, e2e or dev database"
        if env.get("VIBELOOP_RESET_OK") != u.database: return "port 5432 is this computer's own Postgres: set VIBELOOP_RESET_OK to the exact database name to allow it"
    return None

def seed_problem(env) -> str | None:
    """Demo accounts don't belong on a server. Asked only when the database has no demo accounts yet."""
    if is_server(env) and env.get("SEED_DEMO_ON_SERVER") != "yes":
        return "Refusing to add demo accounts: this looks like a server. Set SEED_DEMO_ON_SERVER=yes only if that is really wanted"
    return None

def check(pw: str, reset: bool, env=None, engine_url=None):
    env = os.environ if env is None else env
    if reset and is_server(env): raise RuntimeError("Refusing to drop every table: this looks like a server (ENV=prod or an https PUBLIC_API_URL)")
    if reset and (why := reset_problem(env, engine_url)): raise RuntimeError(f"Refusing to drop every table: {why}")
    if not pw and (env.get("ENV") or "").strip().lower() == "prod": raise RuntimeError("Refusing to seed ENV=prod without SEED_PASSWORD")
    if pw and (p := problem(pw)): raise RuntimeError(f"SEED_PASSWORD: {p}")
