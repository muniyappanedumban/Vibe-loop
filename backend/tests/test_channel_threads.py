"""Part 14 channelThreads (owner OK 19 Dec): comments under Hush channel posts, OFF by default."""
from tests.conftest import login

def u(client, id): return login(client, f"{id}@demo.vibeloop.app")
def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text

def _setup(client, riya):
    c = client.post("/channels", headers=riya, json={"name": "Thread Talk"}).json()
    p = client.post(f"/channels/{c['id']}/posts", headers=riya, json={"text": "Map update is out"}).json()
    return c["id"], p["id"]

def test_off_by_default_then_owner_opens_comments(client, riya, admin):
    cid, pid = _setup(client, riya); u1 = u(client, "u1"); base = f"/channels/{cid}/posts/{pid}/comments"
    assert client.get(base, headers=u1).status_code == 403                       # switch OFF
    cfg(client, admin, {"features": {"channelThreads": True}})
    assert client.get(base, headers=u1).json() == {"on": False, "items": []}       # owner has not opened them
    assert client.post(base, headers=u1, json={"text": "hi"}).status_code == 403
    assert client.put(f"/channels/{cid}/threads", headers=u1, json={"on": True}).status_code == 403
    assert client.put(f"/channels/{cid}/threads", headers=riya, json={"on": True}).json() == {"on": True}
    a = client.post(base, headers=u1, json={"text": "Works offline?"}).json(); assert a["mine"]
    b = client.post(base, headers=riya, json={"text": "Yes", "replyTo": a["id"]}).json()
    got = client.get(base, headers=u1).json(); assert got["count"] == 2 and got["items"][1]["byOwner"] and got["items"][1]["replyTo"] == a["id"]
    assert client.post(base, headers=u1, json={"text": "x", "replyTo": "cnothere"}).status_code == 404
    u2 = u(client, "u2")
    no = client.delete(f"{base}/{a['id']}", headers=u2); assert no.status_code == 403    # not theirs
    one = client.delete(f"{base}/{a['id']}", headers=riya); assert one.json() == {"ok": True}   # the owner removes any
    two = client.delete(f"{base}/{b['id']}", headers=riya); assert two.json() == {"ok": True}
    assert client.get(base, headers=u1).json()["count"] == 0

def test_private_channel_comments_are_for_subscribers(client, riya, admin):
    cfg(client, admin, {"features": {"channelThreads": True}})
    c = client.post("/channels", headers=riya, json={"name": "Quiet Room", "public": False}).json()
    p = client.post(f"/channels/{c['id']}/posts", headers=riya, json={"text": "members only"}).json()
    client.put(f"/channels/{c['id']}/threads", headers=riya, json={"on": True})
    u1 = u(client, "u1"); base = f"/channels/{c['id']}/posts/{p['id']}/comments"
    assert client.get(base, headers=u1).status_code == 403
    assert client.post(base, headers=u1, json={"text": "let me in"}).status_code == 403
