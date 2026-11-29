"""The guard itself. Each case tries something outside in the way the app's libraries do; DB-free, also runnable as `python -m tests.test_net_guard`."""
import os, socket, threading
from contextlib import contextmanager
from tests import net_guard as G

@contextmanager
def refused(host):
    """The attempt is recorded for this host; the record is taken out again so this test doesn't fail at teardown."""
    n = len(G.hits)
    try: yield
    except Exception: pass   # the app would swallow it too
    got = [h for _, h in G.hits[n:]]; del G.hits[n:]
    assert host in got, f"not seen: {host}, saw {got}"

IP = "192.0.2.1"   # a documentation address: nobody's
def _s(kind=socket.SOCK_STREAM):
    s = socket.socket(socket.AF_INET, kind); s.settimeout(0.2); return s

def test_connect():
    with _s() as s, refused(IP): s.connect((IP, 80))
def test_connect_ex():
    with _s() as s, refused(IP): s.connect_ex((IP, 80))
def test_sendto():
    with _s(socket.SOCK_DGRAM) as s, refused(IP): s.sendto(b"x", (IP, 53))
def test_sendto_with_flags():
    with _s(socket.SOCK_DGRAM) as s, refused(IP): s.sendto(b"x", 0, (IP, 53))
def test_sendmsg():
    with _s(socket.SOCK_DGRAM) as s, refused(IP): s.sendmsg([b"x"], [], 0, (IP, 53))
def test_lookups():
    for f in (lambda h: socket.getaddrinfo(h, 80), lambda h: socket.getaddrinfo(host=h, port=80), socket.gethostbyname, socket.gethostbyname_ex, socket.gethostbyaddr):
        with refused("a.invalid"): f("a.invalid")
    with refused(IP): socket.getnameinfo((IP, 80), 0)
    with refused("b.invalid"): socket.getaddrinfo(b"b.invalid", 80)
def test_numbers_written_differently():
    for h in ("3221225985", "0300.0.2.1", "::ffff:192.0.2.1", "0x7f000001"): assert not G.local(h), h
def test_urllib():
    import urllib.request
    with refused("a.invalid"): urllib.request.urlopen("http://a.invalid/", timeout=1)
def test_httpx():
    import httpx
    with refused("a.invalid"): httpx.get("http://a.invalid/", timeout=1)
def test_httpx_async():
    import asyncio, httpx
    async def go():
        async with httpx.AsyncClient() as c: await c.get("http://a.invalid/", timeout=1)
    with refused("a.invalid"): asyncio.run(go())
def test_boto():
    try: import boto3
    except ImportError: import pytest; pytest.skip("boto3 isn't installed")
    from botocore.config import Config
    c = boto3.client("s3", region_name="ap-south-1", endpoint_url="http://a.invalid", aws_access_key_id="x", aws_secret_access_key="x", config=Config(retries={"max_attempts": 0}, connect_timeout=1))
    with refused("a.invalid"): c.list_buckets()
def test_requests():
    try: import requests
    except ImportError: import pytest; pytest.skip("requests isn't installed")
    with refused("a.invalid"): requests.get("http://a.invalid/", timeout=1)
def test_smtplib():
    import smtplib
    with refused("a.invalid"): smtplib.SMTP("a.invalid", 25, timeout=1)
def test_in_a_thread():
    with refused(IP):
        def go():
            try:
                with _s() as s: s.connect_ex((IP, 80))
            except OSError: pass
        t = threading.Thread(target=go); t.start(); t.join()
def test_a_proxy_is_not_used():
    import urllib.request
    env = {"HTTPS_PROXY": "http://127.0.0.1:9", "all_proxy": "x", "KEEP": "1"}; flag = socket._vibeloop_guard
    saved = {n: getattr(socket, n) for n in ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr", "getnameinfo")}; meth = {n: getattr(socket.socket, n) for n in ("connect", "connect_ex", "sendto", "sendmsg")}
    try: socket._vibeloop_guard = False; G.install(env)
    finally:
        socket._vibeloop_guard = flag
        for n, f in saved.items(): setattr(socket, n, f)
        for n, f in meth.items(): setattr(socket.socket, n, f)
    assert env == {"KEEP": "1"} and not set(urllib.request.getproxies()) - {"no"}   # NO_PROXY sends nothing anywhere
    f = getattr(urllib.request, "getproxies_macosx_sysconf", None); assert f is None or f.__module__ == G.__name__   # also on a Mac without a proxy
def test_this_machine_works():
    n = len(G.hits)
    with socket.socket() as srv:
        srv.bind(("127.0.0.1", 0)); srv.listen(); port = srv.getsockname()[1]
        for h in ("127.0.0.1", "localhost"): socket.create_connection((h, port), 2).close()
    a, b = socket.socketpair(); a.send(b"x"); assert b.recv(1) == b"x"; a.close(); b.close()
    for h in (None, "", "LOCALHOST", "::1", "127.9.9.9", "::ffff:127.0.0.1", b"localhost", "0.0.0.0"): assert G.local(h), h
    assert len(G.hits) == n
def test_the_test_client_is_answered_here():
    n = len(G.hits)
    try: socket.getaddrinfo("testserver", 80); raise RuntimeError("answered")
    except socket.gaierror: pass
    assert len(G.hits) == n
def test_a_swallowed_attempt_fails_its_test_and_names_only_host_and_test():
    n = len(G.hits)
    try: socket.create_connection(("c.invalid", 443), 1)
    except OSError: pass
    try: G.require_none(); ok = False
    except AssertionError as e: ok = True; msg = str(e)
    assert ok and "c.invalid" in msg and "443" not in msg
    G.require_none()   # said once, not again for the next test
    del G.hits[n:]; G._seen = n
def test_a_test_that_expects_the_refusal_fails_too():
    """pytest.raises around an outside call doesn't make it allowed."""
    import pytest
    n = len(G.hits)
    with pytest.raises(OSError): socket.create_connection(("d.invalid", 443), 1)
    try: G.require_none(); msg = None
    except AssertionError as e: msg = str(e)
    assert msg and "d.invalid" in msg; del G.hits[n:]; G._seen = n

# ---- the hooks, in small pytest runs of their own: no conftest, no app, no database ----
OUT = "    try: socket.create_connection(('%s', 443), 1)\n    except OSError: pass\n"
def small_run(tmp_path, body, *args):
    import subprocess, sys
    (tmp_path / "test_x.py").write_text("import os, socket, threading, time, pytest\nfrom tests import net_guard\nnet_guard.install(os.environ)\n" + body)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST", "VIBELOOP_TESTS"))} | {"PYTHONPATH": os.pathsep.join([os.path.dirname(os.path.dirname(os.path.abspath(__file__))), str(tmp_path)])}
    r = subprocess.run([sys.executable, "-m", "pytest", "-p", "tests.net_guard", "--noconftest", "-p", "no:cacheprovider", "-q", "--rootdir", str(tmp_path), *args, str(tmp_path / "test_x.py")], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr
def test_run_allowed_is_green(tmp_path): assert small_run(tmp_path, "def test_a():\n    a, b = socket.socketpair(); a.close(); b.close()\n")[0] == 0
def test_run_swallowed_is_red(tmp_path): rc, o = small_run(tmp_path, "def test_a():\n" + OUT % "e1.invalid" + "def test_b(): pass\n"); assert rc == 1 and "e1.invalid" in o and "test_a" in o and "1 error" in o and "2 passed" in o
def test_run_expected_is_red(tmp_path): rc, o = small_run(tmp_path, "def test_a():\n    with pytest.raises(OSError): socket.create_connection(('e2.invalid', 443), 1)\n"); assert rc == 1 and "e2.invalid" in o
def test_run_shows_both_reasons(tmp_path): rc, o = small_run(tmp_path, "def test_a():\n" + OUT % "e3.invalid" + "    assert 'mine' == 'other'\n"); assert rc == 1 and "e3.invalid" in o and "'mine' == 'other'" in o and "1 failed" in o and "1 error" in o
def test_run_import_is_red(tmp_path): rc, o = small_run(tmp_path, "try: socket.create_connection(('e4.invalid', 443), 1)\nexcept OSError: pass\ndef test_a(): pass\n"); assert rc != 0 and "e4.invalid" in o
LATE = "def test_a():\n    def go():\n        time.sleep(0.5)\n        try: socket.create_connection(('e5.invalid', 443), 1)\n        except OSError: pass\n    threading.Thread(target=go).start()\n"
def test_run_fixture_teardown_is_red(tmp_path): rc, o = small_run(tmp_path, "@pytest.fixture\ndef f():\n    yield\n" + OUT % "e6.invalid" + "def test_a(f): pass\n"); assert rc == 1 and "e6.invalid" in o
def late(tmp_path):
    (tmp_path / "late.py").write_text("import pytest, time\n@pytest.hookimpl(tryfirst=True)\ndef pytest_sessionfinish(session): time.sleep(1)\n")
    return LATE
def test_run_after_the_last_test_is_red(tmp_path): rc, o = small_run(tmp_path, late(tmp_path), "-p", "late"); assert rc == 1 and "e5.invalid" in o
def test_run_after_the_last_test_of_a_worker_is_red(tmp_path):
    import pytest; pytest.importorskip("xdist"); rc, o = small_run(tmp_path, late(tmp_path), "-p", "late", "-n", "2"); assert rc == 1 and "e5.invalid" in o
def test_run_nothing_waits_but_the_thread(tmp_path): rc, o = small_run(tmp_path, LATE); assert rc == 1 and "e5.invalid" in o      # without the plugin that keeps the session open
def test_run_nothing_waits_but_the_thread_in_a_worker(tmp_path):
    import pytest; pytest.importorskip("xdist"); rc, o = small_run(tmp_path, LATE, "-n", "2"); assert rc == 1 and "e5.invalid" in o
def test_run_a_thread_that_never_ends_does_not_hold_the_run(tmp_path):
    import time
    t0 = time.monotonic(); rc, o = small_run(tmp_path, "def test_a(): threading.Thread(target=time.sleep, args=(9,), daemon=True).start()\n"); assert rc == 0 and time.monotonic() - t0 < 8
def test_run_swallowed_in_a_worker_is_red(tmp_path):
    import pytest; pytest.importorskip("xdist"); rc, o = small_run(tmp_path, "def test_a():\n" + OUT % "e7.invalid", "-n", "2"); assert rc == 1 and "e7.invalid" in o

def test_off_only_when_asked():
    assert G.install({G.OFF: "1"}) is False and G.install({G.OFF: "0"}) is True and G.install({}) is True

if __name__ == "__main__":
    G.install(os.environ); bad = 0
    for k, f in list(globals().items()):
        if k.startswith("test_") and not k.startswith("test_run_"):   # those start pytest
            try: f(); print("ok", k)
            except BaseException as e:
                if type(e).__name__ == "Skipped": print("SKIPPED", k, e); continue
                bad += 1; print("FAIL", k, type(e).__name__, e)
    raise SystemExit(bad > 0)
