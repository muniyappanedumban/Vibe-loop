# Comments v2, Mood viewers/reactions, notifications v2, Hood kick/ban.
from tests.conftest import login
def u(c, id): return login(c, f"{id}@demo.vibeloop.app")

def test_comments_edit_pin_sort(client, riya):
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "chai or coffee?"}); assert p.status_code == 200, p.text
    pid = p.json()["id"]; u1 = u(client, "u1")
    a = client.post(f"/posts/{pid}/comments", headers=u1, json={"text": "chai"}).json()["comment"]["id"]
    b = client.post(f"/posts/{pid}/comments", headers=riya, json={"text": "coffee"}).json()["comment"]["id"]
    client.post(f"/comments/{b}/like", headers=u1)
    assert client.patch(f"/comments/{a}", headers=riya, json={"text": "x"}).status_code == 403
    e = client.patch(f"/comments/{a}", headers=u1, json={"text": "masala chai"}).json(); assert e["text"] == "masala chai" and e["editedAt"]
    assert client.get(f"/posts/{pid}/comments?sort=top", headers=riya).json()["items"][0]["id"] == b
    assert client.post(f"/comments/{b}/pin", headers=u1).status_code == 403
    assert client.post(f"/comments/{a}/pin", headers=riya).json()["pinned"] is True
    items = client.get(f"/posts/{pid}/comments?sort=top", headers=riya).json()["items"]; assert items[0]["id"] == a and items[0]["pinned"]
    assert client.post(f"/comments/{a}/pin", headers=riya).json()["pinned"] is False

def test_mood_viewers_and_reactions(client, riya):
    s = client.post("/status", headers=riya, json={"kind": "text", "text": "monday", "audience": "public"}).json()
    u1 = u(client, "u1")
    assert client.post(f"/status/{s['id']}/view", headers=u1).json()["ok"]
    assert client.post(f"/status/{s['id']}/view", headers=u1, json={"moji": 42}).json()["moji"] == 42
    v = client.get(f"/status/{s['id']}/viewers", headers=riya).json(); assert v["count"] == 1 and v["reactions"] == 1 and v["items"][0]["moji"] == 42
    assert client.get(f"/status/{s['id']}/viewers", headers=u1).status_code == 404  # only the author sees viewers

def test_notices_paging_and_delete(client, riya):
    first = client.get("/notices?limit=2", headers=riya).json()
    assert len(first["items"]) <= 2
    if first["nextBefore"]:
        nxt = client.get(f"/notices?limit=2&before={first['nextBefore']}", headers=riya).json()
        assert not {n["id"] for n in nxt["items"]} & {n["id"] for n in first["items"]}
    if first["items"]:
        nid = first["items"][0]["id"]
        assert client.delete(f"/notices/{nid}", headers=riya).json()["ok"]
        assert client.delete(f"/notices/{nid}", headers=riya).status_code == 404
    client.post("/notices/read", headers=riya); assert client.delete("/notices", headers=riya).status_code == 200
    assert all(not n["read"] for n in client.get("/notices", headers=riya).json()["items"])

def test_notices_that_share_a_millisecond_are_not_skipped(client, riya):
    from app import models as M
    from app.db import SessionLocal
    now = M.now_ms() + 60_000
    with SessionLocal() as db:
        for i in range(11): db.add(M.Notice(id=f"n_tie{i:02d}", user_id="usr_riya", kind="system", title="t", at=now - (i // 5)))   # 5 + 5 + 1
        db.commit()
    every = client.get("/notices?limit=100", headers=riya).json()["items"]; got, cur = [], ""
    assert [n["id"] for n in every] == [n["id"] for n in client.get("/bootstrap", headers=riya).json()["notices"]][:len(every)]   # the app pages on from bootstrap's list
    for _ in range(60):
        r = client.get(f"/notices?limit=3{cur}", headers=riya).json(); got += [n["id"] for n in r["items"]]
        if r["nextBefore"] is None: break
        assert r["nextBeforeId"] == r["items"][-1]["id"]; cur = f"&before={r['nextBefore']}&beforeId={r['nextBeforeId']}"
    assert got == [n["id"] for n in every] and len([i for i in got if i.startswith("n_tie")]) == 11

def test_hood_kick_and_ban(client):
    owner, member = u(client, "u1"), u(client, "u2")
    t = client.post("/towns", headers=owner, json={"name": "Kick Lab", "open": True}).json()
    me2 = client.get("/me", headers=member).json(); uid = me2.get("id") or me2["user"]["id"]
    assert client.post(f"/towns/{t['id']}/join", headers=member).status_code == 200
    assert client.post(f"/towns/{t['id']}/members/{uid}/kick", headers=member).status_code == 403
    assert client.post(f"/towns/{t['id']}/members/{uid}/kick", headers=owner).json()["ok"]
    assert client.post(f"/towns/{t['id']}/join", headers=member).status_code == 200
    assert client.post(f"/towns/{t['id']}/members/{uid}/ban", headers=owner, json={"reason": "spam"}).json()["ok"]
    assert client.post(f"/towns/{t['id']}/join", headers=member).status_code == 403
    assert client.get(f"/towns/{t['id']}/bans", headers=owner).json()[0]["reason"] == "spam"
    assert client.delete(f"/towns/{t['id']}/bans/{uid}", headers=owner).json()["ok"]
    assert client.post(f"/towns/{t['id']}/join", headers=member).status_code == 200

def test_hood_members_list(client):
    owner, member = u(client, "u1"), u(client, "u2")
    t = client.post("/towns", headers=owner, json={"name": "List Lab", "open": True}).json()
    assert client.get(f"/towns/{t['id']}/members", headers=member).status_code == 403
    client.post(f"/towns/{t['id']}/join", headers=member)
    r = client.get(f"/towns/{t['id']}/members", headers=member).json()
    assert r["total"] == 2 and r["items"][0]["role"] == "owner"

def test_feed_dial_roundtrip_and_switch(client, riya, admin):
    assert client.get("/me/feed-dial", headers=riya).json() == {"friends": 0.5, "hype": 0.5, "boosts": True}
    assert client.put("/me/feed-dial", headers=riya, json={"friends": 0.1, "hype": 0.9}).json()["hype"] == 0.9
    assert client.get("/feed?mode=foryou", headers=riya).status_code == 200
    assert client.put("/me/feed-dial", headers=riya, json={"friends": 2, "hype": 0}).status_code == 422
    client.put("/admin/config/base", headers=admin, json={"features": {"feedDial": False}})
    assert client.get("/me/feed-dial", headers=riya).status_code == 403

def test_mood_rings(client, riya):
    client.post("/status", headers=riya, json={"kind": "mood", "moji": 42, "bg": "#0D9488", "audience": "public"})
    rings = client.get("/moods/rings", headers=u(client, "u1")).json()
    assert any(r["moji"] == 42 for r in rings.values())

def test_echo_rules(client, riya):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "say it"}).json()["id"]
    assert client.post(f"/posts/{pid}/echoes", headers=riya, json={"url": "/media/nope.m4a", "durationSec": 5}).status_code == 400
    assert client.get(f"/posts/{pid}/echoes", headers=riya).json() == []

def test_echo_happy_path(client, riya):
    from tests.test_v4 import upload
    M4A = b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00M4A mp42isom" + b"\x00" * 64
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "say it"}).json()["id"]
    u1 = u(client, "u1")
    ok = upload(client, u1, "e.m4a", M4A, durationSec=8); long = upload(client, u1, "l.m4a", M4A, durationSec=30)
    assert client.post(f"/posts/{pid}/echoes", headers=u1, json={"url": long["url"], "durationSec": 30}).status_code == 400
    e = client.post(f"/posts/{pid}/echoes", headers=u1, json={"url": ok["url"], "durationSec": 8}); assert e.status_code == 200, e.text
    assert client.get(f"/posts/{pid}/echoes", headers=riya).json()[0]["durationSec"] == 8
    assert client.delete(f"/echoes/{e.json()['id']}", headers=riya).json()["ok"]  # post author can remove
