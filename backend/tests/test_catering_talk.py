"""Catering talk (28 Dec): OFF under catering; the booking chat opens once; the team chat is the store's own; support is a ticket that carries the booking; one notice per step; money untouched."""
import pytest
from app import models as M, models_shop as S, catering_talk as CT
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_shop_book import STORE, book, shop, times  # noqa: F401  the store, its services and a plain booking
pytestmark = pytest.mark.usefixtures("dated")


def _id(client, h): return client.get("/me", headers=h).json()["id"]

@pytest.fixture
def cater(client, shop, riya, admin, monkeypatch):
    from app.cache import cache
    u1 = login(client, "u1@demo.vibeloop.app"); at = times(client, u1, shop[0])[0]
    r = book(client, u1, shop[0], at); assert r.status_code == 200, r.text; bid = r.json()["id"]
    with SessionLocal() as db:
        b = db.get(S.ShopBooking, bid); b.what = "Catering: Wedding"; b.data = {**(b.data or {}), "cater": {"event": "wedding", "price": {"total": 500000}}}
        db.merge(S.ShopStaff(store_id=STORE, user_id=_id(client, admin), role="manager")); db.commit()
    monkeypatch.setitem(BASE["features"], "catering", True); cache.clear()
    return bid, u1


def test_off_is_off(client, shop, riya):
    u1 = login(client, "u1@demo.vibeloop.app"); r = book(client, u1, shop[0], times(client, u1, shop[0])[0]); bid = r.json()["id"]
    assert client.post(f"/catering/bookings/{bid}/chat", headers=u1, json={"with": "provider"}).status_code == 404
    assert client.get("/catering/tickets", headers=u1).status_code == 404


def test_booking_chat_opens_once_and_the_team_chat_is_the_stores(client, cater, riya):
    bid, u1 = cater
    r = client.post(f"/catering/bookings/{bid}/chat", headers=u1, json={"with": "provider"}); assert r.status_code == 200, r.text
    assert r.json() == {"chat": f"cvc_{bid}"[:40], "members": 3}      # the customer, the owner and the manager
    assert client.post(f"/catering/bookings/{bid}/chat", headers=u1, json={"with": "provider"}).json()["chat"] == r.json()["chat"]
    assert client.post(f"/catering/bookings/{bid}/chat", headers=u1, json={"with": "team"}).status_code == 403
    t = client.post(f"/catering/bookings/{bid}/chat", headers=riya, json={"with": "team"}); assert t.status_code == 200, t.text
    assert t.json()["chat"] == f"cvc_{bid}_t"[:40] and t.json()["members"] == 2
    with SessionLocal() as db:
        c = db.get(M.Conv, r.json()["chat"]); assert c.created_by == CT.NOBODY and c.module == "hush" and set(c.members) >= {"usr_riya"}


def test_support_is_a_ticket_that_carries_the_booking(client, cater, riya):
    bid, u1 = cater
    r = client.post(f"/catering/bookings/{bid}/chat", headers=u1, json={"with": "support", "text": "The quote has the wrong date on it"}); assert r.status_code == 200, r.text
    code = r.json()["ticket"]["ticket"]
    p = client.post("/catering/tickets", headers=riya, json={"bid": bid, "details": "The customer's phone does not answer, what now?"}); assert p.status_code == 200, p.text
    with SessionLocal() as db:
        ms = {k.key: k.value for k in db.scalars(__import__("sqlalchemy").select(M.KV).where(M.KV.ns == "ticketMeta")) if isinstance(k.value, dict) and k.value.get("booking")}
        types = {m["userType"] for m in ms.values() if m.get("booking") == bid}; assert types == {"customer", "provider"}
        assert all(m["about"] == {"type": "booking", "id": bid} and m["module"] == "hush" for m in ms.values() if m.get("booking") == bid)
    mine = client.get("/catering/tickets", headers=u1).json()["items"]; assert [x["booking"] for x in mine] == [bid] and mine[0]["ticket"] == code and mine[0]["status"] == "open"


def test_one_notice_per_step_and_the_money_stays(client, cater, riya, admin):
    bid, u1 = cater
    client.post(f"/catering/bookings/{bid}/chat", headers=u1, json={"with": "provider"})
    with SessionLocal() as db:
        b = db.get(S.ShopBooking, bid)
        assert CT.notify(db, b, "quoteSent") == 1 and CT.notify(db, b, "quoteSent") == 0 and CT.notify(db, b, "asked") == 2 and CT.notify(db, b, "nothing") == 0
        db.commit()
        rows = list(db.scalars(__import__("sqlalchemy").select(M.Notice).where(M.Notice.route == CT.ROUTE, M.Notice.params["id"].as_string() == bid)))
        assert len(rows) == 3 and {r.title for r in rows} == {"Quote ready", "New catering enquiry"} and all("Wedding" in r.body for r in rows)
        assert db.get(S.ShopBooking, bid).data["cater"]["price"] == {"total": 500000}
    a = client.get(f"/admin/catering/notices?bid={bid}", headers=admin); assert a.status_code == 200, a.text
    assert [x["step"] for x in a.json()["items"]] == ["quoteSent", "asked"] and len(a.json()["items"][1]["to"]) == 2
    assert client.get(f"/admin/catering/notices?bid={bid}", headers=u1).status_code == 403
