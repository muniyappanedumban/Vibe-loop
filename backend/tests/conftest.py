import contextlib, hashlib, os, secrets
import pytest
# Tests import this file as tests.conftest while pytest has loaded it as conftest: it runs twice, and only the first time may set things up.
_first = os.environ.get("VL_CONFTEST_PID") != str(os.getpid()); os.environ["VL_CONFTEST_PID"] = str(os.getpid())
if _first: os.environ["SEED_PASSWORD"] = "Aa1" + secrets.token_urlsafe(24)      # new every run; never a fixed value
from tests.db_guard import apply as _guard
if _refused := _guard(os.environ): pytest.exit(_refused, returncode=4)   # before the app is imported or anything connects
os.environ.setdefault("REQUEST_TIMEOUT_SEC", "240")      # the first request of a cold process took longer than the 30 s of the real server while this Mac was full: a 504 that said nothing about the code
os.environ["RANK_COUNTS_SEC"] = "0"      # a test that reacts and looks at the order at once sees its own reaction
os.environ.setdefault("SANDBOX_MONEY", "0")  # tests exercise the real "not configured" paths; sandbox tests switch it on explicitly
# Parallel runs (pytest -n N): every xdist worker gets its own database (<name>_gw0, _gw1, …) so the per-test
# drop/create/seed in the `client` fixture never races another worker. Created on first use; tables come from create_all.
if _first and os.environ.get("PYTEST_XDIST_WORKER"):
    from sqlalchemy.engine import make_url
    _u = make_url(os.environ["DATABASE_URL"]); _name = f"{_u.database}_{os.environ['PYTEST_XDIST_WORKER']}"
    import psycopg
    with psycopg.connect(_u.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False), autocommit=True) as _c:
        if not _c.execute("select 1 from pg_database where datname = %s", (_name,)).fetchone():
            _c.execute(f'create database "{_name}"')
    os.environ["DATABASE_URL"] = _u.set(database=_name).render_as_string(hide_password=False)
    # ... and its own folder for photos and videos: with one folder for all, a test that looks at what is lying there saw the file another worker had just saved (26 Dec)
    import tempfile
    os.environ["MEDIA_DIR"] = os.path.realpath(tempfile.mkdtemp(prefix=f"vl_media_{os.environ['PYTEST_XDIST_WORKER']}_"))      # the real path: on a Mac /var is a link, and a link out of the folder is refused
from fastapi.testclient import TestClient
from app import seed
from app.main import app
# Tests never reach the real Expo. Sends run on a background pool, so a push that a test doesn't stub went out for real, and Expo answers
# "DeviceNotRegistered" for the made-up tokens, which makes push.py delete them in the middle of a test (test_push_session::test_theft failed so in CI,
# depending on timing). Here every unstubbed send fails at once, as on a machine without a network. Tests that stub httpx.post are unchanged.
from app import push as _push
_push.EXPO_URL = _push.RECEIPT_URL = "http://127.0.0.1:9/no-expo-in-tests"
# Tests never ask a real model. An unstubbed question to RAJI went to the Ollama of the computer the tests ran on: a 3 GB model was loaded for it (26 Dec), each answer
# took 20 seconds and depended on the machine. Port 11434 is closed here, as on GitHub; a test that wants an answer gives its own.
import socket as _socket
if _first:
    _connect = _socket.create_connection
    def _no_model(address, *a, **k):
        if address[1] == 11434: raise ConnectionRefusedError("no real model server in tests")
        return _connect(address, *a, **k)
    _socket.create_connection = _no_model

from app import security as _security
class _QuickHash:
    """Every test signs somebody in. Here a password costs one round instead of 600,000; the app's own number is proven by test_one_list_server_rows (row 1520)."""
    def __getattr__(self, n): return getattr(hashlib, n)
    def pbkdf2_hmac(self, name, pw, salt, rounds): return hashlib.pbkdf2_hmac(name, pw, salt, 1 if rounds >= 290_000 else rounds)
_security.hashlib = _QuickHash()

@contextlib.contextmanager
def one_loop(c):
    """For tests with thousands of requests: the client keeps one event loop and its threads, instead of new ones for every request."""
    from anyio.from_thread import start_blocking_portal
    with start_blocking_portal() as p:
        c.portal = p
        try: yield c
        finally: c.portal = None

@pytest.fixture()
def client():
    from app.ratelimit import limiter
    from app.cache import cache
    _join_background_scans()
    _reset_db(); limiter.reset(); cache.clear(); __import__("app.feed_scale", fromlist=["x"]).reset_publish_throttle()
    from app import ato; ato.reset()   # ATO counters are process memory: one test's wrong passwords must not lock later sign-ins
    return TestClient(app)

@pytest.fixture(autouse=True)
def _money_out_on(request, monkeypatch):
    """Payouts, paid Loops and Earn are OFF in the code since 27 Dec (config_resolver.MONEY_OFF; test_money_starts_off.py proves it with the real values).
    The tests of those parts were written with them on, so every other module runs with them on, as before."""
    if getattr(request.module, "REAL_MONEY_DEFAULTS", False): return
    from app.config_resolver import BASE, MONEY_OFF
    for k in MONEY_OFF: monkeypatch.setitem(BASE["features"], k, True)

_ADS_MODULES: dict[str, bool] = {}

@pytest.fixture(autouse=True)
def _ads_manager_on(request, monkeypatch):
    """R67: the Ads Manager master is OFF by default (test_r67_ads_master proves it and its 403s). Only the test modules that call the
    Ads Manager's own routes (/business/…) run with it on; every other module, the switch and default scans included, sees the real
    OFF default (vibeloop6's review)."""
    f = getattr(request.module, "__file__", "") or ""
    if f not in _ADS_MODULES:
        src = open(f, encoding="utf-8").read()
        # also modules that reach /business/ only through a helper of these files (develop's hiring/enquiry/buzz/marketplace tests, 2 Dec merge)
        helpers = ("tests.test_hiring import", "tests.test_org import", "tests.test_adworks import", "tests.test_ad_zones import")
        _ADS_MODULES[f] = (not f.endswith("test_r67_ads_master.py")) and ("/business/" in src or any(h in src for h in helpers))
    if _ADS_MODULES[f]:
        from app.config_resolver import BASE
        monkeypatch.setitem(BASE["features"], "adsManager", True); monkeypatch.setitem(BASE["features"], "partnerships", True); monkeypatch.setitem(BASE["features"], "adworks.measure", True); monkeypatch.setitem(BASE["features"], "adworks.teamRoles", True)      # test_ads_parts_closed proves it OFF

@pytest.fixture(autouse=True)
def _business_master_on(request, monkeypatch):
    """features.loopvibBusiness (owner 14 Dec) is the master of every business part and OFF by default. Each part's own tests still decide
    with the part's own switch, as before, so the master is ON for them; tests/test_business_master.py proves it OFF (same way as the Ads master above)."""
    if not (getattr(request.module, "__file__", "") or "").endswith(("test_business_master.py", "test_app_feature_keys.py", "test_released_defaults.py")):
        from app.config_resolver import BASE
        monkeypatch.setitem(BASE["features"], "loopvibBusiness", True)

@pytest.fixture(autouse=True)
def _payments_active(request, monkeypatch):
    """features.payments (owner 17 Dec) is the main switch of every payment and OFF by default. The tests of one kind of payment are about that kind, so it is ON for them;
    tests/test_join_fee.py and the default scans see the real OFF."""
    if not (getattr(request.module, "__file__", "") or "").endswith(("test_join_fee.py", "test_join_old_accounts.py", "test_pay_shown.py", "test_app_feature_keys.py", "test_released_defaults.py", "test_switches_closed.py")):
        from app.config_resolver import BASE
        monkeypatch.setitem(BASE["features"], "payments", True)

@pytest.fixture(autouse=True)
def _base_change_clears_config_cache(monkeypatch):
    """CI 47907896460 (block_newer test_loop[False], travel test_one_account_closed_and_open_again): a test turns a switch on in BASE after
    the client fixture cleared the config cache, but a thread left from an earlier test (or anything else) may have resolved the config for
    another viewer slab in between. That entry was built from the old BASE and is served for CONFIG_CACHE_TTL_SEC, so one person sees the
    switch off and another on. In production BASE never changes at run time and every config write invalidates the cache; here a test's change
    to BASE does the same (bg vibeloop4)."""
    from app.config_resolver import BASE
    from app.cache import cache
    real = monkeypatch.setitem
    def setitem(dic, name, value):
        real(dic, name, value)
        if dic is BASE or any(dic is v for v in BASE.values()): cache.clear()
    monkeypatch.setitem = setitem


@pytest.fixture(autouse=True)
def _raji_door_starts_fresh():
    """RAJI's model door (rji_gateway) keeps its queue, its short private cache and its rest after failures in memory: none of it may reach the next test."""
    from app import rji_gateway
    rji_gateway.reset()


@pytest.fixture(autouse=True)
def _no_expo(monkeypatch):
    """Nothing goes to Expo from any test: its URL answers here (empty tickets), and sends run inline so none outlives this stub on push.POOL.
    Any other URL goes to the real httpx.post (the outbound guard still refuses it). A test that looks at what was sent sets its own post over this one."""
    from app import push
    real = push.httpx.post
    class R: status_code = 200; text = ""; json = staticmethod(lambda: {"data": []})
    monkeypatch.setattr(push.httpx, "post", lambda url, *a, **k: R() if str(url).startswith("https://exp.host/") else real(url, *a, **k))
    monkeypatch.setattr(push, "SYNC", True)

def _short_aside():
    """Safe Arrival's late Notices (safe_arrival.later_aside) wait up to two minutes on a daemon thread: here eight tries, on a thread with a name, so that it can be joined."""
    import threading
    from app import safe_arrival as SA
    real = SA.later
    SA.later = lambda db, items, tries=5, pause=0.2: real(db, items, min(tries, ASIDE_TRIES), pause)
    SA._aside = lambda f: threading.Thread(target=f, daemon=True, name="sa_aside").start()

ASIDE_TRIES = 8
_short_aside()

def _join_background_scans(timeout: float = 30.0):
    """FLAKE-1: an upload in the previous test may have started routes_trust._scan_async (daemon thread, sleeps 0.5 s
    then writes media_files/spam flags). If it is still running, its open transaction holds row locks and the next
    seed.run(reset=True) DROP TABLE waits until statement_timeout. Wait for those threads to finish first."""
    import threading
    for t in threading.enumerate():
        if t is not threading.current_thread() and ("_scan_async" in t.name or t.name == "sa_aside"): t.join(timeout)
    _drain_push_pool()
    _sockets_over()
    _end_left_transactions()

def _sockets_over(timeout: float = 15.0):
    """PR 660, part 4 (vibeloop9): when a socket closes, a thread writes "offline" and last seen a moment later. The reset below ended its connection in the middle, the thread
    tried again 5 s later, and u1 "was seen" in the middle of the next test. So: wait until everybody who left has been written, before the tables are emptied."""
    import time
    from app.realtime import hub
    gone = lambda: hub.todo or {u for u in {*hub.added, *hub.said} if not hub.online_local(u)}
    end = time.monotonic() + timeout
    while gone() and time.monotonic() < end: hub.wake.set(); time.sleep(0.02)      # woken: what failed is tried again now, not in 5 s

def _end_other_backends() -> int:
    """Shard 7 on 8b2f708a2 (vibeloop1): a background thread that is busy or only briefly idle (vl-rt-state) still held a lock that DROP TABLE waited on
    until statement_timeout; _end_left_transactions ends only those idle in a transaction for 2 s. Here, right before the reset, EVERY other connection
    to THIS test database is ended: each xdist worker has its own database (_gwN), so these are only this process's own threads and pool. Test-only."""
    from sqlalchemy import text
    from app.db import engine
    if engine.dialect.name != "postgresql": return 0
    engine.dispose()      # this process's pooled connections close cleanly first; a thread that still holds one is ended below
    with engine.connect() as c:
        n = len(c.execute(text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = current_database() AND usename = current_user AND pid <> pg_backend_pid()")).all())
        c.commit()
    engine.dispose(); return n

_MADE = {"shape": None}      # what the tables looked like when this process last made all of them

def _shape(c) -> str | None:
    """One word for every table, column, index, rule, trigger and function: any change a test makes to them changes it. None: this user may not switch triggers off, so tables are always made anew."""
    return c.exec_driver_sql("""SELECT CASE WHEN (SELECT rolsuper FROM pg_roles WHERE rolname = current_user) THEN md5(string_agg(x, ',' ORDER BY x)) END FROM (
        SELECT concat_ws(' ', 'table', oid, relname, relkind, relnatts, relrowsecurity, reloptions::text) FROM pg_class WHERE relnamespace = 'public'::regnamespace
        UNION ALL SELECT concat_ws(' ', 'column', attrelid, attnum, attname, atttypid, atttypmod, attnotnull, atthasdef, attisdropped) FROM pg_attribute WHERE attnum > 0 AND attrelid IN (SELECT oid FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r')
        UNION ALL SELECT concat_ws(' ', 'rule', oid, conname) FROM pg_constraint WHERE connamespace = 'public'::regnamespace
        UNION ALL SELECT concat_ws(' ', 'trigger', oid, tgname, tgenabled) FROM pg_trigger WHERE NOT tgisinternal
        UNION ALL SELECT concat_ws(' ', 'function', oid, proname, md5(prosrc)) FROM pg_proc WHERE pronamespace = 'public'::regnamespace) q(x)""").scalar()

def _empty(c):
    """Every row goes, every counter starts again, the tables stay: 0.1 s, where dropping and making 454 tables took 3 to 8 s before every test (26 Dec). Afterwards a table is
    as if it were just made: no pages (VACUUM gives them back, so rows are found in the order a test writes them), no size and no statistics for the planner."""
    c.exec_driver_sql("SELECT setval(s.seqrelid::regclass, s.seqstart, false) FROM pg_sequence s JOIN pg_class c ON c.oid = s.seqrelid WHERE c.relnamespace = 'public'::regnamespace AND pg_sequence_last_value(s.seqrelid) IS NOT NULL")
    used = c.exec_driver_sql("SELECT oid, oid::regclass::text FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r' AND relname <> 'alembic_version' AND pg_relation_size(oid) > 0").all()
    if not used: return
    ids, names = ", ".join(str(i) for i, _ in used), [n for _, n in used]
    c.exec_driver_sql("BEGIN; SET LOCAL session_replication_role = replica; " + " ".join(f"DELETE FROM {n};" for n in names) + " COMMIT")
    c.exec_driver_sql(f"VACUUM (TRUNCATE) {', '.join(names)}")
    c.exec_driver_sql(f"UPDATE pg_class SET reltuples = -1 WHERE oid IN ({ids}); DELETE FROM pg_statistic WHERE starelid IN ({ids})")

def _fresh_tables():
    """The demo database as at the start: made anew the first time and after a test that changed a table, else only emptied and filled."""
    from app.db import engine
    if engine.dialect.name != "postgresql": return seed.run(reset=True)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
        if same := _MADE["shape"] is not None and _shape(c) == _MADE["shape"]: _empty(c)
    if same: return seed.fill()
    seed.run(reset=True)
    with engine.connect() as c: _MADE["shape"] = _shape(c)

def _reset_db(tries: int = 3):
    """_fresh_tables() with nothing else holding a lock on this test database. A background thread may connect again between the ending and the
    DROP: a reset cancelled by statement_timeout ends the others again and tries once more (at most `tries`), so the failure is never silent."""
    from sqlalchemy.exc import OperationalError
    for i in range(tries):
        _end_other_backends()
        try: _fresh_tables(); return
        except OperationalError as e:
            if i == tries - 1 or "statement timeout" not in str(e) and "canceling statement" not in str(e): raise
            import sys; print(f"conftest: the reset waited on a lock ({str(e).splitlines()[0][:160]}); ending the other connections and trying again", file=sys.stderr)

def _end_left_transactions(idle_sec: int = 2):
    """C1 full run (device_codes_live x4): a thread an earlier test started and gave up on (join with a timeout) can still hold an open transaction
    on kv, and seed.run's DROP TABLE then waits until statement_timeout. In THIS test database only, a connection left idle inside a transaction
    for more than `idle_sec` is ended. Each one is named on stderr with its last statement, so the leak stays visible; VL_FAIL_ON_LEAK=1 makes it fail instead (to hunt one down)."""
    import sys
    from sqlalchemy import text
    from app.db import engine
    if engine.dialect.name != "postgresql": return
    with engine.connect() as c:
        ended = c.execute(text("SELECT left(query, 300), pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid()"
                               " AND state LIKE 'idle in transaction%' AND now() - state_change > make_interval(secs => :s)"), {"s": idle_sec}).all()
        c.commit()
    others = None
    with engine.connect() as c:      # anything else still connected to this test database: named, so a lock that isn't "idle in transaction" can be traced too
        others = c.execute(text("SELECT state, wait_event_type, now() - state_change, left(query, 200) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid()"
                                " AND state <> 'idle'")).all()
    for st, w, age, q in others or []: print(f"conftest: still open before the reset: {st} {w or ''} for {age}: {q}", file=sys.stderr)
    if not ended: return
    import os
    where = os.environ.get("PYTEST_CURRENT_TEST", "?")      # the test about to start; the leak is from the one before it on this worker
    for q, _ in ended: print(f"conftest: ended a transaction left open before {where}; its last statement: {q}", file=sys.stderr)
    if os.environ.get("VL_FAIL_ON_LEAK") == "1": pytest.fail(f"{len(ended)} transaction(s) left open before {where}: see stderr")

def _drain_push_pool(timeout: float | None = None):
    """A push the previous test queued (push.POOL, not SYNC) may still be writing push_sends or reading tokens: its transaction would race this test's
    rows and hold locks against seed.run's DROP TABLE. Wait until every job queued before now has ended: one waiting job per worker, all of them must run
    at once, which only happens when no earlier job is left (the queue is first in, first out). Nothing is cancelled and nothing is sent."""
    import threading
    from app import push
    timeout = timeout or push.RECEIPT_DELAY_SEC + 40   # a receipts job sleeps that long, then Expo has 10 s; never fail while one is still in its wait
    n = push.POOL._max_workers; gate = threading.Barrier(n + 1)
    jobs = [push.POOL.submit(gate.wait, timeout) for _ in range(n)]
    try: gate.wait(timeout)
    except threading.BrokenBarrierError:
        gate.abort(); pytest.fail(f"the push pool didn't come free within {timeout:g} s: a job of an earlier test is still running")
    for j in jobs: j.result(timeout)

def login(c, email):
    r = c.post("/auth/login", json={"email": email, "password": seed.DEMO_PASSWORD}); assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
SEED_ADULTS = ("usr_riya", "u1", "u2", "u3", "u4", "u5", "u6", "m1", "m2", "m3")
@pytest.fixture()
def dated(client):
    """The demo people with a date of birth, for the files that name this fixture. The seed has none on purpose: nobody there is known to be an adult."""
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db:
        for i in SEED_ADULTS:
            if u := db.get(M.User, i): u.profile = {**(u.profile or {}), "birthDate": "1995-01-01", "teen": False}
        db.commit()
@pytest.fixture()
def riya(client): return login(client, "riya@vibeloop.app")
@pytest.fixture()
def admin(client): return login(client, "admin@vibeloop.app")


def plans_on(c, admin):
    """The seeded demo plans (₹99 Backstage, ₹299 Creator Pro) start OFF — sandbox items until an admin turns them on
    (pricing audit P-03). Tests that sell plans switch them on through the real admin endpoint."""
    ps = c.get("/admin/money/plans", headers=admin).json()
    r = c.put("/admin/money/plans", headers=admin, json=[{**{k: p[k] for k in ("id", "name", "perks", "period", "prices", "sort")}, "active": True} for p in ps])
    if r.status_code == 202: plan_approved(c, r)   # turning a plan on needs a second person
    else: assert r.status_code == 200, r.text


def plan_approved(c, r):
    """Someone else approves the plan change `r` asked for; u5 is borrowed for it and gets their own role back.
    The owner's own change is saved at once (26 Dec 2026) while maker-checker is off: then there is nothing to approve."""
    if r.status_code == 200: return r.json()
    from app import models as M
    from app.db import SessionLocal
    from tests.test_price_book import second
    with SessionLocal() as db: was = db.get(M.User, "u5").role
    try: return second(c, r)
    finally:
        with SessionLocal() as db: db.get(M.User, "u5").role = was; db.commit()


# With TEST_HISTORY=<file>, every result is kept with the code it ran on; scripts/find_unreliable_tests.py reads it.
_hist: dict = {}

def _code() -> str | None:
    """The commit, or None when tracked files are changed: those results can't be compared."""
    import subprocess
    git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, cwd=os.path.dirname(__file__), timeout=60)
    try: head, dirty = git("rev-parse", "HEAD"), git("status", "--porcelain", "-uno")
    except (OSError, subprocess.TimeoutExpired): return None
    return head.stdout.strip() if head.returncode == 0 == dirty.returncode and not dirty.stdout.strip() else None

def pytest_runtest_logreport(report):
    if not os.environ.get("TEST_HISTORY") or os.environ.get("PYTEST_XDIST_WORKER"): return  # with xdist the main process reports for all
    if "code" not in _hist: _hist["code"] = _code()
    if not _hist["code"] or report.skipped or not (report.when == "call" or report.failed): return
    import json
    with open(os.environ["TEST_HISTORY"], "a", encoding="utf-8") as f: f.write(json.dumps({"test": report.nodeid, "code": _hist["code"], "ok": report.passed}) + "\n")


# ---- R187 (vibeloop1, 8 Dec): in CI a missing FFmpeg is a failure, never a quiet skip ----
# The real-FFmpeg tests (cuts, exports, renders) skip on a machine without ffmpeg. In CI (CI=true, as GitHub sets it) that skip would hide
# a regression: an exported video out of sync showed only because CI's ffmpeg ran (771506094). Any skip whose reason names ffmpeg or
# ffprobe becomes a failure there, whether it came from a skipif marker or from pytest.skip() in the test. Elsewhere nothing changes.
def _ffmpeg_skip_is_a_failure(report) -> bool:
    import shutil
    if not report.skipped or os.environ.get("CI", "").lower() not in ("true", "1"): return False
    if shutil.which("ffmpeg") and shutil.which("ffprobe"): return False
    why = str(report.longrepr[2] if isinstance(report.longrepr, tuple) and len(report.longrepr) == 3 else report.longrepr).lower()
    return "ffmpeg" in why or "ffprobe" in why


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    out = yield
    report = out.get_result()
    if _ffmpeg_skip_is_a_failure(report):
        report.outcome = "failed"
        report.longrepr = f"{item.nodeid}: skipped for a missing ffmpeg/ffprobe in CI (CI=true). Install ffmpeg in the workflow; a skip here would hide a video regression."


@pytest.fixture(autouse=True)
def _cash_open(request, monkeypatch):
    """Cash is OFF at the start (owner, 17 Dec) and has its own switches and highest amount. Tests of orders are about the order, so it is open for them; the tests of the rule itself set their own."""
    from app import money_pauses as MP
    from app.config_resolver import BASE
    if hasattr(MP, "cash_most") and not (getattr(request.module, "__file__", "") or "").endswith(("test_gate_calls.py", "test_home_services.py", "test_join_fee.py", "test_join_old_accounts.py", "test_pay_shown.py", "test_app_feature_keys.py", "test_released_defaults.py", "test_switches_closed.py")):
        for k in ("cashDelivery", "cashDriver"): monkeypatch.setitem(BASE["features"], k, True)
        monkeypatch.setattr(MP, "cash_most", lambda db: {k: 10**9 for k in MP.CASH})
