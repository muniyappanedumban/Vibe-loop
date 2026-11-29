"""The guard refuses every address that isn't an explicit, local, throwaway test database. No database is used here."""
import os, subprocess, sys
from tests.db_guard import OK, check, problem

GOOD = "postgresql+psycopg://krishna@127.0.0.1:55442/vibeloop_test_x"
BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def test_good_addresses():
    for u in (GOOD, "postgresql://u:p%40ss@localhost:55530/w3_test", "postgresql+psycopg://u@[::1]:5433/test", "postgresql+psycopg://u@127.0.0.1:55442/vibeloop_test_gw0"):
        assert problem(u, {}) is None, u

def test_unset_or_unreadable():
    for u in (None, "", "   ", "sqlite://", "mysql://u@127.0.0.1:55442/test", "postgresql://u@127.0.0.1:notaport/test"): assert problem(u, {}), u

def test_default_server_needs_the_ci_switch():
    for u in ("postgresql+psycopg://localhost:5432/vibeloop_test", "postgresql://u@127.0.0.1:5432/test", "postgresql://u@127.9.9.9:5432/test", "postgresql://[::1]:5432/test"):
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
    for h in ("db", "example.com", "10.0.0.5", "0.0.0.0", "localhost.evil.example", "127.0.0.1.example"): assert problem(f"postgresql://u@{h}:55442/test", {OK: "1"}), h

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
    code = "import sys; sys.modules['app'] = None\nimport tests.conftest"   # the app can't be imported: if the guard lets it through, the error names app, and nothing can connect
    return subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env={"PATH": os.environ.get("PATH", ""), **env}, capture_output=True, text=True, timeout=60)

def test_conftest_stops_before_the_app_is_imported():
    for env in ({}, {"DATABASE_URL": "postgresql+psycopg://localhost/vibeloop_test"}, {"DATABASE_URL": "postgresql+psycopg://localhost:5432/vibeloop_test"}, {"DATABASE_URL": "postgresql://u@127.0.0.1:1/prod"}):
        r = load(**env); assert r.returncode != 0 and "REFUSED" in r.stderr and "'app'" not in r.stderr and "app is None" not in r.stderr, r.stderr

def test_conftest_goes_on_when_the_address_is_fine():
    r = load(DATABASE_URL="postgresql+psycopg://u@127.0.0.1:1/vibeloop_test"); assert r.returncode != 0 and "REFUSED" not in r.stderr and "app" in r.stderr

def test_a_worker_is_refused_before_it_creates_its_database():
    r = load(DATABASE_URL="postgresql+psycopg://localhost:5432/vibeloop_test", PYTEST_XDIST_WORKER="gw0"); assert "REFUSED" in r.stderr and "psycopg" not in r.stderr.replace("postgresql+psycopg", "")
