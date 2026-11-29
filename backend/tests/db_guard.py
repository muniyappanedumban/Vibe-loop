"""Which database the tests may use. Every test that takes `client` DROPS AND RECREATES ALL TABLES, so a wrong address destroys data.
The address used to be guessed (localhost:5432, a shared server). Now nothing runs unless it is explicit and app/db_address.py (the one
parser, shared with seed --reset) says it is on this machine; this file adds what only the tests need: not the default server, a test name,
and the same for the other addresses the app can connect to. Imports nothing that connects."""
import re
from app import db_address as A

OK = "VIBELOOP_TEST_DB_OK"   # "1" only in CI, where localhost:5432 is a throwaway service container
URLS = ("DATABASE_URL", "DATABASE_READ_URL", "DATABASE_DIRECT_URL")   # the last two only when set
HOW = ("The tests drop and recreate every table. Start a throwaway Postgres on its own port and set, for example,\n"
       "  DATABASE_URL=postgresql+psycopg://user@127.0.0.1:55442/vibeloop_test_yourname")

def allowed(url, env, name: str = "DATABASE_URL"):
    """(address to connect with, None), or (None, why). Never contains any part of the address except a plain database name."""
    u, why = A.local(url, env, name)
    if why: return None, why
    if u.port == 5432 and env.get(OK) != "1": return None, f"{name}: port 5432 is the machine's own Postgres, which may hold other data"
    if not re.search(r"(?:^|[_-])(?:test|e2e)", u.database.lower()): return None, f"{name}: '{u.database}' doesn't look like a test database (a word of its name must start with 'test' or 'e2e')"
    return u, None

def problem(url, env) -> str | None: return allowed(url, env)[1]

def redis_problem(url) -> str | None:
    """Tests write and clear Redis keys, so it must be on this machine too."""
    if not isinstance(url, str) or not url.strip(): return None
    m = re.fullmatch(r"redis://(?:[A-Za-z0-9._~%!$&'()*+;=-]*(?::[A-Za-z0-9._~%!$&'()*+;=-]*)?@)?(?P<h>localhost|127\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}|\[::1\]):(?P<p>[1-9][0-9]{0,4})(?:/[0-9]{1,2})?", url, re.ASCII)
    ok = m and int(m["p"]) <= 65535 and (m["h"] in ("localhost", "[::1]") or all(int(x) <= 255 for x in m["h"].split(".")))
    return None if ok else "REDIS_URL must be redis://127.0.0.1:PORT/N: tests never use another server's Redis"

def check(env) -> tuple[dict, str | None]:
    """({name: address to use}, None), or ({}, the refusal)."""
    out = {}
    for k in URLS:
        raw = env.get(k)
        if k != "DATABASE_URL" and not (raw or "").strip(): continue
        u, why = allowed(raw, env, k)
        if why: return {}, f"REFUSED: {why}.\n{HOW}"
        out[k] = u.render_as_string(hide_password=False)
    if p := redis_problem(env.get("REDIS_URL")): return {}, f"REFUSED: {p}."
    return out, None

def apply(env) -> str | None:
    """check(), then use only the rebuilt addresses. A refusal changes nothing."""
    out, why = check(env)
    if why: return why
    env.update(out); return None
