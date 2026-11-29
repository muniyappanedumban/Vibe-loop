"""Which database the tests may use. Every test that takes `client` DROPS AND RECREATES ALL TABLES, so a wrong address destroys data.
The address used to be guessed (localhost:5432, a shared server). Now nothing runs unless the address is
explicit, local, not the default server, and names a test database. Pure (no app import, no connection), so it can be tested."""
import ipaddress, re
from urllib.parse import parse_qsl, unquote, urlsplit

OK = "VIBELOOP_TEST_DB_OK"   # "1" only in CI, where localhost:5432 is a throwaway service container
HOW = ("The tests drop and recreate every table. Start a throwaway Postgres on its own port and set, for example,\n"
       "  DATABASE_URL=postgresql+psycopg://user@127.0.0.1:55442/vibeloop_test_yourname")
# libpq settings that can point the connection somewhere else than the address says
REDIRECT = {"host", "hostaddr", "port", "dbname", "service", "servicefile", "passfile", "options"}

def _local(host: str) -> bool:
    if host == "localhost": return True
    try: return ipaddress.ip_address(host).is_loopback
    except ValueError: return False

def problem(url: str | None, env: dict) -> str | None:
    """Why this address is refused, or None. Never contains the password."""
    if not (url or "").strip(): return "DATABASE_URL is not set."
    try: u = urlsplit(url.strip()); host, port = u.hostname, u.port
    except ValueError: return "DATABASE_URL can't be read."
    if u.scheme.split("+")[0] not in ("postgresql", "postgres"): return "DATABASE_URL must be a Postgres address."
    if bad := sorted({k.lower() for k, _ in parse_qsl(u.query, keep_blank_values=True)} & REDIRECT): return f"DATABASE_URL may not carry {', '.join(bad)} in its query: it changes where the connection goes."
    if bad := [k for k in ("PGHOSTADDR", "PGSERVICE", "PGOPTIONS") if (env.get(k) or "").strip()]: return f"{', '.join(bad)} is set: it changes where the connection goes."
    if not host or host.startswith(("/", "%2f")) or "," in u.netloc: return "DATABASE_URL must name one host (no Unix socket, no default host)."
    if not _local(host): return f"{host} is not this machine: tests never run on another server."
    if port is None: return "DATABASE_URL must name the port (without one it is the default server)."
    if port == 5432 and env.get(OK) != "1": return "Port 5432 is the machine's own Postgres, which may hold other data."
    name = unquote(u.path.lstrip("/"))
    if not name or "/" in name: return "DATABASE_URL must name one database."
    if not re.search(r"(?:^|[_-])(?:test|e2e)", name.lower()): return f"'{name}' doesn't look like a test database: a word of its name must start with 'test' or 'e2e'."
    return None

def check(env: dict) -> str | None:
    """DATABASE_URL, and the two other addresses the app can connect to, when they are set."""
    for k in ("DATABASE_URL", "DATABASE_READ_URL", "DATABASE_DIRECT_URL"):
        if k != "DATABASE_URL" and not (env.get(k) or "").strip(): continue
        if p := problem(env.get(k), env): return f"REFUSED: {p if k == 'DATABASE_URL' else p.replace('DATABASE_URL', k) if 'DATABASE_URL' in p else k + ': ' + p}\n{HOW}"
    return None
