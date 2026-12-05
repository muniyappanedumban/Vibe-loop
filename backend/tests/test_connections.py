"""R172 Connections: OFF = 404; counts are your own; the sender can cancel a pending request; you can remove a follower; mutual
friends follow blocks. Friend requests, follows and nearby stay separate."""
from app import models as M
from app.config_resolver import BASE


def test_connections(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    from tests.conftest import login
    assert client.get("/me/connections", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "connectionsCenter", True); cache.clear()
    c = client.get("/me/connections", headers=riya).json(); assert set(c) >= {"friends", "requests", "sent", "followers", "following", "followRequests", "blocked"}
    db = SessionLocal(); u5 = db.get(M.User, "u5"); h = u5.handle; r = M.FriendRequest(from_id="usr_riya", to_id="u5"); db.add(r)
    db.merge(M.Edge(user_id="u5", kind="follow", target="usr_riya")); db.commit(); rid = r.id; email = u5.email; db.close()
    u5h = login(client, email)
    assert client.post(f"/me/friend-requests/{rid}/cancel", headers=u5h).status_code == 404          # only the sender
    assert client.post(f"/me/friend-requests/{rid}/cancel", headers=riya).json()["status"] == "cancelled"
    assert client.post(f"/me/friend-requests/{rid}/cancel", headers=riya).status_code == 409
    assert client.delete("/me/followers/u5", headers=riya).json()["ok"] is True
    assert client.delete("/me/followers/u5", headers=riya).status_code == 404
    m = client.get("/users/u5/mutual", headers=riya); assert m.status_code == 200 and "count" in m.json()
    assert client.get("/users/usr_riya/mutual", headers=riya).status_code == 404


def test_admin_desk_counts_only(client, admin, riya):
    r = client.get("/admin/connections?days=7", headers=admin); assert r.status_code == 200, r.text
    assert set(r.json()) == {"days", "friendRequests", "followRequests", "newFollows", "fastSenders"}
    assert client.get("/admin/connections", headers=riya).status_code in (401, 403)


def test_mutual_private_stranger_gets_count_only_and_suspended_not_counted(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "connectionsCenter", True); cache.clear()
    db = SessionLocal()
    for a, b in (("usr_riya", "u2"), ("u3", "u2"), ("usr_riya", "u4"), ("u3", "u4")):
        for x, y in ((a, b), (b, a)): db.merge(M.Friend(user_id=x, friend_id=y))
    db.get(M.User, "u4").suspended = True
    t = db.get(M.User, "u3"); t.profile = {**(t.profile or {}), "social_private": True}
    for x, y in (("usr_riya", "u3"), ("u3", "usr_riya")): db.query(M.Friend).filter(M.Friend.user_id == x, M.Friend.friend_id == y).delete()
    db.query(M.Edge).filter(M.Edge.user_id == "usr_riya", M.Edge.kind == "follow", M.Edge.target == "u3").delete(); db.commit(); db.close()   # a stranger: neither friend nor follower
    r = client.get("/users/u3/mutual", headers=riya).json()
    assert r["count"] == 1 and r["items"] == []      # u2 only (the suspended u4 isn't counted), and no names from a private stranger
    db = SessionLocal(); db.get(M.User, "u4").suspended = False; db.commit(); db.close()
