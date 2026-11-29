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
    return (env.get("ENV") or "dev").strip().lower() == "prod" or (env.get("PUBLIC_API_URL") or "").startswith("https://")

def not_local(env=None) -> str | None:
    """Why this isn't clearly a database on this machine (None = it is). Asked before dropping every table; anything unsure is a no."""
    from sqlalchemy.engine import make_url
    env = os.environ if env is None else env
    raw = (env.get("DATABASE_URL") or "").strip()
    if not raw: return "DATABASE_URL is not set"
    try: u = make_url(raw)
    except Exception: return "DATABASE_URL can't be read"
    if u.get_backend_name() == "sqlite": return None
    if u.host not in ("localhost", "127.0.0.1", "::1"): return "the database isn't on this machine"
    if {"host", "hostaddr", "service"} & set(u.query): return "DATABASE_URL names another host in its options"
    if any((env.get(k) or "").strip() for k in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")): return "PGHOSTADDR or PGSERVICE could send it to another machine"
    return None

def check(pw: str, reset: bool, env=None):
    env = os.environ if env is None else env
    if reset and is_server(env): raise RuntimeError("Refusing to drop every table: this looks like a server (ENV=prod or an https PUBLIC_API_URL)")
    if reset and (why := not_local(env)): raise RuntimeError(f"Refusing to drop every table: {why}")
    if not pw and (env.get("ENV") or "").strip().lower() == "prod": raise RuntimeError("Refusing to seed ENV=prod without SEED_PASSWORD")
    if pw and (p := problem(pw)): raise RuntimeError(f"SEED_PASSWORD: {p}")
