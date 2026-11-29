"""Owner phone report: a feed post showed "Unknown". /bootstrap lists only accounts with role "creator"; posts now carry their authors."""
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u

def _role(uid, role):
    db = SessionLocal(); x = db.get(M.User, uid); old = x.role; x.role = role; db.commit(); db.close(); return old

def test_author_outside_the_creators_list_has_a_name(client, riya):
    a1 = u(client, "u1"); p = client.post("/posts", headers=a1, json={"kind": "thought", "text": "who am I"}).json()
    s = client.post("/sparks", headers=a1, json={"text": "blink author"}).json()
    client.post(f"/posts/{p['id']}/comments", headers=u(client, "u2"), json={"text": "hi there"})
    old = _role("u1", "viewer"); old2 = _role("u2", "viewer")
    try:
        b = client.get("/bootstrap", headers=riya).json()["social"]
        assert not any(c["id"] in ("u1", "u2") for c in b["creators"])          # the reason it showed "Unknown"
        feed = client.get("/feed?mode=fresh", headers=riya).json()["items"]
        for x in (next(i for i in b["posts"] if i["id"] == p["id"]), next(i for i in feed if i["id"] == p["id"])):
            assert x["by"] == "u1" and x["authors"]["u1"]["name"] and x["authors"]["u1"]["handle"].startswith("@") and x["authors"]["u2"]["name"]
            assert set(x["authors"]["u1"]) == {"id", "name", "handle", "hue", "badge", "avatar"}   # a label, not the profile
        k = next(i for i in b["sparks"] if i["id"] == s["id"]); assert k["authors"]["u1"]["name"]
    finally: _role("u1", old); _role("u2", old2)

def test_own_post_sends_no_author_for_me(client, riya):
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "mine"}).json()["authors"] == {}
