"""Owner 15 Dec, "OK all" on the missing-features page: nine additions, each OFF by default; ON they do what they say and keep people's choices."""
import datetime as dt
import pytest
from app import models as M
from app import social_extras as X
from app.avatar_maker import Spec
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_gif_library import GIF
from tests.test_v4 import upload

pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def on(monkeypatch):
    def f(*names):
        for n in names: monkeypatch.setitem(BASE["features"], n, True)
        from app.cache import cache; cache.clear()
    return f

def uid(client, h): return client.get("/me", headers=h).json()["id"]

def post(client, h, **kw):
    r = client.post("/posts", headers=h, json={"kind": "thought", "text": "hello", **kw}); assert r.status_code == 200, r.text; return r.json()["id"]

def video(client, h, text):
    pid = post(client, h, text=text)
    with SessionLocal() as db: p = db.get(M.Post, pid); p.kind, p.media_kind = "motion", "video"; db.commit()
    return pid


def test_everything_is_off(client, riya):
    for m, p, j in (("GET", "/me/profile-order", None), ("GET", "/feed/friends-videos", None), ("GET", "/conv/cv_u1/day?date=2026-12-01", None), ("GET", "/me/chat-move", None),
                    ("POST", "/me/avatar-stickers", {"spec": {}, "mood": "happy"}), ("POST", "/messages/x/keep", None), ("POST", "/posts/x/answering", {"commentId": "c"})):
        assert client.request(m, p, headers=riya, json=j).status_code == 404, p


def test_profile_order(client, riya, on):
    on("profileOrder"); a, b, c = (post(client, riya, text=t) for t in "abc")
    ids = lambda h, who: [p["id"] for p in client.get(f"/users/{who}/posts", headers=h).json()["items"]]
    assert ids(riya, "me")[:3] == [c, b, a]
    assert client.put("/me/profile-order", headers=riya, json={"ids": [a, c]}).json()["ids"] == [a, c]
    assert ids(riya, "me")[:3] == [a, c, b]
    u1 = login(client, "u1@demo.vibeloop.app"); assert ids(u1, uid(client, riya))[:3] == [a, c, b]        # everyone sees that order
    assert client.put("/me/profile-order", headers=u1, json={"ids": [a]}).status_code == 400              # not theirs
    client.put("/me/profile-order", headers=riya, json={"ids": []}); assert ids(riya, "me")[:3] == [c, b, a]


def test_gif_comment_needs_an_approved_gif(client, riya, admin, on):
    on("gifLibrary", "richReplies"); g = upload(client, riya, "d.gif", GIF); u1 = login(client, "u1@demo.vibeloop.app"); pid = post(client, riya)
    gid = client.post("/gifs", headers=riya, json={"url": g["url"], "share": True}).json()["id"]
    say = lambda: client.post(f"/posts/{pid}/comments", headers=u1, json={"mediaUrl": g["url"]}).status_code
    client.post(f"/admin/gifs/{gid}/review", headers=admin, json={"approve": True}); assert say() == 400     # switch off
    on("commentGifs"); assert say() == 200
    client.delete(f"/gifs/{gid}", headers=riya); assert say() == 400        # taken out of the shared pack


def test_video_answers_a_comment(client, riya, on):
    on("commentVideoAnswer"); u1 = login(client, "u1@demo.vibeloop.app"); pid = post(client, riya)
    cid = client.post(f"/posts/{pid}/comments", headers=u1, json={"text": "How did you do this?"}).json()["comment"]["id"]
    v = video(client, riya, "Like this"); say = lambda h, p, c: client.post(f"/posts/{p}/answering", headers=h, json={"commentId": c}).status_code
    assert say(u1, v, cid) == 404 and say(riya, pid, cid) == 400        # not their post; not a video
    assert say(riya, v, cid) == 200 and say(riya, v, cid) == 409
    got = client.get(f"/posts/{v}", headers=u1).json()["answering"]; assert got["text"] == "How did you do this?" and got["postId"] == pid
    with SessionLocal() as db: assert [n.user_id for n in db.query(M.Notice).filter(M.Notice.title.like("%answered your comment%"))] == [uid(client, u1)]
    client.delete(f"/comments/{cid}", headers=u1); assert "answering" not in client.get(f"/posts/{v}", headers=riya).json()


def test_friends_videos_and_the_like_choice(client, riya, on):
    on("videosFriends"); u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app"); me, a, b = uid(client, riya), uid(client, u1), uid(client, u2)
    with SessionLocal() as db:
        db.query(M.Friend).filter(M.Friend.user_id == me).delete(); db.commit()
        db.add_all([M.Friend(user_id=me, friend_id=a), *([] if db.get(M.Friend, (a, me)) else [M.Friend(user_id=a, friend_id=me)])]); db.commit()
    theirs, stranger, liked = video(client, u1, "mine"), video(client, u2, "nope"), video(client, u2, "liked")
    with SessionLocal() as db: db.add(M.PostReaction(user_id=a, post_id=liked, key="heart", at=M.now_ms())); db.commit()
    see = lambda: {p["id"]: p["friendsLiked"] for p in client.get("/feed/friends-videos", headers=riya).json()["items"]}
    s = see(); assert theirs in s and stranger not in s and len(s[liked]) == 1
    client.put("/me/extras", headers=u1, json={"showLikes": False}); s = see(); assert theirs in s and liked not in s


def test_stickers_are_pictures_of_mine_and_one_file(client, riya, on):
    on("avatarStickers"); b = {"spec": {"skin": 2}, "mood": "love"}
    r = client.post("/me/avatar-stickers", headers=riya, json=b); assert r.status_code == 200, r.text
    assert client.post("/me/avatar-stickers", headers=riya, json=b).json() == r.json()
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "file", "attachment": {"url": r.json()["url"]}}).status_code == 200
    assert len({X.draw_sticker(Spec(), m) for m in ("happy", "laugh", "love", "sad", "wow", "cool", "sleepy", "party")}) == 8


def test_everyone_only_admins_muted_and_choice(client, riya, on):
    on("groupEveryone"); u1, u2, u3 = (login(client, f"u{i}@demo.vibeloop.app") for i in (1, 2, 3)); a, b, c = (uid(client, h) for h in (u1, u2, u3))
    cid = client.post("/conv", headers=riya, json={"members": [a, b, c], "group": True, "title": "g"}).json()["id"]
    with SessionLocal() as db: members = list(db.get(M.Conv, cid).members)
    assert {a, b, c} <= set(members), "the seed must let all three be added"
    client.put("/me/extras", headers=u3, json={"everyone": False}); client.patch(f"/conv/{cid}", headers=u2, json={"muted": True})
    def told():
        with SessionLocal() as db: return sorted(n.user_id for n in db.query(M.Notice).filter(M.Notice.title.like("%mentioned everyone%")))
    say = lambda h, t: client.post(f"/conv/{cid}/messages", headers=h, json={"text": t}).status_code
    assert say(riya, "mail me at x@everyone.in") == 200 and told() == []
    assert say(riya, "@everyone dinner at 8") == 200 and told() == [a]          # b muted the group, c said no
    assert say(u1, "@everyone hi") == 200 and told() == [a]                       # a member may not
    assert client.put(f"/conv/{cid}/everyone", headers=u1, json={"who": "all"}).status_code == 403
    assert client.put(f"/conv/{cid}/everyone", headers=riya, json={"who": "all"}).json()["who"] == "all"
    me = uid(client, riya); assert say(u1, "hey @everyone!") == 200 and told() == sorted([a, me])


def test_go_to_a_date(client, riya, on):
    on("chatGoToDate"); d0 = dt.datetime(2026, 3, 10, 1, 0, tzinfo=dt.timezone(dt.timedelta(minutes=330)))
    with SessionLocal() as db:
        for i, k in enumerate((-1, 0, 2)): db.add(M.ChatMsg(id=f"day{i}", conv_id="cv_u1", sender="u1", text="x", at=int((d0 + dt.timedelta(days=k)).timestamp() * 1000)))
        db.commit()
    go = lambda d: client.get(f"/conv/cv_u1/day?date={d}", headers=riya).json()
    assert go("2026-03-10")["id"] == "day1" and go("2026-03-10")["sameDay"] and go("2026-03-11") == {**go("2026-03-12"), "sameDay": False}
    assert go("2030-01-01")["id"] is None and client.get("/conv/cv_u1/day?date=2026-03-10", headers=login(client, "u3@demo.vibeloop.app")).status_code in (403, 404)


def test_keep_and_take_back(client, riya, on):
    on("chatKeepMsg"); u1 = login(client, "u1@demo.vibeloop.app")
    new = lambda: client.post("/conv/cv_u1/messages", headers=riya, json={"text": "secret", "expireAfterSec": 3600}).json()["id"]
    act = lambda h, mid, w: client.post(f"/messages/{mid}/{w}", headers=h)
    mid = new(); r = act(u1, mid, "keep"); assert r.status_code == 200 and r.json()["expiresAt"] is None and r.json()["kept"], r.text
    assert act(riya, mid, "unkeep").status_code == 200 and act(u1, mid, "keep").status_code == 403         # the writer said no: for good
    with SessionLocal() as db: assert db.get(M.ChatMsg, mid).expires_at
    client.put("/me/extras", headers=riya, json={"keepMine": False}); m2 = new(); assert act(u1, m2, "keep").status_code == 403 and act(riya, m2, "keep").status_code == 200
    assert act(u1, m2, "unkeep").status_code == 403
    assert act(u1, client.post("/conv/cv_u1/messages", headers=riya, json={"text": "stays"}).json()["id"], "keep").status_code == 409


def test_move_is_mine_once_and_runs_out(client, riya, on):
    on("chatMovePhone"); u1 = login(client, "u1@demo.vibeloop.app"); put = lambda i, d: client.post("/me/chat-move", headers=riya, json={"part": i, "total": 2, "data": d})
    assert put(0, "aa").status_code == 200 and client.get("/me/chat-move", headers=riya).json()["ready"] is False
    put(1, "bb"); assert client.get("/me/chat-move", headers=riya).json() == {"total": 2, "have": 2, "ready": True}
    assert client.get("/me/chat-move", headers=u1).json()["total"] == 0 and client.get("/me/chat-move/0", headers=u1).status_code == 404
    assert [client.get(f"/me/chat-move/{i}", headers=riya).json()["data"] for i in (0, 1)] == ["aa", "bb"]
    with SessionLocal() as db:
        k = db.get(M.KV, (X.MOVE, f"{uid(client, riya)}:1")); k.value = {**k.value, "exp": 1.0}; db.commit()
        assert X.purge(db) == 1
    assert client.get("/me/chat-move", headers=riya).json()["ready"] is False
    client.delete("/me/chat-move", headers=riya); assert client.get("/me/chat-move", headers=riya).json()["have"] == 0
