"""Owner, 30 Nov: words and a collaborator are optional wherever there is a photo, video or sound; video types with their own length, each switched by the admin."""
import os
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_v4 import upload
from tests.test_user_app import put

MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 4 + os.urandom(256)
PNG = b"\x89PNG\r\n\x1a\n" + os.urandom(64)
def video(client, h, seconds, **kw): return upload(client, h, "v.mp4", MP4, durationSec=seconds, **kw)["url"]
def photo(client, h): r = client.post("/media", headers=h, files={"file": ("a.png", PNG, "image/png")}); assert r.status_code == 200, r.text; return r.json()["url"]
def drop(client, h, **b): return client.post("/posts", headers=h, json={"kind": "photo", **b})

def test_a_photo_or_video_needs_no_words(client, riya):
    assert drop(client, riya, mediaUrl=photo(client, riya)).status_code == 200
    assert drop(client, riya, kind="motion", mediaUrl=video(client, riya, 10)).status_code == 200
    assert drop(client, riya, mediaUrl=photo(client, riya), text="   ").json()["text"] == ""
def test_nothing_at_all_is_refused(client, riya):
    r = drop(client, riya, kind="thought", text="  "); assert r.status_code == 400 and "Write something" in r.text
    assert drop(client, riya, kind="thought", text="just words").status_code == 200
def test_a_blink_needs_no_words_with_media(client, riya):
    assert client.post("/sparks", headers=riya, json={"mediaUrl": photo(client, riya)}).status_code == 200
    assert client.post("/sparks", headers=riya, json={"text": ""}).status_code == 400
def test_a_link_post_needs_no_words(client, riya, monkeypatch):
    from app import routes_post_kinds as K
    monkeypatch.setattr(K, "_on", lambda *a: None); monkeypatch.setattr(K, "clean_link", lambda db, url: url)
    assert client.post("/posts/link", headers=riya, json={"url": "https://example.com"}).status_code == 200
    assert client.post("/posts/question", headers=riya, json={"text": ""}).status_code in (400, 422)      # a question is its words
def test_editing_away_the_caption(client, riya):
    p = drop(client, riya, mediaUrl=photo(client, riya), text="hello").json(); assert client.patch(f"/posts/{p['id']}", headers=riya, json={"text": ""}).status_code == 200
    t = drop(client, riya, kind="thought", text="words").json(); assert client.patch(f"/posts/{t['id']}", headers=riya, json={"text": ""}).status_code == 400
def test_a_collaborator_stays_optional(client, riya):
    assert drop(client, riya, mediaUrl=photo(client, riya)).json().get("collab") in (None, "")
def test_a_duet_needs_no_words(client, riya, admin):
    from tests.conftest import login
    from tests.test_v5 import set_features
    set_features(client, admin, duets=True); u1 = login(client, "u1@demo.vibeloop.app")
    p = drop(client, riya, kind="motion", mediaUrl=video(client, riya, 10), audience="public").json()
    r = client.post(f"/posts/{p['id']}/duet", headers=u1, json={"mediaUrl": video(client, u1, 5)}); assert r.status_code == 200 and r.json()["text"] == "" and r.json()["duet"]["of"] == p["id"], r.text

@pytest.mark.parametrize("vt,mx", [("shorts", 60), ("story", 60), ("vlog", 600), ("promotion", 60), ("job", 120), ("other", 60)])
def test_each_type_has_its_own_length(client, riya, admin, vt, mx):
    if vt in ("promotion", "job"):      # off until the owner decides (safe default)
        assert drop(client, riya, kind="motion", mediaUrl=video(client, riya, 5), videoType=vt).status_code == 403
        assert put(client, admin, "base", {"defaults": {"glow": {"videoTypes": ["shorts", "story", "vlog", "promotion", "job", "other"]}}}).status_code == 200
    ok = video(client, riya, mx); assert drop(client, riya, kind="motion", mediaUrl=ok, videoType=vt).status_code == 200
    long = video(client, riya, mx + 5); r = drop(client, riya, kind="motion", mediaUrl=long, videoType=vt); assert r.status_code == 400
    p = drop(client, riya, kind="motion", mediaUrl=video(client, riya, 5), videoType=vt).json(); assert p["canvas"]["videoType"] == vt
def test_the_admin_sets_a_length_and_turns_a_type_off(client, riya, admin):
    assert put(client, admin, "base", {"limits": {"vlogVideoMaxSec": 30}}).status_code == 200
    assert drop(client, riya, kind="motion", mediaUrl=video(client, riya, 40), videoType="vlog").status_code == 400
    assert put(client, admin, "base", {"defaults": {"glow": {"videoTypes": ["shorts"]}}}).status_code == 200
    r = drop(client, riya, kind="motion", mediaUrl=video(client, riya, 5), videoType="vlog"); assert r.status_code == 403 and "turned off" in r.text
    assert drop(client, riya, kind="motion", mediaUrl=video(client, riya, 5), videoType="shorts").status_code == 200
    assert drop(client, riya, kind="motion", mediaUrl=video(client, riya, 5)).status_code == 200      # no type: as before
def test_checked_before_the_upload_too(client, riya, admin):
    r = client.post("/uploads", headers=riya, json={"filename": "v.mp4", "size": len(MP4), "mime": "", "durationSec": 90, "videoType": "shorts"}); assert r.status_code == 400
    assert put(client, admin, "base", {"defaults": {"glow": {"videoTypes": ["vlog"]}}}).status_code == 200
    r = client.post("/uploads", headers=riya, json={"filename": "v.mp4", "size": len(MP4), "mime": "", "durationSec": 5, "videoType": "shorts"}); assert r.status_code == 403
def test_a_type_needs_a_video(client, riya):
    assert drop(client, riya, mediaUrl=photo(client, riya), videoType="shorts").status_code == 400
def test_the_settings_are_in_the_schema(client, admin):
    paths = {s["path"] for s in client.get("/admin/user-app/schema", headers=admin).json()["settings"]}
    assert {"defaults.glow.videoTypes", *(f"limits.{t}VideoMaxSec" for t in ("shorts", "story", "vlog", "promotion", "job", "other"))} <= paths

def test_an_empty_caption_has_a_label_where_one_is_shown(client, riya):
    from app.serial import post_label
    from types import SimpleNamespace as N
    assert post_label(N(text="", media_kind="video", kind="motion")) == "A video Drop" and post_label(N(text="  ", media_kind="image", kind="photo")) == "A photo Drop"
    assert post_label(N(text=None, media_kind=None, kind="audio")) == "A sound Drop" and post_label(N(text="hi there", media_kind=None, kind="thought")) == "hi there"
