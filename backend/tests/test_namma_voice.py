"""L992 Namma Voice (features.nammaVoice, OFF; on audio posts, features.audioPosts): POST /namma-voice/tag, GET /namma-voice. OFF: 403."""
import pytest
from app import models as M, erase_extra as E, export_kv as X
from app.config_resolver import BASE
from app.db import SessionLocal


@pytest.fixture(autouse=True)
def _no_upload_review(client):
    with SessionLocal() as db: db.merge(M.KV(ns="rights", key="settings", value={"uploadReview": False})); db.commit()

@pytest.fixture()
def on(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "nammaVoice", True); cache.clear(); yield; cache.clear()


def _audio(mid, owner="usr_riya", sec=20, mime="audio/mp4", kind="audio"):
    with SessionLocal() as db:
        if not db.get(M.MediaFile, mid): db.add(M.MediaFile(id=mid, owner_id=owner, mime=mime, size=100, kind=kind, duration_sec=sec, scan_status="clean")); db.commit()
    return f"/media/{mid}.m4a"

def _drop(client, h, url, audience="public"):
    r = client.post("/posts", headers=h, json={"kind": "audio", "text": "namma", "mediaUrl": url, "audience": audience}); assert r.status_code == 200, r.text
    return r.json()["id"]


def test_off_by_default_refused(client, riya):
    assert BASE["features"]["nammaVoice"] is False
    pid = _drop(client, riya, _audio("nv_off"))
    assert client.post("/namma-voice/tag", headers=riya, json={"postId": pid, "lang": "ta"}).status_code == 403
    assert client.get("/namma-voice?lang=ta", headers=riya).status_code == 403
    assert client.delete(f"/namma-voice/tag/{pid}", headers=riya).status_code == 403


def test_off_when_audio_posts_off(client, riya, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "audioPosts", False)
    assert client.get("/namma-voice?lang=ta", headers=riya).status_code == 403


def test_tag_and_shelf(client, riya, admin, on):
    pid = _drop(client, riya, _audio("nv_ok"))
    r = client.post("/namma-voice/tag", headers=riya, json={"postId": pid, "lang": "ta"}); assert r.status_code == 200, r.text
    assert pid in [p["id"] for p in client.get("/namma-voice?lang=ta", headers=admin).json()["items"]]
    assert pid not in [p["id"] for p in client.get("/namma-voice?lang=hi", headers=admin).json()["items"]]
    out, _ = X.export(SessionLocal(), "usr_riya"); assert any(x["id"] == pid for x in out.get("nammaVoice", []))
    assert "nammaVoice" in E.BY_POST
    assert client.delete(f"/namma-voice/tag/{pid}", headers=riya).status_code == 200
    assert pid not in [p["id"] for p in client.get("/namma-voice?lang=ta", headers=admin).json()["items"]]


def test_refusals(client, riya, admin, on):
    pid = _drop(client, riya, _audio("nv_r1"))
    assert client.post("/namma-voice/tag", headers=riya, json={"postId": pid, "lang": "xx"}).status_code == 400          # bad language
    assert client.get("/namma-voice?lang=xx", headers=riya).status_code == 400
    assert client.post("/namma-voice/tag", headers=admin, json={"postId": pid, "lang": "ta"}).status_code == 404         # not mine
    long_ = _drop(client, riya, _audio("nv_long", sec=59))
    BASE_LIM = client.post("/namma-voice/tag", headers=riya, json={"postId": long_, "lang": "ta"}); assert BASE_LIM.status_code == 200
    with SessionLocal() as db: db.get(M.MediaFile, "nv_long").duration_sec = 90; db.commit()
    assert client.post("/namma-voice/tag", headers=riya, json={"postId": long_, "lang": "ta"}).status_code == 400        # longer than 60 s
    quiet = _drop(client, riya, _audio("nv_quiet"), audience="quiet")
    assert client.post("/namma-voice/tag", headers=riya, json={"postId": quiet, "lang": "ta"}).status_code == 400        # not public
    text = client.post("/posts", headers=riya, json={"kind": "thought", "text": "plain"}).json()["id"]
    assert client.post("/namma-voice/tag", headers=riya, json={"postId": text, "lang": "ta"}).status_code == 400         # not an audio Drop


def test_blocked_author_hidden(client, riya, admin, on):
    pid = _drop(client, riya, _audio("nv_blk"))
    client.post("/namma-voice/tag", headers=riya, json={"postId": pid, "lang": "kn"})
    with SessionLocal() as db:
        adm = db.query(M.User).filter(M.User.email == "admin@vibeloop.app").order_by(M.User.id).first()
        db.add(M.Edge(user_id=adm.id, kind="block", target="usr_riya")); db.commit()
    try: assert pid not in [p["id"] for p in client.get("/namma-voice?lang=kn", headers=admin).json()["items"]]
    finally:
        with SessionLocal() as db: db.query(M.Edge).filter_by(user_id=adm.id, kind="block", target="usr_riya").delete(); db.commit()
