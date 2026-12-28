"""Special days, and slots that are really free (shopDays, shopSlotPlan, both OFF): the closest day counts, the normal plan stays, two buyers never get the last place twice."""
import threading
from datetime import datetime, timedelta
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, shop_base as B, shop_days as SD, shop_slots as SL
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import ALWAYS, buy, do, k, ok, put, shop, x_add  # noqa: F401

DAY = {"mon": [["09:00", "21:00"]]}
def d(n): return (datetime.now(B.IST) + timedelta(days=n)).date()
def at(day, h, m=0): return int(datetime(day.year, day.month, day.day, h, m, tzinfo=B.IST).timestamp() * 1000)
@pytest.fixture
def plan(shop, monkeypatch):
    for p in ("shopDays", "shopSlotPlan", "shopSlots"): monkeypatch.setitem(BASE["features"], p, True)
    x = shop
    for p in (x.rice, x.dal): ok(x.c.patch(f"/shop/stores/{x.sid}/products/{p}", headers=x.seller, json={"offeredLater": True}))
    return x
def mine(x, code=200, **b): return ok(x.c.put(f"/shop/stores/{x.sid}/days", headers=x.seller, json=b), code)
def staff(x, code=200, **v): return ok(x.c.post("/admin/shop/desks/special-days/new", headers=x.admin, json={"action": "add", "reason": "a day of ours", "values": v}), code)
def rule(x, day, service="collect"):
    with SessionLocal() as db: return SD.day_rule(db, db.get(S.ShopStore, x.sid), service, day)
def times(x, name, value):
    ok(x.c.post(f"/admin/shop/desks/times/{name}", headers=x.admin, json={"action": "set", "reason": "for the test", "values": {"value": value, "who": "store", "which": x.sid}}))
def slots(x, way="collect", h=None): return ok(x.c.get(f"/shop/stores/{x.sid}/slots?way={way}", headers=h or x.buyer))["slots"]

def test_off_nothing_changes(shop):
    x = shop; assert x.c.get(f"/shop/stores/{x.sid}/days", headers=x.seller).status_code == 404 and x.c.put(f"/shop/stores/{x.sid}/days", headers=x.seller, json={"name": "Fair", "from": str(d(1)), "to": str(d(1)), "closed": True}).status_code == 404
    with SessionLocal() as db: db.add(SD.D(store_id=x.sid, name="Old", from_day=d(0), to_day=d(1), closed=True, services=[], hours=[], data={})); db.commit()
    assert rule(x, d(0)) is None and "special" not in ok(x.c.get(f"/shop/stores/{x.sid}", headers=x.buyer)) and ok(x.c.get(f"/shop/stores/{x.sid}", headers=x.buyer))["open"] is True

def test_the_closest_day_counts(plan):
    x = plan; t = d(3)
    staff(x, name="All India", **{"from": str(t), "where": "IN", "hours": "10:00-20:00", "most": "8"}); assert rule(x, t)["hours"] == [["10:00", "20:00"]] and rule(x, d(4)) is None
    with SessionLocal() as db: st = db.get(S.ShopStore, x.sid); state, city = st.state_code, st.district
    if state: staff(x, name="Our state", **{"from": str(t), "where": state, "hours": "11:00-19:00"}); assert rule(x, t)["hours"] == [["11:00", "19:00"]] and rule(x, t)["most"] is None
    mine(x, name="Our fair", **{"from": str(t), "to": str(t), "hours": [["08:00", "15:00"]], "most": 3, "cutoffMin": 90, "notice": "Come early"}); r = rule(x, t)
    assert r["hours"] == [["11:00" if state else "10:00", "15:00"]] and r["most"] == 3 and r["cutoffMin"] == 90 and r["notice"] == "Come early"      # the staff's hours only make it shorter
    mine(x, name="No pickup", **{"from": str(t), "to": str(t), "closed": True, "services": ["collect"]}); assert rule(x, t)["closed"] and not rule(x, t, "quick")["closed"]
    assert mine(x, name="No pickup", **{"from": str(t), "to": str(t), "closed": True, "services": ["collect"]}) and len(ok(x.c.get(f"/shop/stores/{x.sid}/days", headers=x.seller))["items"]) == 2      # the same again is the same row

def test_a_tick_that_turns_inside_one_question_changes_nothing(plan, monkeypatch):
    """CI 27 Dec 23:19 UTC: rule() was None once. _kept() keeps one dict per 5-second tick; day_rule read one and load() filled a newer one when the tick
    turned between the two calls (the switch look-up inside _kept takes a while on a slow machine). Here every look at the clock is a new tick."""
    x = plan; t = d(3); staff(x, name="All India", **{"from": str(t), "where": "IN", "hours": "10:00-20:00"})
    real = M.now_ms; n = [0]
    def jumpy(): n[0] += 1; return real() + n[0] * 5000
    monkeypatch.setattr(M, "now_ms", jumpy); assert rule(x, t)["hours"] == [["10:00", "20:00"]] and rule(x, d(4)) is None

def test_what_a_day_may_say(plan):
    x = plan; t = str(d(2))
    for bad in ({"name": "Same"}, {"name": "Both", "closed": True, "hours": [["09:00", "10:00"]]}, {"name": "Odd", "hours": [["9", "10:00"]]}, {"name": "What", "closed": True, "services": ["boats"]}, {"name": "Past", "closed": True, "from": str(d(-3)), "to": str(d(-2))}): mine(x, 422, **{"from": t, "to": t, **bad})
    assert x.c.put(f"/shop/stores/{x.sid}/days", headers=x.buyer, json={"name": "Theirs", "from": t, "to": t, "closed": True}).status_code == 404
    staff(x, 422, name="Nowhere", **{"from": t, "where": "ZZ", "closed": True}); staff(x, 422, name="Badly", **{"from": "soon", "closed": True})

def test_closed_today_and_away_again(plan):
    x = plan; r = mine(x, name="Family day", **{"from": str(d(0)), "to": str(d(0)), "closed": True, "notice": "We are away today"}); s = ok(x.c.get(f"/shop/stores/{x.sid}", headers=x.buyer))
    assert s["open"] is False and s["special"][0]["notice"] == "We are away today" and s["opensAt"] >= at(d(1), 0); ok(put(x, x.rice, 1)); assert x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": ""}).json()["detail"]["code"] == "closed"
    rid = r["items"][0]["id"]; no = x.c.delete(f"/shop/stores/{x.sid}/days/{rid}", headers=x.buyer); assert no.status_code == 404
    for _ in (0, 1): ok(x.c.delete(f"/shop/stores/{x.sid}/days/{rid}", headers=x.seller))
    assert ok(x.c.get(f"/shop/stores/{x.sid}", headers=x.buyer))["open"] is True

def test_the_desk(plan):
    x = plan; a = staff(x, name="Pongal", **{"from": str(d(5)), "where": "TN", "closed": True, "services": "pickup, tables"}); g = ok(x.c.get("/admin/shop/desks/special-days", headers=x.admin)); assert [r["cells"][0] for r in g["rows"]] == ["Add a special day", "Pongal"] and "Tamil Nadu" in g["rows"][1]["cells"][2]
    one = ok(x.c.get(f"/admin/shop/desks/special-days/{a['id']}", headers=x.admin)); assert [z["key"] for z in one["actions"]] == ["change", "drop"]
    ok(x.c.post(f"/admin/shop/desks/special-days/{a['id']}", headers=x.admin, json={"action": "drop", "reason": "not this year", "values": {}})); assert len(ok(x.c.get("/admin/shop/desks/special-days", headers=x.admin))["rows"]) == 1
    mine(x, name="Fair", **{"from": str(d(1)), "to": str(d(1)), "closed": True}); rid = ok(x.c.get("/admin/shop/desks/special-days?tab=stores", headers=x.admin))["rows"][0]["id"]
    ok(x.c.post(f"/admin/shop/desks/special-days/{rid}", headers=x.admin, json={"action": "drop", "reason": "wrong day", "values": {}})); assert ok(x.c.get(f"/shop/stores/{x.sid}/days", headers=x.seller))["items"] == []

def test_offers_of_the_day(plan):
    x = plan; rows = [{"id": "o1", "code": "FAIR", "scope": {}}, {"id": "o2", "code": "OTHER", "scope": {"store": x.sid}}, {"id": "o3", "code": "ELSE", "scope": {"store": "another"}}]
    mine(x, name="Fair", **{"from": str(d(1)), "to": str(d(1)), "offers": ["fair"]})
    with SessionLocal() as db:
        parts = {x.sid: {"store": db.get(S.ShopStore, x.sid), "way": "collect"}}; assert [o["id"] for o in SD.offers(db, rows, parts, at(d(1), 12))] == ["o1", "o3"] and len(SD.offers(db, rows, parts, at(d(2), 12))) == 3

def test_slots_leave_out_what_is_closed(plan):
    x = plan; ok(x.c.patch(f"/shop/stores/{x.sid}", headers=x.seller, json={"hours": {**{n: [["09:00", "18:00"]] for n in B.DAYS}}})); t = d(1)
    s = [z for z in slots(x) if datetime.fromtimestamp(z["from"] / 1000, B.IST).date() == t]; assert s[0]["from"] == at(t, 9) and s[-1]["to"] == at(t, 18)
    mine(x, name="Short day", **{"from": str(t), "to": str(t), "hours": [["09:30", "12:00"]]}); s = [z for z in slots(x) if datetime.fromtimestamp(z["from"] / 1000, B.IST).date() == t]; assert [z["from"] for z in s] == [at(t, 10), at(t, 11)]
    ok(x.c.put("/shop/cart", headers=x.buyer, json={"ways": {x.sid: "collect"}})); ok(put(x, x.dal, 1))
    c = ok(x.c.get(f"/shop/cart?later={at(t, 10)}", headers=x.buyer)); assert c["ready"]; r = x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": c["mark"], "laterAt": at(t, 14)}); assert r.status_code == 409 and r.json()["detail"]["code"] == "closed"
    times(x, "slotCutMin", 10_080); assert all(z["from"] > at(d(6), 0) for z in slots(x))

def test_two_buyers_and_the_last_place(plan):
    x = plan; t = at(d(1), 12); times(x, "slotMostCollect", 1); marks = {}
    for h in (x.buyer, x.other): ok(x.c.put("/shop/cart", headers=h, json={"ways": {x.sid: "collect"}})); ok(put(x, x.dal, 1, h)); marks[id(h)] = ok(x.c.get(f"/shop/cart?later={t}", headers=h))["mark"]
    got = []; gate = threading.Barrier(2)
    def go(h): gate.wait(); got.append(x.c.post("/shop/orders", headers=h, json={"key": k(), "payWay": "cash", "mark": marks[id(h)], "laterAt": t}))
    ts = [threading.Thread(target=go, args=(h,)) for h in (x.buyer, x.other)]; [z.start() for z in ts]; [z.join() for z in ts]
    assert sorted(r.status_code for r in got) == [200, 409]; no = next(r for r in got if r.status_code == 409).json()["detail"]; assert no["code"] == "full" and no["cart"]["nextSlot"]["from"] == at(d(1), 13) and "next free time" in no["message"]
    assert at(d(1), 12) not in [z["from"] for z in slots(x)] and next(z for z in slots(x) if z["from"] == at(d(1), 13))["left"] == 1 and next(z for z in slots(x, "quick") if z["from"] == t)["left"] is None
    o = next(r for r in got if r.status_code == 200).json(); h = x.buyer if x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer).status_code == 200 else x.other
    ok(x.c.post(f"/shop/orders/{o['id']}/parts/{o['parts'][0]['id']}/cancel", headers=h, json={"why": "changed my mind"})); assert t in [z["from"] for z in slots(x)]      # the place is free again

def test_a_full_hour_names_the_next_time(plan):
    x = plan
    with SessionLocal() as db: s = db.get(S.ShopStore, x.sid); n = SL.next_free(db, s, "collect"); assert n and n["from"] > B.M.now_ms(); assert "at" in SL.say(n["from"])

def test_the_owner_leaves(plan):
    from app.shop_erase import erase
    x = plan; mine(x, name="Family day", **{"from": str(d(1)), "to": str(d(1)), "closed": True, "notice": "At my brother's wedding"})
    with SessionLocal() as db: erase(db, db.get(S.ShopStore, x.sid).owner_id); db.commit()
    with SessionLocal() as db: r = db.scalars(select(SD.D).where(SD.D.store_id == x.sid)).one(); assert (r.state, r.name, r.data, r.by_id) == ("gone", "", {}, None)
