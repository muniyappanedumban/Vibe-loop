"""V7: edit own posts — caption, place, audience, media replace/reorder/delete, per-item edits."""
from tests.test_v4 import upload
from tests.test_signature import u
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_edit_post_media(client, riya):
    a, b, c = (upload(client, riya, f"p{i}.png", PNG)["url"] for i in range(3))
    p = client.post("/posts", headers=riya, json={"kind": "photo", "text": "three", "media": [{"url": a}, {"url": b}]}).json()
    assert p["kind"] == "carousel"
    client.put(f"/posts/{p['id']}/canvas", headers=riya, json={"photos": [{"rotate": 90}, {"flip": True}]})
    # reorder + replace: b stays (keeps its edit), a is dropped, c is new
    r = client.patch(f"/posts/{p['id']}", headers=riya, json={"text": "edited", "place": "Kochi", "media": [{"url": b}, {"url": c}]}).json()
    assert r["text"] == "edited" and r["place"] == "Kochi" and [m["url"] for m in r["media"]] == [b, c]
    ph = r["canvas"]["photos"]; assert len(ph) == 2 and ph[0]["flip"] is True and ph[0]["rotate"] == 0 and ph[1] is None
    # delete down to one → plain photo; new edits in the same call
    r = client.patch(f"/posts/{p['id']}", headers=riya, json={"media": [{"url": c}], "photos": [{"rotate": 180}]}).json()
    assert r["kind"] == "photo" and r["mediaUrl"] == c and r["canvas"]["photos"][0]["rotate"] == 180
    # rules
    assert client.patch(f"/posts/{p['id']}", headers=u(client, "u1"), json={"text": "x"}).status_code == 404
    other = upload(client, u(client, "u1"), "x.png", PNG)["url"]
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"media": [{"url": other}]}).status_code == 400
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"media": [{"url": c}, {"url": c}]}).status_code == 400
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"media": [{"url": c}], "photos": [None, None]}).status_code == 400
    t = client.post("/posts", headers=riya, json={"kind": "thought", "text": "hm"}).json()
    assert client.patch(f"/posts/{t['id']}", headers=riya, json={"media": [{"url": c}]}).status_code == 400
    assert client.patch(f"/posts/{t['id']}", headers=riya, json={"text": "hmm", "audience": "circle"}).json()["text"] == "hmm"


def test_edit_keeps_the_caption_length_and_long_thoughts(client, riya, monkeypatch):
    from app.config_resolver import BASE
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    t = client.post("/posts", headers=riya, json={"kind": "thought", "text": "short"}).json()
    assert client.patch(f"/posts/{t['id']}", headers=riya, json={"text": "x" * 2201}).status_code == 422      # longThoughts OFF
    monkeypatch.setitem(BASE["limits"], "postTextMax", 100); cache.clear()
    assert client.patch(f"/posts/{t['id']}", headers=riya, json={"text": "x" * 101}).status_code == 422
    assert client.patch(f"/posts/{t['id']}", headers=riya, json={"text": "x" * 100}).status_code == 200
    monkeypatch.setitem(BASE["features"], "longThoughts", True); cache.clear()
    assert client.patch(f"/posts/{t['id']}", headers=riya, json={"text": "x" * 3000}).status_code == 200
    cache.clear()
