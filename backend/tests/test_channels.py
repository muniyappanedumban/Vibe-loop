"""Hush broadcast channels (vlq #75)."""
from tests.conftest import login
from app.db import SessionLocal
from app import models as M

def u(client, id): return login(client, f"{id}@demo.vibeloop.app")
def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text

def test_channel_lifecycle(client, riya, admin):
    c = client.post("/channels", headers=riya, json={"name": "Chai  Updates", "about": "Daily chai notes"}).json()
    assert c["name"] == "Chai Updates" and c["mine"] and c["subscribers"] == 1 and c["subscribed"]
    assert client.post("/channels", headers=riya, json={"name": "chai updates"}).status_code == 409
    u1 = u(client, "u1")
    assert any(x["id"] == c["id"] for x in client.get("/channels?q=chai", headers=u1).json()["items"])
    s = client.post(f"/channels/{c['id']}/subscribe", headers=u1).json(); assert s["subscribed"] and s["subscribers"] == 2
    assert client.post(f"/channels/{c['id']}/posts", headers=u1, json={"text": "not mine"}).status_code == 403
    p = client.post(f"/channels/{c['id']}/posts", headers=riya, json={"text": "Ep 6 drops Friday"}).json()
    db = SessionLocal(); uid1 = db.query(M.User).filter_by(email="u1@demo.vibeloop.app").one().id
    assert db.query(M.Notice).filter_by(user_id=uid1, kind="channel").count() == 1; db.close()
    r = client.post(f"/channels/{c['id']}/posts/{p['id']}/react", headers=u1, json={"emoji": "fire"}).json(); assert r["reactions"] == {"fire": 1} and r["myReaction"] == "fire"
    r = client.post(f"/channels/{c['id']}/posts/{p['id']}/react", headers=u1, json={"emoji": "heart"}).json(); assert r["reactions"] == {"heart": 1}
    assert client.post(f"/channels/{c['id']}/posts/{p['id']}/react", headers=u1, json={"emoji": "poop"}).status_code == 400
    feed = client.get(f"/channels/{c['id']}/posts", headers=u1).json()["items"]; assert feed[0]["text"] == "Ep 6 drops Friday" and feed[0]["myReaction"] == "heart"
    assert client.post(f"/channels/{c['id']}/mute", headers=u1, json={"muted": True}).json()["muted"]
    client.post(f"/channels/{c['id']}/posts", headers=riya, json={"text": "second"})
    db = SessionLocal(); assert db.query(M.Notice).filter_by(user_id=uid1, kind="channel").count() == 1; db.close()  # muted → no new notice
    mine = client.get("/channels/mine", headers=u1).json(); assert mine["subscribed"][0]["id"] == c["id"] and not mine["owned"]
    assert client.delete(f"/channels/{c['id']}/subscribe", headers=riya).status_code == 400  # owner stays
    assert client.delete(f"/channels/{c['id']}/subscribe", headers=u1).json()["subscribed"] is False
    assert client.delete(f"/channels/{c['id']}/posts/{p['id']}", headers=u1).status_code == 403
    assert client.delete(f"/channels/{c['id']}/posts/{p['id']}", headers=riya).json()["ok"]

def test_private_suspend_limits_and_switch(client, riya, admin):
    c = client.post("/channels", headers=riya, json={"name": "Inner news", "public": False}).json()
    u1 = u(client, "u1")
    assert not any(x["id"] == c["id"] for x in client.get("/channels", headers=u1).json()["items"])  # private: not listed
    assert client.get(f"/channels/{c['id']}/posts", headers=u1).status_code == 403
    client.post(f"/channels/{c['id']}/subscribe", headers=u1)
    assert client.get(f"/channels/{c['id']}/posts", headers=u1).status_code == 200
    for n in ("Two news", "Three news"): assert client.post("/channels", headers=riya, json={"name": n}).status_code == 200
    assert client.post("/channels", headers=riya, json={"name": "Four news"}).status_code == 409  # default 3 per user
    assert client.get("/admin/channels", headers=u1).status_code == 403
    assert client.post(f"/admin/channels/{c['id']}/suspend", headers=admin, json={"suspended": True, "note": "spam"}).json()["suspended"]
    assert client.get(f"/channels/{c['id']}", headers=u1).status_code == 404
    cfg(client, admin, {"features": {"broadcastChannels": False}})
    assert client.get("/channels", headers=u1).status_code == 403
