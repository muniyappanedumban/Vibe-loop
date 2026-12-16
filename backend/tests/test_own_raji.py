"""RAJI for our other apps, the lunch week, a store's one list (ownRaji, ownWeek, ownStore, ownGrow): OFF; nothing ordered, nothing guessed."""
from datetime import datetime
import pytest
from sqlalchemy import delete
from app import models as M, own_apps as OA, own_raji as R, shop_base as B
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_onetap import OneTapOrder as O
from tests.test_shop_orders import buy, do, ok, put, shop  # noqa: F401

TWO = {"items": [{"id": i, "name": n, "on": True, "here": True, "link": None} for i, n in zip(OA.CODE, ("Foodly", "Ridely"))]}
NOW = datetime(2026, 12, 16, 18, 0, tzinfo=B.IST)      # a Wednesday

@pytest.fixture
def on(monkeypatch):
    for k in ("ownApps", *R.SWITCHES): assert BASE["features"][k] is False; monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(OA, "listed", lambda db, u, p: TWO)
    with SessionLocal() as db: db.execute(delete(O).where(O.user_id == "usr_riya")); db.execute(delete(M.KV).where(M.KV.ns == R.NS)); db.commit()

def test_off(client, riya):
    assert client.post("/own-apps/ask", headers=riya, json={"text": "food"}).status_code == 404 and client.get("/me/lunch-week", headers=riya).status_code == 404

def test_the_clock_in_words():
    at = lambda t: (x := R.time_in(t, NOW)) and x.strftime("%d %H:%M")  # noqa: E731
    assert [at(x) for x in ("home at 8", "by 8:30 pm", "at 7 am", "20:00", "at 5", "a dosa", "at 45")] == ["16 20:00", "16 20:30", "17 07:00", "16 20:00", "17 05:00", None, None]

def test_raji_gets_it_ready_and_guesses_nothing(client, riya, on):
    say = lambda t: ok(client.post("/own-apps/ask", headers=riya, json={"text": t}))  # noqa: E731
    r = say("I reach home at 8. I want dinner and an auto from office."); assert [x["app"] for x in r["rows"]] == list(OA.CODE)[::-1] and "you press and pay" in r["say"]
    assert "no order that is running" in say("where is my food?")["say"] and "no finished order" in say("what did I spend")["say"]
    food = OA.CODE[list(OA.CODE)[0]]; now = M.now_ms()
    with SessionLocal() as db:
        for i, (st, n) in enumerate((("on_the_way", 31000), ("delivered", 12000), ("cancelled", 99900))): db.add(O(user_id="usr_riya", app=food, client_key=f"k{i}", asked_hash="", state=st, total_minor=n, currency="INR", at=now - i, updated_at=now))
        db.commit()
    w = say("where is my food?"); assert "on the way" in w["say"] and w["rows"][0]["app"] == list(OA.CODE)[0]
    assert "₹120 for 1 order" in say("what did I spend?")["say"]
    m = say("I paid too much, I want my money back"); assert m["person"] and "decides about money back" in m["say"]
    s = say("I am not safe in this auto"); assert "112" in s["say"] and "can't call" in s["say"]

def test_lunch_week_asks_once_and_orders_nothing(client, riya, on):
    d = {"days": {"thu": {"what": "Veg biryani", "price": 16000}, "fri": {"what": "Idli", "price": 7000, "skip": True}}, "limit": 60000}
    v = ok(client.put("/me/lunch-week", headers=riya, json=d)); assert v["sum"] == 16000 and v["app"]["name"] == "Foodly" and v["limit"] == 60000
    assert client.put("/me/lunch-week", headers=riya, json={**d, "askAt": "13:30", "lunchAt": "13:00"}).status_code == 422
    thu = datetime(2026, 12, 17, 9, 0, 30, tzinfo=B.IST); notes = lambda db: db.query(M.Notice).filter(M.Notice.user_id == "usr_riya", M.Notice.route == "LunchWeek").count()  # noqa: E731
    with SessionLocal() as db:
        r = db.get(M.KV, (R.NS, "usr_riya")); r.value = {**r.value, "nextAt": R.next_ask(r.value, NOW)}; db.commit(); n = notes(db)
        assert R.sweep(db, thu, True) == 1 and R.sweep(db, thu, True) == 0 and notes(db) == n + 1
        assert R.next_ask({**r.value}, thu) == int(datetime(2026, 12, 24, 9, 0, tzinfo=B.IST).timestamp() * 1000)      # Friday is skipped: next Thursday
        R.forget(db, "usr_riya"); db.commit(); assert db.get(M.KV, (R.NS, "usr_riya")) is None

def test_one_list_and_grow(shop, on):
    x = shop; put(x, x.rice, 2); p = buy(x)["parts"][0]["id"]; at = f"/shop/stores/{x.sid}/one-list"; v = ok(x.c.get(at, headers=x.seller)); i = v["items"][0]; assert (i["id"], i["source"], i["state"], i["title"]) == (p, "loopvib", "new", "2 Rice") and v["today"][0]["orders"] == 1
    do(x, p, "accept"); assert ok(x.c.get(at, headers=x.seller))["items"][0]["state"] == "accepted" and x.c.get(at, headers=x.buyer).status_code == 404
    g = ok(x.c.get(f"/shop/stores/{x.sid}/grow", headers=x.seller)); assert g["postAt"] is None or g["seen"] >= R.LEAST
