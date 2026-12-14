# Moments (vlq #335): admin names, show time 1–60 s within the admin cap, replays once/one/many, Moods that end sooner.
from tests.test_v6 import u, upload_png

def test_moments_config_show_time_and_replays(client, riya, admin):
    c = client.get("/moments/config").json(); assert c["labelHush"] == "Zaps" and c["labelGlow"] == "Sparks" and c["maxShowSec"] == 60 and c["manyMax"] == 5
    assert client.put("/admin/moments", headers=riya, json={}).status_code in (401, 403, 422)
    r = client.put("/admin/moments", headers=admin, json={"labelHush": "Moments", "labelGlow": "Sparks", "maxShowSec": 15, "defaultShowSec": 5, "replays": ["once", "one"], "manyMax": 3})
    assert r.status_code == 200, r.text
    a1 = u(client, "u1")
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "snap", "attachment": {"url": upload_png(client, riya)}, "showSec": 30}).status_code == 400   # over the cap
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "snap", "attachment": {"url": upload_png(client, riya)}, "replay": "many"}).status_code == 400  # turned off
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "snap", "attachment": {"url": upload_png(client, riya)}, "showSec": 8, "replay": "one"}).json()
    o = client.post(f"/messages/{m['id']}/open", headers=a1).json(); assert o["showSec"] == 8 and o["replaysLeft"] == 1
    assert not next(x for x in client.get("/conv/cv_u1/messages", headers=a1).json() if x["id"] == m["id"])["opened"]   # one replay left
    assert client.post(f"/messages/{m['id']}/open", headers=a1).json()["replaysLeft"] == 0
    assert client.post(f"/messages/{m['id']}/open", headers=a1).status_code == 409
    d = client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "snap", "attachment": {"url": upload_png(client, riya)}}).json()
    od = client.post(f"/messages/{d['id']}/open", headers=a1).json(); assert od["showSec"] == 5 and od["replaysLeft"] == 0   # default: once
    client.put("/admin/moments", headers=admin, json={"labelHush": "Moments", "labelGlow": "Sparks", "maxShowSec": 60, "defaultShowSec": 10, "replays": ["once", "one", "many"], "manyMax": 3})

def test_mood_can_end_sooner(client, riya):
    assert client.post("/status", headers=riya, json={"kind": "text", "text": "x", "hours": 500}).status_code == 422
    s = client.post("/status", headers=riya, json={"kind": "text", "text": "quick one", "hours": 2}).json()
    assert 1.9 * 3600_000 < s["expiresAt"] - s["at"] <= 2 * 3600_000

def _upload(client, h, data, size):
    """The app's own wire steps (lib/uploads.ts): announce `size`, send that many bytes, complete."""
    up = client.post("/uploads", headers=h, json={"filename": "snap-1.jpg", "size": size, "mime": "image/jpeg"}); assert up.status_code == 200, up.text
    sid = up.json()["uploadId"]
    r = client.put(f"/uploads/{sid}/chunk?offset=0", headers={**h, "content-type": "application/octet-stream"}, content=data[:size])
    if r.status_code != 200: return r
    return client.post(f"/uploads/{sid}/complete", headers=h)

def test_snap_upload_reaches_the_other_person(client, riya, admin):
    jpg = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + bytes(range(256)) * 40 + b"\xff\xd9"
    assert _upload(client, riya, jpg, 1).status_code == 415            # what `size: 1` in the camera did: one byte, refused
    done = _upload(client, riya, jpg, len(jpg)); assert done.status_code == 200, done.text
    a1, a2 = u(client, "u1"), u(client, "u2")
    # an admin maximum below the app's old 10 s default: a Zap with no picked time must still go through
    before = client.get("/admin/moments", headers=admin).json()
    assert client.put("/admin/moments", headers=admin, json={**before, "maxShowSec": 6, "defaultShowSec": 4}).status_code == 200
    try:
        body = {"kind": "snap", "attachment": {"url": done.json()["url"]}}
        assert client.post("/conv/cv_u1/messages", headers=riya, json={**body, "showSec": 10}).status_code == 400
        sent = client.post("/conv/cv_u1/messages", headers=riya, json=body); assert sent.status_code == 200, sent.text
        mid = sent.json()["id"]
        assert any(x["id"] == mid for x in client.get("/conv/cv_u1/messages", headers=a1).json())
        assert client.post(f"/messages/{mid}/open", headers=a2).status_code in (403, 404)
        o = client.post(f"/messages/{mid}/open", headers=a1); assert o.status_code == 200 and o.json()["showSec"] == 4
        got = client.get(o.json()["mediaUrl"]); assert got.status_code == 200 and got.content == jpg   # the whole photo, byte for byte
        assert client.get(done.json()["url"]).status_code in (401, 403, 404)   # the plain link alone does not open it
    finally: client.put("/admin/moments", headers=admin, json=before)

def test_zap_look_is_given_only_by_opening(client, riya, monkeypatch):
    """R150: off refuses it; on, the words are not in the chat list or the messages before the Zap is opened."""
    from app import config; monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)   # the switch answer isn't kept between the two sends
    from app.config_resolver import BASE
    a1 = u(client, "u1"); look = {"lens": "warm", "layers": [{"kind": "text", "value": "Window seat", "x": 0.5, "y": 0.8}]}
    send = lambda k=look: client.post("/conv/cv_u1/messages", headers=riya, json={"kind": "snap", "attachment": {"url": upload_png(client, riya)}, "look": k})
    assert BASE["features"]["snapLooks"] is False and send().status_code == 403
    monkeypatch.setitem(BASE["features"], "snapLooks", True); from app.cache import cache; cache.clear()   # the send above kept the OFF answer for a few seconds
    # drawings need lookRecipes: since the admin-switch audit (d9cfa9cfb, 5 Dec) snapLooks depends on lookRecipes, so with lookRecipes
    # off the whole Zap look is refused as switched off (403) before its layers are looked at; nothing is drawn either way
    assert send({"lens": "warm", "layers": [{"kind": "art", "value": "cat", "x": 0, "y": 0}]}).status_code == 403
    monkeypatch.setitem(BASE["features"], "lookRecipes", True); cache.clear()       # its parent on: Zap looks are really on now
    r = send(); assert r.status_code == 200, r.text
    assert "Window seat" not in client.get("/conv/cv_u1/messages", headers=a1).text and "Window seat" not in r.text
    o = client.post(f"/messages/{r.json()['id']}/open", headers=a1).json()
    assert o["look"]["lens"] == "warm" and o["look"]["layers"][0]["value"] == "Window seat" and "Window seat" not in str(o["message"])
