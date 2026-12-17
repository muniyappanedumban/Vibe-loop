"""The five Lift desks: empty at the start, a paid lift waits for the state's paper, prices and tips by place, staff can help a running lift, no door, code or chat is shown."""
import json
import pytest
from sqlalchemy import delete
from app import lift as F, models as M, models_lift as L
from app.db import SessionLocal
from tests.test_lift import lift, pick, see, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated"); R = "checked for the test"
def desk(c, h, k, q="", code=200): r = c.get(f"/admin/shop/desks/{k}{q}", headers=h); assert r.status_code == code, r.text[:300]; return r.json()
def act(c, h, k, rid, action, code=200, **v): r = c.post(f"/admin/shop/desks/{k}/{rid}", headers=h, json={"action": action, "reason": R, "values": v}); assert r.status_code == code, r.text[:300]; return r.json()
def _wipe():
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == "lift")); db.commit()

def test_empty_at_the_start_and_only_for_staff(client, admin, riya):
    _wipe()
    for k in ("lift-now", "lift-places", "lift-prices", "lift-vehicles", "lift-money"): desk(client, riya, k, code=403); desk(client, admin, k)
    assert all(c is not True for r in desk(client, admin, "lift-places")["rows"] for c in r["cells"]) and all(r["cells"][2:] == ["Not set"] * 3 for r in desk(client, admin, "lift-prices")["rows"])
    assert "Lift" in {d["group"] for d in client.get("/admin/shop", headers=admin).json()["desks"]}

def test_places_and_prices(client, admin, monkeypatch):
    _wipe(); act(client, admin, "lift-places", "TN", "area", 409, liftBike="yes"); act(client, admin, "lift-places", "TN", "area", 422); act(client, admin, "lift-places", "TN", "area", liftWay="yes", liftTips="yes")
    with SessionLocal() as db: assert F.open_at(db, "liftWay", "TN", "TN:salem") and not F.open_at(db, "liftWay", "KA", None)
    monkeypatch.setattr(F, "paper_ok", lambda db, s, st: s not in L.VEHICLES or st == "TN"); act(client, admin, "lift-places", "TN", "area", liftBike="yes"); act(client, admin, "lift-places", "IN", "area", 409, liftBike="yes")
    act(client, admin, "lift-places", "TN", "area", liftWay="same"); act(client, admin, "lift-places", "ZZ", "area", 404, liftWay="yes")
    act(client, admin, "lift-prices", "bike|TN", "price", 422, start=0, least=500, most=200); act(client, admin, "lift-prices", "bike|TN", "price", 422, start=0, least=500); act(client, admin, "lift-prices", "bike|TN", "price", start=1000, least=200, most=500)
    with SessionLocal() as db: assert not F.open_at(db, "liftWay", "TN", None) and F.limits(db, "bike", "TN", "TN:salem") == {"start": 1000, "least": 200, "most": 500} and F.limits(db, "bike", "KA", None) is None
    act(client, admin, "lift-prices", "bike|TN", "same")
    with SessionLocal() as db: assert F.limits(db, "bike", "TN", None) is None
    m = F.money()
    if m and hasattr(m, "set_tips"):
        act(client, admin, "lift-prices", "tips|IN", "tips", amounts="10, 20", most=5000); act(client, admin, "lift-prices", "tips|IN", "tips", 422, amounts="10, many", most=5000)
        with SessionLocal() as db: assert m.tip_rule(db, "TN", None) == {"amounts": [1000, 2000], "most": 5000}
    _wipe()

def test_a_running_lift(lift, admin):      # noqa: F811
    x = lift; o = want(x); yes(x, o); pick(x, o); row = next(r for r in desk(x.c, admin, "lift-now")["rows"] if r["id"] == o["id"]); assert row["cells"][0] == o["number"]
    one = json.dumps(desk(x.c, admin, f"lift-now/{o['id']}")); assert "Lake Road" not in one and "TN30AB1234" not in one
    act(x.c, admin, "lift-now", o["id"], "done", 409); act(x.c, admin, "lift-now", o["id"], "cancelled"); assert see(x, o)["state"] == "cancelled"
    assert o["id"] not in [r["id"] for r in desk(x.c, admin, "lift-now")["rows"]] and [r["id"] for r in desk(x.c, admin, "lift-now", f"?q={o['number']}")["rows"]] == [o["id"]]

def test_vehicles(lift, admin):      # noqa: F811
    x = lift; v = x.v["car"]
    act(x.c, admin, "lift-vehicles", v, "refused", 409); act(x.c, admin, "lift-vehicles", v, "paused"); assert v in [r["id"] for r in desk(x.c, admin, "lift-vehicles", "?tab=paused")["rows"]]
    act(x.c, admin, "lift-vehicles", v, "open")
    with SessionLocal() as db: assert db.get(L.LiftVehicle, v).state == "open"
