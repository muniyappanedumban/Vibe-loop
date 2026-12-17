"""ONE LIST 684 (vibeloop5): one checkout. What a paying person sees never names the payment gateway; finance staff still see it."""
import json
from tests.test_sandbox import sandbox, money  # noqa: F401  (fixture + helper)

GATEWAYS = ("razorpay", "cashfree", "payu", "provider")


def _clean(obj) -> bool:
    s = json.dumps(obj).lower()
    return not any(f'"{g}"' in s for g in GATEWAYS) and '"provider":' not in s


def test_the_person_never_sees_the_gateway(client, admin, riya, sandbox):
    money(client, admin)
    r = client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya)
    assert r.status_code == 200 and "provider" not in r.json(), r.text
    oid = r.json()["orderId"]
    assert _clean(client.get("/me/orders", headers=riya).json())
    one = client.get(f"/me/orders/{oid}", headers=riya).json()
    assert "provider" not in one and "providerRef" in one          # the payment reference stays: support needs it
    assert all("provider" not in o for o in client.get("/money/me", headers=riya).json()["orders"])


def test_finance_staff_still_see_it(client, admin, riya, sandbox):
    money(client, admin)
    oid = client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).json()["orderId"]
    rows = client.get(f"/admin/money/orders?q={oid}", headers=admin).json()["orders"]
    assert rows and rows[0]["provider"]


def test_the_server_picks_the_gateway_when_the_app_sends_none(client, admin, riya, monkeypatch):
    from app import routes_money as RM
    monkeypatch.setattr(RM, "get_config", lambda db, p: {"mode": "test"} if p == "cashfree" else None)
    seen = []
    def link(cfg, **kw): seen.append("cashfree"); return {"ref": "cf_1", "url": "https://pay.example/1"}
    monkeypatch.setattr(RM.cashfree, "create_link", link)
    money(client, admin); monkeypatch.setattr(RM, "payer_phone", lambda u: "9876500000")      # Cashfree needs a number; who has none is tested in test_pay_activate.py
    r = client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya)   # no provider: the new app
    assert r.status_code == 200 and seen == ["cashfree"] and "provider" not in r.json(), r.text


def test_a_failed_payment_page_never_shows_the_gateways_words(client, admin, riya, monkeypatch):
    from app import routes_money as RM
    from app.providers.common import ProviderRefused   # a definite "no" (bad key): 502, nothing charged. A plain ProviderError is "outcome unknown" (order_unresolved)
    monkeypatch.setattr(RM, "get_config", lambda db, p: {"mode": "test"} if p == "razorpay" else None)
    monkeypatch.setattr(RM, "usable", lambda db, p: p == "razorpay")   # keys AND its Connect switch on (0b75a0c1), so the gateway is really asked
    def boom(cfg, **kw): raise ProviderRefused("Razorpay: BAD_REQUEST_ERROR key_id invalid")
    monkeypatch.setattr(RM.razorpay, "create_link", boom)
    money(client, admin)
    r = client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya)
    assert r.status_code == 502, r.text; assert _clean(r.json()) and "razorpay" not in r.text.lower() and "Nothing was charged" in r.json()["detail"]


def test_a_gateway_switched_off_is_never_picked_even_with_keys(client, admin):
    """vibeloop3's LOW: both gateways' keys are stored; razorpay is switched off in Connect → cashfree is used."""
    from app import routes_money as RM
    from app.db import SessionLocal
    import pytest
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(RM, "get_config", lambda db, p: {"mode": "test"} if p in ("razorpay", "cashfree") else None)
        with SessionLocal() as db: assert RM.checkout_provider(db) == "razorpay"
        r = client.put("/admin/connect/plugs/razorpay", json={"enabled": False, "reason": "keys kept, gateway off"}, headers=admin)
        assert r.status_code == 200, r.text
        with SessionLocal() as db: assert RM.checkout_provider(db) == "cashfree"
        client.put("/admin/connect/plugs/razorpay", json={"enabled": True, "reason": "back on"}, headers=admin)
        r = client.put("/admin/connect/routes", json={"routes": {"payments": {"primary": "cashfree", "fallback": "razorpay"}}, "reason": "admin prefers cashfree"}, headers=admin)
        assert r.status_code == 200, r.text
        with SessionLocal() as db: assert RM.checkout_provider(db) == "cashfree"      # the admin's order wins
    finally: mp.undo()


def test_an_old_app_cannot_force_a_gateway_the_admin_switched_off(client, admin, riya, monkeypatch):
    """vibeloop2's M1: cashfree keys stored but switched off; the client sends provider=cashfree; the order goes to razorpay."""
    from app import routes_money as RM
    monkeypatch.setattr(RM, "get_config", lambda db, p: {"mode": "test"} if p in ("razorpay", "cashfree") else None)
    used = []
    monkeypatch.setattr(RM.cashfree, "create_link", lambda cfg, **kw: used.append("cashfree") or {"ref": "c", "url": "https://pay.example/c"})
    monkeypatch.setattr(RM.razorpay, "create_link", lambda cfg, **kw: used.append("razorpay") or {"ref": "r", "url": "https://pay.example/r"})
    money(client, admin)
    assert client.put("/admin/connect/plugs/cashfree", json={"enabled": False, "reason": "gateway off"}, headers=admin).status_code == 200
    r = client.post("/money/tips", json={"to": "u4", "amount": 5000, "provider": "cashfree"}, headers=riya)
    assert r.status_code == 200 and used == ["razorpay"], (r.text, used)
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db: assert db.get(M.Order, r.json()["orderId"]).provider == "razorpay"


def test_nothing_usable_means_no_order_and_no_gateway_call(client, admin, riya, monkeypatch):
    """vibeloop2: under Connect's emergency off (or every gateway switched off), checkout never calls a gateway and writes no order."""
    from app import routes_money as RM
    from app.db import SessionLocal
    from app import models as M
    monkeypatch.setattr(RM, "get_config", lambda db, p: {"mode": "test"} if p in ("razorpay", "cashfree") else None)
    called = []
    monkeypatch.setattr(RM.razorpay, "create_link", lambda cfg, **kw: called.append("razorpay") or {"ref": "r", "url": "https://pay.example/r"})
    monkeypatch.setattr(RM.cashfree, "create_link", lambda cfg, **kw: called.append("cashfree") or {"ref": "c", "url": "https://pay.example/c"})
    money(client, admin)
    assert client.post("/admin/connect/emergency", json={"on": True, "reason": "incident drill"}, headers=admin).status_code == 200
    with SessionLocal() as db: n = db.query(M.Order).count()
    for body in ({"to": "u4", "amount": 5000}, {"to": "u4", "amount": 5000, "provider": "razorpay"}):
        r = client.post("/money/tips", json=body, headers=riya)
        assert r.status_code == 503 and "paused" in r.json()["detail"] and "razorpay" not in r.text.lower(), r.text
    with SessionLocal() as db: assert db.query(M.Order).count() == n
    assert called == []


def test_emergency_off_also_stops_the_sandbox(client, admin, riya, sandbox):
    """vibeloop2: on staging the sandbox must show what the emergency switch does in production."""
    from app.db import SessionLocal
    from app import models as M
    money(client, admin)
    assert client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya).status_code == 200
    client.post("/admin/connect/emergency", json={"on": True, "reason": "staging drill"}, headers=admin)
    with SessionLocal() as db: n = db.query(M.Order).count()
    r = client.post("/money/tips", json={"to": "u4", "amount": 5000}, headers=riya)
    assert r.status_code == 503 and "paused" in r.json()["detail"]
    with SessionLocal() as db: assert db.query(M.Order).count() == n


# ---- ONE LIST 1493 / 1661: the platform fee is shown before payment, by the rule the paid path books
def test_fee_is_quoted_before_payment_and_equals_what_is_booked(client, admin, riya, sandbox):
    from tests.test_sandbox import money as _m
    _m(client, admin)                        # platformFees on
    client.put("/admin/money/settings", json={"feePercent": 8}, headers=admin)   # the default is 0 (spec §13, 317694a5)
    q = client.get("/money/fee-quote", params={"kind": "tip", "amount": 10000, "creatorId": "u4"}, headers=riya).json()
    assert q == {"amount": 10000, "platformFee": 800, "creatorGets": 9200, "creatorSale": True}, q
    r = client.post("/money/tips", json={"to": "u4", "amount": 10000}, headers=riya).json()
    assert r["feeQuote"]["platformFee"] == 800
    o = next(x for x in client.get("/money/me", headers=riya).json()["orders"] if x["id"] == r["orderId"])
    assert o["status"] == "created" and o["fee"] == 800        # before payment, not 0
    client.post(r["payUrl"][r["payUrl"].index("/sandbox/"):], data={"result": "paid"})
    o = next(x for x in client.get("/money/me", headers=riya).json()["orders"] if x["id"] == r["orderId"])
    assert o["status"] == "paid" and o["fee"] == 800          # the booked value matches the quote


def test_fee_quote_needs_money_on_and_a_real_creator(client, admin, riya):
    assert client.get("/money/fee-quote", params={"kind": "tip", "amount": 10000, "creatorId": "u4"}, headers=riya).status_code == 403
    from tests.test_sandbox import money as _m
    _m(client, admin)
    assert client.get("/money/fee-quote", params={"kind": "tip", "amount": 10000, "creatorId": "nobody"}, headers=riya).status_code == 404
    assert client.get("/money/fee-quote", params={"kind": "tip", "amount": 10000, "creatorId": "u4"}).status_code == 401


def test_fee_quote_is_rate_limited(client, admin, riya, monkeypatch):
    """vibeloop2's LOW: rates can be per creator; a person can't read every creator's rate in bulk."""
    from tests.test_sandbox import money as _m
    from app import ratelimit as RL
    _m(client, admin)
    monkeypatch.setitem(RL.WRITE_LIMITS, "fee_quote", (3, 600, 3600))
    codes = [client.get("/money/fee-quote", params={"kind": "tip", "amount": 100, "creatorId": "u4"}, headers=riya).status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[3:] == [429, 429], codes
