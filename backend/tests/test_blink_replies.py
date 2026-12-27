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


def test_reply_module_new_chat_goes_where_asked_and_an_existing_chat_stays(client, riya):
    """Simple mode: a Glow story reply starts a Glow chat; a pair that already has a chat keeps it (one chat per pair)."""
    a = u(client, "u2"); s = _blink(client, riya); url = f"/sparks/{s['id']}/reply"
    had = {tuple(sorted(m["id"] for m in c["members"])): c for c in client.get("/conv", headers=a).json() if not c["group"]}
    first = client.post(url, headers=a, json={"text": "hi", "module": "glow"}); assert first.status_code == 200, first.text
    c1 = first.json()["conv"]
    if c1["id"] not in {c["id"] for c in had.values()}: assert c1["module"] == "glow"
    again = client.post(url, headers=a, json={"text": "again"}).json()["conv"]
    assert again["id"] == c1["id"] and again["module"] == c1["module"]
    assert client.post(url, headers=a, json={"text": "x", "module": "other"}).status_code == 422


def test_quick_emoji_and_sticker_replies(client, riya, admin, monkeypatch):
    """CALLS_15DEC #15: one tap sends one of our drawn stickers as a picture. features.blinkQuickReplies, OFF; refused while OFF."""
    import app.config_resolver as _CR
    assert _CR.BASE["features"]["blinkQuickReplies"] is False
    a1 = u(client, "u1"); s = _blink(client, riya); url = f"/sparks/{s['id']}/reply"
    assert client.post(url, headers=a1, json={"sticker": "chai"}).status_code == 403
    set_features(client, admin, blinkQuickReplies=True)
    assert client.post(url, headers=a1, json={"sticker": "nothere"}).status_code == 400
    assert client.post(url, headers=a1, json={"sticker": "../x"}).status_code == 422
    set_features(client, admin, blinkRichReplies=True)
    m = client.post(url, headers=a1, json={"sticker": "chai"}); assert m.status_code == 200, m.text
    att = m.json()["message"]["attachment"]; assert att["kind"] == "image" and m.json()["message"]["ref"]["type"] == "spark"
    with SessionLocal() as db:
        f = db.get(M.MediaFile, att["url"].split("/")[-1].split(".")[0].split("?")[0]); assert f.owner_id == "u1" and f.public is False
    set_features(client, admin, blinkQuickReplies=False, blinkRichReplies=False)


def test_a_reaction_reaches_the_author_with_its_drawn_emoji(client, riya):
    """The app sends a Story reaction as a normal emoji plus the invisible letters that name our drawn one: the author gets it whole."""
    a1 = u(client, "u1"); s = _blink(client, riya); said = "\U0001F60D" + "".join(chr(0xE0000 + ord(x)) for x in "v7") + "\U000E007F"
    r = client.post(f"/sparks/{s['id']}/reply", headers=a1, json={"text": said}); assert r.status_code == 200, r.text
    got = client.get(f"/conv/{r.json()['conv']['id']}/messages", headers=riya).json(); got = got["items"] if isinstance(got, dict) else got
    assert any(said in (m["text"] or "") and m["ref"]["id"] == s["id"] for m in got if m.get("ref"))
