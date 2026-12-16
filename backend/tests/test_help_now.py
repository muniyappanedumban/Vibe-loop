"""Help in danger and My driver day (features.helpNow, driverMyDay; OFF): who is told, who sees the place and when it goes; the goal and what is left."""
import pytest
from sqlalchemy import delete, select
from app import help_now as H, location_gate as G, models as M, shop_drivers as D
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_shop_drivers import ShopDriver
from tests.test_shop_drivers import HOME, driver, people  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
AT = {"lat": HOME[0] + .001, "lng": HOME[1] + .001}

@pytest.fixture
def x(people, client, monkeypatch):  # noqa: F811
    for k in ("helpNow", "driverMyDay"): monkeypatch.setitem(BASE["features"], k, True)
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns.in_((H.SET, H.CALL)))); db.execute(delete(M.Notice).where(M.Notice.route == "HelpNow")); db.commit()
    return client, people
def notes(uid):
    with SessionLocal() as db: return [n.title for n in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.route == "HelpNow"))]
def call(c, m, p, h, code=200, **b): r = c.request(m, p, headers=h, json=b); assert r.status_code == code, (p, r.text); return r.json()
def trust(x):
    c, ((h, uid), (t, tid), *_ ) = x
    with SessionLocal() as db: name = db.get(M.User, tid).handle
    assert call(c, "post", "/me/help-now/trusted", h, handle=name)["trusted"] == [{"id": tid, "name": call(c, "get", "/me", t)["name"], "ok": False}]; return c, h, uid, t, tid

def test_off(client, riya):
    for m, p in (("get", "/me/help-now"), ("post", "/me/help-now/start"), ("put", "/me/driver/goal"), ("get", "/help-now/a:b")): assert client.request(m, p, headers=riya, json={}).status_code == 404, p
    assert BASE["features"]["helpNow"] is False and BASE["features"]["driverMyDay"] is False

def test_only_after_a_yes(x):
    c, h, uid, t, tid = trust(x); assert call(c, "post", "/me/help-now/start", h)["running"]["told"] == 0 and "needs help" not in str(notes(tid)); call(c, "post", "/me/help-now/stop", h)
    assert call(c, "get", "/me/help-now", t)["asks"][0]["id"] == uid; call(c, "post", f"/help-now/asks/{uid}", t, yes=True); call(c, "post", f"/help-now/asks/{uid}", t, 404, yes=True)
    r = call(c, "post", "/me/help-now/start", h, **AT)["running"]; assert r["told"] == 1 and r["place"] and r["team"] and call(c, "post", "/me/help-now/start", h, **AT)["running"]["id"] == r["id"]      # a second press is the same call
    p = f"/help-now/{r['id']}"; v = call(c, "get", p, t); assert v["exact"] and v["place"]["lat"] == round(AT["lat"], 5) and call(c, "get", p, x[1][2][0], 404)
    assert call(c, "put", "/me/help-now/place", h, lat=12.5, lng=78.5)["live"] and call(c, "get", p, t)["place"] == {"lat": 12.5, "lng": 78.5}
    call(c, "post", "/me/help-now/stop", h); assert "place" not in call(c, "get", p, t) and call(c, "put", "/me/help-now/place", h, **AT) == {"live": False}
    with SessionLocal() as db: assert "lat" not in db.get(M.KV, (H.CALL, r["id"])).value
    call(c, "delete", f"/me/help-now/trusted/{uid}", t); assert call(c, "get", "/me/help-now", h)["trusted"] == []      # the trusted person can stop

def test_people_nearby_said_yes_and_see_the_area_first(x):
    c, ((h, uid), _, (d, did), *_ ) = x; driver(did, on_since=1)
    assert call(c, "post", "/me/help-now/start", h, **AT)["running"]["told"] == 0; call(c, "post", "/me/help-now/stop", h); call(c, "put", "/me/help-now", d, nearOk=True)
    r = call(c, "post", "/me/help-now/start", h, kind="breakdown", **AT)["running"]; assert r["told"] == 1 and not r["team"]; p = f"/help-now/{r['id']}"
    v = call(c, "get", p, d); assert not v["exact"] and v["place"] == {"lat": round(AT["lat"], 2), "lng": round(AT["lng"], 2)}; assert call(c, "post", p + "/come", d)["exact"] and len(call(c, "get", "/me/help-now", h)["running"]["coming"]) == 1
    assert call(c, "post", "/me/help-now/start", h, kind="danger", **AT)["running"]["kind"] == "danger"      # it got worse

def test_closed_places_keep_no_place_and_the_time_ends(x, monkeypatch, admin):
    c, h, uid, t, tid = trust(x); call(c, "post", f"/help-now/asks/{uid}", t, yes=True); monkeypatch.setattr(G, "allowed", lambda db, u: False)
    r = call(c, "post", "/me/help-now/start", h, **AT)["running"]; assert r["told"] == 1 and not r["place"] and call(c, "get", f"/help-now/{r['id']}", t)["place"] is None
    d = c.get("/admin/shop/desks/help-now", headers=admin); assert d.status_code == 200 and d.json()["rows"][0]["id"] == r["id"], d.text
    with SessionLocal() as db: k = db.get(M.KV, (H.CALL, r["id"])); k.value = {**k.value, "until": 1}; db.commit(); assert H.sweep(db) == 1
    assert call(c, "get", "/me/help-now", h)["running"] is None

def test_my_day(x):
    c, ((h, uid), *_ ) = x; driver(uid, on_since=M.now_ms() - 6 * 3_600_000); call(c, "put", "/me/driver/goal", h, paise=120_000); call(c, "post", "/me/driver/income", h, paise=86_000); call(c, "post", "/me/driver/cost", h, what="fuel", paise=19_000)
    with SessionLocal() as db:
        from app.trust_models import TrustDoc
        db.scalars(select(TrustDoc).where(TrustDoc.user_id == uid, TrustDoc.kind == "vehicle_insurance")).first().valid_until = M.now_ms() + 12 * D.DAY; db.commit()
    v = call(c, "get", "/me/driver/day", h)["more"]; assert (v["goal"], v["earned"], v["left"], v["busy"]) == (120_000, 86_000, 67_000, None) and [r["kind"] for r in v["remind"]] == ["paper", "break"]
    with SessionLocal() as db: db.execute(delete(ShopDriver)); db.commit()
