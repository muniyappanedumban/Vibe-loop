"""Owner 16 Dec, yes to the features page: six additions to chats, Stories and comments, each OFF by default."""
import pytest
from app import chat_story_extras as X
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_social_extras import on, post, uid  # noqa: F401
from tests.test_v4 import upload

pytestmark = pytest.mark.usefixtures("dated")
KEYS = ("groupHistory", "voiceOnce", "replyPrivately", "storyComments", "photoComment", "yourActivity")


def them(client, i): return login(client, f"u{i}@demo.vibeloop.app")

def say(client, h, cid, text="hi", **kw):
    r = client.post(f"/conv/{cid}/messages", headers=h, json={"text": text, **kw}); assert r.status_code == 200, r.text; return r.json()

def friends(a, b):
    with SessionLocal() as db:
        for x, y in ((a, b), (b, a)): db.merge(M.Friend(user_id=x, friend_id=y))
        db.commit()

def group(client, h, *ids):
    r = client.post("/conv", headers=h, json={"members": list(ids), "title": "Trip"}); assert r.status_code == 200, r.text; return r.json()["id"]


def test_everything_is_off(client, riya):
    from app.config_resolver import BASE
    assert not any(BASE["features"][k] for k in KEYS)
    for m, p, j in (("GET", "/me/activity", None), ("POST", "/me/activity/remove", {}), ("GET", "/sparks/x/comments", None), ("POST", "/sparks/x/comments", {"text": "a"})):
        assert client.request(m, p, headers=riya, json=j).status_code == 404, p


def test_a_new_member_reads_only_what_the_group_chose(client, riya, on):  # noqa: F811
    me = uid(client, riya)
    for i in (1, 2, 3, 4, 5): friends(me, f"u{i}")
    g = group(client, riya, "u1", "u5"); one, two, three, four = (them(client, i) for i in (1, 2, 3, 4))
    old = [say(client, riya, g, f"old {i}")["id"] for i in range(30)]
    texts = lambda h: [m["text"] for m in client.get(f"/conv/{g}/messages", headers=h).json() if m["kind"] == "text"]
    assert client.get(f"/conv/{g}/history", headers=riya).status_code == 404
    add = lambda x: client.post(f"/conv/{g}/members", headers=riya, json={"ids": [x]}).status_code
    assert add("u2") == 200 and len(texts(two)) == 30                         # before anyone chooses, all is readable, as always
    on("groupHistory", "chatExport", "chatGoToDate")
    assert client.get(f"/conv/{g}/history", headers=riya).json() == {"messages": "all"}
    put = lambda h, v: client.put(f"/conv/{g}/history", headers=h, json={"messages": v})
    assert put(one, "new").status_code == 403 and put(riya, "new").json() == {"messages": "new"}
    assert add("u3") == 200 and texts(three) == []
    assert len(texts(two)) == 30 and len(texts(one)) == 30                    # nobody already in loses anything
    assert client.post(f"/messages/{old[0]}/star", headers=three).status_code == 404
    assert client.get("/search/messages?q=old", headers=three).json() == [] or client.get("/search/messages?q=old", headers=three).status_code == 404
    assert not any("old" in str((c.get("last") or {}).get("text")) for c in client.get("/conv", headers=three).json() if c["id"] == g)
    assert put(riya, "25").status_code == 200 and add("u4") == 200
    got = texts(four); assert len(got) == 25 and got[0] == "old 5"
    put(riya, "all"); assert texts(three) == [] and len(texts(four)) == 25    # opening it later opens nothing for who joined before
    say(client, riya, g, "fresh"); assert texts(three) == ["fresh"]


def test_private_reply(client, riya, on):  # noqa: F811
    me = uid(client, riya); friends(me, "u1"); friends(me, "u2"); one, two = them(client, 1), them(client, 2)
    g = group(client, riya, "u1", "u2"); m = say(client, one, g, "Can someone lend me a tent?")["id"]; own = say(client, riya, g, "mine")["id"]
    d = client.post("/conv", headers=riya, json={"members": ["u1"]}).json()["id"]; e = client.post("/conv", headers=riya, json={"members": ["u2"]}).json()["id"]
    go = lambda cid, mid: client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "I have one", "privateReplyTo": mid})
    assert go(d, m).status_code == 404; on("replyPrivately")
    r = go(d, m); assert r.status_code == 200, r.text
    assert r.json()["ref"] == {"type": "groupReply", "id": m, "group": "Trip", "text": "Can someone lend me a tent?", "kind": "text"}
    assert go(e, m).status_code == 400 and go(g, m).status_code == 400 and go(d, own).status_code == 400      # not to somebody else, not in the group, not my own


def test_voice_once(client, riya, on, monkeypatch):  # noqa: F811
    me = uid(client, riya); friends(me, "u1"); one = them(client, 1); d = client.post("/conv", headers=riya, json={"members": ["u1"]}).json()["id"]
    with SessionLocal() as db:
        db.add(M.MediaFile(id="v0nce", owner_id=me, mime="audio/mp4", size=900, kind="audio", public=False, scan_status="clean")); db.commit()
    body = {"kind": "voice", "viewOnce": True, "durationSec": 8, "attachment": {"url": "/media/v0nce.m4a"}}
    go = lambda: client.post(f"/conv/{d}/messages", headers=riya, json=body)
    assert go().status_code == 403; on("voiceOnce", "voiceNotes"); r = go(); assert r.status_code == 200, r.text; mid = r.json()["id"]
    seen = next(m for m in client.get(f"/conv/{d}/messages", headers=one).json() if m["id"] == mid)
    assert seen["attachment"] == {"kind": "audio", "mime": "audio/mp4", "locked": True, "url": None, "durationSec": 8} and seen["ref"]["type"] == "voiceOnce" and not seen["opened"]
    assert client.get("/media/v0nce.m4a", headers=one).status_code in (401, 403, 404)                        # never by its plain address
    r = client.post(f"/messages/{mid}/open", headers=one); assert r.status_code == 200 and "sig=" in r.json()["mediaUrl"]
    assert client.post(f"/messages/{mid}/open", headers=one).status_code == 409 and client.post(f"/messages/{mid}/open", headers=riya).status_code == 400
    assert client.post(f"/messages/{mid}/forward", headers=one, json={"to": [d]}).status_code in (404, 409, 422)


def test_story_comments(client, riya, on):  # noqa: F811
    me = uid(client, riya); friends(me, "u1"); one, two = them(client, 1), them(client, 2); on("storyComments")
    s = client.post("/sparks", headers=riya, json={"hue": 10, "text": "sunset", "hours": 24}).json()["id"]
    add = lambda h, t="lovely": client.post(f"/sparks/{s}/comments", headers=h, json={"text": t}); see = lambda h: client.get(f"/sparks/{s}/comments", headers=h).json()
    assert add(two).status_code == 403 and see(two)["may"] is False          # friends only, until the author says everyone
    c = add(one).json()["id"]; assert [x["text"] for x in see(two)["items"]] == ["lovely"] and see(riya)["items"][0]["canRemove"] and not see(two)["items"][0]["canRemove"]
    assert client.put("/me/extras", headers=riya, json={"storyComments": "all"}).json()["storyComments"] == "all" and add(two, "me too").status_code == 200
    for _ in range(X.MINE_MAX - 1): assert add(two).status_code == 200
    assert add(two).status_code == 409
    got = client.delete(f"/sparks/{s}/comments/{c}", headers=two); assert got.status_code == 404; got = client.delete(f"/sparks/{s}/comments/{c}", headers=riya); assert got.status_code == 200
    client.put("/me/extras", headers=riya, json={"storyComments": "off"}); assert add(one).status_code == 403
    with SessionLocal() as db:
        db.get(M.Spark, s).expires_at = 1; db.commit(); assert X.purge(db) == X.MINE_MAX


def test_comment_on_one_photo(client, riya, on):  # noqa: F811
    p, q = post(client, riya), post(client, riya)
    with SessionLocal() as db: db.get(M.Post, p).media = [{"url": f"/media/a{i}.jpg", "kind": "image"} for i in range(3)]; db.commit()
    add = lambda pid, **kw: client.post(f"/posts/{pid}/comments", headers=riya, json={"text": "nice", **kw})
    assert add(p, slide=2).status_code == 404; on("photoComment")
    assert add(p, slide=2).status_code == 200 and add(p).status_code == 200 and add(p, slide=4).status_code == 400 and add(p, slide=0).status_code == 400 and add(q, slide=1).status_code == 400
    ls = lambda x="": client.get(f"/posts/{p}/comments{x}", headers=riya).json()["items"]
    assert [c.get("slide") for c in ls()] == [2, None] and [c["slide"] for c in ls("?slide=2")] == [2] and ls("?slide=1") == []
    got = client.delete(f"/comments/{ls('?slide=2')[0]['id']}", headers=riya); assert got.status_code == 200
    with SessionLocal() as db: assert db.query(M.KV).filter_by(ns=X.SLIDE).count() == 0


def test_my_activity(client, riya, on):  # noqa: F811
    one = them(client, 1); on("yourActivity"); p = post(client, one)
    for t in "abc": assert client.post(f"/posts/{p}/comments", headers=riya, json={"text": t}).status_code == 200
    client.post(f"/posts/{p}/comments", headers=one, json={"text": "theirs"}); client.post(f"/posts/{p}/react", headers=riya, json={"key": "heart"})
    a = client.get("/me/activity", headers=riya).json(); assert [x["text"] for x in a["items"]][:3] == ["c", "b", "a"] and a["items"][0]["on"] == "hello" and a["likes"] >= 1
    theirs = next(c["id"] for c in client.get(f"/posts/{p}/comments", headers=riya).json()["items"] if c["text"] == "theirs")
    r = client.post("/me/activity/remove", headers=riya, json={"comments": [x["id"] for x in a["items"][:3]] + [theirs], "likes": [p]}).json()
    assert r == {"comments": 3, "likes": 1} and [c["text"] for c in client.get(f"/posts/{p}/comments", headers=riya).json()["items"]] == ["theirs"]
