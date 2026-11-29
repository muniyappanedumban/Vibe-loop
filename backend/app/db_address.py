"""Is a database address clearly on this machine? One answer for everything that drops tables (seed --reset, the tests' guard).

Two parsers can read one address differently, so a check on one says nothing about what the other connects to. Here the address is read by
SQLAlchemy (what the engine uses), urlsplit must agree on host and port, and the result is RE-RENDERED from the checked parts: connect with
that, never with the text that came in. Anything unusual is refused. Imports nothing from the app and connects to nothing.

LIMIT: a loopback port can be a tunnel (ssh -L, kubectl port-forward, a proxy) to a real server, and nothing in the address shows it. Never
tunnel a server to a port that tests or --reset use. The name and port rules are the callers': this allows any plain name and port 5432."""
import ipaddress, re
from urllib.parse import parse_qsl, unquote, urlsplit
from sqlalchemy.engine import URL, make_url

QUERY_OK = {"sslmode", "connect_timeout", "application_name"}          # everything else could move the connection
ENV_BAD = ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE", "PGSYSCONFDIR", "PGOPTIONS")   # libpq reads these behind the address's back

def loopback(host: str | None) -> bool:
    if host == "localhost": return True
    try: return ipaddress.ip_address(host or "").is_loopback
    except ValueError: return False

def local(raw: str | None, env) -> tuple[URL | None, str | None]:
    """(address to connect with, None), or (None, why it's refused). The reason never contains any part of the address."""
    if not raw or not raw.strip(): return None, "DATABASE_URL is not set"
    if re.search(r"[\s\x00-\x1f\x7f\\]", raw) or raw.count("@") > 1 or "#" in raw: return None, "DATABASE_URL has characters that can be read in two ways"
    try: u, s = make_url(raw), urlsplit(raw); sh, sp = s.hostname, s.port
    except Exception: return None, "DATABASE_URL can't be read"          # noqa: BLE001
    if u.drivername not in ("postgresql", "postgresql+psycopg"): return None, "DATABASE_URL must be a postgresql address"
    # %00 in a name or password ends libpq's text early: the port after it is lost and the connection goes to 5432
    if any(re.search(r"[\x00-\x1f\x7f]", x or "") for x in (u.username, u.password, u.database, u.host, *map(str, u.query.values()))): return None, "DATABASE_URL has characters that can be read in two ways"
    if (u.host or "").lower() != (sh or "") or u.port != sp or unquote(s.path) != "/" + (u.database or ""): return None, "DATABASE_URL can be read in two ways"
    if not loopback(u.host): return None, "the database isn't on this machine"
    if not u.port: return None, "DATABASE_URL must name the port"
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,63}", u.database or ""): return None, "DATABASE_URL must name one plain database"
    if {k for k, _ in parse_qsl(s.query, keep_blank_values=True)} != set(u.query) or raw.endswith("?"): return None, "DATABASE_URL can be read in two ways"
    if set(u.query) - QUERY_OK or any(not isinstance(v, str) for v in u.query.values()): return None, "DATABASE_URL carries options that could send it elsewhere"
    if any((env.get(k) or "").strip() for k in ENV_BAD): return None, "a PG* setting could send it elsewhere"
    return URL.create(u.drivername, u.username, u.password, u.host, u.port, u.database, dict(u.query)), None

def same(raw: str | None, env, engine_url) -> str | None:
    """Why the engine that is about to be used isn't this checked address (None = it is)."""
    u, why = local(raw, env)
    if why: return why
    return None if make_url(str(engine_url.render_as_string(hide_password=False))) == u else "the open connection isn't the address in DATABASE_URL"
