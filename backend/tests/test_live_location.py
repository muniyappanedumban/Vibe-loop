"""Live location in a chat (features.liveLocation OFF): one chat, ends by itself, never found by anyone else, and the place is deleted at the end."""
import pytest
from app import live_location as L, location_gate as G, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_chat import open_dm
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")
AT = {"lat": 13.0827, "lng": 80.2707}

def on(mp, gate=True):
    from app.cache import cache
    mp.setitem(BASE["features"], "liveLocation", True); mp.setattr(G, "allowed", lambda db, u: gate); mp.setattr("app.adult.is_known_adult", lambda u, *a: True); cache.clear()
def chat():
    with SessionLocal() as db: c = open_dm(db, db.get(M.User, "usr_riya"), db.get(M.User, "usr_admin")); db.commit(); return c.id
def begin(client, h, cid, minutes=60): return client.post(f"/conv/{cid}/live-location", headers=h, json={**AT, "minutes": minutes})
def row(sid):
    with SessionLocal() as db: r = db.get(M.KV, (L.NS, sid)); return dict(r.value) if r else None

def test_off_and_gate_closed(client, riya, monkeypatch):
    cid = chat(); assert begin(client, riya, cid).status_code == 404 and client.get("/me/live-location", headers=riya).json()["available"] is False
    on(monkeypatch, gate=False); assert begin(client, riya, cid).status_code == 404      # the place gate is asked, not only the switch

def test_share_see_move_stop(client, riya, admin, monkeypatch):
    on(monkeypatch); cid = chat(); assert begin(client, riya, cid, 5).status_code == 422
    r = begin(client, riya, cid); assert r.status_code == 200, r.text
    sid = r.json()["id"]; assert r.json()["message"]["ref"]["liveLocation"]["id"] == sid and "13.08" not in str(r.json()["message"])
    d = client.get(f"/live-location/{sid}", headers=admin).json(); assert d["live"] and (d["lat"], d["lng"]) == (AT["lat"], AT["lng"]) and d["mine"] is False
    assert client.put(f"/live-location/{sid}", headers=admin, json=AT).status_code == 404      # only the sharer moves it
    assert client.put(f"/live-location/{sid}", headers=riya, json={"lat": 13.1, "lng": 80.3}).json()["live"] is True
    assert client.get(f"/live-location/{sid}", headers=admin).json()["lat"] == 13.1
    assert client.post(f"/live-location/{sid}/stop", headers=admin).status_code == 404
    sid2 = begin(client, riya, cid, 15).json()["id"]; assert [x["id"] for x in client.get("/me/live-location", headers=riya).json()["sharing"]] == [sid2] and "lat" not in row(sid)      # a new one ends the old
    monkeypatch.setitem(BASE["features"], "liveLocation", False)
    from app.cache import cache; cache.clear()
    assert client.get(f"/live-location/{sid2}", headers=admin).status_code == 404 and client.post("/me/live-location/stop", headers=riya).json()["stopped"] == 1      # stopping always works
    assert "lat" not in row(sid2) and "to" not in row(sid2)

def test_the_map_page_names_the_chat_and_keeps_a_locked_one_to_itself(client, riya, monkeypatch):
    on(monkeypatch); cid = chat(); begin(client, riya, cid); names = lambda: [x["name"] for x in client.get("/me/live-location", headers=riya).json()["sharing"]]
    with SessionLocal() as db: want = db.get(M.User, "usr_admin").name
    assert want and names() == [want]
    with SessionLocal() as db: c = db.get(M.Conv, cid); kept = c.state; c.state = {**(kept or {}), "usr_riya": {**(kept or {}).get("usr_riya", {}), "locked": True}}; db.commit()
    try: assert names() == [""]
    finally:
        with SessionLocal() as db: db.get(M.Conv, cid).state = kept; db.commit()
        client.post("/me/live-location/stop", headers=riya)

def test_nobody_else(client, riya, admin, monkeypatch):
    on(monkeypatch); cid = chat(); sid = begin(client, riya, cid).json()["id"]
    with SessionLocal() as db: other = db.get(M.User, "u2").email
    assert client.get(f"/live-location/{sid}", headers=login(client, other)).status_code == 404
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", target="usr_admin", kind="block")); db.commit()
    assert client.get(f"/live-location/{sid}", headers=admin).status_code == 404
    with SessionLocal() as db: db.execute(M.Edge.__table__.delete().where(M.Edge.user_id == "usr_riya", M.Edge.target == "usr_admin", M.Edge.kind == "block")); db.commit()
    client.post("/me/live-location/stop", headers=riya)

def test_ends_by_itself(client, riya, admin, monkeypatch):
    on(monkeypatch); cid = chat(); sid = begin(client, riya, cid, 15).json()["id"]
    real = M.now_ms; monkeypatch.setattr(M, "now_ms", lambda: real() + 16 * 60_000)
    assert "lat" not in client.get(f"/live-location/{sid}", headers=admin).json()
    with SessionLocal() as db: assert L.sweep(db) == 1
    v = row(sid); assert "lat" not in v and "to" not in v and v["end"] == v["until"]
    assert client.put(f"/live-location/{sid}", headers=riya, json=AT).json()["live"] is False
    monkeypatch.setattr(M, "now_ms", lambda: real() + 26 * 3_600_000)
    with SessionLocal() as db: L.sweep(db)
    assert row(sid) is None

def test_groups_only_when_the_admin_says(client, riya, monkeypatch):
    on(monkeypatch)
    with SessionLocal() as db: c = M.Conv(title="Trip", group=True, members=["usr_riya", "usr_admin", "u2"], state={}, module="hush"); db.add(c); db.commit(); cid = c.id
    assert begin(client, riya, cid).status_code in (403, 404)

def test_minors_never(client, riya, monkeypatch):
    on(monkeypatch); cid = chat()
    import app.adult as A
    monkeypatch.setattr(A, "is_known_adult", lambda u, *a: False); assert begin(client, riya, cid).status_code == 403

def test_on_my_way_ends_when_there(client, riya, admin, monkeypatch):
    on(monkeypatch); cid = chat(); goal = {"name": "Home", "lat": 13.0927, "lng": 80.2707}; go = lambda: client.post(f"/conv/{cid}/live-location", headers=riya, json={**AT, "minutes": 60, "goal": goal, "tell": True})  # noqa: E731
    assert go().status_code == 404; monkeypatch.setitem(BASE["features"], "onMyWay", True); r = go().json(); sid = r["id"]; assert r["message"]["text"] == "I'm on my way"
    d = client.get(f"/live-location/{sid}", headers=admin).json(); assert d["goal"]["name"] == "Home" and 1000 < d["metres"] < 1300
    assert client.put(f"/live-location/{sid}", headers=riya, json={"lat": 13.0922, "lng": 80.2707}).json() == {"live": False, "there": True} and "lat" not in row(sid) and "goal" not in row(sid)
    assert client.get(f"/conv/{cid}/messages", headers=admin).text.count("I have arrived") == 1 and client.put(f"/live-location/{sid}", headers=riya, json=AT).json() == {"live": False}

def test_who_opened_it_is_said_to_the_sharer_only(client, riya, admin, monkeypatch):
    on(monkeypatch); cid = chat(); sid = begin(client, riya, cid).json()["id"]; at = lambda h: client.get(f"/live-location/{sid}", headers=h).json()
    at(admin); assert "seen" not in row(sid) and "seen" not in at(riya)      # OFF: nothing is written
    monkeypatch.setitem(BASE["features"], "liveSeen", True); from app.cache import cache; cache.clear()
    assert at(riya)["seen"] == [] and at(admin)["tells"] is True; first = row(sid)["seen"]["usr_admin"]
    at(admin); assert row(sid)["seen"] == {"usr_admin": first} and "seen" not in at(admin) and len(at(riya)["seen"]) == 1      # once, and never to the others
    client.post(f"/live-location/{sid}/stop", headers=riya); v = row(sid); assert v["seen"] == {"usr_admin": first} and "lat" not in v and "to" not in v
    assert len(at(riya)["seen"]) == 1 and "seen" not in at(admin)
    with SessionLocal() as db: db.add(M.Edge(user_id="usr_riya", target="usr_admin", kind="block")); db.commit()
    assert at(riya)["seen"] == []
    with SessionLocal() as db: db.execute(M.Edge.__table__.delete().where(M.Edge.user_id == "usr_riya", M.Edge.target == "usr_admin", M.Edge.kind == "block")); db.commit()
    real = M.now_ms; monkeypatch.setattr(M, "now_ms", lambda: real() + 25 * 3_600_000)
    with SessionLocal() as db: L.sweep(db)
    assert row(sid) is None
