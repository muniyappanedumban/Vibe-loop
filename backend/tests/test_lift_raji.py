"""RAJI in Lift (liftRaji) and orders read aloud (readAloud): OFF; it looks and explains, it never books, pays, cancels or asks for a tip."""
from datetime import datetime
import pytest
from sqlalchemy import func, select
from app import lift as F, lift_raji as R, models as M, models_lift as L, shop_base as B
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_lift import A, B as TO, lift, ok, pay, people, pick, trip, want, yes  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
NOW = datetime(2026, 12, 16, 15, 0, tzinfo=B.IST)

def say(x, t, h=None, side="person", at=A, code=200): return ok(x.c.post("/lift/raji/ask", headers=h or x.u, json={"text": t, "side": side, **({"at": at} if at else {})}), code)

def test_off(client, riya):
    assert BASE["features"]["liftRaji"] is False and BASE["features"]["readAloud"] is False; assert client.post("/lift/raji/ask", headers=riya, json={"text": "a lift"}).status_code == 404 and client.get("/lift/raji/sorted", headers=riya).status_code == 404

@pytest.mark.parametrize("t,a,b", [("I must be in Erode at 7. Find something cheap.", "", "Erode"), ("from Salem to Erode tomorrow at 8 am", "Salem", "Erode"), ("take me to the new bus stand now", "", "new bus stand"), ("Salem se Erode jana hai", "Salem", "Erode"),
                                   ("send a parcel to Erode by 6 pm", "", "Erode"), ("lift to Sankari please", "", "Sankari"), ("where is my parcel?", "", ""), ("hello", "", "")])
def test_places_in_words(t, a, b): assert R.places(t) == (a, b)

def test_tomorrow_is_tomorrow(): assert R.when("tomorrow at 8 am", NOW).strftime("%d %H") == "17 08" and R.when("at 7", NOW).strftime("%d %H") == "16 19" and R.when("lift to Erode", NOW) is None

def test_it_finds_and_opens_but_books_nothing(lift, monkeypatch):
    x = lift; monkeypatch.setattr(R, "find", lambda db, u, q, at: F.Pt(**TO) if q.lower() == "erode" else None); t = trip(x)
    r = say(x, "a cheap lift to Erode"); assert r["rows"][0]["to"] == "LiftFind" and r["rows"][0]["params"]["tripId"] == t["id"] and "you choose and book" in r["say"] and "fee" in r["say"] and "door" not in str(r) and "TN30" not in str(r)
    assert "can't find" in say(x, "lift to Nowhereville")["say"] and "Where do you start" in say(x, "lift to Erode", at=None)["say"] and "Where do you want to go" in say(x, "I need a lift")["say"]
    with SessionLocal() as db: assert db.scalar(select(func.count()).select_from(L.LiftOrder)) == 0
    with SessionLocal() as db: db.get(M.KV, ("lift", "area")).value = {"TN": {p: p != "liftRaji" for p in F.PARTS}}; db.commit()
    assert say(x, "lift to Erode", code=404)

def test_where_absent_money_tip_safe(lift):
    x = lift; assert "Nothing is running" in say(x, "where is my lift?")["say"]; o = want(x); assert "asking drivers" in say(x, "where is my lift?")["say"]
    yes(x, o); pick(x, o); pay(o); w = say(x, "where is my lift?"); assert "It is booked" in w["say"] and w["rows"][0]["params"]["id"] == o["id"]
    d = say(x, "the driver did not come"); assert "by the rule" in d["say"] and d["person"] and "can't press" in d["say"]
    assert "A person decides" in say(x, "I paid too much")["say"] and "never needed" in say(x, "should I give a tip")["say"] and "can't cancel" in say(x, "cancel it")["say"] and "112" in say(x, "I am not safe")["say"]
    with SessionLocal() as db: assert db.get(L.LiftOrder, o["id"]).state == "booked"
    for t in ("a lift to x", "where is my lift", "cancel it"): assert "tip" not in say(x, t)["say"].lower()

def test_driver_hears_it_and_decides(lift):
    x = lift; q = lambda t: say(x, t, x.d, "driver", None); assert "No request" in q("any new request?")["say"]      # noqa: E731
    t = trip(x); o = want(x, service="way", tripId=t["id"]); r = q("read the new requests"); assert "Own-way drop, 1 seat. Salem to Erode" in r["say"] and "You say yes or no yourself" in r["say"] and "Lake Road" not in str(r)
    s = ok(x.c.get("/lift/raji/sorted", headers=x.d)); assert s["ids"] == [o["id"]] and s["pair"] is None
    assert "don't ask" in q("how do I get a tip")["say"] and "Nothing is finished" in q("what did I earn today")["say"]
    yes(x, o, x.d); pick(x, o); pay(o); assert q("what is next")["say"].startswith("Next: drive to Salem")

def test_a_pair_only_on_the_same_way():
    a = lambda i, s, trip, p, km=10: {"id": i, "answer": "rang", "service": s, "tripId": trip, "offer": None, "suggest": p, "km": km}      # noqa: E731
    rows, pair = R.best([a("1", "bike", None, 5000), a("2", "way", "t", 9000), a("3", "parcel", "t", 6000), a("4", "parcel", "u", 99000)]); assert [r["id"] for r in rows] == ["4", "2", "3", "1"] and pair == ["2", "3"]
    assert R.best([a("1", "way", "t", 1), a("2", "parcel", "u", 1)])[1] is None

def test_staff_get_counts_only(lift, admin, monkeypatch):
    x = lift; assert ok(x.c.get("/admin/lift/raji", headers=admin))["on"] is False; monkeypatch.setitem(BASE["features"], "rji", True); want(x); r = ok(x.c.post("/admin/lift/raji", headers=admin, json={"text": "how is it going"})); assert r["facts"]["asking"] == 1 and "Salem" not in str(r)
    assert "late" in ok(x.c.post("/admin/lift/raji", headers=admin, json={"text": "what is late"}))["say"] and x.c.post("/admin/lift/raji", headers=x.u, json={"text": "what is late"}).status_code == 403

def test_a_ringing_lift_in_parts_for_who_it_rings(lift, monkeypatch):
    x = lift; [monkeypatch.setitem(BASE["features"], k, True) for k in ("lift", "liftRing")]; o = want(x); p = f"/me/rings/{o['id']}/words"; assert x.c.get(p, headers=x.d).status_code == 404
    monkeypatch.setitem(BASE["features"], "readAloud", True); v = ok(x.c.get(p, headers=x.d)); assert (v["what"], v["service"], v["from"], v["to"], v["offer"]) == ("lift", "bike", "Salem", "Erode", False) and v["amount"] and "Lake Road" not in str(v)
    assert x.c.get(p, headers=x.u).status_code == 404


def test_a_long_odd_line_is_read_quickly():
    import time
    t0 = time.perf_counter()
    for t in ("!" * 2000, "\t!" * 1000, "from a " * 280, "go " * 600, "to " * 600): R.places(t)
    assert time.perf_counter() - t0 < 1
    assert R.places("from Salem to the Old Bus Stand at 7") == ("Salem", "the Old Bus Stand")
    assert R.places("Be in Erode by 9") == ("", "Erode")
    assert R.places("Salem se Erode tak jana hai") == ("Salem", "Erode")
    assert R.places("reach .") == ("", "")
