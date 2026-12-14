"""G16 finding posts by colour (features.colourSearch, OFF)."""
import subprocess
import pytest
from app import colour_search as C, models as M, render as R
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal

pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture()
def on(client, dated, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); [monkeypatch.setitem(BASE["features"], k, True) for k in ("colourSearch", "moodSearch", "safeSearch")]; cache.clear()
    yield; cache.clear()

def post(pid, colour=None, **k):
    with SessionLocal() as db:
        db.add(M.Post(**{"id": pid, "author_id": "u1", "kind": "photo", "text": "x", "media_url": f"/media/{pid}.png", "media_kind": "image", "at": M.now_ms(), **k}))
        db.flush()
        if colour and (r := db.get(C.PostColour, pid)): r.colour, r.pending = colour, False
        db.commit()
def find(c, h, colour="red", **k): return c.get("/search/colour", params={"c": colour, **k}, headers=h)
def ids(r): assert r.status_code == 200, r.text; return [x["id"] for x in r.json()["items"]]


@pytest.mark.parametrize("rgb,is_", [((220, 20, 30), "red"), ((250, 140, 20), "orange"), ((245, 225, 40), "yellow"), ((30, 160, 60), "green"), ((30, 90, 220), "blue"), ((130, 50, 200), "purple"),
                                     ((250, 110, 180), "pink"), ((110, 70, 35), "brown"), ((10, 10, 12), "black"), ((250, 250, 248), "white"), ((128, 128, 128), "grey")])
def test_names(rgb, is_): assert C.name(*rgb) == is_ and (is_ in C.COLOURS or is_ == "grey")

def test_the_main_one():
    red, white, grey = bytes((220, 20, 30)), bytes((255, 255, 255)), bytes((128, 128, 128))
    assert C.main_colour(red * 30 + white * 70) == "red" and C.main_colour(red * 10 + white * 90) == "white" and C.main_colour(grey * 9 + red) is None and C.main_colour(b"") is None

def test_off_by_default(client, riya):
    post("p_red", "red"); assert find(client, riya).status_code == 404 and client.get("/search/mood?m=happy", headers=riya).status_code == 404
    with SessionLocal() as db: assert C.run_once(db) == 0

def test_found_by_colour_and_only_what_one_may_see(client, riya, on):
    post("p_red", "red"); post("p_blue", "blue"); post("p_hid", "red", hidden=True); post("p_blk", "red", author_id="u2"); post("p_me", "red", author_id="u3", audience="quiet"); post("p_circ", "red", author_id="u3", audience="circle")
    with SessionLocal() as db: db.add(M.Edge(user_id="u2", kind="block", target="usr_riya")); db.commit()
    assert ids(find(client, riya)) == ["p_red"] and ids(find(client, riya, "blue")) == ["p_blue"] and find(client, riya, "grey").status_code == 422

def test_pages(client, riya, on, monkeypatch):
    monkeypatch.setattr(C, "SIZE", 2); t = M.now_ms()
    for i in range(5): post(f"p_c{i}", "red", at=t - i * 1000)
    got, cur = [], None
    for _ in range(4):
        r = find(client, riya, **({"cursor": cur} if cur else {})); got += ids(r); cur = r.json()["next"]
        if not cur: break
    assert got == [f"p_c{i}" for i in range(5)]

@pytest.mark.skipif(not R.FFMPEG, reason="needs FFmpeg")
def test_the_job_reads_the_photo_once(client, on, monkeypatch):
    import pathlib, tempfile
    f = pathlib.Path(tempfile.mkdtemp()) / "a.png"; subprocess.run([R.FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=0x1E5ADC:s=64x64", "-frames:v", "1", str(f)], check=True)
    monkeypatch.setattr(R, "path_of", lambda url: str(f) if "p_new" in url else None); monkeypatch.setattr(R, "release", lambda p: None)
    post("p_new"); post("p_gone"); post("p_text", kind="thought", media_url=None, media_kind=None)
    with SessionLocal() as db:
        assert C.run_once(db, 500) >= 2 and db.get(C.PostColour, "p_text") is None
        assert [(r.colour, r.pending) for r in (db.get(C.PostColour, i) for i in ("p_new", "p_gone"))] == [("blue", False), (None, False)]
        p = db.get(M.Post, "p_new"); p.text = "other words"; db.commit(); db.expire_all(); assert db.get(C.PostColour, "p_new").colour == "blue"
        p.media_url = "/media/p_new2.png"; db.commit(); db.expire_all(); assert db.get(C.PostColour, "p_new").pending      # another photo: looked at again
        p.media_url = None; p.media_kind = None; db.commit(); db.expire_all(); assert db.get(C.PostColour, "p_new") is None    # as erasure empties it

def test_older_photos_are_queued_in_small_steps(client, on, monkeypatch):
    monkeypatch.setattr(R, "FFMPEG", "x"); monkeypatch.setattr(C, "colour_of", lambda url: "red"); t = M.now_ms()
    for i in range(5): post(f"p_o{i}", at=t - 1000 * i)
    with SessionLocal() as db:
        db.query(C.PostColour).delete(); db.commit(); left = lambda: db.query(C.PostColour).filter(C.PostColour.post_id.like("p_o%")).count()  # noqa: E731
        C.run_once(db, 2); assert left() == 2
        C.run_once(db, 2); assert left() == 2 and not db.get(C.PostColour, "p_o0").pending      # first what waits, then the next step back
        for _ in range(60): C.run_once(db, 2)
        assert left() == 5

@pytest.mark.parametrize("why", ["private account", "blocked", "deleted", "leaving"])
def test_the_same_people_are_left_out_as_in_post_search(client, riya, on, why):
    post("p_x", "red", author_id="u3"); assert ids(find(client, riya)) == ["p_x"]
    with SessionLocal() as db:
        x = db.get(M.User, "u3"); db.query(M.Edge).filter_by(user_id="usr_riya", kind="follow", target="u3").delete()
        if why == "private account": x.social = {**(x.social or {}), "privacy": {**((x.social or {}).get("privacy") or {}), "privateAccount": True}}
        if why == "blocked": db.add(M.Edge(user_id="usr_riya", kind="block", target="u3"))
        if why == "deleted": db.get(M.Post, "p_x").hidden = True
        if why == "leaving": x.settings = {**(x.settings or {}), "deactivated": True, "deleteAt": M.now_ms() + 10**8}
        db.commit()
    assert ids(find(client, riya)) == []

def test_by_mood(client, riya, on, monkeypatch):
    with SessionLocal() as db: db.query(M.Post).update({M.Post.mood: "Other"}); db.commit()
    post("p_fun", mood="Funny"); post("p_sad", mood="Emotional"); post("p_quiet", mood="Funny", audience="quiet")
    ask = lambda m: client.get("/search/mood", params={"m": m}, headers=riya)  # noqa: E731
    assert ids(ask("funny")) == ["p_fun"] and ids(ask("emotional")) == ["p_sad"] and ids(ask("FUNNY ")) == ["p_fun"] and ask("angry").status_code == 404 and ask("x" * 31).status_code == 422 and ask("").status_code == 422
    from app import glow_discovery as G
    old = G.settings; moods = [{"key": "Festive"}, {"key": "Funny", "on": False}]
    monkeypatch.setattr(G, "settings", lambda db: {**old(db), "mood": {**old(db)["mood"], "moods": moods}})
    post("p_new", mood="Festive"); assert ids(ask("festive")) == ["p_new"] and ask("funny").status_code == 404      # one that staff added, one they switched off

@pytest.mark.parametrize("where", ["/search/mood?m=funny", "/search/colour?c=red"])
def test_safe_search_leaves_sensitive_posts_out(client, riya, on, where):
    with SessionLocal() as db: db.query(M.Post).update({M.Post.mood: "Other"}); db.commit()
    post("p_ok", "red", mood="Funny"); post("p_sens", "red", mood="Funny")
    assert set(ids(client.get(where, headers=riya))) == {"p_ok", "p_sens"}
    with SessionLocal() as db: db.add(M.KV(ns="post_label", key="p_sens", value={"sensitive": True})); db.commit()
    assert ids(client.get(where, headers=riya)) == ["p_ok"]

@pytest.mark.parametrize("where", ["/search/mood?m=funny", "/search/colour?c=red", "/posts/p_x/related"])
def test_off_while_safe_search_is_off(client, riya, on, monkeypatch, where):
    post("p_x", "red", mood="Funny"); monkeypatch.setitem(BASE["features"], "relatedPosts", True); cache.clear(); assert client.get(where, headers=riya).status_code == 200
    monkeypatch.setitem(BASE["features"], "safeSearch", False); cache.clear(); assert client.get(where, headers=riya).status_code == 404

@pytest.mark.parametrize("where", ["/search/mood?m=funny", "/search/colour?c=red"])
def test_older_than_half_a_year_is_not_searched(client, riya, on, where):
    with SessionLocal() as db: db.query(M.Post).update({M.Post.mood: "Other"}); db.commit()
    post("p_now", "red", mood="Funny"); post("p_old", "red", mood="Funny", at=M.now_ms() - 181 * 86_400_000); assert ids(client.get(where, headers=riya)) == ["p_now"]


def test_a_mood_tag_counts_as_in_discovery(client, riya, on):
    """Duplicate report D2: /search/mood finds a post by its mood or by its #mood tag, the same rule as /discovery/mood."""
    with SessionLocal() as db: db.query(M.Post).update({M.Post.mood: "Other"}); db.commit()
    post("p_tagged", mood="Other")
    with SessionLocal() as db: db.get(M.Post, "p_tagged").tags = ["#funny"]; db.commit()
    assert "p_tagged" in ids(client.get("/search/mood", params={"m": "funny"}, headers=riya))
