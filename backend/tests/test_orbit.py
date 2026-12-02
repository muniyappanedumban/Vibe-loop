from app.db import SessionLocal
from app import models as M
from app.models_orbit import OrbitShare, OrbitPosition
from tests.conftest import login
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # only known adults share a location


def u(c, id): return login(c, f"{id}@demo.vibeloop.app")
def on(client, admin, flag=True):
    r = client.put("/admin/config/base", headers=admin, json={"features": {"orbit": flag, "nearby": flag}}); assert r.status_code == 200, r.text
def db_do(fn):
    db = SessionLocal()
    try: out = fn(db); db.commit(); return out
    finally: db.close()


def test_off_by_default_but_owner_can_still_stop(client, riya):
    s = client.get("/orbit/status", headers=riya).json()
    assert s["enabled"] is False and s["ttlOptionsMin"] == [15, 60, 480] and s["mine"]["shares"] == []
    assert client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u1"], "ttlMin": 15}).status_code == 403
    assert client.put("/orbit/me/location", headers=riya, json={"lat": 12.9, "lng": 77.6}).status_code == 403
    assert client.delete("/orbit/shares", headers=riya).status_code == 200      # stopping is never blocked


def test_share_with_friend_approximate_by_default(client, riya, admin):
    on(client, admin)
    r = client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u1"], "ttlMin": 60, "lat": 12.971599, "lng": 77.594566})
    assert r.status_code == 200, r.text
    mine = r.json()["mine"]; assert mine["active"] and mine["shares"][0]["viewer"]["id"] == "u1" and mine["shares"][0]["precision"] == "approx"
    w = client.get("/orbit/status", headers=u(client, "u1")).json()["withMe"]
    assert len(w) == 1 and w[0]["owner"]["id"] == "usr_riya"
    assert w[0]["position"]["lat"] == 12.97 and w[0]["position"]["lng"] == 77.59 and w[0]["position"]["stale"] is False
    # stored no finer than needed; friend not in the share sees nothing
    assert db_do(lambda db: (db.get(OrbitPosition, "usr_riya").lat)) == 12.97
    assert client.get("/orbit/status", headers=u(client, "u3")).json()["withMe"] == []
    # the friend got a notice; no coordinates in it
    n = db_do(lambda db: db.query(M.Notice).filter(M.Notice.user_id == "u1", M.Notice.kind == "orbit").one())
    assert "12.9" not in (n.title + n.body)


def test_precise_only_when_chosen_and_per_share(client, riya, admin):
    on(client, admin)
    r = client.put("/admin/config/base", headers=admin, json={"features": {"orbit": True, "nearby": True, "orbitPrecise": True}}); assert r.status_code == 200   # R32: the admin allows precise
    client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u1"], "ttlMin": 15, "precision": "precise", "lat": 12.971599, "lng": 77.594566})
    client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u3"], "ttlMin": 15})
    p1 = client.get("/orbit/status", headers=u(client, "u1")).json()["withMe"][0]["position"]
    p3 = client.get("/orbit/status", headers=u(client, "u3")).json()["withMe"][0]["position"]
    assert (p1["lat"], p1["lng"]) == (12.9716, 77.5946) and (p3["lat"], p3["lng"]) == (12.97, 77.59)


def test_only_friends_valid_ttl_and_limits(client, riya, admin):
    on(client, admin)
    assert client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u2"], "ttlMin": 15}).status_code == 400    # not a friend (request pending)
    assert client.post("/orbit/shares", headers=riya, json={"viewerIds": ["usr_riya"], "ttlMin": 15}).status_code == 400
    assert client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u1"], "ttlMin": 30}).status_code == 400    # not an offered TTL
    assert client.put("/orbit/me/location", headers=riya, json={"lat": 1, "lng": 1}).status_code == 409             # not sharing → nothing stored
    client.put("/admin/config/base", headers=admin, json={"features": {"orbit": True, "nearby": True}, "limits": {"orbitMaxViewers": 1, "orbitTtl1Min": 5}})   # base layer is replaced as a whole
    assert client.get("/orbit/status", headers=riya).json()["ttlOptionsMin"] == [5, 60, 480]
    assert client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u1", "u3"], "ttlMin": 5}).status_code == 400


def test_expiry_stop_hide_and_unfriend_end_sharing(client, riya, admin):
    on(client, admin)
    sid = client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u1", "u4"], "ttlMin": 15, "lat": 12.97, "lng": 77.59}).json()["mine"]["shares"]
    by = {s["viewer"]["id"]: s["id"] for s in sid}
    u1, u4 = u(client, "u1"), u(client, "u4")
    assert client.delete(f"/orbit/shares/{by['u4']}", headers=u4).status_code == 200                # viewer hides it
    assert client.get("/orbit/status", headers=u4).json()["withMe"] == []
    assert client.delete(f"/orbit/shares/{by['u1']}", headers=u(client, "u3")).status_code == 404    # strangers can't touch it
    client.delete("/friends/u1", headers=riya)                                                         # unfriend → share ends
    assert client.get("/orbit/status", headers=u1).json()["withMe"] == []
    assert db_do(lambda db: db.get(OrbitPosition, "usr_riya")) is None                                # last position deleted with the share
    # expiry
    client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u3"], "ttlMin": 15, "lat": 12.97, "lng": 77.59})
    db_do(lambda db: [setattr(s, "expires_at", s.started_at + 1) for s in db.query(OrbitShare).filter(OrbitShare.ended_at.is_(None))])
    assert client.get("/orbit/status", headers=u(client, "u3")).json()["withMe"] == []
    assert client.get("/orbit/status", headers=riya).json()["mine"]["active"] is False


def test_block_ends_share_and_switch_off_hides_positions(client, riya, admin):
    on(client, admin)
    client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u1", "u6"], "ttlMin": 60, "lat": 12.97, "lng": 77.59})
    db_do(lambda db: db.add(M.Edge(user_id="u6", kind="block", target="usr_riya")))
    assert client.get("/orbit/status", headers=u(client, "u6")).json()["withMe"] == []
    on(client, admin, False)                                                                           # emergency off
    w = client.get("/orbit/status", headers=u(client, "u1")).json()["withMe"]
    assert w and w[0]["position"] is None
    assert client.delete("/orbit/shares", headers=riya).json()["stopped"] == 1


def test_admin_sees_aggregates_only(client, riya, admin):
    on(client, admin)
    client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u1", "u3"], "ttlMin": 60, "lat": 12.97, "lng": 77.59})
    s = client.get("/admin/orbit/stats", headers=admin).json()
    assert s["activeShares"] == 2 and s["activeSharers"] == 1 and s["positionsStored"] == 1
    assert "usr_riya" not in str(s) and "12.97" not in str(s)
    assert client.get("/admin/orbit/stats", headers=riya).status_code == 403



def test_precise_is_the_admins_switch_not_the_persons(client, riya, admin):
    """Owner R32: with the admin's orbitPrecise OFF (default), an older build asking 'precise' still shares the approximate area."""
    on(client, admin)
    client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u1"], "ttlMin": 15, "precision": "precise", "lat": 12.971599, "lng": 77.594566})
    w = client.get("/orbit/status", headers=u(client, "u1")).json()["withMe"][0]
    assert w["precision"] == "approx" and (w["position"]["lat"], w["position"]["lng"]) == (12.97, 77.59)
