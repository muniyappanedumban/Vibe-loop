"""Is a database address clearly on this machine? One answer for everything that drops tables (seed --reset, the tests' guard).

Two parsers can read one address differently, so a check on one says nothing about what the other connects to. Here the address is read by
SQLAlchemy (what the engine uses), urlsplit must agree on host and port, and the result is RE-RENDERED from the checked parts: connect with
that, never with the text that came in. Anything unusual is refused. Imports nothing from the app and connects to nothing.

LIMIT: a loopback port can be a tunnel (ssh -L, kubectl port-forward, a proxy) to a real server, and nothing in the address shows it. Never
tunnel a server to a port that tests or --reset use. Which names and ports are acceptable is the callers' rule: this allows any plain name and port 5432."""
import re
from urllib.parse import unquote_to_bytes
from sqlalchemy.engine import URL, make_url

# The whole address, in one spelling: nothing is optional except user, password and the listed options. Names stop at 50 characters because
# Postgres cuts at 63: "<name>_mig" or "<name>_gw0" of a longer name would be the base database itself.
SHAPE = re.compile(r"""postgresql(?:\+psycopg)?://
    (?:(?P<user>[A-Za-z0-9._~%!$&'()*+;=-]+)(?::(?P<pw>[A-Za-z0-9._~%!$&'()*+;=-]*))?@)?
    (?P<host>localhost|127\.0\.0\.1|\[::1\])
    :(?P<port>[1-9][0-9]{0,4})/(?P<db>[A-Za-z0-9_][A-Za-z0-9_-]{0,49})
    (?:\?(?P<q>[A-Za-z0-9_=&-]+))?""", re.X | re.ASCII)
QUERY = {"sslmode": r"disable|allow|prefer|require|verify-ca|verify-full", "connect_timeout": r"[0-9]{1,4}", "application_name": r"[A-Za-z0-9_-]{1,60}"}
ENV_BAD = ("PGHOST", "PGHOSTADDR", "PGPORT", "PGSERVICE", "PGSERVICEFILE", "PGSYSCONFDIR", "PGOPTIONS")   # libpq reads these behind the address's back

def loopback(host) -> bool: return host in ("localhost", "127.0.0.1", "::1")   # these three spellings only: 127.00.0.01 can be octal or a name elsewhere

def _clean(text: str | None) -> bool:
    """User or password: percent escapes decode as strict UTF-8 into printable characters, no spaces (libpq drops or refuses them). %00 would end libpq's text early: the port after it
    is lost and the connection goes to 5432."""
    if not text: return True
    if re.search(r"%(?![0-9A-Fa-f]{2})", text): return False
    try: t = unquote_to_bytes(text).decode("utf-8"); return t.isprintable() and not any(c.isspace() for c in t)
    except UnicodeDecodeError: return False

def local(raw, env, name: str = "DATABASE_URL") -> tuple[URL | None, str | None]:
    """(address to connect with, None), or (None, why it's refused). Never raises; the reason never contains any part of the address."""
    try: return _local(raw, env, name)
    except Exception: return None, f"{name} can't be read"          # noqa: BLE001  anything unexpected is a refusal

def _local(raw, env, name):
    if not isinstance(raw, str) or not raw.strip(): return None, f"{name} is not set"
    if bad := [k for k in ENV_BAD if (env.get(k) or "").strip()]: return None, f"{', '.join(bad)} is set and could send {name} elsewhere"
    m = SHAPE.fullmatch(raw)
    if not m: return None, f"{name} must be exactly postgresql+psycopg://user:password@127.0.0.1:PORT/NAME: this machine, a port, one plain database of at most 50 characters"
    if not (_clean(m["user"]) and _clean(m["pw"])): return None, f"{name} has characters that can be read in two ways"
    host, port, db = m["host"].strip("[]"), int(m["port"]), m["db"]
    if port > 65535: return None, f"{name} has no such port"
    q: dict = {}
    for part in (m["q"] or "").split("&") if m["q"] else ():
        k, eq, v = part.partition("=")
        if not eq or k in q or k not in QUERY or not re.fullmatch(QUERY[k], v): return None, f"{name} carries options that could send it elsewhere"
        q[k] = v
    u = make_url(raw)                                                # what the engine reads
    if (u.host, u.port, u.database, dict(u.query)) != (host, port, db, q): return None, f"{name} can be read in two ways"
    out = URL.create("postgresql+psycopg", u.username, u.password, host, port, db, q)
    from psycopg.conninfo import conninfo_to_dict, make_conninfo     # what libpq reads
    want = {k: str(v) for k, v in {"host": host, "port": port, "dbname": db, "user": u.username, "password": u.password, **q}.items() if v is not None}
    # libpq has two readers, "key=value" text and postgresql:// addresses; both are in use, and both must give exactly this and nothing more
    for text in (make_conninfo(**want), out.set(drivername="postgresql").render_as_string(hide_password=False)):
        if {k: str(v) for k, v in conninfo_to_dict(text).items()} != want: return None, f"{name} can be read in two ways"
    return out, None

def same(raw, env, engine_url, name: str = "DATABASE_URL") -> str | None:
    """Why the engine that is about to be used isn't this checked address (None = it is). Never raises."""
    u, why = local(raw, env, name)
    if why: return why
    try:
        ok = engine_url.get_backend_name() == "postgresql" and engine_url.drivername in ("postgresql", "postgresql+psycopg") and engine_url.set(drivername="postgresql+psycopg") == u
    except Exception: ok = False          # noqa: BLE001
    return None if ok else f"the open connection isn't the address in {name}"
