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
H = U + "127.0.0.1:55442/test_x"
BAD_URLS += [U + "[::1%25lo0]:55442/test_x", U + "[::1%lo0]:55442/test_x", U + "[::ffff:127.0.0.1]:55442/test_x", U + "[0:0:0:0:0:0:0:1]:55442/test_x", U + "127.1:55442/test_x", U + "127.0.0.256:55442/test_x",
             U + "0177.0.0.1:55442/test_x", U + "LOCALHOST:55442/test_x", U + "\u0661\u0662\u0667.0.0.1:55442/test_x", U + "127.0.0.1:\u0665\u0665\u0664\u0664\u0662/test_x", U + "127.0.0.1:005432/test_x", U + "127.0.0.1:0/test_x",
             U + "127.0.0.1:65536/test_x", U + "127.0.0.1:55442/te%73t", U + "127.0.0.1:55442/" + "t" * 51, U + "127.0.0.1:55442/-test", H + "\n", " " + H, H + " ", H.upper(), H.replace("postgresql", "postgres"), 5, b"x", ["x"],
             *[f"postgresql+psycopg://u:p{x}@127.0.0.1:55442/test_x" for x in ("%80", "%zz", "%", "%C2%85", "%E2%80%A8", "%7F", "%1b", "%ED%A0%80", "\u00e9", ":x", "/", "?")], "postgresql+psycopg://:p@127.0.0.1:55442/test_x",
             *[H + "?" + x for x in ("sslmode=disable%20port%3D5432", "sslmode=off", "connect_timeout=x", "connect_timeout=1&connect_timeout=2", "application_name=a b", "application_name=", "sslmode=disable&", "&sslmode=disable")]]
BAD_URLS += [U + h + ":55442/test_x" for h in ("127.0.0.08", "127.08.0.1", "127.00.00.01", "127.0.0.2", "127.255.255.255", "127.000.000.001", "[::01]")]
BAD_URLS += [f"postgresql+psycopg://{x}@127.0.0.1:55442/test_x" for x in ("u:", "u:p%20", "u:%20p", "u:p%20x", "u%20:p", "%20u", "u:%C2%A0", "u:%E3%80%80", "u:%E2%80%83x", "u:p%09")]
BAD_DB = [{"DATABASE_URL": x} if x is not None else {} for x in BAD_URLS] + [{"DATABASE_URL": LOCAL, k: "x"} for k in A.ENV_BAD]


@pytest.mark.parametrize("env", BAD_DB)
def test_refused_without_repeating_any_of_the_address(env):
    u, why = A.local(env.get("DATABASE_URL"), env)
    assert u is None and why and not any(x in why for x in ("remote", "example", "10.0.0.5", "u:p", "test_x"))

@pytest.mark.parametrize("url", [LOCAL, LOCAL.replace("127.0.0.1", "localhost"), LOCAL.replace("127.0.0.1", "[::1]"), LOCAL.replace("+psycopg", ""), LOCAL + "?sslmode=disable", LOCAL.replace("u:p", "u:p%40x"),
                                 "postgresql+psycopg://vibeloop:vibeloop@localhost:5432/vibeloop_e2e", "postgresql+psycopg://127.0.0.1:1/t", U + "127.0.0.1:55442/" + "t" * 50, "postgresql+psycopg://u:p%C3%A9%27x@127.0.0.1:65535/test", "postgresql+psycopg://u%2Bx:a%2Bb+c%25d%3D%26%40%3A%2F%5C%22@127.0.0.1:1/test", LOCAL + "?connect_timeout=5&application_name=x-1"])
def test_allowed_and_rebuilt(url):
    u, why = A.local(url, {}); assert why is None and u == make_url(url).set(drivername="postgresql+psycopg") and A.same(url, {}, make_url(url)) is None
    assert A.local(url, {}, "DATABASE_READ_URL")[1] is None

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

def test_the_reason_names_the_variable_and_nothing_raises(monkeypatch):
    assert A.local(None, {}, "DATABASE_READ_URL")[1].startswith("DATABASE_READ_URL") and "DATABASE_URL" not in A.local("x", {}, "DATABASE_DIRECT_URL")[1]
    for bad in (None, 5, object(), "x"): assert A.same(LOCAL, {}, bad)
    def boom(*a): raise RuntimeError("x")
    monkeypatch.setattr(A, "make_url", boom); assert A.local(LOCAL, {}) == (None, "DATABASE_URL can't be read")

def test_suffixes_added_by_the_tests_stay_under_the_cut():
    u, _ = A.local(U + "127.0.0.1:55442/" + "t" * 50, {}); assert all(len(u.database + x) <= 63 for x in ("_mig", "_gw10", "_gw10_mig"))

@pytest.mark.parametrize("raw", [LOCAL + "#x", LOCAL + "/x", LOCAL + "?sslmode=disable#x", "x" + LOCAL, LOCAL + "@remote.example:5432", LOCAL + "\n"])
def test_the_whole_text_must_match_even_if_both_other_parsers_agree(raw, monkeypatch):
    """Each of the three readings stands alone: here SQLAlchemy is made to agree with whatever prefix the shape would have found."""
    real = make_url
    for agree in (LOCAL, LOCAL + "?sslmode=disable"):
        monkeypatch.setattr(A, "make_url", lambda r, agree=agree: real(agree)); assert A.local(raw, {})[0] is None

@pytest.mark.parametrize("other", [LOCAL.replace("127.0.0.1", "10.0.0.5"), LOCAL.replace("55493", "5432"), LOCAL + "y", LOCAL + "?sslmode=disable"])
def test_sqlalchemy_reading_it_differently_is_a_refusal_by_itself(other, monkeypatch):
    real = make_url; monkeypatch.setattr(A, "make_url", lambda r: real(other)); assert A.local(LOCAL, {}) == (None, "DATABASE_URL can be read in two ways")

@pytest.mark.parametrize("change", [{"host": "10.0.0.5"}, {"port": "5432"}, {"dbname": "x"}, {"hostaddr": "10.0.0.5"}, {"service": "x"}, {"options": "x"}, {"port": None}])
def test_libpq_reading_it_differently_is_a_refusal_by_itself(change, monkeypatch):
    real = psycopg.conninfo.conninfo_to_dict
    def f(*a, **k): d = {**real(*a, **k), **change}; return {x: y for x, y in d.items() if y is not None}
    monkeypatch.setattr(psycopg.conninfo, "conninfo_to_dict", f); assert A.local(LOCAL, {})[0] is None

@pytest.mark.parametrize("q", ["connect_timeout=5x", "connect_timeout=12345", "sslmode=disablex", "sslmode=require-x", "application_name=" + "a" * 61])
def test_an_option_value_must_match_to_its_end(q): assert A.local(LOCAL + "?" + q, {})[0] is None

@pytest.mark.parametrize("q", ["sslmode=disable&sslmode=disable", "sslmode=require&sslmode=disable", "host=x", "port=1", "x=1", "sslmode"])
def test_unknown_and_repeated_options_are_refused_on_their_own(q, monkeypatch):
    real = make_url; monkeypatch.setattr(A, "make_url", lambda r: real(LOCAL + "?sslmode=disable"))
    assert A.local(LOCAL + "?" + q, {}) == (None, "DATABASE_URL carries options that could send it elsewhere")

@pytest.mark.parametrize("change", [{"user": "x"}, {"password": "x"}, {"user": None}, {"password": None}, {"host": "10.0.0.5"}, {"port": "5432"}, {"port": None}, {"dbname": "x"}, {"keepalives": "1"}])
@pytest.mark.parametrize("which", [0, 1])
def test_each_of_libpqs_two_readers_is_compared_in_full(which, change, monkeypatch):
    real, n = psycopg.conninfo.conninfo_to_dict, []
    def f(text, **k):
        d = real(text, **k); n.append(text)
        return {x: y for x, y in {**d, **(change if len(n) - 1 == which else {})}.items() if y is not None}
    monkeypatch.setattr(psycopg.conninfo, "conninfo_to_dict", f); assert A.local(LOCAL, {})[0] is None
    assert len(n) == which + 1 and (which == 0 or n[1].startswith("postgresql://"))

@pytest.mark.parametrize("t", ["p%20", "%20p", "p%20x", "%E3%80%80", "%09"])
def test_spaces_are_refused_by_their_own_rule(t): assert not A._clean(t) and A._clean("p%C3%A9%27x%2B")
