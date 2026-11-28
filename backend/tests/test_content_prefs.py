"""FSI-3: Interested / Not interested with reasons, hide, mute (scopes, durations, keywords) — applied on the server."""
from app.db import SessionLocal
from app import models as M
from app.content_prefs import ContentPref
from tests.conftest import login

H = 3_600_000


def post(uid, text="hello world", interest="Life", tags=None, kind="thought"):
    db = SessionLocal(); p = M.Post(id=M.nid("p"), author_id=uid, kind=kind, text=text, interest=interest, mood="Happy", tags=tags or [], at=M.now_ms() - H, audience="public")
    db.add(p); db.commit(); i = p.id; db.close(); return i

def feed(c, h, mode="fresh"): return {it["id"] for it in c.get(f"/feed/v2?mode={mode}", headers=h).json()["items"]}

def pref(c, h, **b): r = c.post("/me/content-prefs", json=b, headers=h); assert r.status_code == 200, r.text; return r.json()


def test_mute_hide_keyword_and_undo(client, riya):
    a = post("u4", "cricket scores today"); b = post("u5", "chai time"); t = post("u3", "new song", tags=["#Spam"])
    assert {a, b, t} <= feed(client, riya)
    m = pref(client, riya, kind="mute", targetType="author", target="u4", scope="posts", duration="24h")
    assert m["until"] and a not in feed(client, riya)
    pref(client, riya, kind="mute", targetType="keyword", target="  Chai  ")
    pref(client, riya, kind="hide", targetType="hashtag", target="#spam")
    left = feed(client, riya); assert b not in left and t not in left
    assert client.get("/search/v2?q=%23spam&type=posts", headers=riya).json()["posts"] == []  # search too
    client.delete(f"/me/content-prefs/{m['id']}", headers=riya)
    assert a in feed(client, riya)  # undo works at once
    db = SessionLocal(); r = db.query(ContentPref).filter_by(user_id="usr_riya", kind="mute", target_type="keyword").one(); r.until = M.now_ms() - 1; db.commit(); db.close()
    assert b in feed(client, riya)  # an expired mute no longer applies

def test_not_interested_reasons_interested_and_reset(client, riya):
    p = post("u4", "travel vlog", interest="Travel")
    r = client.post(f"/posts/{p}/not-interested", json={"reason": "topic", "why": "language"}, headers=riya).json()
    assert r["prefId"] and p not in feed(client, riya)
    items = client.get("/me/content-prefs?kind=ni", headers=riya).json()["items"]
    assert items[0]["reason"] == "language" and items[0]["target"] == "travel"
    pref(client, riya, kind="interested", targetType="topic", target="Travel")  # changes mind: Interested cancels Not interested
    assert client.get("/me/content-prefs?kind=ni", headers=riya).json()["items"] == []
    assert client.post("/me/content-prefs", json={"kind": "ni", "targetType": "post", "target": p, "reason": "nonsense"}, headers=riya).status_code == 400
    assert client.post("/me/content-prefs", json={"kind": "hide", "targetType": "post", "target": p, "duration": "7d"}, headers=riya).status_code == 400
    assert client.post("/me/content-prefs", json={"kind": "mute", "targetType": "keyword", "target": "x", "scope": "posts"}, headers=riya).status_code == 400
    assert client.post("/me/content-prefs", json={"kind": "mute", "targetType": "author", "target": "usr_riya"}, headers=riya).status_code == 400
    assert client.delete("/me/content-prefs?module=glow", headers=riya).json()["deleted"] >= 1
    assert p in feed(client, riya)

def test_modules_are_separate_and_status_mute(client, riya):
    db = SessionLocal(); s = M.Status(id=M.nid("st"), user_id="u4", kind="text", text="hush status", audience="public", at=M.now_ms()); db.add(s); db.commit(); sid = s.id; db.close()
    ids = lambda: [x["id"] for x in client.get("/status", headers=riya).json()]  # noqa: E731
    assert sid in ids()
    pref(client, riya, module="hush", kind="mute", targetType="author", target="u4", scope="status")
    assert sid not in ids()
    a = post("u4", "glow post")
    assert a in feed(client, riya)  # a Hush mute doesn't touch Glow
    assert client.get("/me/content-prefs?module=glow", headers=riya).json()["items"] == []
    listing = client.get("/me/content-prefs?module=hush", headers=riya).json()
    assert listing["items"][0]["user"]["id"] == "u4" and "blocked" in listing and "restricted" in listing
    assert client.get("/me/content-prefs").status_code == 401
