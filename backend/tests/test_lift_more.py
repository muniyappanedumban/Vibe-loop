"""vibeloop6 19 Dec: split the fare, driver targets, rest for drivers (all OFF by default)."""
from app import lift_more as LM, models as M, shop_base as B
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_lift import lift, ok, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401

def test_split_shows_each_part(lift):      # noqa: F811
    o = want(lift, service="car", seats=2); yes(lift, o, price=None)
    r = ok(lift.c.post(f"/lift/orders/{o['id']}/split", headers=lift.u, json={"people": [lift.did]}))
    assert r["split"]["n"] == 2 and r["split"]["names"]
    assert lift.c.post(f"/lift/orders/{o['id']}/split", headers=lift.u, json={"people": ["nobody"]}).status_code == 422

def test_rest_stops_a_yes(lift, monkeypatch):      # noqa: F811
    monkeypatch.setattr(LM, "driven_min", lambda db, uid, now: 10_000)
    o = want(lift); yes(lift, o, code=409)
    monkeypatch.setattr(LM, "driven_min", lambda db, uid, now: 0); yes(lift, o)

def test_target_progress(lift):      # noqa: F811
    assert ok(lift.c.get("/lift/incentive", headers=lift.d)) == {"on": False}      # no target set
    with SessionLocal() as db: kv_put(db, "shop", "settings", {**B.settings(db), "liftTargetTrips": 5, "liftTargetRupees": 300}); db.commit()
    try:
        r = ok(lift.c.get("/lift/incentive", headers=lift.d)); assert r["on"] and r["trips"] == 5 and r["done"] == 0 and r["rupees"] == 300 and not r["reached"]
    finally:
        with SessionLocal() as db: kv_put(db, "shop", "settings", {**B.settings(db), "liftTargetTrips": 0}); db.commit()

def test_map_guard_areas_and_fake_place(lift):      # noqa: F811
    from tests.test_lift import A, do, pick
    with SessionLocal() as db: kv_put(db, "map_guard", "areas", {"areas": [{"name": "Far", "lat": 28.6, "lng": 77.2, "km": 5, "on": True}]}); db.commit()
    try: want(lift, code=404)      # the pick up is outside every area
    finally:
        with SessionLocal() as db: kv_put(db, "map_guard", "areas", {"areas": []}); db.commit()
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x); yes(x, o); pick(x, o); do(x, o, "here")
    at = {"lat": A["lat"], "lng": A["lng"]}
    assert x.c.put(f"/lift/orders/{o['id']}/place", headers=x.d, json={**at, "mock": True}).status_code == 422
    assert x.c.put(f"/lift/orders/{o['id']}/place", headers=x.d, json={**at, "fixAt": M.now_ms() - 3_600_000}).status_code == 409
    assert x.c.put(f"/lift/orders/{o['id']}/place", headers=x.d, json={**at, "fixAt": M.now_ms()}).status_code == 200
    w = ok(x.c.get(f"/lift/orders/{o['id']}", headers=x.u))["wait"]      # liftNoShow: the timer at the pick up
    assert w["freeUntil"] - w["since"] == 3 * 60_000 and w["leaveAt"] > w["since"] and w["perMin"] == 0 and w["owed"] == 0
    assert x.c.get("/admin/map-guard/areas", headers=x.u).status_code in (401, 403)

def test_share_view_rider_only(lift):      # noqa: F811
    from tests.test_lift import do, pick
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x); yes(x, o); pick(x, o); do(x, o, "here")
    with SessionLocal() as db:
        r = LM.share_view(db, o["id"], db.get(LM.L.LiftOrder, o["id"]).person_id)
        assert r and r["state"] == "here" and r["place"] is None and "plate" not in str(r) and r["driverFirstName"]
        assert LM.share_view(db, o["id"], "someone-else") is None

def test_rides_busy_packages_stops_for(lift, monkeypatch):      # noqa: F811
    from app import lift as F, lift_rides as R
    from tests.test_lift import A
    monkeypatch.setattr(F, "open_at", lambda db, part, s, d: True)
    with SessionLocal() as db: kv_put(db, "lift_rides", "config", {"busy": [{"from": 0, "to": 24, "pct": 80}], "packages": [{"service": "bike", "hours": 2, "km": 20, "price": 30000}]}); db.commit()
    try:
        with SessionLocal() as db: assert R.busy_pct(db) == 30      # capped by liftSurgeMost
        assert ok(lift.c.get("/lift/busy", headers=lift.u, params={"lat": A["lat"], "lng": A["lng"]}))["pct"] == 30
        o = want(lift)
        assert ok(lift.c.post(f"/lift/orders/{o['id']}/package", headers=lift.u, json={"i": 0}))["package"]["hours"] == 2
        r = ok(lift.c.post(f"/lift/orders/{o['id']}/stops", headers=lift.u, json={"name": "Shop", "lat": A["lat"], "lng": A["lng"]})); assert r["stops"][0]["name"] == "Shop"
        assert ok(lift.c.post(f"/lift/orders/{o['id']}/for", headers=lift.u, json={"name": "Amma K"}))["forName"] == "Amma"
        assert lift.c.post(f"/lift/orders/{o['id']}/package", headers=lift.d, json={"i": 0}).status_code in (403, 404)
    finally:
        with SessionLocal() as db: kv_put(db, "lift_rides", "config", {}); db.commit()

def test_the_driver_reads_what_the_passenger_wrote(lift):      # noqa: F811
    """Bag, pet and the photo of the spot reach the chosen driver's own order page, and are gone when the lift is over."""
    from sqlalchemy import select
    from tests.test_lift import do, pick, see
    from tests.test_switch_lift import upload_png
    lift.m.fee = {"amount": 0, "gst": 0}; o = want(lift); u = f"/lift/orders/{o['id']}/notes"; yes(lift, o); pick(lift, o)
    ok(lift.c.post(u, headers=lift.u, json={"bag": "L", "pet": True, "spot": upload_png(lift.c, lift.u)}))
    n = see(lift, o, lift.d)["notes"]; assert n["bag"] == "L" and n["pet"] is True and lift.c.get(n["spot"]).status_code == 200      # opens for the driver
    with SessionLocal() as db: assert {r for r in db.scalars(select(M.Notice.route).where(M.Notice.user_id == lift.did, M.Notice.title == "A note for your lift"))} == {"LiftWork"}
    code = see(lift, o)["code"]; do(lift, o, "here"); do(lift, o, "riding", code=code); do(lift, o, "done"); assert "notes" not in see(lift, o, lift.d) and "notes" not in see(lift, o)
    assert lift.c.get(n["spot"]).status_code in (403, 404)      # the link the driver kept opens nothing now
    from app.more_parts import sweep_notes
    with SessionLocal() as db:
        fid = db.scalar(select(M.MediaUse.media_id).where(M.MediaUse.place == "lift_spot", M.MediaUse.ref_id == o["id"])); assert fid and sweep_notes(db) >= 1
        assert db.get(M.MediaFile, fid) is None and db.get(M.KV, ("lift_notes", o["id"])) is None and sweep_notes(db) == 0

def test_a_new_photo_of_the_spot_deletes_the_old_one(lift):      # noqa: F811
    """liftSpot: changed, the first file goes; a photo already used somewhere else isn't taken; a driver who was only asked opens nothing. liftStops, liftForOther: the driver keeps neither after the end."""
    from tests.test_lift import A, do, pick, see
    from tests.test_switch_lift import upload_png
    lift.m.fee = {"amount": 0, "gst": 0}; o = want(lift); u = f"/lift/orders/{o['id']}/notes"
    ok(lift.c.post(f"/lift/orders/{o['id']}/stops", headers=lift.u, json={"name": "Shop", "lat": A["lat"], "lng": A["lng"]})); ok(lift.c.post(f"/lift/orders/{o['id']}/for", headers=lift.u, json={"name": "Amma"}))
    one, two = upload_png(lift.c, lift.u), upload_png(lift.c, lift.u); mid = lambda x: x.split("/")[-1].split("?")[0].split(".")[0]
    ok(lift.c.post(u, headers=lift.u, json={"spot": one})); ok(lift.c.post(u, headers=lift.u, json={"spot": one})); ok(lift.c.post(u, headers=lift.u, json={"spot": two}))
    with SessionLocal() as db: assert db.get(M.MediaFile, mid(one)) is None and db.get(M.MediaFile, mid(two)) is not None
    p = want(lift); assert lift.c.post(f"/lift/orders/{p['id']}/notes", headers=lift.u, json={"spot": two}).status_code == 409
    yes(lift, o); pick(lift, o); d = see(lift, o, lift.d); assert d["stops"][0]["lat"] and d["forName"] == "Amma" and lift.c.get(d["notes"]["spot"]).status_code == 200
    code = see(lift, o)["code"]; do(lift, o, "here"); do(lift, o, "riding", code=code); do(lift, o, "done"); d = see(lift, o, lift.d); assert "stops" not in d and "forName" not in d

def test_an_order_names_only_the_extras_open_in_its_place(lift):      # noqa: F811
    from app import lift as F, more_parts as MP
    from tests.test_lift import see
    o = want(lift); assert set(see(lift, o)["parts"]) == set(MP.ASKED)
    with SessionLocal() as db: kv_put(db, "lift", "area", {"TN": {p: p != "liftPets" for p in F.PARTS}}); db.commit()
    assert set(see(lift, o)["parts"]) == set(MP.ASKED) - {"liftPets"}

def test_nobody_chooses_a_rule_away(lift):      # noqa: F811
    """A driver can't switch off the fake-place check, the daily rest or the busy-hours note for themselves, not even with an old saved choice."""
    from app import lift as F
    assert F.RULES == {"mapGuard", "liftRest", "liftSurge", "liftPriority"} and F.RULES <= set(F.PARTS)
    assert not F.RULES & {c["key"] for c in ok(lift.c.get("/lift", headers=lift.d))["choices"]}
    for k in F.RULES: assert lift.c.put("/lift/me", headers=lift.d, json={"off": [k]}).status_code == 422, k
    with SessionLocal() as db:
        u = db.get(M.User, lift.did); was = dict(u.settings or {}); u.settings = {**was, "lift": {"off": sorted(F.RULES)}}; db.commit()
        try: assert all(F.on(db, u, k) for k in F.RULES)
        finally: u.settings = was; db.commit()
