"""Command 24: RAJI's switches follow the admin's place and device layers on the server too, not only in the app."""
from tests.test_rji_ai import on, no_model  # noqa: F401


def _on(client, riya, **h): return client.get("/rji/status", headers={**riya, **h}).json()["on"]

def _layer(client, admin, key, **f): r = client.put(f"/admin/config/{key}", headers=admin, json={"features": f}); assert r.status_code == 200, r.text


def test_zone_city_and_device_switch_raji_off(client, riya, admin, on, no_model):  # noqa: F811
    on(); from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); state, city = u.state, "mysuru"; u.city = "Mysuru"; db.commit()
    from app.config_resolver import DEFAULT_ZONES
    zone = next(k for k, z in DEFAULT_ZONES.items() if state in (z.get("states") or []))
    assert _on(client, riya) is True
    for key in (f"zone:{zone}", f"city:{city}"):
        _layer(client, admin, key, rji=False); assert _on(client, riya) is False, key
        assert client.post("/rji/chat", headers=riya, json={"text": "hi"}).status_code in (403, 404), key
        _layer(client, admin, key); assert _on(client, riya) is True, key
    _layer(client, admin, "device:web", rji=False)
    assert _on(client, riya, **{"x-platform": "web"}) is False and _on(client, riya, **{"x-platform": "android"}) is True and _on(client, riya) is True
    _layer(client, admin, "device:web", rjiChat=False)      # one part only: RAJI itself stays
    assert _on(client, riya, **{"x-platform": "web"}) is True
    assert client.post("/rji/chat", headers={**riya, "x-platform": "web"}, json={"text": "hi"}).status_code in (403, 404)
    assert client.post("/rji/chat", headers={**riya, "x-platform": "android"}, json={"text": "hi"}).status_code == 200


def test_raji_lessons_are_drafts_added_once(client, admin, riya):
    assert client.post("/admin/academy/starter", headers=riya).status_code == 403
    made = client.post("/admin/academy/starter", headers=admin).json()["added"]; assert len(made) == 5
    got = {x["id"]: x for x in client.get("/admin/academy/lessons", headers=admin).json()["items"]}
    assert all(not got[k]["published"] and got[k]["questions"] for k in made)
    one = client.get(f"/admin/academy/lessons/{made[0]}", headers=admin).json()
    body = {k: one[k] for k in ("title", "page", "roles", "questions")} | {"body": "Our own words here.", "published": True}
    assert client.put(f"/admin/academy/lessons/{made[0]}", headers=admin, json=body).status_code == 200
    assert client.post("/admin/academy/starter", headers=admin).json()["added"] == []      # an edited lesson is never written over
    assert client.get(f"/admin/academy/lessons/{made[0]}", headers=admin).json()["body"] == "Our own words here."
