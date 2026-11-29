"""The guard refuses every address that isn't an explicit, local, throwaway test database. No database is used here."""
import os, subprocess, sys
from tests.db_guard import OK, allowed, apply, redis_problem
from tests.db_guard import check as _check, problem

def check(env): return _check(env)[1]
def rebuilt(u): return allowed(u, {})[0].render_as_string(hide_password=False)

GOOD = "postgresql+psycopg://krishna@127.0.0.1:55442/vibeloop_test_x"
BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def test_good_addresses():
    for u in (GOOD, "postgresql://u:p%40ss@localhost:55530/w3_test", "postgresql+psycopg://u@[::1]:5433/test", "postgresql+psycopg://u@127.0.0.1:55442/vibeloop_test_gw0", "postgresql://127.0.0.1:55442/e2e"):
        assert problem(u, {}) is None, u

def test_unset_or_unreadable():
    for u in (None, "", "   ", "sqlite://", "mysql://u@127.0.0.1:55442/test", "postgresql://u@127.0.0.1:notaport/test"): assert problem(u, {}), u

def test_default_server_needs_the_ci_switch():
    for u in ("postgresql+psycopg://localhost:5432/vibeloop_test", "postgresql://u@127.0.0.1:5432/test", "postgresql://[::1]:5432/test"):
        assert problem(u, {}) and problem(u, {OK: "0"}) and problem(u, {OK: "true"}), u
        assert problem(u, {OK: "1"}) is None, u

def test_no_port_is_the_default_server_even_in_ci():
    for e in ({}, {OK: "1"}, {"PGPORT": "55442"}): assert problem("postgresql+psycopg://localhost/vibeloop_test", e)

def test_sockets_default_and_many_hosts():
    for u in ("postgresql:///vibeloop_test", "postgresql+psycopg:///vibeloop_test?host=/tmp", "postgresql://%2Ftmp/vibeloop_test", "postgresql://%2ftmp:55442/test", "postgresql://u@127.0.0.1:55442,localhost:5432/test", "postgresql://:55442/test"):
        for e in ({}, {OK: "1"}): assert problem(u, e), u

def test_the_query_cannot_redirect():
    for q in ("host=localhost", "HOST=localhost", "hostaddr=127.0.0.1", "port=5432", "dbname=other", "service=x", "host=", "options=-csearch_path%3Dx"):
        assert problem(f"{GOOD}?{q}", {OK: "1"}), q
    assert problem(GOOD + "?connect_timeout=3", {}) is None

def test_environment_cannot_redirect():
    for k in ("PGHOSTADDR", "PGSERVICE", "PGOPTIONS"): assert problem(GOOD, {k: "x"}), k

def test_another_machine_never_even_in_ci():
    for h in ("db", "example.com", "10.0.0.5", "0.0.0.0", "localhost.evil.example", "127.0.0.1.example", "localhost.", "127.0.0.1.", "LOCALHOST", "localhost.example", "127.1", "2130706433", "0x7f000001", "127.0.0.256", "[::]", "[::ffff:10.0.0.5]", "[::ffff:127.0.0.1]", "%6cocalhost", "127.0.0.1%00x", "l\u043ecalhost", "\uff11\uff12\uff17.0.0.1"): assert problem(f"postgresql://u@{h}:55442/test", {OK: "1"}), h

def test_database_name():
    for n in ("vibeloop_test", "test", "Vibeloop_Test_x", "vibeloop_e2e", "e2e", "a-test"): assert problem(f"postgresql://u@127.0.0.1:55442/{n}", {}) is None, n
    for n in ("vibeloop", "postgres", "template1", "prod", "", "a/test", "vl_x", "latest", "contest_prod", "protest"): assert problem(f"postgresql://u@127.0.0.1:55442/{n}", {OK: "1"}), n

def test_the_other_addresses_are_checked_too():
    for k in ("DATABASE_READ_URL", "DATABASE_DIRECT_URL"):
        assert check({"DATABASE_URL": GOOD, k: ""}) is None and check({"DATABASE_URL": GOOD, k: GOOD}) is None
        m = check({"DATABASE_URL": GOOD, k: "postgresql://localhost:5432/vibeloop"}); assert m and k in m

def test_the_message_says_why_and_never_the_password():
    for u in ("postgresql://me:s3cretpw@localhost:5432/vibeloop_test", "postgresql://me:s3cretpw@db.example:5433/test", "postgresql://me:s3cretpw@127.0.0.1:55442/prod"):
        m = check({"DATABASE_URL": u}); assert m.startswith("REFUSED: ") and "drop and recreate every table" in m and "s3cretpw" not in m
    assert "not set" in check({})

def load(**env):
    """Import conftest in a fresh process, as pytest does first. Port 1 answers nothing, and PATH is all it inherits."""
    code = "import sys; sys.modules['app.db'] = None\nimport tests.conftest"   # the app's engine can't be imported: if the guard lets it through, the error names app.db, and nothing can connect
    return subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env={"PATH": os.environ.get("PATH", ""), **env}, capture_output=True, text=True, timeout=60)

def test_conftest_stops_before_the_app_is_imported():
    for env in ({}, {"DATABASE_URL": "postgresql+psycopg://localhost/vibeloop_test"}, {"DATABASE_URL": "postgresql+psycopg://localhost:5432/vibeloop_test"}, {"DATABASE_URL": "postgresql://u@127.0.0.1:1/prod"}):
        r = load(**env); assert r.returncode != 0 and "REFUSED" in r.stderr and "app.db" not in r.stderr.replace("app.db_address", ""), r.stderr

def test_conftest_goes_on_when_the_address_is_fine():
    r = load(DATABASE_URL="postgresql+psycopg://u@127.0.0.1:1/vibeloop_test"); assert r.returncode != 0 and "REFUSED" not in r.stderr and "import of app.db halted" in r.stderr

def test_a_worker_is_refused_before_it_creates_its_database():
    r = load(DATABASE_URL="postgresql+psycopg://localhost:5432/vibeloop_test", PYTEST_XDIST_WORKER="gw0"); assert "REFUSED" in r.stderr and "psycopg" not in r.stderr.replace("postgresql+psycopg", "")

def test_an_address_two_parsers_read_differently():
    """urlsplit says 127.0.0.1, SQLAlchemy says remote.example (found by vibeloop6)."""
    from sqlalchemy.engine import make_url
    trick = "postgresql://127.0.0.1:55442/test@remote.example:5432"
    assert make_url(trick).host == "remote.example"
    for u in (trick, "postgresql+psycopg://127.0.0.1:55442/test@remote.example:5432/vibeloop_test", trick + "/vibeloop_test?connect_timeout=1", "postgresql://u@127.0.0.1:55442/test@remote.example",
              "postgresql://u:a@b@127.0.0.1:55442/test", "postgresql://u:a/b@127.0.0.1:55442/test", "postgresql://u@127.0.0.1:55442/test#@remote.example", "postgresql://u@127.0.0.1:55442/test?x=@remote.example:5432/vibeloop",
              "postgresql://remote.example\\@127.0.0.1:55442/test", "postgresql://u@127.0.0.1:55442/test/", "postgresql://u@127.0.0.1:55442/te%73t", GOOD + "\n", " " + GOOD, GOOD + " ", "postgresql://u@127.0.0.1:55442/test?host=remote.example"):
        for e in ({}, {OK: "1"}): assert problem(u, e), u

def test_whatever_is_allowed_really_connects_there():
    """The arguments psycopg would be given, for every allowed address above."""
    from sqlalchemy.engine import make_url
    for u, host, port, db in ((GOOD, "127.0.0.1", 55442, "vibeloop_test_x"), ("postgresql+psycopg://u:p%40s%2Fs@localhost:55530/w3_test?connect_timeout=3", "localhost", 55530, "w3_test"), ("postgresql+psycopg://u@[::1]:5433/test", "::1", 5433, "test")):
        assert problem(u, {}) is None; x = make_url(u).set(drivername="postgresql+psycopg"); _, kw = x.get_dialect()().create_connect_args(x)
        assert (kw["host"], int(kw["port"]), kw["dbname"]) == (host, port, db)

def test_only_harmless_query_settings():
    for q in ("sslrootcert=/x", "target_session_attrs=any", "load_balance_hosts=random", "krbsrvname=x", "unknown=1"): assert problem(f"{GOOD}?{q}", {}), q

def test_redis_must_be_local_too():
    for u in (None, "", "redis://localhost:6379/0", "redis://:pw@127.0.0.1:6380", "redis://[::1]:6379", "redis://localhost:6379/15"): assert redis_problem(u) is None, u
    for u in ("redis://cache.example:6379", "rediss://10.0.0.5/0", "redis://127.0.0.1:6379@remote.example", "unix:///tmp/redis.sock", "redis://127.0.0.1.example:6379", "redis://localhost", "redis://127.0.0.256:6379", "redis://127.0.0.077:6379", "redis://127.0.0.010:6379", "redis://127.00.0.1:6379", "redis://127.1.2.3:6379", "redis://127.0.0.1:99999", "redis://127.0.0.1:6379/0?host=x", "redis://u@h@127.0.0.1:6379"): assert redis_problem(u), u
    m = check({"DATABASE_URL": GOOD, "REDIS_URL": "redis://:s3cretpw@cache.example:6379"}); assert m and "s3cretpw" not in m

def test_more_shapes_with_an_at_sign_or_encoding():
    for u in ("postgresql://u@h@127.0.0.1:55442/test", "postgresql://u@@127.0.0.1:55442/test", "postgresql://@127.0.0.1:55442@remote/test", "postgresql://u%40remote@remote:55442/test", "postgresql://u@127.0.0.1:55442:5432/test",
              "postgresql://u@127.0.0.1:55442%2Ftest", "postgresql://u@127.0.0.1:99999/test", "postgresql://u@127.0.0.1:0/test", "postgresql://u@127.0.0.1:/test", "postgresql://u@127.0.0.1:+55442/test", "postgresql://u@127.0.0.1:\uff15432/test", "postgresql+asyncpg://u@127.0.0.1:55442/test", "postgresql+psycopg2://u@127.0.0.1:55442/test"):
        for e in ({}, {OK: "1"}): assert problem(u, e), u

def test_only_checked_parts_are_used():
    from sqlalchemy.engine import make_url
    for u in (GOOD, "postgresql://u:p%40s%2Fs@localhost:55530/w3_test?connect_timeout=3", "postgresql+psycopg://u@[::1]:5433/test", "postgresql+psycopg://127.0.0.1:55442/test"):
        assert problem(u, {}) is None; a, b = make_url(u), make_url(rebuilt(u))
        assert (a.username, a.password, a.host, a.port, a.database, dict(a.query)) == (b.username, b.password, b.host, b.port, b.database, dict(b.query)) and b.drivername == "postgresql+psycopg"
        assert problem(rebuilt(u), {}) is None
    e = {"DATABASE_URL": "postgresql://u@127.0.0.1:55442/test", "DATABASE_READ_URL": "postgresql://u@127.0.0.1:55442/test"}
    assert apply(e) is None and all(v == "postgresql+psycopg://u@127.0.0.1:55442/test" for v in e.values())
    bad = {"DATABASE_URL": "postgresql://u@127.0.0.1:55442/test", "DATABASE_READ_URL": "postgresql://u@db:5432/x"}; was = dict(bad); assert apply(bad) and bad == was

def test_conftest_connects_with_the_rebuilt_address():
    r = load(DATABASE_URL="postgresql://u@127.0.0.1:1/vibeloop_test"); assert "REFUSED" not in r.stderr
    src = open(os.path.join(BACKEND, "tests", "conftest.py")).read()
    assert src.index("_guard(os.environ)") < src.index("import psycopg") < src.index("from app import")

def test_one_whole_line_and_a_real_port():
    for u in (GOOD + "/more", GOOD + " more", GOOD + "\npostgresql://u@db:5432/x", "x" + GOOD, "postgresql://u@127.0.0.1:65536/test", "postgresql://u@127.0.0.1:00000/test"): assert problem(u, {OK: "1"}), u
    for u in ("postgresql://u@127.0.0.1:05432/test", "postgresql://u@127.0.0.1:005432/test"): assert problem(u, {}), u

def test_a_null_or_control_character_cannot_cut_the_address():
    """psycopg's text for such a password had no port, so libpq would have used 5432 (found by vibeloop3)."""
    for where in ("u:p{}@", "u{}:p@", "u{}@"):
        for c in ("%00", "%0A", "%0D", "%09", "%1F", "%7F", "%C2%85", "%E2%80%A8", "%80", "%zz", "%", "%C0%80", "%ED%A0%80"):
            for e in ({}, {OK: "1"}): assert problem(f"postgresql+psycopg://{where.format(c)}127.0.0.1:55442/vibeloop_test_x", e), (where, c)
    for q in ("application_name=x%00", "application_name=a%20port%3D5432", "connect_timeout=1%00", "sslmode=disable%20port%3D5432"): assert problem(f"{GOOD}?{q}", {}), q

def test_what_libpq_reads_is_complete_and_the_same_for_every_allowed_address():
    """An exception, or a missing host, port or name, is a failure, never a harmless crash."""
    import random
    from psycopg.conninfo import conninfo_to_dict, make_conninfo
    rnd, n = random.Random(5), 0
    parts = ["@", "remote.example", ":", "5432", "/", "?", "&", "#", "%00", "%0A", "%2F", "%40", "%25", "%zz", "%", "=", "host=", "port=", ",", "'", '"', " ", "\\", "\x00", "\u0665", "\uff15", "[", "]"]
    for _ in range(30_000):
        r = rnd.choice((GOOD, "postgresql://u:p@localhost:55442/test", "postgresql://u@[::1]:5433/test?sslmode=disable"))
        for _ in range(rnd.randint(1, 3)): k = rnd.randint(0, len(r)); r = r[:k] + rnd.choice(parts) + r[k + rnd.choice((0, 0, 1)):]
        u, why = allowed(r, {})
        if why: continue
        n += 1; kw = u.get_dialect()().create_connect_args(u)[1]; kw.pop("context", None)
        for c in (conninfo_to_dict(make_conninfo(**kw)), conninfo_to_dict(u.set(drivername="postgresql").render_as_string(hide_password=False))):
            assert c["host"] in ("localhost", "::1") or c["host"].startswith("127."), r
            assert int(c["port"]) == u.port != 5432 and c["dbname"] == u.database, r
    assert n > 200

def test_psql_environment_cannot_redirect():
    from app import db_address as A
    for k in A.ENV_BAD:
        for e in ({}, {OK: "1"}): assert problem(GOOD, {**e, k: "x"}), k

def test_long_names_are_refused():
    assert problem("postgresql://u@127.0.0.1:55442/test" + "x" * 46, {}) is None and problem("postgresql://u@127.0.0.1:55442/test" + "x" * 47, {})

def test_the_guard_has_no_parser_of_its_own():
    src = open(os.path.join(BACKEND, "tests", "db_guard.py")).read()
    assert "urlsplit" not in src and "make_url" not in src and "A.local(" in src

def test_spaces_and_leading_zeros():
    """libpq's URI reader trims or refuses a space; a leading zero can mean octal, or a name to look up (found by vibeloop6)."""
    for c in ("%20", "%C2%A0", "%E3%80%80", "a%20b"):
        for where in ("u:p{}@", "u:{}p@", "u{}:p@", "{}u:p@"): assert problem(f"postgresql+psycopg://{where.format(c)}127.0.0.1:55442/vibeloop_test_x", {}), (where, c)
    for h in ("127.0.0.08", "127.08.0.1", "127.00.00.01", "127.0.0.01", "127.0.0.010", "0127.0.0.1"): assert problem(f"postgresql://u@{h}:55442/test", {}), h

def test_only_three_hosts():
    for h in ("127.0.0.2", "127.1.1.1", "127.9.9.9", "127.255.255.254", "127.0.0.1.", "localhost."): assert problem(f"postgresql://u@{h}:55442/test", {OK: "1"}), h

def test_the_password_that_connects_is_the_one_that_was_written():
    from psycopg.conninfo import conninfo_to_dict, make_conninfo
    from sqlalchemy.engine import make_url
    for pw in ("plain", "p%40s%2Fs%3Aa", "%25%32%30", "%27%22%5C", "a%2Bb+c", "%C3%A9%E0%AE%95"):
        u, why = allowed(f"postgresql://u:{pw}@127.0.0.1:55442/test", {}); assert why is None, pw
        want = make_url(f"postgresql://u:{pw}@127.0.0.1:55442/test").password; kw = u.get_dialect()().create_connect_args(u)[1]; kw.pop("context", None)
        assert conninfo_to_dict(make_conninfo(**kw))["password"] == want == conninfo_to_dict(u.set(drivername="postgresql").render_as_string(hide_password=False))["password"], pw

def test_the_password_survives_in_the_environment():
    e = {"DATABASE_URL": "postgresql://u:p%40s%2Fs@127.0.0.1:55442/test"}; assert apply(e) is None and e["DATABASE_URL"] == "postgresql+psycopg://u:p%40s%2Fs@127.0.0.1:55442/test"
