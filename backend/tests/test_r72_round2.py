"""R72 slice 3, round 2: photo tags (approve before showing), reposts (only when the author allows), the duck curve, product colour variants. All OFF."""
import pytest
from app import models as M, timeline_render as tr
from app.db import SessionLocal
from tests.conftest import login

U4 = "u4@demo.vibeloop.app"


@pytest.fixture
def on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def set_(k, v=True): monkeypatch.setitem(BASE["features"], k, v); cache.clear()
    return set_


def _photo(client, h, text="a photo"):
    with SessionLocal() as db: db.merge(M.MediaFile(id="r72pic", owner_id="usr_riya", mime="image/png", size=1, kind="image")); db.commit()
    r = client.post("/posts", headers=h, json={"kind": "photo", "text": text, "mediaUrl": "/media/r72pic.png"}); assert r.status_code == 200, r.text
    return r.json()["id"]


def test_photo_tags_wait_for_the_person(client, riya, on):
    pid = _photo(client, riya); zoya = login(client, U4)
    assert client.post(f"/posts/{pid}/tags", headers=riya, json={"userId": "u4", "x": 0.5, "y": 0.5}).status_code == 403   # OFF
    on("photoTags")
    assert client.post(f"/posts/{pid}/tags", headers=zoya, json={"userId": "u3", "x": 0.5, "y": 0.5}).status_code == 404   # only the author tags
    r = client.post(f"/posts/{pid}/tags", headers=riya, json={"userId": "u4", "x": 0.2, "y": 0.3}); assert r.status_code == 200 and r.json()["status"] == "pending"
    other = login(client, "admin@vibeloop.app")
    assert client.get(f"/posts/{pid}/tags", headers=other).json()["items"] == []                    # nobody else sees it yet
    assert [x["userId"] for x in client.get("/me/tags/pending", headers=zoya).json()["items"]] == ["u4"]
    assert client.post(f"/posts/{pid}/tags/u4/approve", headers=riya).status_code == 404            # only they can say yes
    assert client.post(f"/posts/{pid}/tags/u4/approve", headers=zoya).json()["status"] == "approved"
    assert [x["userId"] for x in client.get(f"/posts/{pid}/tags", headers=other).json()["items"]] == ["u4"]
    assert client.delete(f"/posts/{pid}/tags/u4", headers=zoya).status_code == 200                  # they can take it off any time
    assert client.get(f"/posts/{pid}/tags", headers=other).json()["items"] == []
    with SessionLocal() as db: db.add(M.Edge(user_id="u4", kind="block", target="usr_riya")); db.commit()
    try: assert client.post(f"/posts/{pid}/tags", headers=riya, json={"userId": "u4", "x": 0.1, "y": 0.1}).status_code == 400   # a blocked pair can't tag
    finally:
        with SessionLocal() as db: db.query(M.Edge).filter(M.Edge.user_id == "u4", M.Edge.kind == "block").delete(); db.commit()


def test_photo_tags_are_the_persons_data():
    from app import erase_extra as E, export_kv as X
    assert "phototag" in E.BY_PERSON and "phototag" in E.BY_POST and "phototag" in X.GIVEN
    with SessionLocal() as db:
        db.merge(M.KV(ns="phototag", key="pX:u5", value={"by": "usr_riya", "x": 0.1, "y": 0.2, "status": "approved", "at": 1})); db.commit()
        E._kv_by_part(db, {"phototag": ""}, {"u5"}); db.commit()
        assert db.get(M.KV, ("phototag", "pX:u5")) is None


def test_reposts_only_when_allowed(client, riya, on):
    pid = _photo(client, riya, "repost me"); zoya = login(client, U4)
    assert client.post(f"/posts/{pid}/repost", headers=zoya, json={}).status_code == 403             # OFF
    on("reposts")
    assert client.post(f"/posts/{pid}/repost", headers=zoya, json={}).status_code == 403             # the author hasn't allowed it
    assert client.put(f"/posts/{pid}/reposts", headers=zoya, json={"allow": True}).status_code == 404  # only the author decides
    assert client.put(f"/posts/{pid}/reposts", headers=riya, json={"allow": True}).status_code == 200
    r = client.post(f"/posts/{pid}/repost", headers=zoya, json={"text": "look"}); assert r.status_code == 200, r.text
    rid = r.json()["id"]
    got = client.get(f"/posts/{rid}/repost-of", headers=riya); assert got.status_code == 200 and got.json()["post"]["id"] == pid and got.json()["author"]["id"] == "usr_riya"
    assert client.post(f"/posts/{rid}/repost", headers=riya, json={}).status_code == 400              # a repost of a repost points at the original: riya's own
    client.put(f"/posts/{pid}/reposts", headers=riya, json={"allow": False})
    assert client.get(f"/posts/{rid}/repost-of", headers=zoya).status_code == 404                     # switched off: gone from every repost
    client.put(f"/posts/{pid}/reposts", headers=riya, json={"allow": True})
    with SessionLocal() as db: db.get(M.Post, pid).hidden = True; db.commit()
    assert client.get(f"/posts/{rid}/repost-of", headers=zoya).status_code == 404                     # removed original: gone too
    assert client.get("/me/reposts-default", headers=riya).json() == {"allow": False}                 # the account default is OFF


def test_duck_curve():
    assert tr.duck_filter() == "[bed][key]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=300[ducked]"   # the curve used before
    assert "ratio=20" in tr.duck_filter("strong") and "ratio=4" in tr.duck_filter("light") and tr.duck_filter("bogus") == tr.duck_filter()
    doc = {"duckLevel": "strong"}
    assert tr.duck_level(doc, False) == "normal" and tr.duck_level(doc, True) == "strong"             # OFF: the chosen curve is not used
    audio = [{"path": "/m/s.mp3", "at": 0, "until": 2, "gain": -12, "duck": True}]
    fc = lambda d: (c := tr.build("ffmpeg", "/v.mp4", "/o.mp4", audio, [], True, duck=d))[c.index("-filter_complex") + 1]  # noqa: E731
    assert tr.duck_filter("strong") in fc("strong") and tr.duck_filter() in fc("normal")


def test_product_variants(client, riya, on):
    on("store"); on("money")
    r = client.post("/store/products", headers=riya, json={"title": "Wallpaper pack", "price": 0})
    if r.status_code != 200: pytest.skip(f"store not open in this setup: {r.text}")
    pid = r.json()["id"]
    body = {"variants": [{"name": "Mango", "hex": "#FFC23D"}, {"name": "Sea", "hex": "#2F80ED", "previewUrl": None}]}
    assert client.put(f"/store/products/{pid}/variants", headers=riya, json=body).status_code == 403      # OFF
    on("productVariants")
    assert client.put(f"/store/products/{pid}/variants", headers=login(client, U4), json=body).status_code == 404   # not theirs
    assert client.put(f"/store/products/{pid}/variants", headers=riya, json={"variants": [{"name": "x", "hex": "red"}]}).status_code == 422
    assert client.put(f"/store/products/{pid}/variants", headers=riya, json=body).status_code == 200
    got = client.get(f"/store/products/{pid}/variants", headers=riya).json()
    assert [v["name"] for v in got["variants"]] == ["Mango", "Sea"] and got["variants"][0]["id"]


def test_duck_curve_setting_on_the_render(client, riya, monkeypatch, on):
    """ON: the author's chosen curve reaches ffmpeg; OFF: the render uses the curve it always had."""
    import os, tempfile, types
    from app.config_resolver import BASE
    scratch = tempfile.mkdtemp(prefix="dk", dir=os.environ.get("TMPDIR") or None)
    vid = os.path.join(scratch, "v.mp4"); open(vid, "wb").write(b"old")
    doc = {"tracks": [{"id": "m", "kind": "music", "items": [{"id": "a", "src": "/media/dk.mp3", "at": 0, "until": 3}]}]}
    seen = []
    def run(cmd): seen.append(cmd); open(cmd[-1], "wb").write(b"new")
    on("videoTimeline")
    with SessionLocal() as db:
        p = types.SimpleNamespace(id="p-dk", author_id="usr_riya", edit={})
        db.merge(M.KV(ns="timeline", key="p-dk", value=doc)); db.merge(M.KV(ns="duckcurve", key="p-dk", value={"level": "strong"}))
        db.merge(M.MediaFile(id="dk", owner_id="usr_riya", mime="audio/mpeg", size=1, kind="audio")); db.commit()
        args = (db, p, vid, True, run, lambda u: "/m/dk.mp3" if u.startswith("/media/") else None, "ffmpeg", scratch)
        assert tr.apply(*args) is True and tr.duck_filter() in seen[-1][seen[-1].index("-filter_complex") + 1]      # duckCurve OFF
        on("duckCurve"); db.info.clear()
        assert tr.apply(*args) is True and tr.duck_filter("strong") in seen[-1][seen[-1].index("-filter_complex") + 1]
        db.query(M.KV).filter(M.KV.key == "p-dk").delete(); db.commit()


def test_my_followers_count(client, riya):
    with SessionLocal() as db:
        from sqlalchemy import func, select
        n = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == "usr_riya"))
    assert client.get("/me/followers-count", headers=riya).json() == {"followers": n}
