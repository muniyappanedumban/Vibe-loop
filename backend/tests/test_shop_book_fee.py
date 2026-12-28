"""The booking fee: nothing while it is empty or OFF, the whole price before the yes, paid only by the server's own confirmation, once, and back by the conditions."""
from datetime import timedelta
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, shop_book_more as X, shop_tables as TB
from app.db import SessionLocal
from tests.test_earn import fake_provider, on as money, pay as paid  # noqa: F401
from tests.test_shop_tables import DAY, ID, PLAN, book, flags, put, shop, step, times, u  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def fee(client, admin, riya, shop, monkeypatch, fake_provider):  # noqa: F811
    money(client, admin); flags(monkeypatch, "bookRules", "bookFee", "shopOffers"); monkeypatch.setattr(X, "can_pay", lambda db, u: True)
    with SessionLocal() as db:
        db.execute(S.ShopFeeRule.__table__.delete().where(S.ShopFeeRule.kind == "table_fee")); db.execute(S.ShopOffer.__table__.delete().where(S.ShopOffer.store_id == ID))
        db.add(S.ShopFeeRule(kind="table_fee", rule={"on": True, "amount": 20000, "scope": {"store": ID}}, from_at=1, by_id="usr_riya")); db.add(S.ShopOffer(store_id=ID, code="TABLE50", name="Half", text="", rule={"for": "table", "bps": 5000, "scope": {}}, from_at=1, most_uses=1, state="live")); db.commit()
    yield shop
    with SessionLocal() as db: db.execute(S.ShopFeeRule.__table__.delete().where(S.ShopFeeRule.kind == "table_fee")); db.commit()

def quote(client, h, sid, at, **k): r = client.post(f"/shop/stores/{ID}/booking/quote", headers=h, json={"service": sid, "at": at, "people": 2, **k}); assert r.status_code == 200, r.text; return r.json()
def make(client, h, sid, at, **k): q = quote(client, h, sid, at, **k); return book(client, h, sid, at, people=2, agree=True, seen=q["seen"], **k)
def tickets(oid):
    with SessionLocal() as db: return len(db.scalars(select(M.Ticket).where(M.Ticket.category == "refund", M.Ticket.target_id == oid)).all())

def test_nothing_without_a_price_or_a_switch(client, fee, monkeypatch):
    u1 = u(client, 1); at = times(client, u1, fee)["items"][0]["at"]; assert quote(client, u1, fee, at)["fee"]["amount"] == 20000
    flags(monkeypatch, "bookFee", on=False); assert quote(client, u1, fee, at)["fee"] is None; flags(monkeypatch, "bookFee")
    with SessionLocal() as db: db.query(S.ShopFeeRule).filter(S.ShopFeeRule.kind == "table_fee").update({"rule": {"on": True, "scope": {"store": ID}}}); db.commit()
    assert quote(client, u1, fee, at)["fee"] is None and book(client, u1, fee, at, people=2).json()["state"] == "yes"

def test_paid_once_and_only_by_the_server(client, riya, fee):
    u1 = u(client, 1); at = times(client, u1, fee)["items"][0]["at"]; a = make(client, u1, fee, at).json(); assert a["state"] == "pay" and a["fee"]["state"] == "due" and a["fee"]["canPay"] and a["code"] is None
    p = client.post(f"/shop/booking/{a['id']}/pay", headers=u1); assert p.status_code == 200, p.text
    o = p.json()
    with SessionLocal() as db: assert db.get(M.Order, o["orderId"]).amount == 20000
    assert client.post(f"/shop/booking/{a['id']}/pay", headers=u1).json()["orderId"] == o["orderId"] and client.post(f"/shop/booking/{a['id']}/pay", headers=u(client, 2)).status_code == 404
    assert client.get(f"/shop/bookings/{a['id']}", headers=u1).json()["state"] == "pay"; paid(o["orderId"]); v = client.get(f"/shop/bookings/{a['id']}", headers=u1).json(); assert v["state"] == "yes" and v["fee"]["state"] == "paid" and v["code"]
    assert step(client, riya, a["id"], "cancel", why="Kitchen is closed").json()["fee"]["state"] == "coming" and tickets(o["orderId"]) == 1

def test_too_late_goes_back_and_the_place_is_free(client, fee):
    u1 = u(client, 1); at = times(client, u1, fee)["items"][1]["at"]; a = make(client, u1, fee, at, code="table50").json(); assert a["fee"]["amount"] == 10000 and a["fee"]["off"] == 10000
    assert quote(client, u(client, 2), fee, at, code="TABLE50")["fee"]["codeWhy"]      # one use only
    o = client.post(f"/shop/booking/{a['id']}/pay", headers=u1).json()["orderId"]
    with SessionLocal() as db: r = db.get(S.ShopBooking, a["id"]); X.put(r, until=5); db.commit(); X.sweep(db)
    assert client.get(f"/shop/bookings/{a['id']}", headers=u1).json()["state"] == "cancelled"
    with SessionLocal() as db: assert TB.of(db, a["id"]) == [] and db.scalar(select(S.ShopOffer.used).where(S.ShopOffer.store_id == ID)) == 0
    paid(o); assert client.get(f"/shop/bookings/{a['id']}", headers=u1).json()["state"] == "cancelled" and tickets(o) == 1

def test_the_customer_calls_off_in_time_or_not(client, riya, fee):
    put(client, riya, services=[{"id": fee, "name": "Table", "minutes": 60}], cancelHours=2); u1 = u(client, 1); xs = times(client, u1, fee)["items"]
    for i, late in ((0, False), (4, True)):
        a = make(client, u1, fee, xs[i]["at"]).json(); o = client.post(f"/shop/booking/{a['id']}/pay", headers=u1).json()["orderId"]; paid(o)
        if late:
            with SessionLocal() as db: r = db.get(S.ShopBooking, a["id"]); r.data = {**r.data, "terms": {**r.data["terms"], "feeBackUntil": 5, "cancelUntil": 5}}; db.commit()
        assert step(client, u1, a["id"], "cancel").status_code == 200 and tickets(o) == (0 if late else 1)

def test_who_leaves_gets_it_back_and_the_table_is_free(client, fee):
    u1 = u(client, 1); at = times(client, u1, fee, day=DAY + timedelta(days=1))["items"][0]["at"]; a = make(client, u1, fee, at).json(); o = client.post(f"/shop/booking/{a['id']}/pay", headers=u1).json()["orderId"]; paid(o)
    with SessionLocal() as db: X.leaving(db, db.get(S.ShopBooking, a["id"]).user_id); db.commit(); assert db.get(S.ShopBooking, a["id"]).state == "cancelled" and TB.of(db, a["id"]) == []
    assert tickets(o) == 1

def test_as_last_time(client, fee, monkeypatch):
    flags(monkeypatch, "bookAgain"); flags(monkeypatch, "bookFee", on=False); u2 = u(client, 2); url = f"/shop/stores/{ID}/booking/again"
    # "As last time" offers the closest free time within 90 minutes on the first day that has one. In the evening that day is today, and when the hour of last time has
    # just gone, today's next time is rightly offered (seen at 19:20 with the 19:00 time). The store takes nothing more today, so the first day is tomorrow at every hour.
    at = times(client, u2, fee)["items"][2]["at"]; day0 = (M.now_ms() + 19_800_000) // 86_400_000 * 86_400_000 - 19_800_000
    with SessionLocal() as db: db.get(S.ShopStore, ID).paused_until = day0 + 86_400_000; db.commit()
    assert client.get(url, headers=u2).json()["quote"] is None; book(client, u2, fee, at, people=2); v = client.get(url, headers=u2).json(); assert v["last"]["people"] == 2 and v["quote"]["left"] and v["quote"]["seen"] and (v["quote"]["at"] - at) % 86_400_000 == 0
    assert [x["id"] for x in client.get("/shop/booking/again", headers=u2).json()["items"]] == [ID]
