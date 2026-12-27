"""L277 outbound signed webhooks: OFF = 404 and nothing sent; https public address only; secret shown once and kept encrypted;
HMAC signature over "<t>.<body>"; ids only in the body; retried with backoff, then given up; every try in the delivery log."""
import hashlib, hmac, json
import pytest
from app import biz_webhooks as W, models as M
from app.db import SessionLocal
from app.cache import cache
from app.config_resolver import BASE
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


def test_webhooks(client, admin, riya, monkeypatch):
    a, _ = setup(client, admin, riya)
    assert client.get("/business/webhook", headers=riya).status_code == 404                     # OFF
    monkeypatch.setitem(BASE["features"], "bizWebhooks", True); cache.clear()
    assert client.put("/business/webhook", json={"url": "http://shop.example.com/hook", "on": False}, headers=riya).status_code == 400   # https only
    assert client.put("/business/webhook", json={"url": "https://127.0.0.1/hook", "on": False}, headers=riya).status_code == 400        # never inside
    monkeypatch.setattr(W, "_url_problem", lambda url: None)
    assert client.put("/business/webhook", json={"url": "https://shop.example.com/hook", "on": True}, headers=riya).status_code == 400   # no secret yet
    s = client.post("/business/webhook/secret", headers=riya).json()["secret"]; assert s.startswith("whsec_")
    with SessionLocal() as db: assert s not in json.dumps(db.get(M.KV, (W.NS, a["id"])).value)      # kept encrypted
    assert client.put("/business/webhook", json={"url": "https://shop.example.com/hook", "on": True}, headers=riya).json()["on"] is True
    assert "secret" not in client.get("/business/webhook", headers=riya).json()
    with SessionLocal() as db: W.enqueue(db, a["id"], "lead.created", {"leadId": "lead_1", "campaignId": "c", "creativeId": "x", "at": 1}); db.commit()
    got = []
    def ok(url, hdr, body): got.append((url, hdr, body)); return 204
    with SessionLocal() as db: assert W.send_due(db, post=ok) == 1
    url, hdr, body = got[0]; t = int(hdr["X-VibeLoop-Signature"].split(",")[0][2:])
    assert hdr["X-VibeLoop-Signature"].endswith(hmac.new(s.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest())
    assert json.loads(body)["data"] == {"leadId": "lead_1", "campaignId": "c", "creativeId": "x", "at": 1}     # ids only
    with SessionLocal() as db: assert W.send_due(db, post=ok) == 0                                 # delivered once
    client.post("/business/webhook/test", headers=riya)
    bad = lambda url, hdr, body: 500
    import time as T
    now = int(T.time())
    with SessionLocal() as db:
        for i, wait in enumerate((0,) + W.BACKOFF):
            now += wait; assert W.send_due(db, post=bad, now=now) == 0
        assert [r.value["next"] for r in db.scalars(__import__("sqlalchemy").select(M.KV).where(M.KV.ns == W.QNS))] == [W.GIVEN]     # given up after 6 tries, kept for staff
        assert W.send_due(db, post=ok, now=now + 86400) == 0
    assert client.get("/admin/biz-api/hooks", headers=riya).status_code == 403
    [x] = client.get("/admin/biz-api/hooks", headers=admin).json()["items"]; assert (x["org"], x["host"], x["waiting"], x["given"], x["why"]) == (a["id"], "shop.example.com", 0, 1, "500") and "hook\"" not in json.dumps(x)
    assert client.post(f"/admin/biz-api/hooks/{a['id']}/again", json={"reason": "Their shop is up again"}, headers=admin).json()["again"] == 1
    assert client.post(f"/admin/biz-api/hooks/{a['id']}/again", json={"reason": "Their shop is up again"}, headers=admin).status_code == 409
    with SessionLocal() as db:
        k = db.scalars(__import__("sqlalchemy").select(M.KV).where(M.KV.ns == W.QNS)).one(); k.value = {**k.value, "tries": 5, "next": now}; db.commit()
        assert W.send_due(db, post=bad, now=now) == 0 and W.send_due(db, post=ok, now=now + W.KEEP + 1) == 0 and not W._given(db, a["id"])      # kept 14 days, then gone
    log = client.get("/business/webhook", headers=riya).json()["log"]
    assert log[0]["result"].startswith("given up") and any(x["result"].startswith("delivered") for x in log) and len(log) == 8
    monkeypatch.setitem(BASE["features"], "bizWebhooks", False); cache.clear()
    with SessionLocal() as db: W.enqueue(db, a["id"], "lead.created", {}); db.commit(); assert W.send_due(db, post=ok) == 0


def test_a_slow_host_never_holds_the_loop(client, admin, riya, monkeypatch):
    import time as T
    a, _ = setup(client, admin, riya)
    monkeypatch.setitem(BASE["features"], "bizWebhooks", True); cache.clear(); monkeypatch.setattr(W, "_url_problem", lambda url: None)
    client.post("/business/webhook/secret", headers=riya); client.put("/business/webhook", json={"url": "https://slow.example.com/h", "on": True}, headers=riya)
    assert client.post("/business/webhook/test", headers=riya).status_code == 200 and client.post("/business/webhook/test", headers=riya).status_code == 429   # one ping at a time
    with SessionLocal() as db:
        for i in range(12): W.enqueue(db, a["id"], "lead.created", {"leadId": f"l{i}"})
        db.commit()
    calls = []
    def slow(url, hdr, body): calls.append(1); T.sleep(0.3); return 204
    with SessionLocal() as db:
        t = T.monotonic(); W.send_due(db, post=slow, budget_s=1.0); took = T.monotonic() - t
    assert took < 1.0 + 0.3 + 0.5 and len(calls) <= W.PER_ADV      # stops at the budget, and one business gets at most PER_ADV a round
    with SessionLocal() as db: assert W.send_due(db, post=lambda *x: 204) == W.PER_ADV            # the rest wait for the next rounds
