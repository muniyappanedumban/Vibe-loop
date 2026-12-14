"""L1659/L1497: tickets for a scheduled live. Off by default; the host prices it before it starts; a paid order makes a holder once;
joining needs a ticket (host and guests don't); a live with sold tickets can't be cancelled; the price can't change after a sale."""
import pytest
from fastapi import HTTPException

from app import live_tickets as T
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_creator_money import on as money_on
from tests.test_earn import adult, fake_provider, pay  # noqa: F401  (fake_provider: autouse)
from tests.test_live import on as live_on

pytestmark = pytest.mark.usefixtures("dated")


def soon(mins=60): return M.now_ms() + mins * 60_000


@pytest.fixture
def tickets(client, admin, monkeypatch):
    live_on(client, admin); money_on(client, admin); adult("usr_riya")      # Live first: its save of the base layer would switch money off again
    for k in ("scheduledLive", "liveTickets"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()


def scheduled(client, h): return client.post("/live/scheduled", headers=h, json={"title": "Chai talk", "at": soon()}).json()["id"]


def test_off_by_default(client, riya):
    assert BASE["features"]["liveTickets"] is False
    assert client.get("/live/x/ticket", headers=riya).status_code in (403, 404)      # Live itself or the ticket switch is off


def test_price_buy_hold_and_rules(client, admin, riya, tickets):
    lid = scheduled(client, riya); fan = login(client, "u4@demo.vibeloop.app")
    assert client.put(f"/live/{lid}/ticket", headers=fan, json={"price": 5000}).status_code == 404                # not the host
    assert client.put(f"/live/{lid}/ticket", headers=riya, json={"price": 50}).status_code == 422                 # under ₹1
    assert client.put(f"/live/{lid}/ticket", headers=riya, json={"price": 5000}).status_code == 200
    assert client.get(f"/live/{lid}/ticket", headers=fan).json() == {"liveId": lid, "price": 5000, "mine": False}
    assert client.post(f"/live/{lid}/ticket/buy", headers=riya, json={}).status_code == 400                       # own live
    o = client.post(f"/live/{lid}/ticket/buy", headers=fan, json={}).json()
    pay(o["orderId"]); pay(o["orderId"])                                                                          # a repeated webhook adds nobody twice
    with SessionLocal() as db: assert T.ticket(db, lid)["holders"] == ["u4"]
    assert client.get(f"/live/{lid}/ticket", headers=fan).json()["mine"] is True
    assert client.post(f"/live/{lid}/ticket/buy", headers=fan, json={}).status_code == 409                        # already has one
    assert client.put(f"/live/{lid}/ticket", headers=riya, json={"price": 9000}).status_code == 409               # sold: price fixed
    assert client.delete(f"/live/scheduled/{lid}", headers=riya).status_code == 409                               # refund first


def test_joining_a_ticketed_live_needs_a_ticket(client, admin, riya, tickets):
    lid = scheduled(client, riya)
    assert client.put(f"/live/{lid}/ticket", headers=riya, json={"price": 5000}).status_code == 200
    with SessionLocal() as db:
        v = db.get(M.LiveEvent, lid); host, fan, guest = db.get(M.User, "usr_riya"), db.get(M.User, "u4"), db.get(M.User, "u5")
        T.need_ticket(db, v, host, []); T.need_ticket(db, v, guest, ["u5"])           # host and guests: in
        with pytest.raises(HTTPException) as e: T.need_ticket(db, v, fan, [])
        assert e.value.status_code == 402
        r = db.get(M.KV, (T.NS, lid)); r.value = {**r.value, "holders": ["u4"]}; db.commit()
        T.need_ticket(db, v, fan, [])                                                  # a holder: in


def test_no_ticket_means_an_open_live(client, admin, riya, tickets):
    lid = scheduled(client, riya)
    with SessionLocal() as db: T.need_ticket(db, db.get(M.LiveEvent, lid), db.get(M.User, "u4"), [])
    assert client.delete(f"/live/scheduled/{lid}", headers=riya).status_code == 200


def test_an_erased_buyer_leaves_the_holders_and_a_buyer_downloads_their_tickets():
    from app import erase_extra as E, export_kv as X
    with SessionLocal() as db:
        db.merge(M.KV(ns=T.NS, key="lv_erase", value={"price": 5000, "holders": ["u4", "u5"]})); db.commit()
        got, missing = X.export(db, "u4")
        assert {"id": "lv_erase", "price": 5000, "holder": True} in got.get("live_ticket", []) and "live_ticket" not in missing
        assert "lv_erase" not in [x["id"] for x in X.export(db, "u6")[0].get("live_ticket", [])]
        E._live_tickets(db, "u4"); db.commit()
        assert db.get(M.KV, (T.NS, "lv_erase")).value["holders"] == ["u5"]
        db.delete(db.get(M.KV, (T.NS, "lv_erase"))); db.commit()
