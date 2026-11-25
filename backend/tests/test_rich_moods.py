# Rich Replies (photo / VibeMoji comments, nested replies) and Mood Circle (selected audience, hide-from, mute, report).
from tests.conftest import login
from tests.test_v5 import set_features
from tests.test_v6 import upload_png
def u(c, id): return login(c, f"{id}@demo.vibeloop.app")

def test_rich_replies(client, riya, admin):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "rate my chai"}).json()["id"]
    u1 = u(client, "u1"); img = upload_png(client, u1)
    a = client.post(f"/posts/{pid}/comments", headers=u1, json={"moji": 42}); assert a.status_code == 200, a.text
    b = client.post(f"/posts/{pid}/comments", headers=u1, json={"text": "look", "mediaUrl": img}); assert b.status_code == 200, b.text
    c = client.post(f"/posts/{pid}/comments", headers=riya, json={"text": "nice", "replyTo": b.json()["comment"]["id"]}).json()["comment"]["id"]
    d = client.post(f"/posts/{pid}/comments", headers=u1, json={"text": "thanks", "replyTo": c}); assert d.status_code == 200   # reply to a reply
    items = {x["id"]: x for x in client.get(f"/posts/{pid}/comments?sort=old", headers=riya).json()["items"]}
    assert items[a.json()["comment"]["id"]]["moji"] == 42 and items[b.json()["comment"]["id"]]["mediaUrl"] == img
    assert client.post(f"/posts/{pid}/comments", headers=riya, json={"mediaUrl": img}).status_code == 400   # not my upload
    assert client.post(f"/posts/{pid}/comments", headers=riya, json={"moji": 5000}).status_code == 400
    set_features(client, admin, richReplies=False)
    assert client.post(f"/posts/{pid}/comments", headers=u1, json={"moji": 7}).status_code == 403
    assert client.post(f"/posts/{pid}/comments", headers=u1, json={"text": "plain still works"}).status_code == 200

def ids(client, h): return {s["id"] for s in client.get("/status", headers=h).json()}

def test_mood_circle(client, riya, admin):
    u1, u3, u4 = u(client, "u1"), u(client, "u3"), u(client, "u4")   # all riya's friends (seed)
    sel = client.post("/status", headers=riya, json={"kind": "text", "text": "for u1 only", "audience": "selected", "audienceIds": ["u1"]}).json()
    hid = client.post("/status", headers=riya, json={"kind": "text", "text": "not for u3", "audience": "friends", "hideFrom": ["u3"]}).json()
    assert sel["audienceIds"] == ["u1"]
    assert sel["id"] in ids(client, u1) and sel["id"] not in ids(client, u3)
    assert hid["id"] in ids(client, u4) and hid["id"] not in ids(client, u3)
    assert client.post("/status", headers=riya, json={"kind": "text", "text": "x", "audience": "selected", "audienceIds": ["u2"]}).status_code == 400   # not in Squad
    assert client.post("/me/mood-mutes/usr_riya", headers=u4).json()["ok"]
    assert hid["id"] not in ids(client, u4) and client.get("/me/mood-mutes", headers=u4).json()[0]["user"]["id"] == "usr_riya"
    client.delete("/me/mood-mutes/usr_riya", headers=u4); assert hid["id"] in ids(client, u4)
    assert client.post("/reports", headers=u4, json={"target": f"status:{hid['id']}", "reason": "Bullying"}).status_code == 200
    set_features(client, admin, moodCircle=False)
    assert client.post("/status", headers=riya, json={"kind": "text", "text": "y", "audience": "selected", "audienceIds": ["u1"]}).status_code == 403
    assert client.get("/me/mood-mutes", headers=u4).status_code == 403

def test_hood_watch(client, admin):
    owner, joiner, other = u(client, "u1"), u(client, "u2"), u(client, "u3")
    t = client.post("/towns", headers=owner, json={"name": "Watch Lab", "open": True}).json()
    s = client.patch(f"/towns/{t['id']}/settings", headers=owner, json={"rules": "Be kind. No spam.", "approval": True}).json()
    assert s["rules"] and s["approval"]
    assert client.post(f"/towns/{t['id']}/join", headers=joiner, json={}).status_code == 428                   # must accept rules
    r = client.post(f"/towns/{t['id']}/join", headers=joiner, json={"acceptRules": True, "note": "hi"}).json(); assert r["requested"] and not r["role"]
    assert client.get(f"/towns/{t['id']}/requests", headers=joiner).status_code == 403
    assert client.get(f"/towns/{t['id']}/requests", headers=owner).json()[0]["note"] == "hi"
    assert client.post(f"/towns/{t['id']}/requests/u2/approve", headers=owner).json()["ok"]
    assert client.get(f"/towns/{t['id']}", headers=joiner).json()["role"] == "member"
    ch = client.get(f"/towns/{t['id']}", headers=owner).json()["channels"][0]["id"]
    m = client.post(f"/towns/{t['id']}/channels/{ch}/messages", headers=joiner, json={"text": "spam spam"}).json()
    assert client.delete(f"/towns/{t['id']}/messages/{m['id']}", headers=joiner).status_code == 403
    assert client.delete(f"/towns/{t['id']}/messages/{m['id']}", headers=owner).json()["ok"]
    bp = client.post(f"/towns/{t['id']}/board", headers=owner, json={"text": "Meetup Sunday"}).json()
    bid = bp["board"][0]["id"] if "board" in bp else client.get(f"/towns/{t['id']}", headers=owner).json()["board"][0]["id"]
    assert client.delete(f"/towns/{t['id']}/board/{bid}", headers=owner).json()["ok"]
    client.post(f"/towns/{t['id']}/join", headers=other, json={"acceptRules": True})
    assert client.post(f"/towns/{t['id']}/requests/u3/reject", headers=owner).json()["ok"]
    assert client.get(f"/towns/{t['id']}", headers=other).json()["role"] is None
