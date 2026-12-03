"""PERF-2 admission limit: beyond MAX_INFLIGHT the API answers 503 + Retry-After at once; exempt paths always pass."""
import asyncio, json
from app.middleware import AdmissionMiddleware

async def slow_app(scope, receive, send):
    await asyncio.sleep(0.2)
    await send({"type": "http.response.start", "status": 200, "headers": []}); await send({"type": "http.response.body", "body": b"ok"})

async def call(mw, path):
    out = {}
    async def send(m):
        if m["type"] == "http.response.start": out["status"] = m["status"]; out["headers"] = dict(m["headers"])
    await mw({"type": "http", "path": path, "method": "GET", "headers": []}, None, send)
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
    assert shed["headers"][b"retry-after"] == b"2" and mw.shed == 3 and mw.inflight == 0

def test_zero_turns_it_off():
    mw = AdmissionMiddleware(slow_app, limit=0)
    async def run(): return await asyncio.gather(*[call(mw, "/feed") for _ in range(5)])
    res = asyncio.run(run())
    assert all(r["status"] == 200 for r in res)
