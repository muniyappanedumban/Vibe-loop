import re
import pytest
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


@pytest.fixture()
def sandbox(monkeypatch):
    import app.sandbox as S
    monkeypatch.setattr(S, "SANDBOX_MONEY", True)
    return S

def money(c, admin): c.put("/admin/money/settings", json={"money": True, "tips": True, "subscriptions": True, "platformFees": True, "holdDays": 0}, headers=admin)


def test_without_sandbox_unconfigured_is_409(client, admin, riya):
    money(client, admin)
    assert client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).status_code == 409
    assert client.get("/admin/demo/status", headers=admin).json()["sandbox"] is False
    assert client.post("/admin/demo/seed", headers=admin).status_code == 409


def test_sandbox_checkout_pay_and_fail(client, admin, riya, sandbox):
    money(client, admin)
    r = client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).json()
    assert r["sandbox"] is True and "provider" not in r and r["testMode"] and "/sandbox/pay/" in r["payUrl"]
    path = r["payUrl"][r["payUrl"].index("/sandbox/"):]
    assert client.get(path.split("?")[0] + "?t=wrong").status_code == 404  # signed link only
    page = client.get(path); assert page.status_code == 200 and "SANDBOX" in page.text and "₹50.00" in page.text
    done = client.post(path, data={"result": "paid"}); assert "Payment successful" in done.text
    db = SessionLocal(); o = db.get(M.Order, r["orderId"]); assert o.status == "paid" and o.test_mode; db.close()
    assert "Already paid" in client.get(path).text
    r2 = client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).json()
    p2 = r2["payUrl"][r2["payUrl"].index("/sandbox/"):]
    assert "Payment failed" in client.post(p2, data={"result": "failed"}).text


def test_sandbox_refund_and_payout_settle(client, admin, riya, sandbox):
    money(client, admin)
    u4 = login(client, "u4@demo.vibeloop.app")
    r = client.post("/money/tips", json={"to": "usr_riya", "amount": 100000}, headers=u4).json()
    client.post(r["payUrl"][r["payUrl"].index("/sandbox/"):], data={"result": "paid"})
    rf = client.post("/admin/money/refunds", json={"orderId": r["orderId"], "amount": 10000}, headers=admin).json()
    sent = client.post(f"/admin/money/refunds/{rf['id']}/send", headers=admin).json()
    assert sent["status"] == "processed" and sent["providerRef"].startswith("SBX-RF-")
    client.put("/me/kyc", json={"legalName": "Riya K", "pan": "ABCDE1234F", "vpa": "riya@okaxis"}, headers=riya)
    client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    client.put("/admin/money/settings", json={"minPayout": 1000}, headers=admin)
    t = client.post("/approvals", headers=riya, json={"action": "payout", "payload": "100"}).json()["token"]
    p = client.post("/payouts", headers=riya, json={"amount": 100, "approvalToken": t}).json()
    at = client.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{p['id']}:approved"}).json()["token"]
    client.post(f"/admin/payouts/{p['id']}/decide", headers=admin, json={"decision": "approved", "approvalToken": at})
    s = client.post(f"/admin/payouts/{p['id']}/send", json={"provider": "sandbox"}, headers=admin).json()
    assert s["status"] == "paid" and s["ref"].startswith("SBX-UTR-")
    assert client.get("/me/earnings", headers=riya).json()["paid"] == 10000


def test_demo_seed_is_idempotent_and_owner_only(client, admin, riya, sandbox):
    assert client.post("/admin/demo/seed", headers=riya).status_code == 403
    r = client.post("/admin/demo/seed", headers=admin).json()
    assert r["ok"] and r["paidOrders"] >= 5 and r["adTopup"] == 1
    assert client.post("/admin/demo/seed", headers=admin).json()["paidOrders"] == 0
    assert client.get("/admin/demo/status", headers=admin).json()["seeded"] is True
    e = client.get("/me/earnings", headers=riya).json()
    assert e["available"] > 0 and e["byKind"].get("tip") and e["byKind"].get("gift") and e["byKind"].get("membership")
    assert client.get("/admin/journal/trial-balance?includeTest=true", headers=admin).json()["balanced"]
    assert client.get("/admin/journal/trial-balance", headers=admin).json()["rows"] == []  # demo money is test mode
    viewer = login(client, "u5@demo.vibeloop.app")
    slot = client.get("/ads/slot?place=feed", headers=viewer).json()
    assert slot["ad"] and slot["ad"]["campaignId"] == "dm_cmp" and slot["ad"]["label"] == "Sponsored"
    assert any(p["id"] == "dm_payout_0" for p in client.get("/admin/payouts", headers=admin).json())


def test_demo_clear_reverses_everything(client, admin, riya, sandbox):
    client.post("/admin/demo/seed", headers=admin)
    assert client.get("/me/earnings", headers=riya).json()["available"] > 0
    r = client.post("/admin/demo/clear", headers=admin).json()
    assert r["ok"] and r["ordersVoided"] >= 5 and r["journalReversed"] >= 5
    assert client.get("/me/earnings", headers=riya).json()["available"] == 0
    tb = client.get("/admin/journal/trial-balance?includeTest=true", headers=admin).json()
    assert tb["balanced"] and all(row["balance"] == 0 for row in tb["rows"])
    assert client.get("/admin/journal/integrity", headers=admin).json()["ok"]
    assert client.get("/ads/slot?place=feed", headers=login(client, "u5@demo.vibeloop.app")).json()["ad"] is None or \
        client.get("/ads/slot?place=feed", headers=login(client, "u5@demo.vibeloop.app")).json()["ad"].get("campaignId") != "dm_cmp"
    st = client.get("/admin/demo/status", headers=admin).json()
    assert st["cleared"] and not st["seeded"]
    assert client.post("/admin/demo/clear", headers=admin).json()["ordersVoided"] == 0  # idempotent


def test_sandbox_never_in_prod(monkeypatch):
    import app.sandbox as S, app.config as cfg
    monkeypatch.setattr(S, "SANDBOX_MONEY", True); monkeypatch.setattr(cfg, "IS_PROD", True)
    assert S.enabled() is False
    from app.config import production_problems
    good = {"DATABASE_URL": "x", "JWT_SECRET": "j" * 40, "APPROVAL_SECRET": "a" * 40, "OTP_SECRET": "o" * 40, "MASTER_KEY": "m" * 44, "CORS_ORIGINS": "https://a.b", "DEMO_OTP": "0", "AI_HASH_KEY": "h" * 40, "PII_INDEX_KEY": "p" * 40}   # + PII_INDEX_KEY (R113, CE)
    assert any("SANDBOX_MONEY" in p for p in production_problems({**good, "SANDBOX_MONEY": "1"}))


def test_sandbox_links_use_routed_host_only(sandbox):
    from starlette.requests import Request
    def req(host, fwd_host=None):
        headers = [(b"host", host.encode())] + ([(b"x-forwarded-host", fwd_host.encode())] if fwd_host else [])
        return Request({"type": "http", "scheme": "http", "server": (host, 80), "path": "/", "headers": headers, "query_string": b""})
    import contextvars
    ctx = contextvars.copy_context()
    def run():
        sandbox.remember_base(req("api-staging.example.in", fwd_host="evil.example"))
        return sandbox.base_url()
    assert ctx.run(run) == "http://api-staging.example.in"
    assert contextvars.copy_context().run(sandbox.base_url) == ""  # never leaks to another request
