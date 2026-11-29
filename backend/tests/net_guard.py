"""Tests reach this machine only. Any other connection, datagram or name lookup made through Python's socket module is refused, and the test
that was running FAILS at its teardown even when the app swallowed the error. Only host and test are named, never a key or a body.
Installed by conftest before the app is imported. VIBELOOP_TESTS_OUTSIDE=1 switches it off (never in CI).
Not seen: other programs (ffmpeg, curl, a Python we start), C libraries with their own sockets (libpq: tests/db_guard.py allows only a local
database), and code that uses _socket directly. A call from a thread is put down to the test running at that moment. A thread still alive at the end is waited for, 3 s at most in all; what a daemon
thread, or one that lives longer, tries after that is refused too, but nobody is told."""
import errno, ipaddress, os, socket, threading, time, urllib.request
import pytest

OFF = "VIBELOOP_TESTS_OUTSIDE"
hits: list[tuple[str, str]] = []   # (test, host)
_seen = 0
WAIT = 3.0

def local(host) -> bool:
    if host is None: return True
    h = host.decode("ascii", "replace") if isinstance(host, (bytes, bytearray)) else str(host)
    if h.lower() in ("", "localhost"): return True
    try: ip = ipaddress.ip_address(h.split("%")[0])
    except ValueError: return False   # a name, or a number written in another way: not ours
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_loopback or ip.is_unspecified

def _hit(host):
    h = host.decode("ascii", "replace") if isinstance(host, (bytes, bytearray)) else str(host)
    hits.append((os.environ.get("PYTEST_CURRENT_TEST", "(no test running)").rsplit(" (", 1)[0], h[:253]))

def _address(sock, a):
    if sock.family not in (socket.AF_INET, socket.AF_INET6) or not isinstance(a, tuple) or not a: return
    if not local(a[0]): _hit(a[0]); raise ConnectionRefusedError(errno.ECONNREFUSED, f"tests may not reach {a[0]}")

def _wrap_socket(name, address):
    real = getattr(socket.socket, name)
    def guarded(self, *args, **kw):
        a = address(args)
        if a is not None: _address(self, a)
        return real(self, *args, **kw)
    setattr(socket.socket, name, guarded)

def _wrap_lookup(name, arg=lambda a, k: a[0] if a else k.get("host")):
    real = getattr(socket, name)
    def guarded(*args, **kw):
        h = arg(args, kw)
        if str(h).lower() == "testserver": raise socket.gaierror(socket.EAI_NONAME, "the test client is not a server")   # answered here, nothing is asked
        if not local(h): _hit(h); raise socket.gaierror(socket.EAI_NONAME, f"tests may not look up {h}")
        return real(*args, **kw)
    setattr(socket, name, guarded)

def install(env) -> bool:
    if env.get(OFF) == "1": return False
    if getattr(socket, "_vibeloop_guard", False): return True
    socket._vibeloop_guard = True
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"): env.pop(k, None); env.pop(k.lower(), None)   # a proxy on this machine would carry everything out
    if hasattr(urllib.request, "getproxies_macosx_sysconf"): urllib.request.getproxies_macosx_sysconf = lambda: {}
    _wrap_socket("connect", lambda a: a[0] if a else None); _wrap_socket("connect_ex", lambda a: a[0] if a else None)
    _wrap_socket("sendto", lambda a: a[-1] if len(a) > 1 else None)
    _wrap_socket("sendmsg", lambda a: a[3] if len(a) > 3 else None)
    for n in ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr"): _wrap_lookup(n)
    _wrap_lookup("getnameinfo", lambda a, k: a[0][0])
    return True

def new() -> str | None:
    """What was tried since the last time this was asked, or None."""
    global _seen
    got, _seen = hits[_seen:], len(hits)
    if not got: return None
    return "outside network tried: " + ", ".join(sorted({f"{h} ({t})" for t, h in got}))

def require_none():
    """Raised as a plain AssertionError so that it is a failed test, not a skipped one."""
    why = new()
    if why: raise AssertionError(why)


# ---- pytest's hooks, taken over by conftest (and by test_net_guard's own small runs) ----
@pytest.hookimpl(trylast=True)
def pytest_runtest_teardown(item): require_none()   # after the fixtures: also what a swallowed error hid, beside the test's own failure
def pytest_collection_finish(session): require_none()   # while importing
@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session):   # a thread that outlived the last test: the ones the process would wait for anyway are waited for here, at most WAIT seconds
    end = time.monotonic() + WAIT
    for t in threading.enumerate():
        if t not in (threading.current_thread(), threading.main_thread()) and not t.daemon: t.join(max(0, end - time.monotonic()))
    why = new()
    if not why: return
    if hasattr(session.config, "workeroutput"): session.config.workeroutput["outside_network"] = why
    else: session.exitstatus = 1; print("\n" + why)
@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node, error):   # xdist: what a worker said at its end
    why = getattr(node, "workeroutput", {}).get("outside_network")
    if why: hits.append(("(after the last test of a worker)", why))
