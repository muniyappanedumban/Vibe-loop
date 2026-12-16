"""PERF-2 admission limit: beyond MAX_INFLIGHT the API answers 503 at once; exempt paths always pass."""
import asyncio, json
from app.middleware import AdmissionMiddleware

async def slow_app(scope, receive, send):
    await asyncio.sleep(0.2)
    await send({"type": "http.response.start", "status": 200, "headers": []}); await send({"type": "http.response.body", "body": b"ok"})

async def call(mw, path, headers=()):
    out = {}
    async def send(m):
        if m["type"] == "http.response.start": out["status"] = m["status"]; out["headers"] = dict(m["headers"])
        else: out["body"] = m["body"]
    await mw({"type": "http", "path": path, "method": "GET", "headers": list(headers)}, None, send)
    return out

def test_sheds_over_limit_and_exempts_critical_paths():
    mw = AdmissionMiddleware(slow_app, limit=2)
    async def run():
        res = await asyncio.gather(*[call(mw, "/feed") for _ in range(5)], call(mw, "/auth/login"), call(mw, "/webhooks/razorpay"), call(mw, "/health"))
        return res
    res = asyncio.run(run())
    feed = [r["status"] for r in res[:5]]
    assert feed.count(200) == 2 and feed.count(503) == 3
    assert all(r["status"] == 200 for r in res[5:])                       # sign-in, payments, health never shed
    shed = next(r for r in res[:5] if r["status"] == 503)
    assert shed["headers"][b"retry-after"] == b"2" and json.loads(shed["body"])["code"] == "busy" and mw.shed == 3 and mw.inflight == 0

def test_zero_turns_it_off():
    mw = AdmissionMiddleware(slow_app, limit=0)
    async def run(): return await asyncio.gather(*[call(mw, "/feed") for _ in range(5)])
    res = asyncio.run(run())
    assert all(r["status"] == 200 for r in res)

def test_our_app_is_never_told_retry_after():
    """Installed versions show the whole-screen maintenance page on 503 + Retry-After."""
    mw = AdmissionMiddleware(slow_app, limit=1)
    async def run(): return await asyncio.gather(*[call(mw, "/feed", [(b"x-app-version", b"1.0")]) for _ in range(2)])
    shed = next(r for r in asyncio.run(run()) if r["status"] == 503); body = json.loads(shed["body"])
    assert b"retry-after" not in shed["headers"] and body["code"] == "busy" and body["retryIn"] == 2

def test_the_server_setting_is_off_unless_set(monkeypatch):
    monkeypatch.delenv("MAX_INFLIGHT", raising=False); assert AdmissionMiddleware(slow_app).limit == 0
    monkeypatch.setenv("MAX_INFLIGHT", "40"); assert AdmissionMiddleware(slow_app).limit == 40
