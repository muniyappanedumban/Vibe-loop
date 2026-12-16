from app.db import SessionLocal
from app import models as M
from tests.conftest import login
import pytest


@pytest.fixture(autouse=True)
def _no_upload_review(client):
    """These tests cover the Sound library itself; upload rights review is covered in test_rights_uploads.py."""
    db = SessionLocal(); db.merge(M.KV(ns="rights", key="settings", value={"uploadReview": False})); db.commit(); db.close()


def _audio(mid, owner="usr_riya", sec=12):
    db = SessionLocal()
    try: db.add(M.MediaFile(id=mid, owner_id=owner, mime="audio/mp4", size=100, kind="audio", duration_sec=sec)); db.commit()
    finally: db.close()
    return f"/media/{mid}.m4a"


def test_original_sound_used_by_post_and_listed(client, riya):
    url = _audio("snda1")
    s = client.post("/sounds", headers=riya, json={"mediaUrl": url, "title": "Chai Beat", "genre": "lofi"})
    assert s.status_code == 200, s.text
    sid = s.json()["id"]; assert s.json()["source"] == "original" and s.json()["artist"]
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "with a sound", "sound": sid})
    assert p.status_code == 200, p.text
    got = client.get(f"/sounds/{sid}", headers=riya).json()
    assert got["sound"]["uses"] == 1 and got["posts"][0]["id"] == p.json()["id"]
    assert any(x["id"] == sid for x in client.get("/sounds?q=chai", headers=riya).json()["items"])


def test_audio_post(client, riya):
    url = _audio("snda2", sec=30)
    r = client.post("/posts", headers=riya, json={"kind": "audio", "text": "voice note to the world", "mediaUrl": url})
    assert r.status_code == 200, r.text
    assert client.post("/posts", headers=riya, json={"kind": "audio", "text": "no file"}).status_code == 400


def test_rejects_non_audio_and_others_files(client, riya):
    db = SessionLocal(); db.add(M.MediaFile(id="sndimg", owner_id="usr_riya", mime="image/png", size=1, kind="image")); db.commit(); db.close()
    assert client.post("/sounds", headers=riya, json={"mediaUrl": "/media/sndimg.png", "title": "x"}).status_code == 400
    other = _audio("sndother", owner="u1")
    assert client.post("/sounds", headers=riya, json={"mediaUrl": other, "title": "x"}).status_code == 400


def test_admin_library_and_hide(client, admin, riya):
    url = _audio("sndlib", owner="usr_admin", sec=60)
    s = client.post("/admin/sounds", headers=admin, json={"mediaUrl": url, "title": "Monsoon", "artist": "LoopVib Library"}).json()
    assert s["source"] == "library"
    assert client.patch(f"/admin/sounds/{s['id']}", headers=admin, json={"status": "hidden"}).json()["status"] == "hidden"
    assert not any(x["id"] == s["id"] for x in client.get("/sounds", headers=riya).json()["items"])
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "hidden sound", "sound": s["id"]}).status_code == 400
    assert client.get("/admin/sounds", headers=riya).status_code == 403


def test_switches(client, admin, riya):
    client.put("/admin/config/base", headers=admin, json={"features": {"sounds": False, "audioPosts": False}})
    assert client.get("/sounds", headers=riya).status_code == 403
    url = _audio("snda3")
    assert client.post("/posts", headers=riya, json={"kind": "audio", "text": "off", "mediaUrl": url}).status_code == 403


def test_trending_sounds_rank_by_recent_public_uses(client, riya):
    a = client.post("/sounds", headers=riya, json={"mediaUrl": _audio("sndt1"), "title": "Hot Track"}).json()["id"]
    b = client.post("/sounds", headers=riya, json={"mediaUrl": _audio("sndt2"), "title": "Quiet Track"}).json()["id"]
    for i in range(3): client.post("/posts", headers=riya, json={"kind": "thought", "text": f"hot {i}", "sound": a})
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "quiet", "sound": b})
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "circle only", "sound": b, "audience": "quiet"})
    t = client.get("/sounds/trending?days=7", headers=riya)
    assert t.status_code == 200, t.text
    items = t.json()["items"]
    assert [x["id"] for x in items][:2] == [a, b] and items[0]["usesInWindow"] == 3 and items[0]["trend"] == "new"
    assert items[1]["usesInWindow"] == 1                                          # the non-public use isn't counted


def test_a_sound_among_the_photos(client, riya, monkeypatch):
    """M3 (features.audioSlides, OFF): never first, never too long, never somebody else's."""
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    with SessionLocal() as db: db.add(M.MediaFile(id="slideimg", owner_id="usr_riya", mime="image/png", size=1, kind="image")); db.commit()
    pic, snd, long, other = "/media/slideimg.png", _audio("slidesnd"), _audio("slidelong", sec=4000), _audio("slideother", owner="u1")
    post = lambda *urls: client.post("/posts", headers=riya, json={"kind": "photo", "text": "a walk", "media": [{"url": x} for x in urls]})  # noqa: E731
    assert post(pic, snd).status_code == 400                                              # OFF: as before
    monkeypatch.setitem(BASE["features"], "audioSlides", True); cache.clear()
    for urls in ((snd, pic), (snd,), (pic, long), (pic, other)): assert post(*urls).status_code == 400, urls
    r = post(pic, snd); assert r.status_code == 200, r.text
    with SessionLocal() as db: p = db.get(M.Post, r.json()["id"]); assert p.kind == "carousel" and p.media_kind == "image" and [m["kind"] for m in p.media] == ["image", "audio"]
    monkeypatch.setitem(BASE["features"], "audioSlides", False); cache.clear()          # OFF again: what is in the post may stay, nothing new comes in
    edit = lambda *urls: client.patch(f"/posts/{r.json()['id']}", headers=riya, json={"media": [{"url": x} for x in urls]}).status_code  # noqa: E731
    assert edit(pic, snd) == 200 and edit(pic, _audio("slidenew")) == 400


def test_post_sound_page(client, riya):
    """R72 slice 3: a Drop's sound and the Drops using it; a Drop without a catalogue sound says so."""
    sid = client.post("/sounds", headers=riya, json={"mediaUrl": _audio("snda9"), "title": "Rain Tap", "genre": "lofi"}).json()["id"]
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "rain", "sound": sid}).json()["id"]
    got = client.get(f"/posts/{pid}/sound", headers=riya)
    assert got.status_code == 200, got.text
    assert got.json()["sound"]["id"] == sid and got.json()["posts"][0]["id"] == pid
    bare = client.post("/posts", headers=riya, json={"kind": "thought", "text": "no sound"}).json()["id"]
    assert client.get(f"/posts/{bare}/sound", headers=riya).status_code == 404
    assert client.get("/posts/nope/sound", headers=riya).status_code == 404


def test_sounds_popular_in_my_state(client, riya, monkeypatch):
    """soundsNearMe (OFF): only posts from my state, only when three different people there used the sound, private accounts left out."""
    from sqlalchemy import select
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    from app.routes_sounds import PostSound
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    a, b = (client.post("/sounds", headers=riya, json={"mediaUrl": _audio("near" + x), "title": x}).json()["id"] for x in ("Here", "Far"))
    url = "/sounds/trending?near=true"; ids = lambda: [x["id"] for x in client.get(url, headers=riya).json()["items"]]  # noqa: E731
    assert client.get(url, headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "soundsNearMe", True); cache.clear()
    with SessionLocal() as db:
        db.get(M.User, "usr_riya").state = ""; db.commit()
    assert client.get(url, headers=riya).json() == {"items": [], "days": 7, "state": None}
    def use(uid, sound, n):
        db.add(M.Post(id=f"ns{n}", author_id=uid, kind="thought", text="x", audience="public", at=M.now_ms())); db.flush(); db.add(PostSound(post_id=f"ns{n}", sound_id=sound))
    with SessionLocal() as db:
        db.get(M.User, "usr_riya").state = "TN"
        for i, uid in enumerate(("u3", "u4", "u5")): x = db.get(M.User, uid); x.state = "TN" if i < 2 else "KL"; use(uid, a, i); use(uid, b, 10 + i)
        db.commit()
    assert ids() == []                                  # two people here: too few to show
    with SessionLocal() as db: db.get(M.User, "u6").state = "TN"; use("u6", a, 20); db.commit()
    r = client.get(url, headers=riya).json(); assert [x["id"] for x in r["items"]] == [a] and r["items"][0]["usesInWindow"] == 3 and r["state"] == "TN"
    assert {a, b} <= {x["id"] for x in client.get("/sounds/trending", headers=riya).json()["items"]}      # the list for everyone is as before
