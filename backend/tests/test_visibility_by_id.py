"""Things opened by id follow the same rule as a Drop: audience, blocks in both directions, not published, suspended author."""
import pytest
from tests.conftest import login
from tests.test_v5 import set_features
from app.db import SessionLocal
from app import models as M
from app.addons import routes_addons_b3 as B3, routes_addons_b4 as B4

ME, OTHER = "u1", "usr_riya"   # ME looks; the thing belongs to OTHER


def put(*rows):
    with SessionLocal() as db:
        for r in rows: db.add(r); db.flush()
        db.commit()

def block(a, b): put(M.Edge(user_id=a, kind="block", target=b))
def post(id, **kw): put(M.Post(**{"id": id, "author_id": OTHER, "kind": "thought", "text": "secret words", **kw}))

@pytest.fixture()
def me(client): return login(client, "u1@demo.vibeloop.app")

@pytest.fixture()
def pushed(monkeypatch):
    out = []
    for m in ("app.addons.routes_addons_b3", "app.addons.routes_addons_b4", "app.routes_addons"):
        monkeypatch.setattr(f"{m}.push", lambda uid, *a, **k: out.append(uid))
    return out

both = pytest.mark.parametrize("a,b", [(ME, OTHER), (OTHER, ME)], ids=["i-blocked", "blocked-me"])


@pytest.mark.parametrize("path", ["surface-captions", "creator-tags"])
@pytest.mark.parametrize("case", ["ok", "circle", "scheduled", "hidden", "i-blocked", "blocked-me", "suspended"])
def test_captions_and_tags(client, admin, riya, me, path, case):
    set_features(client, admin, creatorTools=True)
    post("p_vis", **{"circle": {"audience": "circle"}, "scheduled": {"publish_at": M.now_ms() + 9_000_000}, "hidden": {"hidden": True}}.get(case, {}))
    with SessionLocal() as db:
        for pair in ((OTHER, ME), (ME, OTHER)):
            if f := db.get(M.Friend, pair): f.close = False
        if case == "suspended": db.get(M.User, OTHER).suspended = True
        db.commit()
    if case == "i-blocked": block(ME, OTHER)
    if case == "blocked-me": block(OTHER, ME)
    r = client.get(f"/posts/p_vis/{path}", headers=me)
    if case == "ok": assert r.status_code == 200, r.text; return
    missing = client.get(f"/posts/p_nope/{path}", headers=me)
    assert missing.status_code == 404 and (r.status_code, r.text) == (404, missing.text)
    if case != "suspended": assert client.get(f"/posts/p_vis/{path}", headers=riya).status_code == 200  # the author still reads their own


@both
def test_blink_vote(client, me, a, b):
    put(M.Spark(id="s_v", author_id=OTHER, hue=1, text="?", poll={"q": "?", "a": "x", "b": "y", "va": 0, "vb": 0}))
    block(a, b)
    r = client.post("/sparks/s_v/vote", headers=me, json={"v": "a"}); missing = client.post("/sparks/s_nope/vote", headers=me, json={"v": "a"})
    assert (r.status_code, r.text) == (missing.status_code, missing.text) and r.status_code == 400
    with SessionLocal() as db: assert db.get(M.Spark, "s_v").poll["va"] == 0


def test_blink_vote_expired_and_open(client, me):
    poll = {"q": "?", "a": "x", "b": "y", "va": 0, "vb": 0}
    put(M.Spark(id="s_old", author_id=OTHER, hue=1, text="?", poll=dict(poll), expires_at=M.now_ms() - 1), M.Spark(id="s_ok", author_id=OTHER, hue=1, text="?", poll=dict(poll)))
    assert client.post("/sparks/s_old/vote", headers=me, json={"v": "a"}).status_code == 400
    assert client.post("/sparks/s_ok/vote", headers=me, json={"v": "a"}).json()["va"] == 1


@both
def test_sound_posts(client, admin, me, a, b):
    from app.models_sounds import Sound, PostSound
    set_features(client, admin, sounds=True)
    post("p_snd"); put(Sound(id="snd_v", title="t", url="/media/x.m4a", source="library", status="active", created_by=ME), PostSound(post_id="p_snd", sound_id="snd_v"))
    ids = lambda: [p["id"] for p in client.get("/sounds/snd_v", headers=me).json()["posts"]]  # noqa: E731
    assert ids() == ["p_snd"]
    block(a, b); assert ids() == []


@both
def test_duets_list(client, admin, me, a, b):
    set_features(client, admin, duets=True)
    post("p_orig", author_id=ME, kind="flick", media_kind="video", media_url="/media/x.mp4"); post("p_duet")
    put(M.KV(ns="duet", key="p_duet", value={"of": "p_orig"}))
    ids = lambda: [p["id"] for p in client.get("/posts/p_orig/duets", headers=me).json()["items"]]  # noqa: E731
    assert ids() == ["p_duet"]
    block(a, b); assert ids() == []


@both
def test_my_likes(client, me, a, b):
    post("p_like"); put(M.PostReaction(user_id=ME, post_id="p_like", key="spark", at=M.now_ms() + 1000))
    ids = lambda: [p["id"] for p in client.get("/me/likes", headers=me).json()["items"]]  # noqa: E731
    assert "p_like" in ids()
    block(a, b); assert "p_like" not in ids()


@both
@pytest.mark.parametrize("path,row", [
    ("/addons/spark/{}/cheer", lambda: M.SparkAnswer(id="x_v", day="2020-01-01", user_id=OTHER, text="hi", cheers=[])),
    ("/addons/b4/gems/{}/upvote", lambda: B4.B4Gem(id="x_v", user_id=OTHER, name="Cafe", area="Pune", category="cafe", why="good coffee here", upvotes=[])),
    ("/addons/b3/goals/{}/cheer", lambda: B3.Goal(id="x_v", user_id=OTHER, title="Run", steps=[], cheers=[])),
], ids=["spark", "gem", "goal"])
def test_cheers_and_upvotes(client, me, pushed, a, b, path, row):
    put(row()); block(a, b)
    r = client.post(path.format("x_v"), headers=me); missing = client.post(path.format("x_nope"), headers=me)
    assert missing.status_code == 404 and (r.status_code, r.text) == (404, missing.text) and pushed == []


@both
def test_mentorship(client, me, pushed, a, b):
    put(B4.B4Mentorship(id="ms_p", mentor_id=ME, mentee_id=OTHER, topic="art", status="pending"),
        B4.B4Mentorship(id="ms_a", mentor_id=ME, mentee_id=OTHER, topic="music", status="active"))
    block(a, b); url = "/addons/b4/mentorships/"
    for act in ("accept", "decline"): assert client.post(url + "ms_p", headers=me, json={"action": act}).status_code == 404
    assert client.get(url + "ms_a/notes", headers=me).status_code == 404
    assert client.post(url + "ms_a/notes", headers=me, json={"text": "hi"}).status_code == 404
    assert client.post(url + "ms_a", headers=me, json={"action": "end"}).json()["status"] == "ended"   # leaving always works, quietly
    assert pushed == []


@both
def test_swap_and_ask_answers(client, me, pushed, a, b):
    put(B3.SkillListing(id="skl_v", user_id=ME, teach="art", learn="yoga"), B3.SwapRequest(id="swp_v", listing_id="skl_v", from_id=OTHER, to_id=ME),
        B3.AskQuestion(id="ask_v", owner_id=ME, asker_id=OTHER, text="why?"))
    block(a, b)
    assert client.post("/addons/b3/swaps/swp_v", headers=me, json={"action": "accept"}).status_code == 404
    assert client.post("/addons/b3/ask/q/ask_v/answer", headers=me, json={"text": "because"}).status_code == 404
    assert pushed == []
