"""Which database the tests may use. Every test that takes `client` DROPS AND RECREATES ALL TABLES, so a wrong address destroys data.
The address used to be guessed (localhost:5432, a shared server). Now nothing runs unless the address is
explicit, local, not the default server, and names a test database. Pure (no app import, no connection), so it can be tested."""
import ipaddress, re
from urllib.parse import parse_qsl, urlsplit

OK = "VIBELOOP_TEST_DB_OK"   # "1" only in CI, where localhost:5432 is a throwaway service container
HOW = ("The tests drop and recreate every table. Start a throwaway Postgres on its own port and set, for example,\n"
       "  DATABASE_URL=postgresql+psycopg://user@127.0.0.1:55442/vibeloop_test_yourname")
# The whole address must look like this and nothing else. User and password may not contain @ / ? # (write them %40 %2F %3F %23), so there is
# only one way to read it: postgresql://127.0.0.1:55442/test@elsewhere:5432 is local to one parser and "elsewhere" to another.
SHAPE = re.compile(r"postgres(?:ql)?(?:\+psycopg)?://(?:(?P<who>[A-Za-z0-9._~%!$&'()*+;=:-]*)@)?(?P<host>localhost|127\.\d{1,3}\.\d{1,3}\.\d{1,3}|\[::1\]):(?P<port>\d{1,5})/(?P<db>[A-Za-z0-9_-]{1,63})(?:\?(?P<q>[^#\s]*))?", re.ASCII)   # ASCII: \d would also match other scripts' digits
# Only settings that can't change where the connection goes (libpq has many that can: host, hostaddr, port, dbname, service, options …)
HARMLESS = {"connect_timeout", "application_name", "sslmode"}

def _local(host: str | None) -> bool:
    if host == "localhost": return True
    try: return ipaddress.ip_address(host or "").is_loopback
    except ValueError: return False

def problem(url: str | None, env: dict) -> str | None:
    """Why this address is refused, or None. Never contains the password. A loopback port can still be a tunnel to a real server:
    the database name is the only protection there, so never tunnel a server to a port you run tests on."""
    if not (url or "").strip(): return "DATABASE_URL is not set."
    if bad := [k for k in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE", "PGOPTIONS") if (env.get(k) or "").strip()]: return f"{', '.join(bad)} is set: it changes where the connection goes."
    from sqlalchemy.engine import make_url   # what the app really uses; parses only, connects to nothing
    try: u = make_url(url)
    except Exception: return "DATABASE_URL can't be read."
    m = SHAPE.fullmatch(url)
    if not m:
        if not u.drivername.startswith("postgres"): return "DATABASE_URL must be a Postgres address."
        if u.host and not _local(u.host): return "DATABASE_URL names another machine: tests never run on another server."
        return "DATABASE_URL must be postgresql+psycopg://user@127.0.0.1:PORT/NAME: one host on this machine, a port, one database, and no other @ / or # in it."
    port, name = int(m["port"]), m["db"]
    if (u.host, u.port, u.database) != (m["host"].strip("[]"), port, name): return "DATABASE_URL can be read in more than one way."
    if not _local(u.host): return "DATABASE_URL names another machine: tests never run on another server."
    if bad := sorted(({k for k, _ in parse_qsl(m["q"] or "", keep_blank_values=True)} | set(u.query)) - HARMLESS): return f"DATABASE_URL may not carry {', '.join(bad)}: it can change where the connection goes."
    if not 1 <= port <= 65535: return "DATABASE_URL has no such port."
    if port == 5432 and env.get(OK) != "1": return "Port 5432 is the machine's own Postgres, which may hold other data."
    if not re.search(r"(?:^|[_-])(?:test|e2e)", name.lower()): return f"'{name}' doesn't look like a test database: a word of its name must start with 'test' or 'e2e'."
    return None

def redis_problem(url: str | None) -> str | None:
    """Tests write and clear Redis keys, so it must be on this machine too."""
    if not (url or "").strip(): return None
    try: ok = re.fullmatch(r"rediss?://(?:[^@/?#\s]*@)?(?:localhost|127\.\d{1,3}\.\d{1,3}\.\d{1,3}|\[::1\])(?::\d{1,5})?(?:/\d{1,3})?", url, re.ASCII) and _local(urlsplit(url).hostname)
    except ValueError: ok = False
    return None if ok else "REDIS_URL must be redis://127.0.0.1:PORT/N: tests never use another server's Redis."

def rebuilt(url: str) -> str:
    """The address made again from the checked parts only, so nothing that wasn't checked is ever used. Call it after problem() said None."""
    from sqlalchemy.engine import URL, make_url
    u = make_url(url)
    return URL.create("postgresql+psycopg", u.username, u.password, u.host, u.port, u.database, {k: v for k, v in u.query.items() if k in HARMLESS}).render_as_string(hide_password=False)

def check(env: dict) -> str | None:
    """DATABASE_URL, and the other addresses the app can connect to, when they are set."""
    for k in ("DATABASE_URL", "DATABASE_READ_URL", "DATABASE_DIRECT_URL"):
        if k != "DATABASE_URL" and not (env.get(k) or "").strip(): continue
        if p := problem(env.get(k), env): return f"REFUSED: {p.replace('DATABASE_URL', k) if 'DATABASE_URL' in p else k + ': ' + p}\n{HOW}"
    if p := redis_problem(env.get("REDIS_URL")): return f"REFUSED: {p}"
    return None

def apply(env) -> str | None:
    """check(), then replace each address by its rebuilt form. Returns the refusal, with nothing changed, or None."""
    if p := check(env): return p
    for k in ("DATABASE_URL", "DATABASE_READ_URL", "DATABASE_DIRECT_URL"):
        if (env.get(k) or "").strip(): env[k] = rebuilt(env[k])
    return None
