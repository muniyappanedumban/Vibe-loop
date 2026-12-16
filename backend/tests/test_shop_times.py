"""All times in one place: the closest value wins, one value is never kept twice, and nothing outside its limits is taken."""
import pytest
from sqlalchemy import delete
from app import models as M, models_shop as S, shop_base as B, shop_opening as SO, shop_times as T
from app.db import SessionLocal
from tests.test_v6 import u  # noqa: F401
R = "checked for the test"; URL = "/admin/shop/desks/times"

@pytest.fixture(autouse=True)
def clean(client):
    def wipe():
        with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == "shop", M.KV.key.in_(("times", "settings", "sending")))); db.execute(delete(S.ShopStore).where(S.ShopStore.id == "t_time")); db.commit()
    wipe(); yield; wipe()

def put(client, h, rid, action="set", **v): return client.post(f"{URL}/{rid}", headers=h, json={"action": action, "reason": R, "values": v})

def test_the_list_is_whole():
    T._join()
    for k, t in T.TIMES.items(): assert t[3] in T.UNIT and (t[0] is None or t[1] <= t[0] <= t[2]), k      # None: it starts not set, the admin gives it
    assert set(B.NUMBERS) <= set(T.TIMES) and {"storeDays", "driverDays", "creatorDays"} <= set(T.TIMES) and all(T.TIMES[k][0] == SO.SENDING[k][3] for k in ("storeDays", "driverDays", "creatorDays"))

def test_the_closest_value_wins(client, admin, riya):
    me = client.get("/me", headers=admin).json()["id"]
    with SessionLocal() as db: s = S.ShopStore(id="t_time", owner_id=me, name="T", kind="food", state="open", state_code="TN", district="TN:dharmapuri"); db.add(s); db.commit(); assert T.rule(db, "sendLast", s) == 1080
    for who, which, v in (("everyone", "", "17:00"), ("place", "TN", "16:00"), ("place", "TN:dharmapuri", "15:30"), ("kind", "food", "14:00"), ("store", "t_time", "13:00")):
        assert put(client, admin, "sendLast", who=who, which=which, value=v).status_code == 200, who
        with SessionLocal() as db: assert T.words("sendLast", T.rule(db, "sendLast", db.get(S.ShopStore, "t_time"))) == T.words("sendLast", int(v[:2]) * 60 + int(v[3:]))
    with SessionLocal() as db: assert T.rule(db, "sendLast") == 1020 and T.rule(db, "sendLast", place={"state": "TN", "district": "TN:chennai"}) == 960 and T.rule(db, "sendLast", place={"state": "KA"}) == 1020
    assert put(client, admin, "sendLast", "same", who="store", which="t_time").status_code == 200 and put(client, admin, "sendLast", "same", who="store", which="t_time").status_code == 404
    with SessionLocal() as db: assert T.rule(db, "sendLast", db.get(S.ShopStore, "t_time")) == 840
    assert put(client, riya, "sendLast", who="everyone", value="17:00").status_code == 403

def test_wrong_values_are_refused(client, admin):
    for rid, v in (("sendLast", {"who": "everyone", "value": "25:00"}), ("answerQuickMin", {"who": "everyone", "value": 0}), ("answerQuickMin", {"who": "everyone", "value": 5.5}), ("answerQuickMin", {"who": "everyone", "value": True}),
                   ("answerQuickMin", {"who": "everyone", "value": 9, "which": "TN"}), ("answerQuickMin", {"who": "place", "which": "ZZ", "value": 9}), ("answerQuickMin", {"who": "store", "which": "none", "value": 9})): assert put(client, admin, rid, **v).status_code == 422, (rid, v)

def test_one_value_two_pages(client, admin):
    """The older places read what is changed here."""
    assert put(client, admin, "holdMin", who="everyone", value=15).status_code == 200 and put(client, admin, "storeDays", who="everyone", value=4).status_code == 200 and put(client, admin, "checkProducts", who="everyone", value="0").status_code == 200
    with SessionLocal() as db: assert B.setting(db, "holdMin") == 15 == T.rule(db, "holdMin") and SO.sending(db)["storeDays"] == 4 and B.setting(db, "checkProducts") == 0

def test_a_number_that_comes_later_is_there_too(monkeypatch):
    """shop_send and shop_live are loaded after shop_times in main.py."""
    from app import shop_base as B
    monkeypatch.setitem(B.NUMBERS, "laterOne", (3, 1, 9, "Comes later"))
    with SessionLocal() as db: assert T.rule(db, "laterOne") == 3 and T.rule(db, "sendMostDays") == 15 and T.rule(db, "liveDays") == 90
    T.TIMES.pop("laterOne"); T._JOINED.discard("laterOne")
