from app.db import SessionLocal
from app import models as M
from app.providers import razorpay
from tests.conftest import login


def _setup(client, admin, monkeypatch, seen):
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_k", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    client.put("/admin/money/settings", json={"money": True, "tips": True}, headers=admin)
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: seen.append(k) or {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})

def test_defaults_leave_link_unchanged_and_limits(client, admin, riya, monkeypatch):
    seen = []; _setup(client, admin, monkeypatch, seen)
    assert client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).status_code == 200
    assert seen[-1]["methods"] is None  # all methods on → no options sent
    assert client.put("/admin/money/methods", json={"card": False, "netbanking": False, "wallet": False, "upi": {"enabled": False}}, headers=admin).status_code == 400
    assert client.put("/admin/money/methods", json={"upi": {"intent": False, "collect": False, "qr": False}}, headers=admin).status_code == 400
    assert client.put("/admin/money/methods", json={"upi": {"bogus": 1}}, headers=admin).status_code == 400
    r = client.put("/admin/money/methods", json={"card": False, "netbanking": False, "wallet": False, "upi": {"maxPerTxn": 1_000_000, "collect": False}}, headers=admin)
    assert r.status_code == 200
    assert client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).status_code == 200
    assert seen[-1]["methods"] == {"upi": True, "card": False, "netbanking": False, "wallet": False}
    big = client.post("/money/tips", json={"to": "u4", "amount": 2_000_000}, headers=riya)
    assert big.status_code == 400 and "UPI" in big.json()["detail"]
    pm = client.get("/app-config").json()["payments"]["methods"]
    assert pm["upi"]["collect"] is False and pm["upi"]["intent"] is True and pm["card"] is False
    db = SessionLocal(); assert db.query(M.Audit).filter_by(action="money.methods").count() == 1; db.close()

def test_provider_payloads():
    import httpx
    sent = {}
    class R:  # noqa: D401
        status_code = 200
        def json(self): return {"id": "pl_1", "short_url": "u", "link_id": "x", "link_url": "u"}
    orig = httpx.post
    httpx.post = lambda url, json=None, **k: sent.setdefault(url, json) and R() or R()
    try:
        razorpay.create_link({"keyId": "k", "keySecret": "s"}, order_id="o1", amount=100, currency="INR", description="d", email=None, name=None,
                             methods={"upi": True, "card": False, "netbanking": False, "wallet": True})
        from app.providers import cashfree
        cashfree.create_link({"appId": "a", "secretKey": "s"}, order_id="o2", amount=100, currency="INR", description="d", email=None, name=None, phone=None,
                             methods={"upi": True, "card": True, "netbanking": False, "wallet": False})
    finally: httpx.post = orig
    rz = next(v for k, v in sent.items() if "payment_links" in k); cf = next(v for k, v in sent.items() if k.endswith("/links"))
    assert rz["options"]["checkout"]["method"] == {"upi": "1", "card": "0", "netbanking": "0", "wallet": "1"}
    assert cf["link_meta"]["payment_methods"] == "upi,cc,dc"

def test_rbac(client, riya):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "marketing_admin"; db.commit(); email = u.email; db.close()
    h = login(client, email)
    for hd in (h, riya):
        assert client.get("/admin/money/methods", headers=hd).status_code == 403
        assert client.put("/admin/money/methods", json={"card": False}, headers=hd).status_code == 403
