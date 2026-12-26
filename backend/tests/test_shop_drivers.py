"""Drivers of the shop (features.shop, shopDrivers, shopLiveMap; all OFF): no job before staff said yes, one winner, the code at the door, the place only during a job, the door's address only for its driver."""
import pytest
from sqlalchemy import delete, select
from app import crypto_store as C, location_gate as G, models as M, shop_drivers as S
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_shop_drivers import ShopDriver, ShopJob
from app.payouts import CreatorKyc
from app.trust_models import TrustDoc
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
HOME, STORE, DOOR = (12.0, 78.0), (12.005, 78.0), (12.02, 78.0)
KEYS = ("shop", "shopDrivers", "shopLiveMap", "trust", "trustVault")

@pytest.fixture()
def people(client, monkeypatch):
    from app.cache import cache
    for k in KEYS: monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr(G, "allowed", lambda db, u: True); cache.clear()
    with SessionLocal() as db:
        for t in (ShopJob, ShopDriver, TrustDoc, CreatorKyc): db.execute(delete(t))
        db.execute(delete(M.KV).where(M.KV.ns.in_(("driverday", "driverpaper", "driverhelp")))); db.commit()
    out = []
    for e in ("riya@vibeloop.app", "u2@demo.vibeloop.app", "fan1@demo.vibeloop.app", "fan2@demo.vibeloop.app"):
        h = login(client, e); out.append((h, client.get("/me", headers=h).json()["id"]))
    with SessionLocal() as db:
        for _, i in out: u = db.get(M.User, i); u.profile = {**(u.profile or {}), "birthDate": "1995-01-01", "teen": False}
        db.commit()
    return out

def driver(uid, state="open", **k):
    with SessionLocal() as db:
        db.merge(ShopDriver(**{**dict(user_id=uid, state=state, vehicle="two", works=["stores"], allowed=["stores"], pin="636701", town="Town", lat=HOME[0], lng=HOME[1], km=5, helper_enc=C.encrypt('{"name": "Amma", "phone": "9000000001"}'), version=1), **k}))
        db.merge(CreatorKyc(creator_id=uid, legal_name="R", pan_enc="x", status="verified"))
        for p in S.PAPERS[:-1]: db.add(TrustDoc(user_id=uid, kind="pan" if p == "identity" else p, status="accepted", decided_at=1, files_enc=[], valid_until=M.now_ms() + 90 * S.DAY))
        db.commit()

def job(ref="sop_1", **k):
    with SessionLocal() as db:
        j = S.make_job(db, **{**dict(order_ref=ref, work="stores", from_name="Selvi Foods", from_addr="1 Bazaar", to_area="Lake Road", to={"name": "Anu", "address": "7 Lake Road, blue gate"}, from_at=STORE, to_at=DOOR, from_pin="636701", code="4821"), **k}); db.commit(); return j.id
def go(client, h, j, to, want=200, **k):
    r = client.post(f"/shop-jobs/{j}/step", headers=h, json={"to": to, **k}); assert r.status_code == want, r.text; return r.json()

def test_everything_is_off(client, riya):
    for m, p, b in (("get", "/me/driver", None), ("put", "/me/driver", {"km": 3}), ("post", "/me/driver/send", None), ("post", "/me/driver/online", {"on": True}), ("post", "/shop-jobs/x/take", None)):
        assert client.request(m, p, headers=riya, json=b).status_code == 404, p
    assert not any(BASE["features"][k] for k in KEYS[:3])

def test_joining_needs_every_paper_and_a_person(client, people, admin):
    (h, uid), *_ = people
    r = client.put("/me/driver", headers=h, json={"works": ["stores", "food"], "km": 50, "helper": {"name": "Amma", "phone": "9000000001"}}).json()
    assert r["state"] == "draft" and r["km"] == 15 and "pin" in r["missing"] and "driving_licence" in r["missing"]
    assert client.post("/me/driver/send", headers=h).status_code == 400
    with SessionLocal() as db: assert "9000000001" not in db.get(ShopDriver, uid).helper_enc
    driver(uid, "draft")
    with SessionLocal() as db: db.get(CreatorKyc, uid).status = "pending"; db.commit()
    v = client.post("/me/driver/send", headers=h); assert v.json()["state"] == "waiting"
    assert client.post("/me/driver/online", headers=h, json={"on": True}).status_code == 409
    assert client.put("/me/driver", headers=h, json={"vehicle": "three"}).status_code == 409
    desk = f"/admin/shop/desks/drivers/{uid}"; do = lambda action, reason="Looked at every paper": client.post(desk, headers=admin, json={"action": action, "reason": reason})
    assert client.get(desk, headers=h).status_code == 403 and uid in [x["id"] for x in client.get("/admin/shop/desks/drivers", headers=admin).json()["rows"]] and "9000000001" not in client.get(desk, headers=admin).text
    r = do("open"); assert r.status_code == 409 and "Bank account" in r.json()["detail"] and do("refuse", "no").status_code == 422
    with SessionLocal() as db: db.get(CreatorKyc, uid).status = "verified"; db.commit()
    assert do("open").status_code == 200 and do("refuse").status_code == 409 and do("stop_stores").status_code == 200 and client.get("/me/driver", headers=h).json()["allowed"] == []; do("allow_stores")
    assert client.post("/me/driver/online", headers=h, json={"on": True}).json()["online"]
    assert do("pause").status_code == 200 and not client.get("/me/driver", headers=h).json()["online"]

def test_a_job_from_the_store_to_the_door(client, people):
    (h, uid), (h2, u2), (hb, buyer), _ = people; driver(uid); driver(u2); seen = []
    S.ON_STEP.append(f := lambda db, j, old: seen.append((old, j.state)))
    try:
        for x in (h, h2): client.post("/me/driver/online", headers=x, json={"on": True})
        with SessionLocal() as db: assert set(S.free_drivers(db, *STORE, "636701", "stores")) == {uid, u2} and not S.free_drivers(db, *STORE, "636701", "food") and not S.free_drivers(db, 20.0, 78.0, "", "stores")
        j = job(buyer_id=buyer, cash_paise=9000); assert job(buyer_id=buyer) == j      # the same part again
        free = client.post("/me/driver/jobs", headers=h, json={}).json()["free"]; assert [x["id"] for x in free] == [j] and "blue gate" not in str(free) and "Anu" not in str(free) and "4821" not in str(free)
        assert client.post(f"/shop-jobs/{j}/take", headers=hb).status_code == 409
        got = client.post(f"/shop-jobs/{j}/take", headers=h); assert "blue gate" in got.json()["to"]["address"] and "4821" not in got.text
        assert client.post(f"/shop-jobs/{j}/take", headers=h).status_code == 200 and client.post(f"/shop-jobs/{j}/take", headers=h2).status_code == 409
        assert client.post(f"/shop-jobs/{j}/step", headers=h2, json={"to": "picked"}).status_code == 404
        t = client.get("/shop-jobs/of/sop_1", headers=hb).json(); assert t["driver"] and t["code"] is None and t["live"] is None
        assert client.get("/shop-jobs/of/sop_1", headers=h2).status_code == 404
        assert client.put("/shop-jobs/of/sop_1/wishes", headers=hb, json={"noBell": True, "landmark": "Temple"}).status_code == 200
        go(client, h, j, "at_door", 409); go(client, h, j, "picked"); assert client.put(f"/shop-jobs/{j}/place", headers=h, json={"lat": 12.01, "lng": 78.0}).json()["live"]
        t = client.get("/shop-jobs/of/sop_1", headers=hb).json(); assert t["live"]["lat"] == 12.01 and 1 <= t["minutes"] <= 10 and t["code"] == "4821" and t["wishes"]["noBell"]
        go(client, h, j, "at_door"); go(client, h, j, "delivered", 400, code="0000", cashPaise=9000); go(client, h, j, "delivered", 400, code="4821"); go(client, h, j, "delivered", code="4821", cashPaise=9000)
        t = client.get("/shop-jobs/of/sop_1", headers=hb).json(); assert t["state"] == "delivered" and t["live"] is None and t["driver"] is None and t["code"] is None
        assert client.put(f"/shop-jobs/{j}/place", headers=h, json={"lat": 12.01, "lng": 78.0}).json() == {"live": False}
        with SessionLocal() as db: assert db.get(ShopJob, j).live is None
        d = client.get("/me/driver/day", headers=h).json(); assert d["trips"] == {"stores": 1} and d["cashPaise"] == 9000 and d["payPaise"] is None
        assert seen == [("open", "taken"), ("taken", "picked"), ("picked", "at_door"), ("at_door", "delivered")]
    finally: S.ON_STEP.remove(f)

def test_giving_back_has_an_end(client, people, admin):
    (h, uid), _, (hb, buyer), _ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); j = job(buyer_id=buyer); w = lambda x: client.post(f"/shop-jobs/{j}/{x}", headers=h)
    f = client.post("/me/driver/jobs", headers=h, json={}).json()["free"][0]; assert f["trip"] == 1500 and w("take").json()["trip"] not in (None, 1500); w("release")      # half kilometres before, exact after
    for _ in range(4): assert w("take").status_code == 200 and w("release").status_code == 200
    w("take"); r = w("release"); assert r.status_code == 409 and "gave back 5 jobs" in r.text and "Safety" in r.text
    d = client.get(f"/admin/shop/desks/drivers/{uid}", headers=admin).json(); assert next(x for x in d["facts"] if x[0] == "Gave back today")[2] == 5
    assert next(x for x in client.get("/admin/shop/desks/drivers", headers=admin).json()["settings"] if x["key"] == "releasesDay")["value"] == 5
    i = client.post("/me/driver/help", headers=h, json={"kind": "wrong", "note": "Too heavy", "jobId": j}).json()["id"]; p = f"/admin/shop/desks/driver-help/{i}"; assert "release" in [a["key"] for a in client.get(p, headers=admin).json()["actions"]]
    r = client.post(p, headers=admin, json={"action": "release", "reason": "Too heavy for them"}); assert r.status_code == 200 and "Taken back" in r.text
    with SessionLocal() as db: x = db.get(ShopJob, j); assert (x.state, x.driver_id) == ("open", None); r = db.get(M.KV, ("shop", "drivers")) or M.KV(ns="shop", key="drivers", value={}); was = dict(r.value); r.value = {**was, "releasesDay": 6}; db.merge(r); db.commit()
    try: w("take"); assert w("release").status_code == 200; w("take"); assert w("release").status_code == 409      # the admin's number
    finally:
        with SessionLocal() as db: db.get(M.KV, ("shop", "drivers")).value = was; db.commit()

def test_nobody_at_home(client, people, monkeypatch):
    (h, uid), _, (hb, buyer), _ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); j = job(buyer_id=buyer)
    client.post(f"/shop-jobs/{j}/take", headers=h); go(client, h, j, "picked"); go(client, h, j, "at_door"); do = lambda x: client.post(f"/shop-jobs/{j}/nobody", headers=h, json={"do": x}).status_code
    assert do("back") == 409 and do("ring") == 200 and do("ring") == 409 and do("neighbour") == 200
    now = M.now_ms(); monkeypatch.setattr(M, "now_ms", lambda: now + 60_000); assert do("ring") == 200 and do("back") == 409
    assert client.post("/shop-jobs/of/sop_1/neighbour", headers=hb, json={"yes": False}).json() == {"neighbour": "no"}; go(client, h, j, "delivered", 400)
    monkeypatch.setattr(M, "now_ms", lambda: now + 6 * 60_000); assert do("back") == 200; go(client, h, j, "came_back"); assert client.get("/me/driver/day", headers=h).json()["back"] == 1

def test_five_wrong_codes_and_a_yes_for_the_neighbour(client, people):
    (h, uid), _, (hb, buyer), _ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); j = job(buyer_id=buyer)
    client.post(f"/shop-jobs/{j}/take", headers=h); go(client, h, j, "picked"); go(client, h, j, "at_door")
    for _ in range(5): go(client, h, j, "delivered", 400, code="0000")
    go(client, h, j, "delivered", 409, code="4821"); client.post(f"/shop-jobs/{j}/nobody", headers=h, json={"do": "neighbour"}); client.post("/shop-jobs/of/sop_1/neighbour", headers=hb, json={"yes": True}); go(client, h, j, "delivered")

def test_a_running_job_outlives_the_switch_and_a_paused_account(client, people, monkeypatch):
    (h, uid), (h2, u2), (hb, buyer), _ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); j = job(buyer_id=buyer); client.post(f"/shop-jobs/{j}/take", headers=h); go(client, h, j, "picked")
    client.put(f"/shop-jobs/{j}/place", headers=h, json={"lat": 12.01, "lng": 78.0})
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "shopDrivers", False); cache.clear()
    assert client.get("/shop-jobs/of/sop_1", headers=hb).json()["live"] is None and client.put(f"/shop-jobs/{j}/place", headers=h, json={"lat": 12.01, "lng": 78.0}).json() == {"live": False}
    r = client.post("/me/driver/jobs", headers=h, json={}).json(); assert len(r["running"]) == 1 and r["free"] == []
    assert client.post("/me/driver/help", headers=h, json={"kind": "accident", "jobId": j}).status_code == 200      # help always works
    go(client, h, j, "at_door"); go(client, h, j, "delivered", code="4821"); assert client.post("/me/driver/online", headers=h, json={"on": False}).status_code == 200

def test_a_shops_own_person_and_an_ended_paper(client, people):
    (h, uid), (h2, u2), _, _ = people; driver(uid, store_id="sst_1"); driver(u2)
    for x in (h, h2): client.post("/me/driver/online", headers=x, json={"on": True})
    a, b = job("a", store_id="sst_1", own_only=True), job("b", store_id="sst_2"); see = lambda x: [i["id"] for i in client.post("/me/driver/jobs", headers=x, json={}).json()["free"]]
    assert see(h) == [a] and see(h2) == [b] and client.post(f"/shop-jobs/{a}/take", headers=h2).status_code == 409 and client.post(f"/shop-jobs/{b}/take", headers=h).status_code == 409
    with SessionLocal() as db: d = db.scalar(select(TrustDoc).where(TrustDoc.user_id == u2, TrustDoc.kind == "vehicle_insurance")); d.valid_until = M.now_ms() - 1; db.commit()
    assert see(h2) == [] and "ended" in client.post(f"/shop-jobs/{b}/take", headers=h2).json()["detail"]
    with SessionLocal() as db:      # a new paper beside the old one that still runs: work goes on
        d = db.scalar(select(TrustDoc).where(TrustDoc.user_id == u2, TrustDoc.kind == "vehicle_insurance")); d.valid_until = M.now_ms() + S.DAY; d.status = "withdrawn"; db.flush(); db.add(TrustDoc(user_id=u2, kind="vehicle_insurance", status="added", files_enc=[])); db.commit()
    assert see(h2) == [b]

def test_the_clock_and_a_cancelled_order(client, people):
    (h, uid), _, (hb, buyer), _ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); a, b = job("a", buyer_id=buyer), job("b", buyer_id=buyer)
    for x in (a, b): client.post(f"/shop-jobs/{x}/take", headers=h)
    go(client, h, b, "picked")
    with SessionLocal() as db: assert S.cancel_job(db, "a") == "cancelled" and S.cancel_job(db, "b") == "going_back" and S.cancel_job(db, "none") is None; db.commit()
    with SessionLocal() as db:
        db.get(ShopJob, a).over_at -= 8 * S.DAY; db.get(ShopDriver, uid).on_since -= 11 * 3_600_000
        for t in db.scalars(select(TrustDoc).where(TrustDoc.user_id == uid, TrustDoc.kind == "driving_licence")): t.valid_until = M.now_ms() + 10 * S.DAY
        db.commit(); n = S.sweep(db); assert n["off"] >= 1 and n["addresses"] >= 1 and n["papers"] == 1 and S.sweep(db)["papers"] == 0
        assert db.get(ShopJob, a).to_enc is None and db.get(ShopJob, b).to_enc; assert client.get("/me/driver/day", headers=h).json()["weekMinutes"] >= 600

def test_leaving_empties_the_names(client, people):
    (h, uid), _, (hb, buyer), _ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); a = job("a", buyer_id=buyer); client.post(f"/shop-jobs/{a}/take", headers=h)
    with SessionLocal() as db:
        from app.shop_erase import erase
        erase(db, uid); db.commit(); j = db.get(ShopJob, a); assert j.state == "open" and j.driver_id is None and j.buyer_id == buyer
        S.cancel_job(db, "a"); erase(db, buyer); db.commit(); db.refresh(j); assert j.to_enc is None and j.code_enc is None

def test_settings_and_the_help_desk(client, people, admin):
    (h, uid), *_ = people; driver(uid); d = "/admin/shop/desks/drivers"; put = lambda **v: client.put(d, headers=admin, json={"values": v, "reason": "Owner asked for it"}).status_code
    assert put(maxKm=20) == 200 and put(maxKm=900) == 400 and put(maxKm=True) == 400 and put(x=1) == 400 and put(paper_driving_licence=False) == 400 and put(paper_bank=False) == 200
    assert "bank" not in [p["kind"] for p in client.get("/me/driver", headers=h).json()["papers"]]; assert put(maxKm=15, paper_bank=True) == 200
    i = client.post("/me/driver/help", headers=h, json={"kind": "accident", "note": "Near the bridge"}).json()["id"]; p = "/admin/shop/desks/driver-help"
    assert [x["id"] for x in client.get(p, headers=admin).json()["rows"]] == [i] and "Near the bridge" in client.get(f"{p}/{i}", headers=admin).text
    assert client.post(f"{p}/{i}", headers=admin, json={"action": "done", "reason": "Called, all is well"}).status_code == 200 and client.get(p, headers=admin).json()["rows"] == []

def test_two_people_block(people, client):
    (h, uid), (b, buyer), *_ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True})
    a, c = job("sop_a", buyer_id=buyer), job("sop_b", buyer_id=buyer); a, c = (x if isinstance(x, str) else x.id for x in (a, c))
    for x in (a, c): assert client.post(f"/shop-jobs/{x}/take", headers=h).status_code == 200
    go(client, h, a, "picked"); assert "block" not in S.CAN
    with SessionLocal() as db:
        d = db.get(ShopDriver, uid); d.state = "blocked"; S.stop_work(db, d); db.commit()
        assert d.on_since is None and db.get(ShopJob, a).state == "picked" and db.get(ShopJob, c).state == "open" and db.get(ShopJob, c).driver_id is None
    go(client, h, a, "at_door"); go(client, h, a, "delivered", code="4821")

def test_a_new_paper_never_loses_the_old_one(people, client):
    (h, uid), *_ = people; driver(uid); now = M.now_ms()
    with SessionLocal() as db: old = db.scalar(select(TrustDoc.id).where(TrustDoc.user_id == uid, TrustDoc.kind == "vehicle_papers"))
    post = lambda n, rep: client.post("/me/trust/docs", headers=h, json={"kind": "vehicle_papers", "number": n, "replaces": rep, "validUntil": now + 400 * S.DAY})  # noqa: E731
    assert post("!", old).status_code == 400 and post("TN29AB1234", None).status_code == 409 and post("TN29AB1234", "no-such").status_code == 409
    state = lambda: next(p["state"] for p in client.get("/me/driver", headers=h).json()["papers"] if p["kind"] == "vehicle_papers")  # noqa: E731
    assert state() == "accepted"; r = post("TN29AB1234", old); assert r.status_code == 200, r.text; assert state() == "renewing"

def test_jobs_of_our_other_apps_are_on_the_same_list(people, client, monkeypatch):
    (h, uid), (b, buyer), *_ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); j = job("sop_z", buyer_id=buyer); j = j if isinstance(j, str) else j.id
    rows = [{"id": f"x{i}", "sourceName": "NXA Ride", "kind": "parcel", "state": s} for i, s in enumerate(("new", "accepted"))]; monkeypatch.setattr(S, "other_apps", lambda db, u: rows)
    r = client.post("/me/driver/jobs", headers=h, json={}).json(); assert [x["id"] for x in r["apps"]] == ["x0", "x1"] and r["free"]
    rows += [{**rows[1], "id": "x2"}, {**rows[1], "id": "x3"}]; r = client.post("/me/driver/jobs", headers=h, json={}).json(); assert [x["id"] for x in r["apps"]] == ["x1", "x2", "x3"] and r["free"] == []
    assert client.post(f"/shop-jobs/{j}/take", headers=h).status_code == 409      # three at once, whichever app they come from

@pytest.mark.parametrize("who", ["buyer_id", "sender_id"])
@pytest.mark.parametrize("by_driver", [False, True])
def test_a_blocked_pair_never_meets(people, client, who, by_driver):
    """SAFETY_23 number 2: not in the list, no ring, and the same words as for a job somebody else has."""
    (h, uid), _, (_, other), _ = people; driver(uid); assert client.post("/me/driver/online", headers=h, json={"on": True}).status_code == 200
    a, b = (uid, other) if by_driver else (other, uid); j = job("bl", **{who: other}); near = {"at": {"lat": HOME[0], "lng": HOME[1]}}
    def free():
        with SessionLocal() as db: rings = uid in S._free(db, db.get(ShopJob, j))
        return rings, j in [x["id"] for x in client.post("/me/driver/jobs", headers=h, json=near).json()["free"]]
    assert free() == (True, True)
    with SessionLocal() as db: db.add(M.Edge(user_id=a, target=b, kind="block")); db.commit()
    try: seen = free(); r = client.post(f"/shop-jobs/{j}/take", headers=h)
    finally:
        with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.user_id == a, M.Edge.target == b, M.Edge.kind == "block")); db.commit()
    assert seen == (False, False) and r.status_code == 409 and "Somebody else has this one" in r.text and "blue gate" not in r.text
    assert client.post(f"/shop-jobs/{j}/take", headers=h).status_code == 200

def test_the_way_back_shows_no_home_and_two_taps_call_once(people, client):
    (h, uid), _, (_, buyer), _ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); j = job("bk", buyer_id=buyer)
    assert "blue gate" in client.post(f"/shop-jobs/{j}/take", headers=h).text; go(client, h, j, "picked")
    with SessionLocal() as db: assert S.cancel_job(db, "bk") == "going_back"; db.commit()
    r = client.post("/me/driver/jobs", headers=h, json={}); assert r.json()["running"][0]["state"] == "going_back" and "blue gate" not in r.text and r.json()["running"][0]["to"] is None and r.json()["running"][0]["toAt"] is None
    def notices():
        with SessionLocal() as db: return db.query(M.Notice).filter(M.Notice.title == "A driver needs help").count()
    ask = lambda **k: client.post("/me/driver/help", headers=h, json={"kind": "wrong", "jobId": j, **k}).json()["id"]
    one = ask(); n = notices(); assert n and ask(note="At the bridge") == one and notices() == n and ask(kind="accident") != one
    with SessionLocal() as db: assert db.get(M.KV, ("driverhelp", one)).value["note"] == "At the bridge"

def test_the_road_server_says_when_they_arrive(client, people, monkeypatch):
    """liveEta: first to the store, then to the door. Asked once for a while, never in the answer to the driver's phone, and without it the straight guess stays."""
    from app import trip_route as R
    from app.cache import cache
    (h, uid), _, (hb, buyer), _ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); j = job(buyer_id=buyer); client.post(f"/shop-jobs/{j}/take", headers=h); asked = []
    monkeypatch.setattr(R, "router_url", lambda db=None: "http://road"); monkeypatch.setattr(R, "ask", lambda b, wait=12: asked.append((b.to.lat, b.by, wait)) or [{"min": 17, "km": 3.2}])
    at = lambda lat: client.put(f"/shop-jobs/{j}/place", headers=h, json={"lat": lat, "lng": 78.0}); see = lambda: client.get("/shop-jobs/of/sop_1", headers=hb).json()
    at(12.0); t = see(); assert not asked and t["to"] == "store" and t["byRoad"] is False and t["minutes"] < 17 and t["store"] == {"lat": STORE[0], "lng": 78.0}
    monkeypatch.setitem(BASE["features"], "liveEta", True); cache.clear()
    at(12.0); at(12.0001); t = see(); assert asked == [(STORE[0], "two", 4)] and t["minutes"] == 17 and t["byRoad"] and set(t["live"]) == {"lat", "lng", "at"}
    go(client, h, j, "picked"); t = see(); assert t["to"] == "home" and t["byRoad"] is False and t["store"] is None      # the minutes to the store say nothing about the door
    at(12.005); t = see(); assert asked[-1][0] == DOOR[0] and t["minutes"] == 17 and t["byRoad"]
    monkeypatch.setattr(R, "ask", lambda b, wait=12: 1 / 0); assert at(12.015).json() == {"live": True} and see()["minutes"] == 17      # a broken road server never hurts
    go(client, h, j, "at_door"); assert see()["minutes"] is None

def test_a_silent_phone_gives_no_minutes():
    """An old place is shown with its time, never as "3 minutes"."""
    from types import SimpleNamespace as N
    from app import live_eta as LE, models as M, shop_drivers as D
    j = N(state="picked", live={"lat": 12.0, "lng": 78.0, "at": M.now_ms() - LE.FRESH - 1000}); assert D.way(None, j, "two") == {"to": D.GOAL["picked"], "metres": None, "minutes": None, "byRoad": False}

def test_a_no_to_a_driver_brings_the_opening_back(client, people, admin):
    """What was paid for the opening goes back when staff say no. After a yes it is used."""
    from app import models_shop as SH, shop_pay as SP
    from app.kvutil import kv_put
    (_, uid), *_ = people; no = lambda: client.post(f"/admin/shop/desks/drivers/{uid}", headers=admin, json={"action": "refuse", "reason": "The licence can not be read"})
    def paid(key):
        with SessionLocal() as db:
            pl = SH.ShopPlan(side="driver", name="Rider", days=30, price=5000, active=False, what={}); db.add(pl); db.flush(); u = SH.ShopPlanUse(owner_id=uid, plan_id=pl.id, state="live", from_at=M.now_ms(), until_at=M.now_ms() + S.DAY, key=M.nid(key)); db.add(u); db.flush()
            SP.put(db, uid, "driver", "add", 5000, M.nid("a")); SP.take(db, uid, "driver", "plan", 5000, 0, f"{u.id}:plan", "Rider", ref=u.id); kv_put(db, SP.PAID, u.id, {"lines": [{"kind": "plan", "gross": 5000, "tax": 0}], "total": 5000, "tax": 0, "how": "wallet", "backIfNo": 5000}); db.commit(); return u.id
    def again():
        with SessionLocal() as db: db.get(ShopDriver, uid).state = "waiting"; db.commit()
    had = lambda: sum(x["amount"] for x in _wallet(uid)); first = paid("k"); before = had(); driver(uid, "waiting"); r = no()
    assert r.status_code == 200 and r.json()["said"] == "Sent back. ₹50.00 goes back to them" and had() == before + 5000, r.text
    second = paid("k"); before = had(); again(); assert client.post(f"/admin/shop/desks/drivers/{uid}", headers=admin, json={"action": "open", "reason": "Looked at every paper"}).json()["said"] == "They may drive now"
    again(); assert no().json()["said"] == "Sent back" and had() == before
    with SessionLocal() as db: assert [db.get(SH.ShopPlanUse, i).state for i in (first, second)] == ["stopped", "live"]

def _wallet(uid):
    from app import shop_pay as SP
    with SessionLocal() as db: return SP.wallet(db, uid, "driver")
