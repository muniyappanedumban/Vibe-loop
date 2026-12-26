"""Six features people know from other apps (social_more): OFF by default, off per person, and each with its one risk tested."""
import pytest
from app import config, models as M, social_more as S
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import PNG
pytestmark = pytest.mark.usefixtures("dated")
N = iter(range(10_000))

@pytest.fixture
def sw(client, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    put = lambda k, v: (monkeypatch.setitem(BASE["features"], k, v), cache.clear())
    for k in (*S.SWITCHES, "flicksTemplate", "stickerStudio", "commentFilters", "chosenPosts"): put(k, True)
    yield put
    cache.clear()

def who(c, n): h = login(c, f"u{n}@demo.vibeloop.app"); return h, c.get("/me", headers=h).json()["id"]
def upload(c, h, data=PNG): return c.post("/media", files={"file": ("a.png", data, "image/png")}, headers=h).json()["url"]
def apart(a, b, friends=False):
    with SessionLocal() as db:
        for x, y in ((a, b), (b, a)):
            for k in ("follow", "block", "close"):
                if e := db.get(M.Edge, (x, k, y)): db.delete(e)
            f = db.get(M.Friend, (x, y))
            if f and not friends: db.delete(f)
            if friends and not f: db.add(M.Friend(user_id=x, friend_id=y))
        for c in db.query(M.Conv).filter(M.Conv.group.is_(False)).all():
            if sorted(c.members) == sorted([a, b]): db.query(M.ChatMsg).filter(M.ChatMsg.conv_id == c.id).delete(); db.delete(c)
        db.commit()

def test_everything_is_off_and_each_person_may_switch_it_off(client, riya):
    from app.feature_center import USER_OFF
    assert all(BASE["features"][k] is False for k in S.SWITCHES) and set(S.SWITCHES) <= USER_OFF
    for path in ("/me/photo-stickers", "/me/duo", "/me/calm"): assert client.get(path, headers=riya).status_code == 404, path
    assert client.put("/me/calm", headers=riya, json={"hours": 24}).status_code == 404

def test_poll_pictures(client, riya, sw):
    ha, a = who(client, 1); apart("usr_riya", a, friends=True); cid = client.post("/conv", headers=riya, json={"members": [a]}).json()["id"]; one, two = upload(client, riya), upload(client, riya)
    send = lambda h, pics, **k: client.post(f"/conv/{cid}/messages", headers=h, json={"text": "Which?", "kind": "poll", "poll": {"q": "Which?", "options": ["A", "B"], "pics": pics}, **k})
    r = send(riya, [one, two]); assert r.status_code == 200, r.text
    seen = client.get(f"/conv/{cid}/messages", headers=ha).json(); seen = seen if isinstance(seen, list) else seen["items"]
    pics = [o["pic"] for o in next(m for m in seen if m["id"] == r.json()["id"])["poll"]["options"]]
    assert all(client.get(p).status_code == 200 for p in pics) and client.get(one).status_code in (401, 403, 404)      # the chat's people by link; nobody without
    assert client.post(f"/messages/{r.json()['id']}/vote", headers=ha, json={"option": 1}).json()["poll"]["options"][1]["votes"] == 1
    assert send(ha, [one, two]).status_code == 400 and send(riya, [one]).status_code == 400      # not theirs; one per choice
    assert send(riya, [None, None]).status_code == 200
    with SessionLocal() as db: assert db.get(M.MediaGrant, (one.split("/")[-1].split(".")[0], cid)) is not None
    got = client.delete(f"/messages/{r.json()['id']}", headers=riya); assert got.status_code == 200
    with SessionLocal() as db: assert db.get(M.MediaGrant, (one.split("/")[-1].split(".")[0], cid)) is None      # unsent: closed to the chat
    sw("chatPollPics", False); assert send(riya, [one, two]).status_code == 403 and send(riya, None).status_code == 200

def photo():
    import cv2, numpy as np
    g = np.random.default_rng(3); im = np.full((600, 500, 3), (205, 190, 180), np.uint8); im = np.clip(im.astype(int) + g.integers(-6, 7, im.shape), 0, 255).astype(np.uint8)
    cv2.circle(im, (250, 300), 130, (30, 40, 210), -1); return cv2.imencode(".png", im)[1].tobytes()

def test_photo_sticker(client, riya, sw):
    import cv2, numpy as np
    url = upload(client, riya, photo()); r = client.post("/media/photo-sticker", headers=riya, json={"url": url}); assert r.status_code == 200, r.text
    im = cv2.imdecode(np.frombuffer(client.get(r.json()["show"]).content, np.uint8), cv2.IMREAD_UNCHANGED)
    assert im.shape[2] == 4 and im[im.shape[0] // 2, im.shape[1] // 2, 3] == 255 and im[1, 1, 3] < 40      # the ball stays, the corner is see-through
    ha, a = who(client, 1); assert client.post("/media/photo-sticker", headers=ha, json={"url": url}).status_code == 404      # somebody else's photo
    flat = cv2.imencode(".png", np.full((300, 300, 3), 127, np.uint8))[1].tobytes(); assert client.post("/media/photo-sticker", headers=riya, json={"url": upload(client, riya, flat)}).status_code == 422
    assert [x["id"] for x in client.get("/me/photo-stickers", headers=riya).json()["items"]][0] == r.json()["id"]
    sw("photoSticker", False); got = client.delete(f"/me/photo-stickers/{r.json()['id']}", headers=riya); assert got.status_code == 200
    with SessionLocal() as db: assert r.json()["id"] not in db.get(M.KV, ("photostick", "usr_riya")).value["ids"]

def test_photo_sticker_border(client, riya, sw):
    """The social engines, 26 Dec: a white border and how close it is cut (features.cutoutBorder, OFF)."""
    import cv2, numpy as np
    url = upload(client, riya, photo())
    def make(**k):
        r = client.post("/media/photo-sticker", headers=riya, json={"url": url, **k}); assert r.status_code == 200, r.text
        im = cv2.imdecode(np.frombuffer(client.get(r.json()["show"]).content, np.uint8), cv2.IMREAD_UNCHANGED); assert client.delete(f"/me/photo-stickers/{r.json()['id']}", headers=riya).status_code == 200; return im
    white = lambda im: float(((im[..., :3].min(2) > 245) & (im[..., 3] > 200)).mean()); solid = lambda im: float((im[..., 3] > 127).sum())
    sw("cutoutBorder", False); plain = make(rim=10); sw("cutoutBorder", True)
    try:
        rim = make(rim=10); assert white(rim) > white(plain) + 0.02 and solid(rim) > solid(plain)      # OFF: the border is not made
        assert solid(make(rim=0, sense=58)) < solid(make(rim=0, sense=18)) < solid(make(rim=0, sense=4))
        assert client.post("/media/photo-sticker", headers=riya, json={"url": url, "rim": 11}).status_code == 422
    finally: sw("cutoutBorder", False)

def video(by, aud="public"):
    with SessionLocal() as db: p = M.Post(id=f"pst_sm{next(N)}", author_id=by, kind="motion", text="v", hue=1, media_url="/media/none.mp4", media_kind="video", audience=aud, at=M.now_ms()); db.add(p); db.commit(); return p.id

def test_videos_for_two(client, riya, sw):
    ha, a = who(client, 1); hb, b = who(client, 2); apart("usr_riya", a, friends=True)
    assert client.post(f"/me/duo/{a}", headers=riya).json() == {"state": "asked"} and client.post(f"/me/duo/{a}", headers=riya).json() == {"state": "asked"}      # asking twice isn't a yes
    assert client.get(f"/me/duo/{a}/feed", headers=riya).status_code == 403
    pid, closed = video(b), video(b, "close"); assert client.post("/me/duo/usr_riya", headers=ha).json() == {"state": "on"}
    r = client.get(f"/me/duo/{a}/feed", headers=riya); ids = [x["id"] for x in r.json()["items"]]; assert r.status_code == 200 and pid in ids and closed not in ids
    assert client.get("/me/duo/usr_riya/feed", headers=hb).status_code == 404
    with SessionLocal() as db: db.add(M.Edge(user_id=b, kind="block", target=a)); db.commit()
    try: assert pid not in [x["id"] for x in client.get(f"/me/duo/{a}/feed", headers=riya).json()["items"]]      # one of the two may not see it: neither does here
    finally: apart(a, b)
    client.delete("/me/duo/usr_riya", headers=ha); assert client.get(f"/me/duo/{a}/feed", headers=riya).status_code == 403
    apart("usr_riya", a); assert client.post(f"/me/duo/{a}", headers=riya).status_code == 404

def test_quiet_time(client, riya, sw):
    ha, a = who(client, 3); apart("usr_riya", a); assert client.put("/me/calm", headers=riya, json={"hours": 5}).status_code == 422
    assert client.put("/me/calm", headers=riya, json={"hours": 24}).json()["until"] > M.now_ms()
    r = client.post("/conv", headers=ha, json={"members": ["usr_riya"]}); assert r.status_code == 403 and "isn't accepting" in r.text
    with SessionLocal() as db:
        from app.private_account import guarded
        me, o = db.get(M.User, "usr_riya"), db.get(M.User, a); assert guarded(db, me, o) and not S.keeps_away(db, o, me)
        db.add(M.Edge(user_id="usr_riya", kind="follow", target=a)); db.flush(); assert not S.keeps_away(db, me, o); db.rollback()      # somebody they follow
        db.get(M.KV, ("calmtime", "usr_riya")).value = {"until": M.now_ms() - 1}; db.flush(); assert not S.keeps_away(db, db.get(M.User, "usr_riya"), db.get(M.User, a)); db.rollback()      # over by itself
    sw("calmTime", False); assert client.put("/me/calm", headers=riya, json={"hours": 0}).json() == {"until": None}
    assert client.post("/conv", headers=ha, json={"members": ["usr_riya"]}).status_code == 200; apart("usr_riya", a)

def test_cuts():
    assert S.slots([2.0, 2.1, 5.0, 9.9], 10.0) == [2.0, 3.0, 5.0] and S.slots([], 10.0) == [] and S.slots([i * 0.5 for i in range(1, 60)], 30.0) == []

def test_template_gives_the_cuts_only_while_on(client, riya, sw, monkeypatch):
    pid = video("usr_riya"); monkeypatch.setattr(S, "cuts_of", lambda db, p: [1.0, 2.0]); get = lambda: client.get(f"/posts/{pid}/template", headers=riya).json()
    assert get()["cuts"] == [1.0, 2.0]; sw("flicksCuts", False); assert "cuts" not in get()

def test_secret_code(client, riya, sw):
    ha, a = who(client, 1); hb, b = who(client, 2); apart("usr_riya", a); apart("usr_riya", b)
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "zqxhidden words", "audience": "quiet"}).json()["id"]; code = lambda h, c: client.post(f"/posts/{pid}/unlock", headers=h, json={"code": c})
    assert client.put(f"/posts/{pid}/code", headers=ha, json={"code": "mango tree"}).status_code == 404 and client.put(f"/posts/{pid}/code", headers=riya, json={"code": "mango", "hint": "a Mango"}).status_code == 400
    assert client.put(f"/posts/{pid}/code", headers=riya, json={"code": "Mango  Tree", "hint": "Where we met"}).status_code == 200
    lst = client.get("/users/usr_riya/code-posts", headers=ha); assert [x for x in lst.json()["items"] if x["id"] == pid][0]["hint"] == "Where we met" and "zqxhidden" not in lst.text
    assert client.get(f"/posts/{pid}", headers=ha).status_code == 404 and code(ha, "apple").status_code == 403 and code(ha, " mango tree ").json()["ok"] is True
    assert client.get(f"/posts/{pid}", headers=ha).status_code == 200 and client.get(f"/posts/{pid}", headers=hb).status_code == 404 and pid not in client.get("/users/usr_riya/code-posts", headers=ha).text
    with SessionLocal() as db: v = db.get(M.KV, ("codepost", pid)).value; assert "mango" not in str(v).lower() and v["in"] == [a]
    with SessionLocal() as db: r = db.get(M.KV, ("chosenPost", pid)); r.value = {**r.value, "ids": []}; db.commit()      # the author takes them off: the code doesn't bring them back
    assert code(ha, "mango tree").status_code == 403 and client.get(f"/posts/{pid}", headers=ha).status_code == 404
    for _ in range(5): assert code(hb, "wrong").status_code == 403
    assert code(hb, "mango tree").status_code == 429      # five tries, then an hour
    with SessionLocal() as db: db.delete(db.get(M.KV, ("codetry", f"{pid}:{b}"))); db.add(M.Edge(user_id="usr_riya", kind="block", target=b)); db.commit()
    assert code(hb, "mango tree").status_code == 404 and client.get("/users/usr_riya/code-posts", headers=hb).json()["items"] == []; apart("usr_riya", b)
    sw("codePosts", False); assert code(hb, "mango tree").status_code == 404; got = client.delete(f"/posts/{pid}/code", headers=riya); assert got.status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, ("codepost", pid)) is None
