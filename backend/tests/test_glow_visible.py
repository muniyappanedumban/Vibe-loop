"""V2 Glow lists (mood, pulse, digest, timebox, moments, asks, trails, premieres) never connect blocked people, either way, or show
suspended accounts; a block can't be walked around by a direct id."""
import pytest
from types import SimpleNamespace as N
from app import models as M
from app.db import SessionLocal
from app.glow_visible import Viewer
from tests.conftest import login
from tests.test_glow_discovery import _cfg

ME, HIM = "usr_riya", "u5"
ALL = ("timeBox", "moodDiscovery", "loopPulse", "dailyDigest", "momentCards", "communityQuestions", "creatorRequests", "loopTrails", "skillJourney", "communityPremiere")


# ---- no database ----
def viewer(blocked=(), users=None, see=True, hidden=False, monkeypatch=None):
    v = Viewer.__new__(Viewer); users = users if users is not None else {"a": N(suspended=False), "s": N(suspended=True)}
    v.db, v.me, v.blocked, v.prefs, v._ok = N(get=lambda m, i: users.get(i)), N(id="me"), set(blocked), {}, {}
    if monkeypatch:
        from app import routes_feed, content_prefs
        monkeypatch.setattr(routes_feed, "can_see", lambda *a: see); monkeypatch.setattr(content_prefs, "post_blocked", lambda *a: hidden)
    return v

def test_person():
    v = viewer(blocked={"a"}); assert v.person("me") and not v.person("a") and not v.person("s") and not v.person("gone") and not v.person(None) and not v.person("")
    assert viewer().person("a") and viewer(blocked={"me"}).person("me")

@pytest.mark.parametrize("kw,opens,suggested", [({}, True, True), ({"blocked": {"a"}}, False, False), ({"see": False}, False, False), ({"hidden": True}, True, False)])
def test_post(monkeypatch, kw, opens, suggested):
    v = viewer(monkeypatch=monkeypatch, **kw); p = N(hidden=False, author_id="a")
    assert v.post(p) is opens and v.suggest(p) is suggested and not v.post(None) and not v.suggest(None) and not v.post(N(hidden=True, author_id="a")) and not v.post(N(hidden=False, author_id="s"))

def test_my_own_hidden_words_do_not_hide_my_own_post(monkeypatch): assert viewer(monkeypatch=monkeypatch, hidden=True).suggest(N(hidden=False, author_id="me"))

def test_no_list_uses_can_see_alone():
    import pathlib, app
    for f in pathlib.Path(app.__file__).parent.glob("glow_*.py"):
        if f.name != "glow_visible.py": assert "can_see(" not in f.read_text() and "import can_see" not in f.read_text(), f.name

def test_unreadable_digest_settings():
    from app.glow_discovery import _digest_prefs as d
    for bad in ("x", [1], 3, None, {"on": "yes", "hour": "8", "categories": "Food", "lastSent": 4}, {"hour": True}, {"hour": 99}): assert d(N(settings={"digest": bad})) == {"on": False, "hour": 8, "categories": []}, bad
    assert d(N(settings={"digest": {"on": True, "hour": 20, "categories": ["Food", 3], "lastSent": "2026-11-29"}})) == {"on": True, "hour": 20, "categories": ["Food"], "lastSent": "2026-11-29"}
    assert d(N(settings=None))["on"] is False


# ---- with the app ----
@pytest.fixture()
def world(client, admin, riya, monkeypatch):
    _cfg(client, admin, **{k: True for k in ALL}); him = login(client, "u5@demo.vibeloop.app"); now = M.now_ms()
    with SessionLocal() as db:
        db.get(M.User, HIM).state = "TN"; r = db.get(M.User, ME); r.settings = {**(r.settings or {}), "digest": {"on": True, "hour": 0, "categories": []}}
        db.add(M.MediaFile(id="vis0video", owner_id=HIM, mime="video/mp4", size=10, kind="video", duration_sec=120))
        for i in (1, 2): db.add(M.Post(id=f"vis{i}", author_id=HIM, kind="motion", text=f"vis {i}", mood="Happy", tags=["#happy"], audience="public", media_kind="video", media_url="/media/vis0video.mp4", views=10 ** 6, at=now - i))
        db.flush()   # the posts are in before their comments (Postgres checks comments_post_id_fkey; SQLite doesn't)
        for x in ("u1", "u2", "u3", "u4"): db.get(M.User, x).created_at = 1; db.add(M.Comment(post_id="vis1", by=x, text="hi", at=now))
        db.commit()
    t = client.post("/trails", headers=him, json={"kind": "trail", "title": "His trail", "items": ["vis1", "vis2"]}).json()["id"]
    hid = client.post("/trails", headers=him, json={"kind": "trail", "title": "By link only", "items": ["vis1", "vis2"], "visibility": "unlisted"}).json()["id"]
    a = client.post("/asks", headers=him, json={"kind": "question", "text": "Which chai shop is best?"}).json()["id"]
    prm = client.post("/premieres", headers=him, json={"postId": "vis1", "startAt": now + 3_600_000}).json()["id"]
    return N(c=client, me=riya, him=him, trail=t, hid=hid, ask=a, prm=prm)

LISTS = ["/discovery/mood?key=Happy", "/discovery/pulse?state=TN", "/me/digest/today", "/discovery/timebox?minutes=10", "/trails?kind=trail", "/asks?kind=question", "/premieres"]
def _has(w, path):
    r = w.c.get(path, headers=w.me); assert r.status_code == 200, (path, r.text); return any(x in r.text for x in ('"vis1"', w.trail, w.ask, w.prm))
def _block(w, who): assert w.c.post(f"/edges/block/{HIM if who == 'me' else ME}", headers=w.me if who == "me" else w.him, json={"on": True}).json()["on"] is True
def _direct(w):
    j = lambda m, p, b=None: w.c.request(m, p, headers=w.me, json=b).status_code
    return {"trail": j("GET", f"/trails/{w.trail}"), "step": j("POST", f"/trails/{w.trail}/progress", {"postId": "vis1"}), "vote": j("POST", f"/asks/{w.ask}/vote"),
            "answer": j("POST", f"/asks/{w.ask}/answer", {"postId": "p_none"}), "premiere": j("GET", f"/premieres/{w.prm}"), "join": j("POST", f"/premieres/{w.prm}/join"), "moment": j("POST", "/posts/vis1/moment", {"startSec": 1})}

def test_everything_is_there_without_a_block(world):
    for p in LISTS: assert _has(world, p), p
    d = _direct(world); assert d.pop("answer") == 400 and set(d.values()) == {200}, d

@pytest.mark.parametrize("who", ["me", "him"])
def test_a_block_either_way_removes_it_from_every_list_and_direct_call(world, who):
    _direct(world); _block(world, who)
    for p in LISTS + ["/me/trails"]: assert not _has(world, p), p
    d = _direct(world); assert set(d.values()) == {404}, d
    _block_off = world.c.post(f"/edges/block/{HIM if who == 'me' else ME}", headers=world.me if who == "me" else world.him, json={"on": False}).json()["on"]; assert _block_off is False   # say what is wanted: a repeat within 2 min stays a block
    for p in LISTS: assert _has(world, p), p

def test_suspended_author(world):
    with SessionLocal() as db: db.get(M.User, HIM).suspended = True; db.commit()
    for p in LISTS: assert not _has(world, p), p
    assert set(_direct(world).values()) == {404}

def test_not_interested_is_out_of_suggestions_but_opens(world):
    world.c.post("/me/content-prefs", headers=world.me, json={"module": "glow", "kind": "mute", "targetType": "author", "target": HIM})
    for p in LISTS[:4]: assert '"vis1"' not in world.c.get(p, headers=world.me).text, p
    assert world.c.get(f"/trails/{world.trail}", headers=world.me).status_code == 200

def test_blocked_authors_do_not_use_up_the_limit(world):
    with SessionLocal() as db:
        db.add_all([M.Post(id=f"many{i}", author_id=HIM, kind="thought", text="x", mood="Happy", audience="public", views=10 ** 7, at=M.now_ms()) for i in range(420)])
        db.add(M.Post(id="other1", author_id="u2", kind="thought", text="x", mood="Happy", audience="public", views=1, at=M.now_ms())); db.commit()
    _block(world, "me")
    assert '"other1"' in world.c.get("/discovery/mood?key=Happy", headers=world.me).text and '"other1"' in world.c.get("/discovery/timebox?minutes=60", headers=world.me).text

def test_unlisted_trails_are_by_link_only(world):
    assert world.hid not in world.c.get(f"/trails?kind=trail&ownerId={HIM}", headers=world.me).text and world.c.get(f"/trails/{world.hid}", headers=world.me).status_code == 200
    assert world.hid in world.c.get(f"/trails?kind=trail&ownerId={HIM}", headers=world.him).text

def test_premiere_chat_hides_lines_between_blocked_viewers_and_moderators_still_moderate(world, admin):
    u2 = login(world.c, "u2@demo.vibeloop.app")
    for h in (world.me, u2): world.c.post(f"/premieres/{world.prm}/join", headers=h)
    with SessionLocal() as db: k = db.get(M.KV, ("premiere", world.prm)); k.value = {**k.value, "startAt": M.now_ms() - 30_000}; db.commit()
    assert world.c.post(f"/premieres/{world.prm}/chat", headers=u2, json={"text": "hello"}).status_code == 200
    msgs = lambda h: world.c.get(f"/premieres/{world.prm}", headers=h).json()["messages"]
    assert msgs(world.me); world.c.post("/edges/block/u2", headers=world.me, json={"on": True}); assert msgs(world.me) == [] and len(msgs(world.him)) == 1
    mid = msgs(world.him)[0]["id"]; world.c.post("/edges/block/usr_admin", headers=world.him, json={"on": True})
    assert world.c.post(f"/premieres/{world.prm}/chat/{mid}/hide", headers=admin).status_code == 200 and msgs(world.him) == []

def test_one_bad_digest_setting_does_not_stop_the_run(world, admin, monkeypatch):
    from app import glow_discovery as G
    monkeypatch.setattr(G, "_ist_hour", lambda: 0)
    with SessionLocal() as db: x = db.get(M.User, "u1"); x.settings = {**(x.settings or {}), "digest": "oops"}; db.commit()
    assert world.c.post("/admin/glow/digest/run", headers=admin).json()["sent"] == 1
