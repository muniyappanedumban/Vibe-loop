"""Owner 20 Dec (S20-01/02): a settings change agrees in the app config, the API and the server's own check; the owner's rule order
(rulePrecedence, OFF) puts role after city; security and legal settings set for all are never changed by a narrower layer."""
from app import models as M
from app.cache import cache
from app.db import SessionLocal
from app.realtime import feature


def _feat(client, h): return client.get("/app-config", headers=h).json()["features"]


def test_change_reaches_app_api_and_server(client, admin):
    assert client.get("/admin/config/propagation", headers=admin).status_code == 404                       # OFF
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", headers=admin, json={**cur, "features": {**(cur.get("features") or {}), "configPropagation": True, "devDocs": True}}).status_code == 200
    cache.clear()
    b = client.get("/admin/config/propagation", headers=admin).json()
    assert b["ok"] and b["disagree"] == [] and b["switches"] > 100
    assert _feat(client, {})["devDocs"] is True and client.get("/developers").status_code == 200                # the app config and the API agree
    with SessionLocal() as db: assert feature(db, None, "devDocs") is True                                       # and the server's own check


def test_owner_order_and_locked_globals(client, admin, riya):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.city, u.state = "Salem", "Tamil Nadu"; role = u.role; db.commit()
    assert client.put(f"/admin/config/role:{role}", headers=admin, json={"features": {"devDocs": False}}).status_code == 200
    assert client.put("/admin/config/city:salem", headers=admin, json={"features": {"devDocs": True, "e2ee": not _feat(client, {}).get("e2ee")}}).status_code == 200
    r = client.put("/admin/config/state:tamil-nadu", headers=admin, json={"features": {"travel": True}}); assert r.status_code == 200, r.text
    cache.clear(); f = _feat(client, riya)
    assert f["devDocs"] is True and f["travel"] is True                       # standard order: city after role; the state layer applies
    cur = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    client.put("/admin/config/base", headers=admin, json={**cur, "features": {**(cur.get("features") or {}), "rulePrecedence": True}}); cache.clear()
    f, g = _feat(client, riya), _feat(client, {})
    assert f["devDocs"] is False                                              # owner's order: role after city
    assert f.get("e2ee") == g.get("e2ee")                                     # security setting for all: the city layer cannot change it
    assert client.put("/admin/config/state:Tamil Nadu", headers=admin, json={}).status_code == 400
