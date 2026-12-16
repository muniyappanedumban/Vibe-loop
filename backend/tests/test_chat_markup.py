"""L1706: draw on a photo before sending it in a chat (features.chatMarkup, OFF). Only the sender's own photo; a new private copy."""
import os
from PIL import Image
from app import config, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_layer_export_api import media, ME, OTHER

STROKE = {"tool": "line", "color": "#FF0000", "width": 0.05, "opacity": 1, "points": [[0.1, 0.5], [0.9, 0.5]]}


def test_off_by_default(client, riya):
    assert BASE["features"]["chatMarkup"] is False
    url = media("mk_off", ME, Image.new("RGB", (200, 200), "white"))
    assert client.post("/media/markup", json={"url": url, "strokes": [STROKE]}, headers=riya).status_code == 404


def test_drawing_is_burned_into_a_new_private_copy(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatMarkup", True)
    url = media("mk_base", ME, Image.new("RGB", (400, 300), "white"))
    r = client.post("/media/markup", json={"url": url, "strokes": [STROKE]}, headers=riya); assert r.status_code == 200, r.text
    new = r.json()["url"]; assert new != url
    from app.routes_media import MEDIA_DIR
    with Image.open(os.path.join(MEDIA_DIR, new.split("/")[-1])) as im:
        assert im.size == (400, 300)
        px = im.convert("RGB").getpixel((200, 150)); assert px[0] > 200 and px[1] < 80, px   # the red line through the middle
        assert im.convert("RGB").getpixel((200, 20))[1] > 240                                 # the rest stays white
    with SessionLocal() as db:
        f = db.get(M.MediaFile, new.split("/")[-1].split(".")[0]); assert f.owner_id == ME and f.public is False
    other = media("mk_other", OTHER, Image.new("RGB", (100, 100), "white"))      # never another person's picture
    assert client.post("/media/markup", json={"url": other, "strokes": [STROKE]}, headers=riya).status_code == 400
    bad = {**STROKE, "color": "red"}
    assert client.post("/media/markup", json={"url": url, "strokes": [bad]}, headers=riya).status_code == 422


def test_words_and_stickers_need_their_own_switch_and_are_burned_in(client, riya, monkeypatch):
    """CALLS_15DEC #12: text and emoji put on by hand. chatPhotoLayers is OFF by default and the server refuses while it is OFF."""
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatMarkup", True)
    assert BASE["features"]["chatPhotoLayers"] is False
    url = media("mk_layers", ME, Image.new("RGB", (400, 400), "white"))
    word = {"kind": "text", "value": "Hello", "x": 0.5, "y": 0.5, "scale": 3, "color": "#000000"}
    assert client.post("/media/markup", json={"url": url, "layers": [word]}, headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "chatPhotoLayers", True)
    assert client.post("/media/markup", json={"url": url}, headers=riya).status_code == 422                     # nothing to put on
    assert client.post("/media/markup", json={"url": url, "layers": [{**word, "kind": "image"}]}, headers=riya).status_code == 422   # never another file
    odd = {"kind": "emoji", "value": "\U0001FAE8", "x": 0.5, "y": 0.5}      # an emoji the server can't draw: refused, not left out
    assert client.post("/media/markup", json={"url": url, "layers": [word, odd]}, headers=riya).status_code == 422
    heart = {"kind": "emoji", "value": "\u2764", "x": 0.2, "y": 0.2}
    r = client.post("/media/markup", json={"url": url, "layers": [word, heart]}, headers=riya); assert r.status_code == 200, r.text
    from app.routes_media import MEDIA_DIR
    with Image.open(os.path.join(MEDIA_DIR, r.json()["url"].split("/")[-1])) as im:
        g = im.convert("L"); assert min(g.crop((120, 160, 280, 240)).getdata()) < 80        # dark letters near the middle
        assert g.getpixel((10, 10)) > 240


def test_trim_a_video_before_sending(client, riya, monkeypatch):
    """CALLS_15DEC #13: features.chatVideoTrim, OFF; own clean video only; a new private copy, muted on request, with a cover."""
    import shutil, subprocess, pytest
    if not shutil.which("ffmpeg"): pytest.skip("no ffmpeg here")
    from app.routes_media import MEDIA_DIR
    os.makedirs(MEDIA_DIR, exist_ok=True); path = os.path.join(MEDIA_DIR, "clip_src.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10", "-f", "lavfi", "-i", "sine=frequency=440",
                    "-t", "4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", path], check=True)
    with SessionLocal() as db:
        db.merge(M.MediaFile(id="clip_src", owner_id=ME, mime="video/mp4", size=1, kind="video", duration_sec=4, scan_status="clean"))
        db.merge(M.MediaFile(id="clip_other", owner_id=OTHER, mime="video/mp4", size=1, kind="video", duration_sec=4, scan_status="clean")); db.commit()
    body = {"url": "/media/clip_src.mp4", "start": 1, "end": 3, "mute": True, "coverAt": 2}
    assert BASE["features"]["chatVideoTrim"] is False
    assert client.post("/media/chat-clip", json=body, headers=riya).status_code == 404
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatVideoTrim", True)
    assert client.post("/media/chat-clip", json={**body, "url": "/media/clip_other.mp4"}, headers=riya).status_code == 400
    assert client.post("/media/chat-clip", json={**body, "end": 1.5}, headers=riya).status_code == 422
    r = client.post("/media/chat-clip", json=body, headers=riya); assert r.status_code == 200, r.text
    j = r.json(); out = os.path.join(MEDIA_DIR, j["url"].split("/")[-1])
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", out], capture_output=True, text=True).stdout
    import json as _j; d = _j.loads(probe)
    assert 1.5 < float(d["format"]["duration"]) < 2.6 and {s["codec_type"] for s in d["streams"]} == {"video"}    # two seconds, no sound
    with SessionLocal() as db:
        for u in (j["url"], j["cover"]):
            f = db.get(M.MediaFile, u.split("/")[-1].split(".")[0]); assert f.owner_id == ME and f.public is False
    assert os.path.exists(path)                                                    # the original stays


def test_words_on_a_video_and_its_cover_in_the_chat(client, monkeypatch):
    """CALLS_15DEC #13b: words over the trimmed clip (needs chatPhotoLayers too), and the cover shown on the chat message (chatVideoTrim)."""
    import shutil, subprocess, pytest
    if not shutil.which("ffmpeg"): pytest.skip("no ffmpeg here")
    from tests.test_live import person
    from tests.test_chat_export import friends, dm
    from app.routes_media import MEDIA_DIR
    a = person("usr_vt_a"); person("usr_vt_b"); friends("usr_vt_a", "usr_vt_b")
    os.makedirs(MEDIA_DIR, exist_ok=True); path = os.path.join(MEDIA_DIR, "vt_src.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=white:size=200x200:rate=10", "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p", path], check=True)
    with SessionLocal() as db: db.merge(M.MediaFile(id="vt_src", owner_id="usr_vt_a", mime="video/mp4", size=1, kind="video", duration_sec=3, scan_status="clean")); db.commit()
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatVideoTrim", True)
    word = {"kind": "text", "value": "Hello", "x": 0.5, "y": 0.5, "scale": 3, "color": "#000000"}
    body = {"url": "/media/vt_src.mp4", "start": 0, "end": 2, "coverAt": 1, "layers": [word]}
    assert client.post("/media/chat-clip", json=body, headers=a).status_code == 404            # words need chatPhotoLayers too
    monkeypatch.setitem(BASE["features"], "chatPhotoLayers", True); monkeypatch.setitem(BASE["features"], "chatMarkup", True)   # words sit under drawing
    r = client.post("/media/chat-clip", json=body, headers=a); assert r.status_code == 200, r.text
    with Image.open(os.path.join(MEDIA_DIR, r.json()["cover"].split("/")[-1])) as im:     # the cover is a frame of the clip with the words
        g = im.convert("L"); assert min(g.crop((144, 252, 576, 468)).getdata()) < 80 and g.getpixel((5, 5)) > 230
    vid, cover = r.json()["url"], r.json()["cover"]
    with SessionLocal() as db:
        db.get(M.MediaFile, vid.split("/")[-1].split(".")[0]).scan_status = "clean"; db.get(M.MediaFile, cover.split("/")[-1].split(".")[0]).scan_status = "clean"; db.commit()
    monkeypatch.setitem(BASE["features"], "chatMedia", True); monkeypatch.setitem(BASE["features"], "chatVideos", True)
    cid = dm(client, a, "usr_vt_b").json()["id"]
    m = client.post(f"/conv/{cid}/messages", headers=a, json={"kind": "file", "attachment": {"url": vid, "poster": cover}})
    assert m.status_code == 200, m.text and m.json()
    att = [x for x in client.get(f"/conv/{cid}/messages", headers=a).json() if x["kind"] == "file"][-1]["attachment"]
    assert vid.split("/")[-1].split(".")[0] in att["url"] and cover.split("/")[-1].split(".")[0] in att["poster"] and "sig=" in att["poster"], att
    monkeypatch.setitem(BASE["features"], "chatVideoTrim", False)
    assert client.post(f"/conv/{cid}/messages", headers=a, json={"kind": "file", "attachment": {"url": vid, "poster": cover}}).status_code == 403
