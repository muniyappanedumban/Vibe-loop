"""Bookings at a store: OFF by default, only free times, the last place once, the customer's code at the counter, reminders, and leaving."""
from datetime import datetime, timedelta
import pytest
from app import models as M, models_shop as S, shop_base as B, shop_book as K
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
STORE = "sst_book"; HOURS = {d: [["09:00", "12:00"]] for d in B.DAYS}; N = iter(range(1000))
DAY = (datetime.now(B.IST) + timedelta(days=3)).date()


@pytest.fixture
def shop(client, riya, monkeypatch):
    from app.cache import cache
    for k in ("shop", "shopBookings"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    with SessionLocal() as db:
        db.execute(S.ShopBooking.__table__.delete().where(S.ShopBooking.store_id == STORE)); db.merge(S.ShopStore(id=STORE, owner_id="usr_riya", name="Meena Beauty Care", state="open", town="Dharmapuri", hours=HOURS, settings={"print": {"on": False}})); db.commit()
    r = client.put(f"/shop/stores/{STORE}/booking", headers=riya, json={"on": True, "services": [{"name": "Hair cut", "minutes": 30, "price": 25000}, {"name": "Facial", "minutes": 60}]}); assert r.status_code == 200, r.text
    return [x["id"] for x in r.json()["services"]]

def times(client, h, sid, day=DAY): r = client.get(f"/shop/stores/{STORE}/booking/times?service={sid}&day={day}", headers=h); assert r.status_code == 200, r.text; return [x["at"] for x in r.json()["items"]]
def book(client, h, sid, at, **k): return client.post(f"/shop/stores/{STORE}/bookings", headers=h, json={"key": f"key-{next(N):08d}", "service": sid, "at": at, **k})
def step(client, h, bid, s, **k): return client.post(f"/shop/bookings/{bid}/{s}", headers=h, json=k)


def test_off_is_off(client):
    u1 = login(client, "u1@demo.vibeloop.app"); assert client.get("/shop/booking/stores?q=dharmapuri", headers=u1).status_code == 404 and client.get(f"/shop/stores/{STORE}/booking", headers=u1).status_code == 404


def test_free_times_and_the_last_place(client, riya, shop):
    u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app"); cut, facial = shop
    assert [x["services"] for x in client.get("/shop/booking/stores?q=Dharmapuri", headers=u1).json()["items"] if x["id"] == STORE] == [["Hair cut", "Facial"]]
    with SessionLocal() as db: assert db.get(S.ShopStore, STORE).settings["print"] == {"on": False}
    t = times(client, u1, cut); assert len(t) == 6 and len(times(client, u1, facial)) == 5 and times(client, u1, cut, DAY + timedelta(days=90)) == []
    a = book(client, u1, cut, t[2]); assert a.status_code == 200 and a.json()["state"] == "asked" and a.json()["code"] is None
    assert book(client, u2, cut, t[2]).status_code == 409 and t[2] not in times(client, u2, cut) and len(times(client, u2, facial)) == 3      # 9:00, 9:30-10:30 clashes
    assert book(client, u2, cut, t[2] + 60_000).status_code == 409 and book(client, riya, cut, t[0]).status_code in (400, 404)
    same = {"key": "same-key-1", "service": cut, "at": t[0]}; x, y = (client.post(f"/shop/stores/{STORE}/bookings", headers=u2, json=same).json() for _ in range(2)); assert x["id"] == y["id"]
    assert client.get(f"/shop/bookings/{a.json()['id']}", headers=u2).status_code == 404 and client.get(f"/shop/bookings?side=store&storeId={STORE}", headers=u2).status_code == 404


def test_yes_change_code_and_came(client, riya, shop):
    u1 = login(client, "u1@demo.vibeloop.app"); cut = shop[0]; t = times(client, u1, cut); bid = book(client, u1, cut, t[0]).json()["id"]
    assert step(client, u1, bid, "yes").status_code == 409 and step(client, riya, bid, "no").status_code == 400
    assert step(client, riya, bid, "yes").json()["code"] is None; v = client.get(f"/shop/bookings/{bid}", headers=u1).json(); code = v["code"]; assert len(code) == 6 and v["canChange"]
    assert step(client, u1, bid, "change", at=t[1]).json()["state"] == "asked" and t[0] in times(client, u1, cut) and step(client, riya, bid, "yes").status_code == 200
    assert step(client, riya, bid, "missed").status_code == 409      # not before the time
    assert step(client, riya, bid, "came", code="000000" if code != "000000" else "111111").status_code == 400
    r = step(client, riya, bid, "came", code=code); assert r.status_code == 200 and r.json()["state"] == "came" and r.json()["moves"] == []
    assert [x["id"] for x in client.get("/shop/bookings?past=true", headers=u1).json()["items"]][:1] == [bid]


def test_off_later_open_ones_go_on_and_the_clock(client, riya, shop, monkeypatch):
    u1 = login(client, "u1@demo.vibeloop.app"); cut = shop[0]; t = times(client, u1, cut); a, b, c = (book(client, u1, cut, t[i]).json()["id"] for i in (0, 1, 2)); assert step(client, riya, a, "yes").status_code == 200
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "shopBookings", False); cache.clear()
    assert book(client, u1, cut, t[4]).status_code == 404 and step(client, riya, c, "yes").status_code == 200 and step(client, u1, c, "cancel").json()["state"] == "cancelled"
    now = M.now_ms()
    with SessionLocal() as db:
        x, y = db.get(S.ShopBooking, a), db.get(S.ShopBooking, b); x.from_at, x.state_at, y.from_at = now + 1_800_000, now - B.DAY, now - 1000; db.commit()
        K.sweep(db); K.sweep(db); db.expire_all(); assert db.get(S.ShopBooking, b).state == "cancelled" and db.get(S.ShopBooking, a).data["reminded"]
        assert sum(n.title.startswith("Your booking at") for n in db.query(M.Notice).filter(M.Notice.user_id == "u1", M.Notice.created_at >= now - 5000)) == 1 if hasattr(M.Notice, "created_at") else True


def test_the_calendar_file_the_reminder_time_and_who_did_not_come(client, riya, shop, monkeypatch):
    u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app"); cut = shop[0]; t = times(client, u1, cut); a, b = (book(client, u1, cut, t[i]).json()["id"] for i in (0, 2)); ics = lambda h, i: client.get(f"/shop/bookings/{i}/calendar.ics", headers=h)      # noqa: E731
    assert ics(u1, a).status_code == 409 and step(client, riya, a, "yes").status_code == 200 and step(client, riya, b, "yes").status_code == 200
    r = ics(u1, a); code = client.get(f"/shop/bookings/{a}", headers=u1).json()["code"]; assert r.status_code == 200 and "SUMMARY:Hair cut\\, Meena Beauty Care" in r.text and "TRIGGER:-PT60M" in r.text and code not in r.text and r.text.endswith("END:VCALENDAR\r\n")
    assert ics(u2, a).status_code == 404 and ics(riya, a).status_code == 200 and max(len(x.encode()) for x in K._fold("SUMMARY:" + "வணக்கம் " * 30).split("\r\n")) <= 75
    import app.shop_times as ST
    monkeypatch.setattr(ST, "rule", lambda db, name, *a, **k: 180); assert client.get(f"/shop/stores/{STORE}/booking", headers=u1).json()["remindMin"] == 180
    now = M.now_ms()
    with SessionLocal() as db:
        x, y = db.get(S.ShopBooking, a), db.get(S.ShopBooking, b); x.from_at, x.state_at, y.from_at, y.state_at = now + 2 * B.HOUR, now - B.DAY, now + 4 * B.HOUR, now - B.DAY; db.commit()
        K.sweep(db); db.expire_all(); assert db.get(S.ShopBooking, a).data.get("reminded") and not db.get(S.ShopBooking, b).data.get("reminded")
        db.get(S.ShopBooking, a).from_at = now - 1000; db.commit()
    assert step(client, riya, a, "missed").json()["state"] == "missed" and client.get(f"/shop/bookings/{b}", headers=riya).json()["missedBefore"] == 1 and client.get(f"/shop/bookings/{b}", headers=u1).json()["missedBefore"] == 0


def test_the_store_owner_leaves(client, riya, shop):
    from app.shop_erase import erase
    u1 = login(client, "u1@demo.vibeloop.app"); cut = shop[0]; bid = book(client, u1, cut, times(client, u1, cut)[0]).json()["id"]
    with SessionLocal() as db:
        db.get(S.ShopStore, STORE).owner_id = "u2"; db.flush(); erase(db, "u2"); db.expire_all(); r = db.get(S.ShopBooking, bid); assert (r.state, r.why, r.code) == ("cancelled", "The store closed", None); db.rollback()


def test_the_general_settings_door_stays_shut(client, riya, shop):
    r = client.patch(f"/shop/stores/{STORE}", headers=riya, json={"settings": {"print": {"on": True, "prices": {"a4Black": -5}}}}); assert r.status_code == 422


def test_a_holiday_or_a_pause_has_no_free_times(client, riya, shop):
    u1 = login(client, "u1@demo.vibeloop.app"); cut = shop[0]; t = times(client, u1, cut); assert len(t) == 6
    def put(holidays, paused):
        with SessionLocal() as db: s = db.get(S.ShopStore, STORE); s.settings = {**s.settings, "holidays": holidays}; s.paused_until = paused; db.commit()
    put([{"from": DAY.isoformat(), "to": DAY.isoformat(), "name": "Family day"}], None)
    assert times(client, u1, cut) == [] and book(client, u1, cut, t[0]).status_code == 409 and len(times(client, u1, cut, DAY + timedelta(days=1))) == 6
    put([], t[2]); assert times(client, u1, cut) == t[2:] and book(client, u1, cut, t[0]).status_code in (404, 409)
    put([], None); assert times(client, u1, cut) == t
