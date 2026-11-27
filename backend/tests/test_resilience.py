"""EM-21-032 circuit breaker: opens after consecutive failures, fails fast while open, half-open trial, closes on success."""
import httpx, pytest
from app import resilience as R

class Resp:
    def __init__(self, code): self.status_code = code

def test_breaker_opens_fails_fast_and_recovers(monkeypatch):
    R.reset(); calls = []
    def fake(method, url, **kw):
        calls.append(url)
        if fake.mode == "down": raise httpx.ConnectTimeout("timeout")
        return Resp(fake.code)
    fake.mode, fake.code = "down", 200
    monkeypatch.setattr(httpx, "request", fake)
    for m in ("get", "post", "put"): monkeypatch.setattr(httpx, m, lambda url, _m=m.upper(), **k: fake(_m, url, **k))
    for _ in range(R.FAILS):
        with pytest.raises(httpx.HTTPError): R.http.post("https://api.provider.test/x")
    assert R.snapshot()["api.provider.test"]["state"] == "open"
    n = len(calls)
    with pytest.raises(httpx.ConnectError): R.http.get("https://api.provider.test/y")   # fails fast, no network call
    assert len(calls) == n
    assert R.http.get("https://other.test/z").status_code == 200 if (setattr(fake, "mode", "up") or True) else False   # other hosts unaffected
    clock = [R.time.monotonic() + R.COOL + 1]; monkeypatch.setattr(R.time, "monotonic", lambda: clock[0])
    assert R.http.get("https://api.provider.test/y").status_code == 200                # half-open trial succeeds
    assert R.snapshot()["api.provider.test"]["state"] == "closed"

def test_5xx_counts_and_half_open_failure_reopens(monkeypatch):
    R.reset()
    monkeypatch.setattr(httpx, "post", lambda u, **k: Resp(503))
    for _ in range(R.FAILS): R.http.post("https://pay.test/a")
    assert R.snapshot()["pay.test"]["state"] == "open"
    t = [R.time.monotonic() + R.COOL + 1]; monkeypatch.setattr(R.time, "monotonic", lambda: t[0])
    R.http.post("https://pay.test/a")                                                   # trial gets 503 -> open again
    assert R.snapshot()["pay.test"]["state"] == "open"

def test_admin_endpoint(client, admin, riya):
    assert client.get("/admin/observability/breakers", headers=riya).status_code == 403
    assert isinstance(client.get("/admin/observability/breakers", headers=admin).json(), dict)
