"""R71 area 12: cover candidates + denoise/loudness — OFF by default (404, fields ignored), owner-only, stored once."""
from app import config, media_helpers as MH, render as R
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def test_off_by_default_and_registered():
    from app import feature_registry as FR
    assert BASE["features"]["mediaHelpers"] is False and "mediaHelpers" in FR.NEW_OFF


def test_times_skip_ends_and_score_prefers_bright_sharp():
    assert MH.times(10) == [1.0, 2.6, 4.2, 5.8, 7.4, 9.0] and MH.times(0) == [0.3]
    good = MH.score("lavfi.signalstats.YAVG=128\nlavfi.blur=0.5"); dark = MH.score("lavfi.signalstats.YAVG=8\nlavfi.blur=9")
    assert 0 <= dark < good <= 1


def test_audio_filters_only_from_the_keys():
    assert MH.audio_filters({}) == []
    assert MH.audio_filters({"denoise": True, "loudness": "auto"})[0].startswith("afftdn") and "loudnorm" in MH.audio_filters({"loudness": "auto"})[0]
    cmd = R.build_cmd("in.mp4", "o.mp4", {"speed": 2, "denoise": True}, True)
    af = cmd[cmd.index("-af") + 1]; assert af.startswith("atempo") and "afftdn" in af
    assert "-af" not in R.build_cmd("in.mp4", "o.mp4", {"denoise": "yes"}, True)   # only a real true


def test_endpoint_off_404_owner_only_and_cached(client, riya, monkeypatch):
    from tests.conftest import login
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db:
        db.merge(M.MediaFile(id="mhvid000000000000000001", owner_id="usr_riya", mime="video/mp4", size=10, kind="video", public=True, duration_sec=5, scan_status="clean")); db.commit()
    assert client.post("/media/mhvid000000000000000001/thumbnails", headers=riya).status_code == 404       # switch OFF
    monkeypatch.setitem(BASE["features"], "mediaHelpers", True)
    assert client.post("/media/mhvid000000000000000001/thumbnails", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404   # not theirs
    with SessionLocal() as db: db.merge(M.KV(ns=MH.NS, key="usr_riya:mhvid000000000000000001", value={"candidates": [{"at": 1.0, "url": "/media/x.jpg", "score": 0.9}]})); db.commit()
    r = client.post("/media/mhvid000000000000000001/thumbnails", headers=riya)
    assert r.status_code == 200 and r.json()["candidates"][0]["score"] == 0.9                                 # stored: no second run
    assert r.json()["view"] == {}      # no such file: nothing to sign
    with SessionLocal() as db: db.merge(M.MediaFile(id="mhcov00000000000000000001", owner_id="usr_riya", mime="image/jpeg", size=10, kind="image", public=True, scope="audience", scan_status="clean")); db.merge(M.KV(ns=MH.NS, key="usr_riya:mhvid000000000000000001", value={"candidates": [{"at": 1.0, "url": "/media/mhcov00000000000000000001.jpg", "score": 0.9}]})); db.commit()
    v = client.post("/media/mhvid000000000000000001/thumbnails", headers=riya).json()["view"]; assert "vsig=" in v["/media/mhcov00000000000000000001.jpg"]      # a cover for some people: the author's own link, to choose it again


def test_one_running_request_per_person_and_erased_with_them(client, riya, monkeypatch):
    from app import erase_extra as E
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "mediaHelpers", True)
    with SessionLocal() as db:
        db.merge(M.MediaFile(id="mhvid000000000000000002", owner_id="usr_riya", mime="video/mp4", size=10, kind="video", public=True, duration_sec=5, scan_status="clean"))
        db.merge(M.KV(ns=MH.BUSY, key="usr_riya", value={"at": M.now_ms()})); db.commit()
    assert client.post("/media/mhvid000000000000000002/thumbnails", headers=riya).status_code == 429
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == MH.BUSY).delete(); db.commit()
    assert "thumbs" in E.BY_PERSON and "thumbs_busy" in E.BY_PERSON and E.has_part("usr_riya:mhvid000000000000000002", {"usr_riya"})


def test_cover_after_publish_only_from_this_videos_candidates(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db:
        db.merge(M.Post(id="p-mhcover", author_id="usr_riya", kind="motion", text="", media_kind="video", media_url="/media/mhvid000000000000000003.mp4"))
        db.merge(M.KV(ns=MH.NS, key="usr_riya:mhvid000000000000000003", value={"candidates": [{"at": 1.0, "url": "/media/c1.jpg", "score": 0.9}]})); db.commit()
    assert client.patch("/posts/p-mhcover", headers=riya, json={"coverUrl": "/media/c1.jpg"}).status_code == 404     # OFF
    monkeypatch.setitem(BASE["features"], "mediaHelpers", True)
    assert client.patch("/posts/p-mhcover", headers=riya, json={"coverUrl": "/media/other.jpg"}).status_code == 400
    from tests.conftest import login
    assert client.patch("/posts/p-mhcover", headers=login(client, "u2@demo.vibeloop.app"), json={"coverUrl": "/media/c1.jpg"}).status_code == 404   # not their post
    assert client.patch("/posts/p-mhcover", headers=riya, json={"coverUrl": "/media/c1.jpg"}).status_code == 200
    with SessionLocal() as db:
        p = db.get(M.Post, "p-mhcover"); assert p.media[0]["poster"] == "/media/c1.jpg" and p.edit["poster"] == "/media/c1.jpg"
        db.delete(p); db.query(M.KV).filter(M.KV.ns == MH.NS).delete(); db.commit()
