"""Module 41: stays, tours, parking and vehicles asked for (travelListings, travelRequests, rentalRecord: OFF). Never more than there is, the price the person saw,
the code at the start, papers that ended, what both sides say about the vehicle, and nothing of a person left after erasure. No money moves."""
import pytest
from app import models as M, mobility as MO
from app.db import SessionLocal
from app.models_mobility import TravelRequest as Q
from tests.conftest import login
from tests.test_business_more import shop
from tests.test_hiring import _ads_manager  # noqa: F401
from tests.test_lift_parcels import photo
from tests.test_shop_vehicles import V
pytestmark = pytest.mark.usefixtures("dated")

ON = {"travelListings": True, "travelRequests": True}; DAY, HOUR = 86_400_000, 3_600_000
L = {"kind": "stay", "name": "Sea view room", "about": "Two beds", "unit": "night", "pricePaise": 200000, "many": 2, "guests": 2, "includes": ["Breakfast"], "licence": "TN/HOTEL/77", "terms": "No smoking in the room", "cancelHours": 24, "area": "Besant Nagar, Chennai", "lat": 13.0, "lng": 80.27}
NEAR = "/travel/listings?lat=13.0&lng=80.2"

def day(n): return MO._day(M.now_ms() + n * DAY)
def noon(n): return MO._noon(day(n))
def add(c, riya, admin=None, **f):
    r = c.post("/org/listings", headers=riya, json={**L, **f}); assert r.status_code == 200, r.text
    if admin: assert c.put(f"/admin/travel/listings/{r.json()['id']}", headers=admin, json={"ok": True, "seen": r.json()["at"]}).status_code == 200
    return r.json()
def ask(c, h, v, key="key-00001", a=3, b=5, **f): return c.post("/travel/requests", headers=h, json={"key": key, "kind": v.get("kind", "vehicle"), "item": v["id"], "from": noon(a), "until": noon(b), "agree": True, **f})
def step(c, h, rid, s, **b): return c.post(f"/travel/requests/{rid}/{s}", headers=h, json=b)
def rec(c, h, rid, path, **b): return c.post(f"/travel/requests/{rid}/record/{path}", headers=h, json=b)
def started(rid):
    with SessionLocal() as db: r = db.get(Q, rid); r.until_at = M.now_ms() + 2 * HOUR; r.from_at = M.now_ms() - HOUR; db.commit()

def test_off_is_gone(client, admin, riya):
    _, u1 = shop(client, admin, riya)
    assert client.get("/org/listings", headers=riya).status_code == 404 and client.post("/org/listings", headers=riya, json=L).status_code == 404
    assert client.get(NEAR, headers=u1).status_code == 404 and ask(client, u1, {"kind": "stay", "id": "x"}).status_code == 404
    assert client.get("/travel/requests", headers=u1).json() == {"items": [], "more": False, "open": False}      # what was agreed stays readable

def test_staff_accept_first_and_look_again_after_new_words(client, admin, riya):
    oid, u1 = shop(client, admin, riya, **ON); v = add(client, riya); seen = lambda: [x["id"] for x in client.get(NEAR, headers=u1).json()["items"]]      # noqa: E731
    path = f"/admin/travel/listings/{v['id']}"; assert seen() == [] and client.get("/admin/travel/listings", headers=admin).json()["waiting"] == 1
    assert client.get("/admin/travel/listings", headers=u1).status_code in (401, 403) and client.put(path, headers=admin, json={"ok": False, "seen": v["at"]}).status_code == 422
    assert client.put(path, headers=admin, json={"ok": True, "seen": 1}).status_code == 409 and client.put(path, headers=admin, json={"ok": True, "seen": v["at"]}).status_code == 200 and seen() == [v["id"]]
    row = client.get(NEAR, headers=u1).json()["items"][0]; assert row["shop"]["id"] == oid and L["licence"] not in str(row)
    edit = lambda at, **f: client.patch(f"/org/listings/{v['id']}", headers=riya, json={"listing": {**L, **f}, "seen": at})      # noqa: E731
    one = edit(v["at"], pricePaise=250000).json(); assert one["state"] == "ok" and edit(v["at"], pricePaise=1000).status_code == 409
    assert edit(one["at"], name="Garden room").json()["state"] == "new" and seen() == []
    assert client.post("/org/listings", headers=riya, json={**L, "unit": "hour"}).status_code == 422 and client.post("/org/listings", headers=riya, json={**L, "kind": "tour", "unit": "person"}).status_code == 422

def test_never_more_than_there_is(client, admin, riya):
    _, u1 = shop(client, admin, riya, **ON); u2 = login(client, "u2@demo.vibeloop.app"); v = add(client, riya, admin)
    a, b = ask(client, u1, v, many=2).json(), ask(client, u2, v, "key-00002", a=4, b=6).json()
    assert a["totalPaise"] == 2 * 2 * 200000 and b["state"] == "asked"      # asking takes no place
    assert step(client, riya, a["id"], "yes").status_code == 200 and step(client, riya, b["id"], "yes").status_code == 409
    page = lambda x, y: client.get(f"/travel/listings/stay/{v['id']}?from={noon(x)}&until={noon(y)}", headers=u2).json()["time"]      # noqa: E731
    assert page(4, 6)["left"] == 0 and page(5, 6)["left"] == 2      # the day one leaves, the next one comes
    assert ask(client, u2, v, "key-00003", a=3, b=4).status_code == 409
    assert step(client, u1, a["id"], "cancel", why="Plans changed").json()["state"] == "cancelled" and step(client, riya, b["id"], "yes").status_code == 200
    gone = client.delete(f"/org/listings/{v['id']}", headers=riya); assert gone.status_code == 409

def test_price_conditions_and_the_same_key(client, admin, riya):
    _, u1 = shop(client, admin, riya, **ON); v = add(client, riya, admin, offerPct=10, offerUntil=day(2))
    assert ask(client, u1, v, agree=False).status_code == 422 and ask(client, u1, v, total=400000).status_code == 409 and ask(client, u1, v, people=3).status_code == 422
    r = ask(client, u1, v, total=360000); assert r.status_code == 200 and ask(client, u1, v, total=360000).json()["id"] == r.json()["id"] and r.json()["code"] is None
    assert ask(client, riya, v, "key-00009").status_code == 400 and ask(client, u1, v, "key-00010", a=-2, b=1).status_code == 422

def test_tours_start_on_their_days_and_parking_is_by_the_hour(client, admin, riya):
    _, u1 = shop(client, admin, riya, **ON)
    t = add(client, riya, admin, kind="tour", unit="person", many=10, days=2, starts=[day(5)], pricePaise=150000); r = ask(client, u1, t, a=5, b=6, many=3, people=3).json()
    assert r["totalPaise"] == 450000 and r["until"] - r["from"] == 2 * DAY and ask(client, u1, t, "key-00002", a=6, b=7).status_code == 422
    p = add(client, riya, admin, kind="parking", unit="hour", many=1, pricePaise=4000, closed=[day(4)]); s = noon(3)
    assert client.post("/travel/requests", headers=u1, json={"key": "key-00003", "kind": "parking", "item": p["id"], "from": s, "until": s + 2 * HOUR + 1, "agree": True}).json()["totalPaise"] == 12000
    assert ask(client, u1, p, "key-00004", a=4, b=5).status_code == 422

def test_the_code_starts_it_and_others_see_nothing(client, admin, riya):
    _, u1 = shop(client, admin, riya, **ON); u2 = login(client, "u2@demo.vibeloop.app"); v = add(client, riya, admin); rid = ask(client, u1, v).json()["id"]
    assert client.get(f"/travel/requests/{rid}", headers=u2).status_code == 404 and step(client, u1, rid, "yes").status_code == 409
    step(client, riya, rid, "yes"); code = client.get(f"/travel/requests/{rid}", headers=u1).json()["code"]; assert len(code) == 6 and client.get(f"/travel/requests/{rid}", headers=riya).json()["code"] is None
    assert step(client, riya, rid, "out", code=code).status_code == 409      # days before: not yet
    started(rid); assert step(client, riya, rid, "out", code="000000" if code != "000000" else "111111").status_code == 400 and step(client, riya, rid, "out", code=code).json()["state"] == "out"
    assert step(client, u1, rid, "cancel").status_code == 409 and step(client, riya, rid, "done").json()["state"] == "done"
    assert [x["id"] for x in client.get("/travel/requests?past=true", headers=u1).json()["items"]] == [rid]
    n = client.get("/admin/travel/requests", headers=admin).json(); assert n["counts"]["stay"]["done"] == 1 and n["found"] is None

def car(client, admin, riya, **papers):
    oid, u1 = shop(client, admin, riya, **ON, shopVehicles=True, rentalRecord=True)
    r = client.post("/org/vehicles", headers=riya, json={**V, "terms": "Bring it back full", "papers": {k: {"number": "TN01AB1234", "until": papers.get(k, day(300))} for k in MO.PAPERS}}); assert r.status_code == 200, r.text
    client.put(f"/admin/shop-vehicles/{r.json()['id']}", headers=admin, json={"ok": True, "reason": ""}); return r.json(), u1

def test_a_vehicle_whose_paper_ended_is_not_offered(client, admin, riya):
    v, u1 = car(client, admin, riya, insurance=day(-1)); near = lambda: client.get("/travel/rentals?lat=13.08&lng=80.2", headers=u1).json()["items"]      # noqa: E731
    assert near() == [] and client.get("/org/vehicles", headers=riya).json()["items"][0]["lacking"] == ["insurance"] and ask(client, u1, v).status_code == 404
    r = client.put("/admin/travel/rental-rules", headers=admin, json={"papers": ["rc", "permit", "puc"], "why": "Testing the second person"}); assert r.status_code == 202 and near() == []      # fewer papers: a second person

def test_the_record_of_a_rental(client, admin, riya):
    d = client.get("/admin/travel/rental-rules", headers=admin).json(); assert d["all"] == MO.PAPERS and set(d["papers"]) <= set(d["all"])      # the desk reads the names from this map
    v, u1 = car(client, admin, riya); assert client.put("/admin/travel/rental-rules", headers=admin, json={"papers": list(MO.PAPERS), "photos": 1, "why": "One photo at least"}).status_code == 200
    r = ask(client, u1, v).json(); rid = r["id"]; assert r["depositPaise"] == 200000 and r["totalPaise"] == 100000
    code = step(client, riya, rid, "yes") and client.get(f"/travel/requests/{rid}", headers=u1).json()["code"]; started(rid)
    assert step(client, riya, rid, "out", code=code).status_code == 409      # first the record
    hand = {"side": "out", "km": 1200, "fuel": 80, "licenceSeen": True, "damage": [{"what": "Scratch on the left", "paise": 0}]}
    assert rec(client, riya, rid, "hand", **hand).status_code == 422 and rec(client, riya, rid, "hand", **{**hand, "licenceSeen": False}).status_code == 422
    pic = photo("usr_riya"); d = rec(client, riya, rid, "hand", **hand, photos=[pic]); assert d.status_code == 200, d.text
    see = client.get(f"/travel/requests/{rid}", headers=u1).json()["record"]["out"]["photos"][0]["see"]; assert pic.split(".")[0] in see
    assert rec(client, u1, rid, "hand", **hand).status_code == 404 and rec(client, u1, rid, "answer", side="out", ok=False).status_code == 422
    assert rec(client, u1, rid, "answer", side="out", ok=True).json()["record"]["out"]["ok"] is True and rec(client, riya, rid, "hand", **hand, photos=[pic]).status_code == 409
    assert step(client, riya, rid, "out", code=code).status_code == 200 and step(client, riya, rid, "done").status_code == 409
    back = {"side": "back", "km": 1300, "fuel": 60, "photos": [photo("usr_riya")], "damage": [{"what": "Broken mirror", "paise": 50000}]}
    assert rec(client, riya, rid, "hand", **{**back, "km": 1000}).status_code == 422 and rec(client, riya, rid, "hand", **back).status_code == 200
    assert rec(client, u1, rid, "answer", side="back", ok=False, words="The mirror was broken before").status_code == 200 and step(client, riya, rid, "done").status_code == 200
    assert rec(client, riya, rid, "deposit", back=100000, kept=50000, why="Mirror").status_code == 422 and rec(client, riya, rid, "deposit", back=150000, kept=50000).status_code == 422
    assert rec(client, riya, rid, "deposit", back=150000, kept=50000, why="Mirror").status_code == 200 and rec(client, u1, rid, "deposit/answer", ok=True).json()["record"]["deposit"]["ok"] is True
    n = client.get(f"/admin/travel/requests?number={r['number']}", headers=admin).json(); assert n["disagree"][0]["parts"] == ["back"] and n["found"]["record"]["back"]["words"] and "photos" not in n["found"]["record"]["back"]
    with SessionLocal() as db: MO.erase(db, "u1"); db.commit(); q = db.get(Q, rid); assert q.user_id is None and q.record["back"]["words"] == "" and q.record["back"]["km"] == 1300

def test_the_clock_ends_what_nobody_answered(client, admin, riya):
    _, u1 = shop(client, admin, riya, **ON); v = add(client, riya, admin); a, b = ask(client, u1, v).json()["id"], ask(client, u1, v, "key-00002", a=0, b=1).json()["id"]
    with SessionLocal() as db: db.get(Q, a).from_at = M.now_ms() - DAY; db.commit(); assert MO.sweep(db) == 1 and db.get(Q, a).state == "cancelled" and db.get(Q, b).state == "asked"      # today's stay can still be answered
    with SessionLocal() as db: MO.erase(db, "u1"); db.commit(); assert db.get(Q, b).state == "cancelled" and db.get(Q, b).user_id is None and db.get(Q, b).code is None
