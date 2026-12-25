"""Several own UPI IDs with a default, the payer's choice, the eight plans, debit/credit apart, and identity asked once for ordinary money settings."""
import time
import pytest
from app import models as M, seed, stepup
from app.db import SessionLocal
from tests.conftest import login
from tests.test_admin_roles import as_role
from tests.test_stepup import stale
from tests.test_trust_safety import cfg

U, P = "/admin/money/upis", "/admin/money/plan-slots"
def add(c, h, v, **k): r = c.post(U, headers=h, json={"upiId": v, "payee": "Test Co", **k}); assert r.status_code == 200, r.text; return r.json()
def ids(d): return {x["upiId"]: x for x in d["items"]}

@pytest.fixture
def selling(client, admin):
    """Payments open, plans paid to the company's UPI ID, a weekly plan on sale."""
    cfg(client, admin, {"features": {"money": True, "subscriptions": True, "payments": True, "payDirectUpi": True}})
    client.put("/admin/money/settings", headers=admin, json={"money": True, "subscriptions": True})
    d = add(client, admin, "one@bank", label="Main"); d = add(client, admin, "two@bank", label="Second")
    assert client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "reason": "test money"}).status_code == 200
    r = client.put(f"{P}/weekly", headers=admin, json={"name": "Weekly plan", "price": 4900, "features": ["hd_download"], "active": True}); assert r.status_code == 200, r.text
    return ids(d)

def test_add_choose_switch_off_and_remove(client, admin, riya):
    d = add(client, admin, "one@bank"); assert ids(d)["one@bank"]["default"]      # the first is the default by itself
    d = add(client, admin, "two@bank"); assert ids(d)["one@bank"]["default"] and not ids(d)["two@bank"]["default"]
    assert client.post(U, headers=admin, json={"upiId": "ONE@bank", "payee": "x"}).status_code == 409 and client.post(U, headers=admin, json={"upiId": "bad", "payee": "x"}).status_code == 422
    two = ids(d)["two@bank"]["id"]; d = client.post(f"{U}/{two}/default", headers=admin).json(); assert ids(d)["two@bank"]["default"]
    direct = lambda: client.get("/admin/money/pay-modes", headers=admin).json()["direct"]
    assert direct()["upiId"] == "two@bank"
    d = client.put(f"{U}/{two}", headers=admin, json={"on": False}).json(); assert ids(d)["one@bank"]["default"] and direct()["upiId"] == "one@bank"      # passes on by itself
    d = client.put(f"{U}/{two}", headers=admin, json={"upiId": "three@bank", "label": "Shop", "on": True}).json(); assert ids(d)["three@bank"]["label"] == "Shop"
    for i in [x["id"] for x in d["items"]]: d = client.post(f"{U}/{i}/remove", headers=admin).json()
    assert d["items"] == [] and direct()["upiId"] == ""
    assert client.get(U, headers=riya).status_code == 403 and client.post(U, headers=as_role(client, "auditor"), json={"upiId": "x1@bank", "payee": "x"}).status_code == 403

def test_the_old_form_and_the_guard(client, admin):
    client.put("/admin/money/pay-modes", headers=admin, json={"upiId": "old@bank", "payee": "Old", "reason": "old form"})
    d = client.get(U, headers=admin).json(); assert ids(d)["old@bank"]["default"] and ids(d)["old@bank"]["payee"] == "Old"
    cfg(client, admin, {"features": {"payConfigGuard": True}})
    assert client.post(U, headers=admin, json={"upiId": "new@bank", "payee": "x"}).status_code == 409

def test_a_person_buys_with_the_id_they_choose_and_the_plan_opens(client, admin, riya, selling):
    r = client.post("/money/subscribe", headers=riya, json={"planId": "std_weekly"}); assert r.status_code == 200, r.text
    oid, d = r.json()["orderId"], r.json()["direct"]; assert d["upiId"] == "one@bank" and "am=49.00" in d["qr"] and [a["upiId"] for a in d["accounts"]] == ["one@bank", "two@bank"]
    x = client.post(f"/me/orders/{oid}/upi-account", headers=riya, json={"id": selling["two@bank"]["id"]}).json(); assert "pa=two%40bank" in x["qr"] and "am=49.00" in x["qr"]
    assert client.post(f"/me/orders/{oid}/upi-account", headers=admin, json={"id": selling["two@bank"]["id"]}).status_code == 404
    client.put(f"{U}/{selling['two@bank']['id']}", headers=admin, json={"on": False}); assert client.get(f"/me/orders/{oid}", headers=riya).json()["direct"]["upiId"] == "two@bank"      # an open payment stays as shown
    assert client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "123456789012"}).status_code == 200
    assert client.post(f"/me/orders/{oid}/upi-account", headers=riya, json={"id": selling["one@bank"]["id"]}).status_code == 409      # money was reported: fixed
    assert not client.get("/me/features", headers=riya).json()["features"]["hd_download"]
    w = client.get("/admin/money/utr-checks", headers=admin).json()["items"][0]; assert w["to"] == "two@bank"
    assert client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": True, "note": "seen in the bank"}).status_code == 200
    f = client.get("/me/features", headers=riya).json()["features"]; assert f["hd_download"] and not f["magic_filters"]
    s = client.get("/me/subscription", headers=riya).json()["subscription"]; assert s["planId"] == "std_weekly" and 6.9 < (s["renewsAt"] - M.now_ms()) / 86_400_000 < 7.1
    with SessionLocal() as db: x = db.query(M.Subscription).filter_by(user_id="usr_riya").one(); x.renews_at = M.now_ms() - 30 * 86_400_000; db.commit()
    assert not client.get("/me/features", headers=riya).json()["features"]["hd_download"]      # over: locked again

def test_a_refused_payment_opens_nothing(client, admin, riya, selling):
    oid = client.post("/money/subscribe", headers=riya, json={"planId": "std_weekly"}).json()["orderId"]; client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "123456789012"})
    assert client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": False, "note": "not in the bank"}).status_code == 200
    assert client.get("/me/subscription", headers=riya).json()["subscription"] is None and client.get(f"/me/orders/{oid}", headers=riya).json()["direct"]["utr"] == "refused"

DAYS = {"single": 1, "weekly": 7, "monthly": 30, "two_months": 60, "six_months": 180, "yearly": 365, "individual": 30, "all": 30}
@pytest.mark.parametrize("slot", DAYS)
def test_every_plan_is_sold_opened_and_ends(client, admin, riya, selling, slot):
    from app.routes_money import mark_paid
    from app.entitlements import has
    assert client.put(f"{P}/{slot}", headers=admin, json={"name": "A plan", "features": ["hd_download"], "active": True}).status_code == 422      # no price, no sale
    r = client.put(f"{P}/{slot}", headers=admin, json={"name": "A plan", "price": 9900, "features": ["hd_download"], "active": True}); assert r.status_code == 200, r.text
    seen = next(p for p in client.get("/money/plans", headers=riya).json() if p["id"] == f"std_{slot}"); assert seen["price"]["amount"] == 9900 and ("Magic filters" in seen["included"]) is (slot == "all") and (seen["locked"] == []) is (slot == "all")
    oid = client.post("/money/subscribe", headers=riya, json={"planId": f"std_{slot}"}).json()["orderId"]
    with SessionLocal() as db: assert mark_paid(db, oid, "upi_direct", 9900).status == "paid"; db.commit()
    s = client.get("/me/subscription", headers=riya).json()["subscription"]; assert abs((s["renewsAt"] - M.now_ms()) / 86_400_000 - DAYS[slot]) < .01
    f = client.get("/me/features", headers=riya).json()["features"]; assert f["hd_download"] and all(f.values()) is (slot == "all")
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); assert has(db, u, "studio_video") is (slot == "all") and not has(db, u, "exclusive_access")
        db.query(M.Subscription).filter_by(user_id=u.id).one().renews_at = M.now_ms() - 30 * 86_400_000; db.commit()
    assert not any(client.get("/me/features", headers=riya).json()["features"].values())

def test_plans_have_no_price_until_the_owner_types_one(client, admin, riya):
    d = client.get(P, headers=admin).json(); assert len(d["plans"]) == 8 and all(p["price"] is None and not p["active"] for p in d["plans"])
    assert client.put(f"{P}/weekly", headers=admin, json={"name": "W", "price": 4900, "active": True}).status_code == 422      # nothing in it
    assert client.put(f"{P}/weekly", headers=admin, json={"name": "W", "period": "year"}).status_code == 422 and client.put(f"{P}/nope", headers=admin, json={"name": "W"}).status_code == 404
    r = client.put(f"{P}/weekly", headers=as_role(client, "finance_admin"), json={"name": "W", "price": 4900, "features": ["hd_download"]}); assert r.status_code == 202
    assert client.get(P, headers=riya).status_code == 403

def test_debit_and_credit_cards_apart(client, admin):
    from app import pay_methods as PM
    r = client.put("/admin/money/methods", headers=admin, json={"cardTypes": {"credit": False}}); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert PM.check_order(db, 5000)["cardTypes"] == {"debit": True, "credit": False}
    assert client.put("/admin/money/methods", headers=admin, json={"cardTypes": {"debit": False}}).status_code == 400
    assert client.put("/admin/money/methods", headers=admin, json={"card": False, "cardTypes": {"debit": False}}).status_code == 200

def test_identity_is_asked_once_for_settings_and_again_for_the_upi_id(client, admin):
    cfg(client, admin, {"security": {"stepUp": True}}); old = stale(admin)
    try:
        body = {"name": "W", "price": 4900, "features": ["hd_download"]}; assert client.put(f"{P}/weekly", headers=old, json=body).status_code == 401
        r = client.post("/me/step-up", headers=old, json={"scope": "payment", "password": seed.DEMO_PASSWORD}).json(); assert r["expiresIn"] == 1800
        h = {**old, "X-Step-Up": r["stepUpToken"]}; assert client.put(f"{P}/weekly", headers=h, json=body).status_code == 200 and client.post(U, headers=h, json={"upiId": "a1@bank", "payee": "x"}).status_code == 200
        with SessionLocal() as db: u = db.query(M.User).filter_by(role="owner").first(); ten = stepup._token(u.id, u.token_version or 0, "payment", int(time.time()) + 1200)      # ten minutes old
        h = {**old, "X-Step-Up": ten}; assert client.put(f"{P}/weekly", headers=h, json=body).status_code == 200      # a setting: not asked again
        assert client.post(U, headers=h, json={"upiId": "b1@bank", "payee": "x"}).status_code == 401      # where the money goes: asked again
    finally: cfg(client, admin, {"security": {"stepUp": False}})
