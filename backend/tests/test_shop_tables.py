"""Tables, the waiting list and the rules of a booking: OFF as before, one table never twice, the line in turn, limits and conditions, and leaving."""
from datetime import datetime, timedelta
from threading import Barrier, Thread
import pytest
from app import models as M, models_shop as S, shop_base as B, shop_book as K, shop_tables as TB, shop_wait as W
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_food import StoreTable, StoreWait, TableTake
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
ID = "sst_tables"; N = iter(range(10_000)); DAY = (datetime.now(B.IST) + timedelta(days=3)).date(); ALL = {d: [["00:00", "23:59"]] for d in B.DAYS}; EVE = {d: [["18:00", "22:00"]] for d in B.DAYS}
PLAN = [{"no": "1", "seats": 2, "marks": ["couple"], "x": 0}, {"no": "2", "seats": 4, "marks": ["family", "outdoor"], "joins": ["3"], "x": 20}, {"no": "3", "seats": 4, "joins": ["2"], "x": 40}, {"no": "4", "seats": 6, "marks": ["private"], "x": 60, "floor": "First", "least": 3}]


def flags(monkeypatch, *ks, on=True):
    from app.cache import cache
    for k in ks: monkeypatch.setitem(BASE["features"], k, on)
    cache.clear()

def clean(db):
    db.execute(TableTake.__table__.delete().where(TableTake.store_id == ID)); db.execute(StoreWait.__table__.delete().where(StoreWait.store_id == ID)); db.execute(StoreTable.__table__.delete().where(StoreTable.store_id == ID)); db.execute(S.ShopBooking.__table__.delete().where(S.ShopBooking.store_id == ID))

@pytest.fixture
def shop(client, riya, monkeypatch):
    flags(monkeypatch, "shop", "shopBookings", "tablePlan", "tableWait")
    with SessionLocal() as db: clean(db); db.merge(S.ShopStore(id=ID, owner_id="usr_riya", name="Hill View Hotel", state="open", town="Dharmapuri", hours=EVE, settings={}, paused_until=None)); db.commit()
    v = put(client, riya); draw(client, riya); return v["services"][0]["id"]

def put(client, h, **k): r = client.put(f"/shop/stores/{ID}/booking", headers=h, json={"on": True, "auto": True, "services": k.pop("services", None) or [{"name": "Table", "minutes": 60}], **k}); assert r.status_code == 200, r.text; return r.json()
def plan(client, h): r = client.get(f"/shop/stores/{ID}/tables", headers=h); assert r.status_code == 200, r.text; return r.json()
def draw(client, h, rows=PLAN): return client.put(f"/shop/stores/{ID}/tables", headers=h, json={"was": plan(client, h)["mark"], "tables": rows})
def times(client, h, sid, q="", day=DAY): r = client.get(f"/shop/stores/{ID}/booking/times?service={sid}&day={day}{q}", headers=h); assert r.status_code == 200, r.text; return r.json()
def book(client, h, sid, at, **k): return client.post(f"/shop/stores/{ID}/bookings", headers=h, json={"key": f"tab-{next(N):08d}", "service": sid, "at": at, **k})
def step(client, h, bid, s, **k): return client.post(f"/shop/bookings/{bid}/{s}", headers=h, json=k)
def post(client, h, path, **k): return client.post(f"/shop/stores/{ID}/{path}", headers=h, json=k)
def u(client, n): return login(client, f"u{n}@demo.vibeloop.app")


def test_choosing_a_table():
    T = lambda i, seats, joins=(), marks=(), least=1: StoreTable(id=i, no=i, seats=seats, least=least, joins=list(joins), marks=list(marks), state="open", until=None)
    ts = [T("a", 2), T("b", 4, ["c"]), T("c", 4), T("d", 4, marks=["private"]), T("e", 8, least=5)]
    got = lambda n, m=(): [t.id for t in TB.choose(ts, n, m) or []]
    assert got(2) == ["a"] and got(3) == ["b"] and got(3, ["private"]) == ["d"] and got(4) == ["b"] and got(6) == ["e"] and got(9) == []
    assert [t.id for t in TB.choose(ts[:3], 7)] == ["b", "c"] and TB.choose([ts[0], ts[1]], 6) is None      # a and b don't stand together
    assert TB.Room(ts[:2], [("a", 0, 10)]).left(5, 15, 2) == 1 and TB.Room(ts[:2], [("a", 0, 10)]).left(10, 20, 2) == 2


def test_off_is_off(client, riya, shop, monkeypatch):
    flags(monkeypatch, "tablePlan", "tableWait", on=False); u1 = u(client, 1)
    assert client.get(f"/shop/stores/{ID}/tables", headers=riya).status_code == 404 and client.get(f"/shop/stores/{ID}/wait/look", headers=u1).status_code == 404
    a = times(client, u1, shop)["items"]; assert set(times(client, u1, shop)) == {"items"} and a[0]["left"] == 1      # "together", as before
    x = book(client, u1, shop, a[0]["at"], people=9).json(); assert x["state"] == "yes" and "table" not in x and "steps" not in x and book(client, u(client, 2), shop, a[0]["at"]).status_code == 409


def test_drawing(client, riya, shop):
    p = plan(client, riya); by = {t["no"]: t for t in p["tables"]}; assert p["seats"] == 16 and by["2"]["joins"] == ["3"] and by["4"]["floor"] == "First"
    assert client.get(f"/shop/stores/{ID}/tables", headers=u(client, 1)).status_code == 404
    assert client.put(f"/shop/stores/{ID}/tables", headers=riya, json={"was": "old", "tables": PLAN}).status_code == 409 and draw(client, riya, [PLAN[0], PLAN[0]]).status_code == 400 and draw(client, riya, [{**PLAN[1]}]).status_code in (400, 409)
    swap = [{**{k: t[k] for k in TB.TableIn.model_fields}, "no": {"1": "2", "2": "1"}.get(t["no"], t["no"]), "joins": []} for t in p["tables"]]; assert draw(client, riya, swap).status_code == 200


def test_a_table_for_the_people_and_never_two_on_one(client, riya, shop):
    us = [u(client, i) for i in range(1, 6)]; at = times(client, us[0], shop, "&people=6")["items"][0]; assert at["left"] == 1; at = at["at"]
    a = book(client, us[0], shop, at, people=6).json(); assert a["table"]["no"] == "4" and a["table"]["floor"] == "First"
    b = book(client, us[1], shop, at, people=7).json(); assert b["table"]["no"] == "2, 3"      # put together
    assert book(client, us[2], shop, at, people=3).status_code == 409 and book(client, us[2], shop, at, people=2).json()["table"]["no"] == "1" and book(client, us[3], shop, at, people=1).status_code == 409
    assert at not in [x["at"] for x in times(client, us[3], shop)["items"]] and step(client, us[1], b["id"], "cancel").status_code == 200
    t = {x["no"]: x for x in client.get(f"/shop/stores/{ID}/booking/tables?service={shop}&at={at}&people=2", headers=us[3]).json()["items"]}; assert t["2"]["free"] and not t["1"]["free"] and "who" not in t["1"]
    c = book(client, us[3], shop, at, people=2, table=t["3"]["id"]).json(); assert c["table"]["no"] == "3"
    later = at + 60 * B.MIN; d = step(client, us[3], c["id"], "change", at=later); assert d.status_code == 200 and d.json()["table"]["no"] == "3" and book(client, us[4], shop, at, people=2, table=t["3"]["id"]).status_code == 200


def test_two_people_at_the_same_moment(client, riya, shop):
    at = times(client, u(client, 1), shop, "&people=6")["items"][2]["at"]; hs = [u(client, i) for i in range(1, 5)]; go, out = Barrier(4), []
    def run(h): go.wait(); out.append(book(client, h, shop, at, people=6).status_code)
    ts = [Thread(target=run, args=(h,)) for h in hs]; [t.start() for t in ts]; [t.join() for t in ts]
    assert sorted(out) == [200, 200, 409, 409]      # table 4, and 2 with 3
    with SessionLocal() as db: ks = [k.table_id for k in db.query(TableTake).filter(TableTake.store_id == ID, TableTake.state == "kept")]; assert len(ks) == len(set(ks)) == 3


def test_blocking_moves_people_and_who_sits_where(client, riya, shop):
    u1 = u(client, 1); at = times(client, u1, shop)["items"][0]["at"]; a = book(client, u1, shop, at, people=2).json(); ts = {t["no"]: t["id"] for t in plan(client, riya)["tables"]}; assert a["table"]["no"] == "1"
    r = post(client, riya, f"tables/{ts['1']}/state", state="repair", why="Broken leg"); assert r.status_code == 200 and r.json()["stuck"] == [] and client.get(f"/shop/bookings/{a['id']}", headers=u1).json()["table"]["no"] == "2"
    assert post(client, u1, f"tables/{ts['2']}/state", state="blocked").status_code == 404 and post(client, riya, f"tables/{ts['2']}/state", state="blocked", until=5).status_code == 400
    for n in ("2", "3"): stuck = post(client, riya, f"tables/{ts[n]}/state", state="blocked", until=at + B.DAY).json()["stuck"]
    assert [x["booking"] for x in stuck] == [a["id"]] and draw(client, riya, PLAN[:1]).status_code in (400, 409)      # 4 is for three and more
    assert post(client, riya, "seating/move", booking=a["id"], tables=[ts["4"]]).status_code == 200 and client.get(f"/shop/bookings/{a['id']}", headers=u1).json()["table"]["no"] == "4"
    assert post(client, riya, f"tables/{ts['1']}/state", state="open").status_code == 200
    s = post(client, riya, "seating/sit", key="walkin-0001", people=2); assert s.status_code == 200, s.text
    s = post(client, riya, "seating/sit", key="walkin-0001", people=2).json(); assert s["seated"] == 1; t = next(x for x in s["tables"] if x["no"] == "1"); assert t["now"] == "seated" and t["who"]["walkIn"] and t["who"]["name"] is None
    s = post(client, riya, "seating/move", take=t["who"]["take"], tables=[ts["4"]]).json(); t = next(x for x in s["tables"] if x["now"] == "seated"); assert t["no"] == "4"
    for _ in range(2): s = post(client, riya, f"seating/{t['who']['take']}/left"); assert s.status_code == 200 and s.json()["seated"] == 0


def wait(client, h, people=2, **k): return post(client, h, "wait", key=f"wait-{next(N):08d}", people=people, **k)
def full(client, riya, monkeypatch):
    with SessionLocal() as db: s = db.get(S.ShopStore, ID); s.hours = {d: [["00:00", "24:00"]] for d in B.DAYS}; db.commit()
    monkeypatch.setattr(B, "open_now", lambda s, *a, **k: {"open": True})
    put(client, riya, wait=True); draw(client, riya, [{"no": "1", "seats": 4}]); s = post(client, riya, "seating/sit", key=f"sit-{next(N):08d}", people=2); assert s.status_code == 200, s.text
    return s.json()["tables"][0]["who"]["take"]

def test_waiting_line(client, riya, shop, monkeypatch):
    u1, u2, u3 = (u(client, i) for i in (1, 2, 3)); assert client.get(f"/shop/stores/{ID}/wait/look", headers=u1).status_code == 404      # the store didn't open its line
    take = full(client, riya, monkeypatch); l = client.get(f"/shop/stores/{ID}/wait/look?people=2", headers=u1).json(); assert l["ahead"] == 0 and l["about"] is None and l["most"] == 4
    a = wait(client, u1).json(); assert a["state"] == "waiting" and a["place"] == 1 and wait(client, u1).json()["id"] == a["id"]
    b = wait(client, u2, 4).json(); assert b["place"] == 2 and wait(client, u3, 5).status_code == 409      # no table for five
    c = post(client, riya, "wait/add", key="door-000001", name="Mani", people=2).json()["items"][-1]; assert c["name"] == "Mani"
    assert client.get(f"/shop/stores/{ID}/wait/list", headers=u1).status_code == 404 and client.post(f"/shop/waits/{a['id']}/yes", headers=u2).status_code == 404 and client.post(f"/shop/waits/{a['id']}/yes", headers=u1).status_code == 409
    post(client, riya, f"seating/{take}/left"); mine = client.get("/shop/waits", headers=u1).json()["items"][0]; assert mine["state"] == "offered" and mine["table"] == "1" and mine["until"]
    with SessionLocal() as db: db.get(StoreWait, a["id"]).offer_until = 1; db.commit(); W.sweep(db)      # no answer: the next in line
    assert client.get("/shop/waits", headers=u1).json()["items"][0]["state"] == "late"; mine = client.get("/shop/waits", headers=u2).json()["items"][0]; assert mine["state"] == "offered"
    assert client.post(f"/shop/waits/{b['id']}/yes", headers=u2).json()["coming"] and post(client, riya, f"wait/{b['id']}/seat").status_code == 200
    s = client.get(f"/shop/stores/{ID}/seating", headers=riya).json(); assert s["seated"] == 1 and s["tables"][0]["who"]["wait"] == b["id"]
    assert post(client, riya, f"wait/{c['id']}/no").json()["items"] == []
    with SessionLocal() as db: assert db.get(StoreWait, c["id"]).name == ""

def test_time_to_wait_comes_from_real_visits():
    T = [StoreTable(id="a", no="1", seats=4), StoreTable(id="b", no="2", seats=2)]; now = 1_000_000_000_000; M_ = B.MIN; sat = [(2, 40)] * 5
    assert W.about(T, {}, sat[:4], [], 2, now) is None and W.about(T, {}, sat, [], 2, now) == 0
    ends = {"a": now + 20 * M_, "b": now + 10 * M_}; assert W.about(T, ends, sat, [], 2, now) == 10 and W.about(T, ends, sat, [2], 2, now) == 20 and W.about(T, ends, sat, [2, 2], 2, now) == 50 and W.about(T, ends, sat, [], 5, now) is None

def test_clock_leaving_and_switched_off(client, riya, shop, monkeypatch):
    u1, u2 = u(client, 1), u(client, 2); take = full(client, riya, monkeypatch); w = wait(client, u1, note="Near the window").json(); x = wait(client, u2).json(); flags(monkeypatch, "tableWait", on=False)
    assert wait(client, u(client, 3)).status_code == 404 and post(client, riya, f"seating/{take}/left").status_code == 200 and client.get("/shop/waits", headers=u1).json()["items"][0]["state"] == "offered"      # who stands in line is still served
    with SessionLocal() as db: uid = db.get(StoreWait, w["id"]).user_id; W.erase(db, uid); db.commit()
    with SessionLocal() as db: r = db.get(StoreWait, w["id"]); assert (r.user_id, r.note, r.state, r.data) == (None, "", "left", {}); s = db.get(S.ShopStore, ID, with_for_update=True); W.serve(db, s); db.commit(); assert db.get(StoreWait, x["id"]).state == "offered"
    with SessionLocal() as db: db.query(TableTake).filter(TableTake.store_id == ID).update({"from_at": 1, "until_at": 5}); db.commit(); TB.sweep(db); assert not db.query(TableTake).filter(TableTake.store_id == ID, TableTake.state.in_(TB.LIVE)).count()


def test_rules(client, riya, shop, monkeypatch):
    from app.shop_book_more import missed
    flags(monkeypatch, "bookRules", "bookDays"); u1, u2 = u(client, 1), u(client, 2); v = put(client, riya, services=[{"id": shop, "name": "Table", "minutes": 60}], least=2, most=6, step=20, noticeMin=60, sameDay=False, cancelHours=24, missMost=1, text="We keep a table for 15 minutes")
    assert v["rules"]["most"] == 6 and v["own"]["step"] == 20 and put(client, riya, services=[{"id": shop, "name": "Table", "minutes": 60}])["own"]["least"] == 2      # an old app that sends no rules keeps them
    xs = times(client, u1, shop, "&people=2")["items"]; assert xs[1]["at"] - xs[0]["at"] == 20 * B.MIN and times(client, u1, shop, day=datetime.now(B.IST).date())["items"] == [] ; at = xs[0]["at"]
    q = client.post(f"/shop/stores/{ID}/booking/quote", headers=u1, json={"service": shop, "at": at, "people": 2}).json(); assert q["mustAgree"] and q["terms"]["cancelUntil"] == at - B.DAY and q["left"] == 3 and q["fee"] is None and "_fee" not in q
    assert book(client, u1, shop, at, people=2).status_code == 400 and book(client, u1, shop, at, people=2, agree=True, seen="x").status_code == 409 and book(client, u1, shop, at, people=1, agree=True).status_code == 409
    a = book(client, u1, shop, at, people=2, agree=True, seen=q["seen"]).json(); assert a["state"] == "yes" and a["terms"]["text"].startswith("We keep") and a["steps"][0]["to"] == "yes"
    assert client.post(f"/shop/stores/{ID}/booking/quote", headers=u1, json={"service": shop, "at": at, "people": 7}).json()["why"]
    ts = {t["no"]: t["id"] for t in plan(client, riya)["tables"]}; full_ = times(client, u2, shop, f"&people=2&table={ts['1']}&all=true")["items"]; assert full_[0] == {"at": at, "left": 0} and at not in [x["at"] for x in times(client, u2, shop, f"&people=2&table={ts['1']}")["items"]]
    d = client.get(f"/shop/stores/{ID}/booking/days?from={DAY}&days=7", headers=riya).json()["days"]; assert len(d) == 7 and d[0]["bookings"] == 1 and d[0]["people"] == 2 and d[0]["items"][0]["table"]["no"] == "1" and client.get(f"/shop/stores/{ID}/booking/days", headers=u1).status_code == 404
    n = client.get(f"/shop/stores/{ID}/today", headers=riya).json()["booking"]; assert n["next"]["id"] == a["id"] and n["free"]
    with SessionLocal() as db: r = db.get(S.ShopBooking, a["id"]); r.data = {**r.data, "terms": {**r.data["terms"], "cancelUntil": 5}}; db.commit()
    assert step(client, u1, a["id"], "cancel").json()["late"]
    with SessionLocal() as db: assert missed(db, ID, db.get(S.ShopBooking, a["id"]).user_id) == 1
    q = client.post(f"/shop/stores/{ID}/booking/quote", headers=u1, json={"service": shop, "at": at, "people": 2}).json(); assert q["byHand"] and book(client, u1, shop, at, people=2, agree=True, seen=q["seen"]).json()["state"] == "asked"      # called off too late once: the store decides

def test_the_admin_sets_the_limits_and_calls_off(client, admin, riya, shop, monkeypatch):
    from app import shop_times
    flags(monkeypatch, "bookRules"); real = shop_times.rule; import app.shop_book_more as X
    monkeypatch.setattr(X, "rule", lambda db, k, s=None: 4 if k == "bookMost" else real(db, k, s)); put(client, riya, most=20); u1 = u(client, 1); sid = client.get(f"/shop/stores/{ID}/booking", headers=u1).json(); assert sid["rules"]["most"] == 4 and "own" not in sid
    at = times(client, u1, sid["services"][0]["id"], "&people=2")["items"][0]["at"]; a = book(client, u1, sid["services"][0]["id"], at, people=2).json(); assert a["state"] == "yes"
    with SessionLocal() as db:
        adm = db.query(M.User).filter(M.User.role == "owner").first() or db.query(M.User).first(); v = X.desk_one(db, adm, a["id"]); assert v["actions"][0]["key"] == "cancel" and ["Table", "", "1"] in v["facts"]
        X.desk_act(db, adm, a["id"], "cancel", "The street is flooded", {}); db.commit(); assert TB.of(db, a["id"]) == [] and db.get(S.ShopBooking, a["id"]).state == "cancelled"
