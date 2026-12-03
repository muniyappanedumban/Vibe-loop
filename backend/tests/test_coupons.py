"""Coupon codes: a second person, one use each, the last place sold once, and the first period only."""
import pytest
from sqlalchemy import select
from app import config_resolver as R, coupons as C, models as M
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
DAY = 86_400_000

def body(code, **k): return {"code": code, "startAt": M.now_ms() - 1000, "endAt": M.now_ms() + 9 * DAY, "reason": "festival week", **k}
def made(code, **k):
    with SessionLocal() as db: db.add(M.KV(ns=C.NS, key=code, value={"percent": 0, "amount": 0, "plans": [], "max": 0, **body(code, **k), "by": "t", "at": 1, "endedAt": None, "paid": 0, "open": []})); db.commit()

@pytest.fixture
def shop(client, admin, monkeypatch):
    from app import sandbox
    from tests.test_ledger import money_on
    from tests.conftest import plans_on
    money_on(client, admin); plans_on(client, admin); monkeypatch.setattr(sandbox, "SANDBOX_MONEY", True); monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "coupons", True); cache.clear()
    with SessionLocal() as db: p = next(p for p in db.scalars(select(M.Plan).where(M.Plan.active.is_(True))) if (p.prices or {}).get("IN", 0) >= 1000); return p.id, p.prices["IN"]

def test_off(client, riya):
    assert client.post("/money/coupon", headers=riya, json={"code": "DIWALI", "planId": "x"}).status_code == 404

def test_a_second_person_and_the_end(client, admin, riya, shop):
    from tests.test_makerchecker import finance_staff
    assert client.post("/admin/money/coupons", headers=riya, json=body("DIWALI", percent=20)).status_code == 403
    for bad in ({"percent": 20, "amount": 5}, {}, {"percent": 95}, {"percent": 5, "plans": ["nosuch"]}, {"percent": 5, "endAt": 1}): assert client.post("/admin/money/coupons", headers=admin, json=body("DIWALI", **bad)).status_code == 422, bad
    r = client.post("/admin/money/coupons", headers=admin, json=body("diwali", percent=20)); assert r.status_code == 202 and client.get("/admin/money/coupons", headers=admin).json() == []
    two = finance_staff(client); rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=two, json={}).json()["status"] == "executed"
    assert client.post("/admin/money/coupons", headers=admin, json=body("DIWALI", percent=50)).status_code == 409      # never changed
    q = client.post("/money/coupon", headers=riya, json={"code": " diwali", "planId": shop[0]}).json(); assert (q["was"], q["amount"]) == (shop[1], shop[1] - shop[1] * 20 // 100)
    assert client.delete("/admin/money/coupons/DIWALI?reason=it is over", headers=admin).status_code == 200
    assert client.post("/money/coupon", headers=riya, json={"code": "DIWALI", "planId": shop[0]}).status_code == 409

def test_one_use_each_and_the_last_place(client, admin, riya, shop):
    pid, full = shop; made("ONLY1", amount=300, max=1); u4 = login(client, "u4@demo.vibeloop.app")
    buy = lambda h, **k: client.post("/money/subscribe", headers=h, json={"planId": pid, **k})  # noqa: E731
    a = buy(riya, coupon="only1"); assert a.status_code == 200, a.text
    with SessionLocal() as db: o = db.get(M.Order, a.json()["orderId"]); assert (o.amount, o.note) == (full - 300, "coupon:ONLY1")
    assert buy(riya, coupon="ONLY1").json()["orderId"] == o.id and buy(u4, coupon="ONLY1").status_code == 409      # the same link again; nobody else's place
    ask = lambda h: client.post("/money/coupon", headers=h, json={"code": "only1", "planId": pid})  # noqa: E731
    assert ask(riya).json()["amount"] == full - 300 and ask(u4).status_code == 409      # back from the payment page: still theirs
    with SessionLocal() as db: db.get(M.Order, o.id).at -= 2 * DAY; db.commit()
    assert "has closed" in ask(riya).text and "has closed" in buy(riya, coupon="ONLY1").text      # never sent to a dead page
    with SessionLocal() as db: db.get(M.Order, o.id).status = "expired"; db.commit()      # never paid: the place is free again
    b = buy(u4, coupon="ONLY1"); assert b.status_code == 200
    with SessionLocal() as db: db.get(M.Order, b.json()["orderId"]).status = "paid"; db.commit()
    assert buy(riya, coupon="ONLY1").status_code == 409 and client.get("/admin/money/coupons", headers=admin).json()[0]["paid"] == 1
    assert buy(riya, coupon="NOSUCH").status_code == 409 and buy(riya).status_code == 200

def test_for_other_plans(client, riya, shop):
    made("OTHER", percent=10, plans=["another"]); assert client.post("/money/coupon", headers=riya, json={"code": "OTHER", "planId": shop[0]}).status_code == 409

def test_a_retry_gets_its_order_and_paying_twice_is_reported(client, riya, shop, monkeypatch):
    from app import pay_orders as PO, routes_money as RM
    pid, _ = shop; made("TWICE", percent=10); said = []; monkeypatch.setattr(PO, "alert", lambda db, o, why: said.append(why))
    plain = client.post("/money/subscribe", headers=riya, json={"planId": pid}).json()["orderId"]; h = {**riya, "Idempotency-Key": "coupon-retry-1"}
    buy = lambda: client.post("/money/subscribe", headers=h, json={"planId": pid, "coupon": "TWICE"})  # noqa: E731
    cut = buy().json()["orderId"]; assert cut != plain
    for oid in (cut, plain):
        with SessionLocal() as db: RM.mark_paid(db, oid, db.get(M.Order, oid).provider); db.commit()
        if oid == cut: assert buy().json()["orderId"] == cut and said == []
    assert len(said) == 1 and cut in said[0]
    with SessionLocal() as db: assert RM.began_again(db, db.get(M.Order, cut)) == plain      # both are paid: the twin is found although amount and note differ

def test_a_tip_note_is_no_use(client, riya, shop):
    made("SAVE50", percent=50)
    with SessionLocal() as db: db.add(M.Order(user_id="usr_riya", kind="tip", ref_id="x", amount=100, currency="INR", provider="razorpay", note="coupon:SAVE50", status="paid")); db.commit()
    assert client.post("/money/coupon", headers=riya, json={"code": "SAVE50", "planId": shop[0]}).status_code == 200
