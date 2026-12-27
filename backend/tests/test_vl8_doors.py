"""Each of vl8's extra parts by itself (27 Dec): this one switch OFF closes its own routes while all the others stay open, and the wrong person is refused.
Also two faults: "I'm not OK" in a lift really tells the staff, and a store's answer to a buyer who is leaving is kept."""
import pytest
from sqlalchemy import delete, select
from app import models as M, models_lift as L, shop_growth as G
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.more_parts import LIFT, SHOP, _today
from tests import test_trust as TT
from tests.conftest import login
from tests.test_home_services import A, ask, at, home, me  # noqa: F401
from tests.test_lift import lift, ok, pay, pick, see, want, yes  # noqa: F401
from tests.test_lift_desks import act, desk
from tests.test_own_people import on as own_on  # noqa: F401
from tests.test_shop_drivers import people  # noqa: F401
from tests.test_shop_orders import buy, put, shop  # noqa: F401
from tests.test_trust import blob_dir, staff  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    import app.config as config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()


def _each(monkeypatch, client, doors):
    """doors: part -> [(headers, method, path, body)]. All ON: every door opens. One OFF: only its own doors close, with 404."""
    def code(d): h, m, p, b = d; return client.request(m, p, headers=h, **({"json": b} if b is not None else {})).status_code
    for part, ds in doors.items():
        for d in ds: assert code(d) == 200, (part, d[1:3], code(d))
    for part, ds in doors.items():
        with monkeypatch.context() as off:
            off.setitem(BASE["features"], part, False)
            for d in ds: assert code(d) == 404, (part, "OFF", d[1:3])
            for o, xs in doors.items():
                if o != part: assert code(xs[0]) == 200, (part, "OFF closes", o)


def test_shop_parts_alone(shop, monkeypatch):
    x = shop; s = f"/shop/stores/{x.sid}"; b, o = x.buyer, x.seller
    for p in (*SHOP, *G.PARTS, "shopWishes"): monkeypatch.setitem(BASE["features"], p, True)
    uid = ok(x.c.get("/me", headers=b))["id"]; ok(put(x, x.rice, 1)); buy(x); ok(x.c.put(f"/shop/wishes/{x.rice}", headers=b))
    tok = ok(x.c.post("/shop/me/wishes/share", headers=b))["token"]
    _each(monkeypatch, x.c, {
        "shopKhata": [(o, "GET", s + "/khata", None), (b, "GET", s + "/khata/mine", None), (o, "POST", s + "/khata", {"buyer": uid, "amount": 100})],
        "shopBottles": [(o, "GET", s + "/bottles", None), (b, "GET", s + "/bottles/mine", None), (o, "POST", s + "/bottles", {"buyer": uid, "amount": 1})],
        "shopPool": [(b, "GET", s + "/pool?pin=560001", None), (b, "POST", s + "/pool", {"pin": "560001"})],
        "storeTryHome": [(b, "GET", s + "/try", None)],
        "storeLive": [(b, "GET", s + "/live-hour", None), (o, "PUT", s + "/live-hour", {"at": M.now_ms() + 60_000, "minutes": 30, "title": "New rice"})],
        "wishShare": [(x.other, "GET", f"/shop/wishes/{tok}", None)],
        "passportQuest": [(b, "GET", "/shop/me/quest", None)],
        "shopLooks": [(b, "GET", "/shop/me/looks", None), (b, "POST", "/shop/me/looks", {"name": "Dinner", "productIds": [x.rice, x.dal]})],
        "makerCorner": [(b, "GET", "/shop/makers", None), (o, "PUT", s + "/maker", {"on": True, "craft": "Pots"})],
        "shopFunnel": [(o, "GET", s + "/funnel", None)], "shopSales": [(o, "GET", s + "/sales", None)]})
    assert ok(x.c.get(s + "/live-hour", headers=b))["live"]["title"] == "New rice"
    for m, p, j in (("GET", "/khata", None), ("GET", "/bottles", None), ("POST", "/khata", {"buyer": uid, "amount": -100}), ("PUT", "/live-hour", {"at": M.now_ms(), "minutes": 30, "title": "Not mine"}),
                    ("PUT", "/maker", {"on": False}), ("GET", "/funnel", None), ("GET", "/sales", None), ("POST", "/try/x/answer", {"yes": True})):
        assert x.c.request(m, s + p, headers=b, **({"json": j} if j else {})).status_code == 404, p      # a buyer isn't the store
    assert ok(x.c.get(s + "/khata/mine", headers=x.other)) == {"open": 0, "rows": []}      # nobody reads another buyer's lines


def test_the_answer_to_a_leaving_buyer_is_kept(shop, monkeypatch):
    x = shop; monkeypatch.setitem(BASE["features"], "storeTryHome", True); s = f"/shop/stores/{x.sid}/try"; told = []
    t = ok(x.c.post(s, headers=x.buyer, json={"productIds": [x.rice], "day": "2099-01-01", "slot": "evening"}))["id"]
    monkeypatch.setattr("app.more_parts.gone_for", lambda *a: True); monkeypatch.setattr("app.more_parts.F.tell", lambda *a, **k: told.append(a))
    assert ok(x.c.post(f"{s}/{t}/answer", headers=x.seller, json={"yes": False})) == {"state": "no"} and not told
    assert next(r for r in ok(x.c.get(s, headers=x.seller))["items"] if r["id"] == t)["state"] == "no"


def test_home_parts_alone(client, riya, home, me, monkeypatch):
    parts = [k for k, v in SHOP.items() if v[2] == "Home services"]
    for p in parts: monkeypatch.setitem(BASE["features"], p, True)
    bid = ask(client, me, at(9)).json()["id"]; u, b = f"/home/helpers/{A}", f"/home/bookings/{bid}"
    doors = {"homeDays": [(me, "GET", f"{u}/days?month={_today()[:7]}", None), (me, "POST", u + "/days", {"day": _today(), "came": True})],
             "homeLeave": [(riya, "GET", u + "/leave", None), (riya, "POST", u + "/leave", {"day": "2999-01-02"})],
             "homeMenu": [(me, "GET", u + "/menu", None), (me, "PUT", u + "/menu", {"days": {"mon": ["Idli"]}})],
             "homeNeeds": [(me, "GET", u + "/needs", None), (riya, "POST", u + "/needs", {"booking": bid, "items": ["Rice"]}), (me, "POST", u + "/needs/approve", None)],
             "homeSkills": [(me, "GET", u + "/skills", None), (riya, "PUT", u + "/skills", {"skills": ["Deep clean"]})],
             "homeChecklist": [(me, "GET", b + "/checklist", None), (me, "PUT", b + "/checklist", {"items": ["Sweep"]}), (riya, "POST", b + "/checklist/0", None)],
             "homeCard": [(me, "GET", u + "/card", None)],
             "homeGifts": [(me, "GET", u + "/gifts", None), (me, "POST", u + "/gifts", {"what": "Saree", "day": "2026-01-14"})],
             "homeCareLog": [(me, "GET", b + "/diary", None), (riya, "POST", b + "/diary/new", {"text": "Ate lunch"})]}
    assert set(doors) == set(parts); _each(monkeypatch, client, doors)
    other = login(client, "u5@demo.vibeloop.app")      # never booked this helper
    for p in (f"{u}/days?month={_today()[:7]}", u + "/leave", u + "/menu", u + "/needs", u + "/gifts", b + "/checklist", b + "/diary"): assert client.get(p, headers=other).status_code == 404, p
    assert client.put(b + "/checklist", headers=other, json={"items": ["Mine"]}).status_code == 404 and client.put(u + "/skills", headers=other, json={"skills": ["Cook"]}).status_code == 422
    assert client.put(f"/admin/home/skills/{A}", headers=me, json={"seen": [], "reason": "not staff"}).status_code == 403


@pytest.fixture
def ride(lift, monkeypatch):  # noqa: F811
    for p in LIFT: monkeypatch.setitem(BASE["features"], p, True)
    return lift


def test_lift_parts_alone(ride, admin, monkeypatch):
    x = ride; o = want(x); n = f"/lift/orders/{o['id']}/notes"
    from tests.test_v6 import upload_png
    pic = upload_png(x.c, x.u)
    with SessionLocal() as db: kv_put(db, "lift", "area", {"TN": {p: True for p in (*LIFT, "liftBike", "liftCar", "liftAuto", "liftWay")}}); kv_put(db, "lift_queue", "places", {"items": [{"id": "q_doors", "name": "Bus stand", "state": "TN"}]}); db.commit()
    _each(monkeypatch, x.c, {
        "liftCommute": [(x.u, "GET", "/lift/me/commute?state=TN", None), (x.u, "PUT", "/lift/me/commute?state=TN", {"days": [0], "at": "09:00", "fromName": "Home", "toName": "Office"})],
        "liftGreen": [(x.u, "GET", "/lift/me/green?state=TN", None)],
        "liftLuggage": [(x.u, "POST", n, {"bag": "M"})], "liftPets": [(x.u, "POST", n, {"pet": True})], "liftSpot": [(x.u, "POST", n, {"spot": pic})],
        "liftCheck": [(x.u, "GET", f"/lift/orders/{o['id']}/check", None)],
        "liftQueue": [(x.d, "GET", "/lift/queues", None), (x.d, "POST", "/lift/queues/q_doors/join", None)]})
    assert x.c.get(f"/lift/orders/{o['id']}/check", headers=x.u2).status_code == 404 and x.c.post(n, headers=x.u2, json={"pet": True}).status_code == 404
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == "lift_queue")); db.commit()


def test_not_ok_tells_the_staff(ride, admin, monkeypatch):
    x = ride; o = want(x); yes(x, o); pick(x, o); pay(o); url, pushed = f"/lift/orders/{o['id']}/check", []
    monkeypatch.setattr("app.help_now.tell_staff", lambda ids, t, b, loud: pushed.append((list(ids), t, b, loud)))
    def notices():
        with SessionLocal() as db: return [r.user_id for r in db.scalars(select(M.Notice).where(M.Notice.title == "Somebody in a lift isn't OK", M.Notice.body.contains(o["number"])))]
    assert x.c.post(url, headers=x.u2, json={"ok": False}).status_code == 404 and not notices()      # somebody else's lift
    r = ok(x.c.post(url, headers=x.u, json={"ok": False})); assert r["call"] == "112" and "staff have been told" in r["said"]
    first = notices(); assert first and pushed[0][0] == first and pushed[0][3] is True and o["number"] not in pushed[0][2]
    with SessionLocal() as db: r = db.get(L.LiftOrder, o["id"]); assert not {r.person_id, r.driver_id} & set(first)      # never the driver
    assert ok(x.c.post(url, headers=x.u, json={"ok": False}))["call"] == "112" and notices() == first      # pressed again at once: one notice
    row = next(r for r in desk(x.c, admin, "lift-now", "?tab=bad")["rows"] if r["id"] == o["id"]); assert "asked for help" in row["cells"][-1]
    one = desk(x.c, admin, f"lift-now/{o['id']}"); assert "Asked for help" in one["tags"] and "helped" in [a["key"] for a in one["actions"]]
    ok(x.c.post(url, headers=x.u, json={"ok": True})); assert "Asked for help" in desk(x.c, admin, f"lift-now/{o['id']}")["tags"]      # a later "I'm OK" doesn't hide it from staff
    act(x.c, admin, "lift-now", o["id"], "helped"); act(x.c, admin, "lift-now", o["id"], "helped", 409)
    assert o["id"] not in [r["id"] for r in desk(x.c, admin, "lift-now", "?tab=bad")["rows"]]
    monkeypatch.setitem(BASE["features"], "liftCheck", False)      # switched off while the question is on the screen: help still goes out
    assert ok(x.c.post(url, headers=x.u, json={"ok": False}))["call"] == "112" and len(notices()) == 2 * len(first) and x.c.post(url, headers=x.u, json={"ok": True}).status_code == 404


def test_who_is_told_is_said_truly(ride, monkeypatch):
    x = ride; o = want(x); monkeypatch.setattr("app.perms.staff_with", lambda *a: [])
    assert ok(x.c.post(f"/lift/orders/{o['id']}/check", headers=x.u, json={"ok": False})) == {"call": "112", "said": "Call 112 now."}


def test_a_drivers_trip_with_store_jobs_on_the_way(lift, monkeypatch):  # noqa: F811
    from app.models_shop_drivers import ShopJob
    from tests.test_lift import A as FROM, B as TO, trip
    x = lift
    for p in ("shop", "multiStop"): monkeypatch.setitem(BASE["features"], p, True)
    with SessionLocal() as db:
        kv_put(db, "shop_area", "IN", {"multiStop": True})
        db.merge(ShopJob(id="sj_doors", order_ref="ref_doors", work="stores", from_name="Selvi Foods", from_lat=FROM["lat"], from_lng=FROM["lng"], to_area="Lake Road", to_lat=TO["lat"], to_lng=TO["lng"])); db.commit()
    try:
        with SessionLocal() as db: db.execute(L.LiftVehicle.__table__.update().values(parcel_kg=10)); db.commit()
        u = f"/lift/trips/{trip(x, parcels=True)['id']}/shop-jobs"; got = ok(x.c.get(u, headers=x.d))["items"]
        assert [(j["id"], j["to"]) for j in got] == [("sj_doors", "Lake Road")] and "lat" not in str(got)      # the area, never the door
        assert x.c.get(u, headers=x.d2).status_code == 404      # another driver
        monkeypatch.setitem(BASE["features"], "multiStop", False); assert x.c.get(u, headers=x.d).status_code == 404
    finally:
        with SessionLocal() as db: db.execute(delete(ShopJob).where(ShopJob.id == "sj_doors")); db.execute(delete(M.KV).where(M.KV.ns == "shop_area")); db.commit()


def test_money_back_steps_only_with_their_switch(shop, monkeypatch):  # noqa: F811
    x = shop; ok(put(x, x.dal, 1)); u = f"/shop/orders/{buy(x)['id']}"
    assert "refunds" not in ok(x.c.get(u, headers=x.buyer))["parts"][0]
    monkeypatch.setitem(BASE["features"], "shopRefundSteps", True); assert ok(x.c.get(u, headers=x.buyer))["parts"][0]["refunds"] == [] and x.c.get(u, headers=x.other).status_code == 404


def test_each_of_the_own_app_notes_alone(client, riya, own_on, monkeypatch):  # noqa: F811
    from app.own_people import PARTS
    mine = lambda: ok(client.get("/own-people/me", headers=riya))["parts"]      # noqa: E731
    assert PARTS == {"together": "ownTogether", "family": "ownFamily", "lost": "ownLost", "notes": "ownNotes"} and all(p["allowed"] for p in mine().values())
    for k, sw in PARTS.items():
        with monkeypatch.context() as off: off.setitem(BASE["features"], sw, False); assert {n for n, p in mine().items() if not p["allowed"]} == {k}
    monkeypatch.setitem(BASE["features"], "ownTogether", False); assert client.get("/own-together/cv_owntest", headers=riya).status_code == 404


def test_the_business_check_alone(client, admin, riya, staff, blob_dir, monkeypatch):  # noqa: F811
    from tests.test_paper_log import doc
    TT.on(client, admin); d = doc(client, riya)
    def check(h, **k): return client.post("/me/trust/checks", headers=h, json={"kind": "trusted_business", "slab": "local", "docs": [d["id"]], "consent": True, "noticeVersion": TT.notice(client), **k})
    r = check(riya); assert r.status_code == 404 and "Trustcheck" in r.json()["detail"]
    TT.on(client, admin, trustcheck=True)
    assert check(riya, slab=None).status_code == 400 and check(login(client, "u5@demo.vibeloop.app")).status_code == 404      # somebody else's paper
    k = ok(check(riya)); assert k["kind"] == "trusted_business" and k["status"] == "in_review" and check(riya).status_code == 409
