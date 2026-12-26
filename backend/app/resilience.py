"""EM-21-032 circuit breakers for outbound provider calls (payments, SMS/email, push, payouts, scanner, media server).

`http` is a drop-in for the `httpx` module functions the providers use (get/post/put/request) with one breaker per host:
  closed    -> normal; a call that raises a network error or returns 5xx counts as a failure
  open      -> after FAILS consecutive failures: calls fail fast for COOL seconds (httpx.ConnectError, which every
               provider already turns into a safe ProviderError), so a dead provider can't tie up API workers
  half-open -> after the cool-down one trial call goes through; success closes, failure re-opens
Per process (each API worker protects itself). State is visible at GET /admin/observability/breakers.

EM-21-030 retries: a call that is safe to repeat is retried up to RETRIES times with jittered exponential backoff
(0.2 s, 0.6 s ...) on a network error or 502/503/504. Safe = GET, or any call that carries an Idempotency-Key header
(payment providers de-duplicate on it). A POST without one is never retried, so nothing is charged or sent twice.
Each attempt passes through the breaker, so retries stop as soon as the breaker opens."""
import random, threading, time
from urllib.parse import urlsplit
import httpx

FAILS = 5
COOL = 30.0
RETRIES = 2
RETRY_STATUS = {502, 503, 504}
_sleep = time.sleep   # tests replace this
_state: dict[str, dict] = {}
ON_ANSWER: list = []      # f(url, ok) after every real call, never slow and never an error (integration_health counts there)
def _said(url, ok: bool):
    for f in ON_ANSWER:
        try: f(str(url), ok)
        except Exception: __import__("logging").getLogger("vibeloop.outside").exception("an outside answer was not counted")
_lock = threading.Lock()


class CircuitOpen(httpx.ConnectError):
    """Raised without any network call while a host's breaker is open; never retried (that would defeat the breaker)."""

def _host(url) -> str: return urlsplit(str(url)).netloc or "?"

def _before(host: str):
    with _lock:
        s = _state.setdefault(host, {"fails": 0, "opened": 0.0, "trial": False, "state": "closed", "lastError": ""})
        if s["state"] == "open":
            if time.monotonic() - s["opened"] < COOL: raise CircuitOpen(f"{host} is unavailable right now (circuit open); try again shortly")
            if s["trial"]: raise CircuitOpen(f"{host} is being retried; try again shortly")
            s["trial"] = True; s["state"] = "half-open"

def _after(host: str, ok: bool, err: str = ""):
    with _lock:
        s = _state[host]
        if ok: s.update(fails=0, state="closed", trial=False); return
        s["fails"] += 1; s["lastError"] = err[:120]; s["trial"] = False
        was = s["state"]
        if was == "half-open" or s["fails"] >= FAILS: s.update(state="open", opened=time.monotonic())
        news = was == "closed" and s["state"] == "open"
    if news:
        from .observability import capture
        capture("service", f"An outside service does not answer: {host}", "", route=host)      # once when it begins, not at every retry

def _safe_to_repeat(method: str, kw: dict) -> bool:
    if method in ("GET", "HEAD"): return True
    return any(k.lower() == "idempotency-key" for k in (kw.get("headers") or {}))

def _call(method: str, url, **kw):
    tries = 1 + (RETRIES if _safe_to_repeat(method, kw) else 0)
    for n in range(tries):
        last = n == tries - 1
        try: r = _once(method, url, **kw)
        except CircuitOpen: raise
        except httpx.HTTPError:
            if last: raise
        else:
            if r.status_code not in RETRY_STATUS or last: return r
        _sleep(0.2 * (3 ** n) * (0.75 + random.random() / 2))   # 0.2 s, 0.6 s ... with jitter

def _once(method: str, url, **kw):
    host = _host(url); _before(host); from .db_held import slow; slow(host)
    fn = {"GET": httpx.get, "POST": httpx.post, "PUT": httpx.put}.get(method)   # same functions callers (and tests) expect
    try: r = fn(url, **kw) if fn else httpx.request(method, url, **kw)
    except httpx.HTTPError as e:
        _after(host, False, type(e).__name__); _said(url, False); raise
    _after(host, r.status_code < 500, f"HTTP {r.status_code}"); _said(url, r.status_code < 500 and r.status_code not in (401, 403))      # 401, 403: it answers, but our key is refused
    return r

class _Http:
    """Module-like: get/post/put/request plus every other httpx attribute (HTTPError, Timeout, ...) passed through."""
    def get(self, url, **kw): return _call("GET", url, **kw)
    def post(self, url, **kw): return _call("POST", url, **kw)
    def put(self, url, **kw): return _call("PUT", url, **kw)
    def request(self, method, url, **kw): return _call(method, url, **kw)
    def __getattr__(self, name): return getattr(httpx, name)

http = _Http()

def snapshot() -> dict[str, dict]:
    now = time.monotonic()
    with _lock:
        return {h: {"state": s["state"], "fails": s["fails"], "lastError": s["lastError"],
                    "retryInSec": max(0, round(COOL - (now - s["opened"]))) if s["state"] == "open" else 0} for h, s in _state.items()}

def reset():
    with _lock: _state.clear()
