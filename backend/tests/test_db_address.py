"""db_address: only an address that every parser reads as this machine is allowed, and what comes back is rebuilt from the checked parts."""
import random
import psycopg, pytest
from sqlalchemy.engine import make_url
from app import db_address as A

LOCAL = "postgresql+psycopg://u:p@127.0.0.1:55493/test_x"
U = "postgresql+psycopg://u:p@"
BAD_URLS = [None, "", "  ", "not a url", "postgresql:///test_x", U + "db:5432/test_x", U + "10.0.0.5:5432/test_x", U + "localhost.example.com:5432/test_x", U + "127.0.0.1/test_x",
            # read differently by different parsers, or able to move the connection
            U + "127.0.0.1:55442/test@remote.example:5432", U + "127.0.0.1:55442/test@remote.example:5432/x", "postgresql+psycopg://u@127.0.0.1:1/@remote.example:5432/test",
            U + "127.0.0.1:1,remote.example:2/test", U + "127.0.0.1:55442/host=remote.example dbname=test", U + "127.0.0.1:55442/host%3Dremote.example", U + "127.0.0.1:55442/test%40remote.example",
            U + "127.0.0.1:55442\\@remote.example/test", U + "127.0.0.1:55442#@remote.example:5432/test", U + "127.0.0.1:55442/", U + "127.0.0.1:55442/a/b", U + "0.0.0.0:55442/test_x", "postgresql+psycopg://u:p%00@127.0.0.1:55442/test_x", "postgresql+psycopg://u%00:p@127.0.0.1:55442/test_x", "postgresql+psycopg://u:p%0A@127.0.0.1:55442/test_x", LOCAL + "?application_name=%00", U + "[::2]:55442/test_x",
            "postgresql+psycopg2://u:p@127.0.0.1:55442/test_x", "sqlite:///x.db", "mysql://u:p@127.0.0.1:55442/test_x"]
BAD_URLS += [LOCAL + "?" + q for q in ("host=10.0.0.5", "HOST=10.0.0.5", "hostaddr=10.0.0.5", "service=prod", "port=1", "dbname=x", "options=-c%20x", "passfile=/x", "sslmode=disable&sslmode=require", "", "x", "sslmode", "sslmode=")]
BAD_DB = [{"DATABASE_URL": x} if x is not None else {} for x in BAD_URLS] + [{"DATABASE_URL": LOCAL, k: "x"} for k in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE", "PGSYSCONFDIR", "PGOPTIONS")]


@pytest.mark.parametrize("env", BAD_DB)
def test_refused_without_repeating_any_of_the_address(env):
    u, why = A.local(env.get("DATABASE_URL"), env)
    assert u is None and why and not any(x in why for x in ("remote", "example", "10.0.0.5", "u:p", "test_x"))

@pytest.mark.parametrize("url", [LOCAL, LOCAL.replace("127.0.0.1", "localhost"), LOCAL.replace("127.0.0.1", "[::1]"), LOCAL.replace("+psycopg", ""), LOCAL + "?sslmode=disable", LOCAL.replace("u:p", "u:p%40x"),
                                 "postgresql+psycopg://vibeloop:vibeloop@localhost:5432/vibeloop_e2e", "postgresql+psycopg://127.0.0.1:1/t"])
def test_allowed_and_rebuilt(url):
    u, why = A.local(url, {}); assert why is None and u == make_url(url) and A.same(url, {}, make_url(url)) is None

def test_the_engine_must_be_the_checked_address():
    for other in (LOCAL.replace("127.0.0.1", "10.0.0.5"), LOCAL.replace("55493", "5432"), LOCAL + "y", LOCAL + "?host=10.0.0.5", LOCAL.replace("u:p", "u:q")):
        assert A.same(LOCAL, {}, make_url(other))

def test_mutated_addresses_that_are_allowed_go_to_this_machine_as_libpq_reads_them():
    rnd, n = random.Random(7), 0
    parts = ["@", "remote.example", ":", "5432", "/", "?", "&", "#", "\\", "%40", "%2F", "%3D", "%3F", "%00", "%0A", ",", "[", "]", "::1", " ", "host=remote.example", "=", "//", "localhost", "127.0.0.1", ".", "\t", ";", "p", "2"]
    for _ in range(20_000):
        r = rnd.choice((LOCAL, LOCAL.replace("127.0.0.1", "localhost"), LOCAL.replace("127.0.0.1", "[::1]") + "?sslmode=disable"))
        for _ in range(rnd.randint(1, 2)): k = rnd.randint(0, len(r)); r = r[:k] + rnd.choice(parts) + r[k + rnd.choice((0, 0, 0, 1, 3)):]
        u, _why = A.local(r, {})
        if u is None: continue
        n += 1; kw = u.get_dialect()().create_connect_args(u)[1]
        c = psycopg.conninfo.conninfo_to_dict(psycopg.conninfo.make_conninfo(**kw) if "context" not in kw else psycopg.conninfo.make_conninfo(**{x: y for x, y in kw.items() if x != "context"}))
        assert A.loopback(c["host"]) and int(c["port"]) == u.port and c["dbname"] == u.database and not {"hostaddr", "service", "options", "passfile"} & set(c), r
    assert n > 200      # a check that allows nothing would prove nothing
