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
        if colour: db.add(M.KV(ns=C.NS, key=f"{colour}:{pid}", value=True))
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
    post("p_new"); post("p_gone"); post("p_circle", audience="circle")
    with SessionLocal() as db:
        assert C.run_once(db, 500) >= 2 and C.run_once(db, 500) == 0
        keys = set(db.scalars(M.KV.__table__.select().with_only_columns(M.KV.key).where(M.KV.ns == C.NS)))
    assert {"done:p_new", "blue:p_new", "done:p_gone"} <= keys and not any(k.endswith("p_circle") for k in keys)

def test_by_mood(client, riya, on):
    with SessionLocal() as db: db.query(M.Post).update({M.Post.mood: "Other"}); db.commit()
    post("p_fun", mood="Funny"); post("p_sad", mood="Emotional"); post("p_quiet", mood="Funny", audience="quiet")
    ask = lambda m: client.get("/search/mood", params={"m": m}, headers=riya)  # noqa: E731
    assert ids(ask("funny")) == ["p_fun"] and ids(ask("emotional")) == ["p_sad"] and ask("angry").status_code == 422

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
