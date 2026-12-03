"""vlq #372 Blink rich replies: photo/video/file, voice, templates through the chat send path (features.blinkRichReplies)."""
from tests.test_v6 import u, upload_png
from tests.test_v4 import upload
from tests.test_v5 import set_features
from app.db import SessionLocal
from app import models as M

def _blink(client, riya): return client.post("/sparks", headers=riya, json={"text": "blink for replies"}).json()

def test_rich_reply_kinds(client, riya, admin, monkeypatch):
    import app.config_resolver as _CR; [monkeypatch.setitem(_CR.BASE["features"], _k, False) for _k in ("blinkRichReplies",)]   # R112 put these ON in BASE; this test checks the switch when OFF
    a1 = u(client, "u1"); s = _blink(client, riya); url = f"/sparks/{s['id']}/reply"
    img = upload_png(client, a1)
    assert client.post(url, headers=a1, json={"kind": "file", "attachment": {"url": img}}).status_code == 403   # switch OFF by default
    set_features(client, admin, blinkRichReplies=True)
    r = client.post(url, headers=a1, json={"kind": "file", "text": "nice", "attachment": {"url": upload_png(client, a1)}})
    assert r.status_code == 200, r.text; m = r.json()["message"]; assert m["kind"] == "file" and m["ref"]["type"] == "spark" and m["attachment"]["kind"] == "image"
    t = client.post(url, headers=a1, json={"kind": "text", "template": "love_this", "text": "x"}).json()["message"]
    assert t["text"].startswith("Love this!") and t["ref"]["id"] == s["id"]
    assert client.post(url, headers=a1, json={"kind": "text", "template": "nope"}).status_code == 400
    from tests.test_hush_media import MP4
    v = upload(client, a1, "clip.mp4", MP4, durationSec=3)
    assert client.post(url, headers=a1, json={"kind": "file", "attachment": {"url": v["url"]}}).json()["message"]["attachment"]["kind"] == "video"
    # someone else's upload can't be attached
    other = upload_png(client, u(client, "u2"))
    assert client.post(url, headers=a1, json={"kind": "file", "attachment": {"url": other}}).status_code == 400
    # voice needs audio + duration (same rule as chat)
    assert client.post(url, headers=a1, json={"kind": "voice", "attachment": {"url": upload_png(client, a1)}, "durationSec": 3}).status_code == 400
    set_features(client, admin, blinkRichReplies=False)

def test_own_blink_and_blocked(client, riya, admin):
    set_features(client, admin, blinkRichReplies=True)
    s = _blink(client, riya); url = f"/sparks/{s['id']}/reply"
    assert client.post(url, headers=riya, json={"kind": "text", "template": "same"}).status_code == 400   # own Blink
    a3 = u(client, "u3")
    client.post("/edges/block/u3", headers=riya)
    assert client.post(url, headers=a3, json={"kind": "text", "template": "same"}).status_code in (403, 404)
    client.post("/edges/block/u3", headers=riya)   # toggle back
    set_features(client, admin, blinkRichReplies=False)
