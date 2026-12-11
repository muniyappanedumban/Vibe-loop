"""AI-area gaps L1272 (voice intro on a profile) and L1166 (voice note on a photo post): OFF by default, one's own scanned audio only,
heard only by who may see the profile or the post, and taken off always."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login


def _me(client, h): return client.get("/me", headers=h).json()["id"]


def _audio(owner, mid, sec=10, status="clean", kind="audio"):
    with SessionLocal() as db:
        db.merge(M.MediaFile(id=mid, owner_id=owner, kind=kind, mime="audio/mp4", size=1000, scan_status=status, duration_sec=sec)); db.commit()
    return f"/media/{mid}.m4a"


def test_voice_intro(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    me, u1 = _me(client, riya), login(client, "u1@demo.vibeloop.app")
    url = _audio(me, "vbintro1")
    assert client.put("/me/voice-intro", headers=riya, json={"mediaUrl": url}).status_code == 404          # OFF
    monkeypatch.setitem(BASE["features"], "voiceIntro", True)
    assert client.put("/me/voice-intro", headers=riya, json={"mediaUrl": _audio(me, "vbintro2", sec=45)}).status_code == 400   # too long
    assert client.put("/me/voice-intro", headers=riya, json={"mediaUrl": _audio(me, "vbintro3", status="pending")}).status_code == 409
    assert client.put("/me/voice-intro", headers=u1, json={"mediaUrl": url}).status_code == 400            # not one's own clip
    assert client.put("/me/voice-intro", headers=riya, json={"mediaUrl": url}).json() == {"url": url, "sec": 10}
    assert client.get(f"/users/{me}/voice-intro", headers=u1).json()["url"].split("?")[0] == url
    from app.media_scope import may_view
    def file_ok():
        with SessionLocal() as db: return may_view(db, db.get(M.MediaFile, "vbintro1"), _me(client, u1))
    assert file_ok()                                                                                         # the file opens to a listener too (vibeloop2 MED 1)
    with SessionLocal() as db: db.merge(M.Edge(user_id=me, kind="block", target=_me(client, u1))); db.commit()
    assert client.get(f"/users/{me}/voice-intro", headers=u1).status_code == 404                           # a block: not heard
    assert not file_ok()                                                                                     # nor the file
    with SessionLocal() as db: db.query(M.Edge).filter_by(user_id=me, kind="block").delete(); db.commit()
    monkeypatch.setitem(BASE["features"], "voiceIntro", False)
    assert client.delete("/me/voice-intro", headers=riya).json() == {"ok": True}                           # taking it off always works
    assert not file_ok()                                                                                     # its file closes with it
    monkeypatch.setitem(BASE["features"], "voiceIntro", True)
    assert client.get(f"/users/{me}/voice-intro", headers=u1).status_code == 404


def test_voice_note_on_a_photo_post(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    me, u1 = _me(client, riya), login(client, "u1@demo.vibeloop.app")
    with SessionLocal() as db:
        db.merge(M.Post(id="vb_photo", author_id=me, kind="post", text="sunset", media_url="/media/x.jpg", media_kind="image", audience="public"))
        db.merge(M.Post(id="vb_text", author_id=me, kind="post", text="words only", audience="public")); db.commit()
    url = _audio(me, "vbcap1", sec=50)
    assert client.put("/posts/vb_photo/voice-caption", headers=riya, json={"mediaUrl": url}).status_code == 404     # OFF
    monkeypatch.setitem(BASE["features"], "voiceCaption", True)
    assert client.put("/posts/vb_text/voice-caption", headers=riya, json={"mediaUrl": url}).status_code == 400      # photos only
    assert client.put("/posts/vb_photo/voice-caption", headers=u1, json={"mediaUrl": url}).status_code == 404       # not their post
    assert client.put("/posts/vb_photo/voice-caption", headers=riya, json={"mediaUrl": url}).status_code == 200
    assert client.get("/posts/vb_photo/voice-caption", headers=u1).json()["url"].split("?")[0] == url
    assert "?" in client.get("/posts/vb_photo/voice-caption", headers=u1).json()["url"]                            # a signed, expiring link
    them = _me(client, u1); url1 = _audio(them, "vbcap2", sec=20)                                                   # L1258 Voice Collab
    with SessionLocal() as db: db.merge(M.KV(ns="collab", key="vb_photo", value={"partner": them, "status": "pending", "by": me})); db.commit()
    assert client.put("/posts/vb_photo/voice-caption", headers=u1, json={"mediaUrl": url1}).status_code == 404      # asked, not accepted yet
    with SessionLocal() as db: db.get(M.KV, ("collab", "vb_photo")).value = {"partner": them, "status": "accepted", "by": me}; db.commit()
    assert client.put("/posts/vb_photo/voice-caption", headers=u1, json={"mediaUrl": url}).status_code == 400       # still only one's own clip
    assert client.put("/posts/vb_photo/voice-caption", headers=u1, json={"mediaUrl": url1}).status_code == 409      # the author's own voice stays
    assert client.get("/posts/vb_photo/voice-caption", headers=riya).json()["url"].split("?")[0] == url
    client.delete("/posts/vb_photo/voice-caption", headers=riya)
    assert client.put("/posts/vb_photo/voice-caption", headers=u1, json={"mediaUrl": url1}).status_code == 200      # the collaborator narrates
    assert client.get("/posts/vb_photo/voice-caption", headers=riya).json()["url"].split("?")[0] == url1
    assert client.delete("/posts/vb_photo/voice-caption", headers=riya).json() == {"ok": True}                      # the author can take it off
    assert client.get("/posts/vb_photo/voice-caption", headers=riya).status_code == 404
    assert client.put("/posts/vb_photo/voice-caption", headers=riya, json={"mediaUrl": url}).status_code == 200
    with SessionLocal() as db: db.get(M.Post, "vb_photo").hidden = True; db.commit()
    assert client.get("/posts/vb_photo/voice-caption", headers=u1).status_code == 404                              # as the post itself


def test_both_go_with_the_person():
    from app.erase_extra import BY_OWNER
    assert BY_OWNER["voice_intro"] == "owner" and BY_OWNER["voice_caption"] == "by"


def test_voice_caption_length_is_the_admin_limit(client, riya, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "voiceCaption", True); cache.clear()
    me = _me(client, riya)
    with SessionLocal() as db:
        db.merge(M.Post(id="vb_photo2", author_id=me, kind="post", text="sea", media_url="/media/y.jpg", media_kind="image", audience="public")); db.commit()
    url = _audio(me, "vbcap3", sec=50)
    monkeypatch.setitem(BASE["limits"], "voiceCaptionMaxSec", 30); cache.clear()
    assert client.put("/posts/vb_photo2/voice-caption", headers=riya, json={"mediaUrl": url}).status_code == 400
    monkeypatch.setitem(BASE["limits"], "voiceCaptionMaxSec", 60); cache.clear()
    assert client.put("/posts/vb_photo2/voice-caption", headers=riya, json={"mediaUrl": url}).status_code == 200
    cache.clear()
