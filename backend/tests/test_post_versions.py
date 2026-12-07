"""R187 section 19 (bg vibeloop4): replacing a posted Drop's media keeps the post and keeps the old media as a version."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from tests.test_v4 import upload
from tests.test_signature import u
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _upload(client, h, name="a.png"): return upload(client, h, name, PNG)["url"]


def _post(client, h, urls):
    return client.post("/posts", headers=h, json={"kind": "photo", "text": "first", "media": [{"url": x} for x in urls]}).json()["id"]


def test_off_by_default_nothing_kept(client, riya):
    assert BASE["features"]["postVersions"] is False
    a, b = _upload(client, riya), _upload(client, riya, "b.png"); pid = _post(client, riya, [a])
    assert client.patch(f"/posts/{pid}", headers=riya, json={"media": [{"url": b}]}).status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, ("postver", pid)) is None
    assert client.get(f"/posts/{pid}/versions", headers=riya).status_code == 404


def test_a_media_change_keeps_the_post_and_makes_a_version(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "postVersions", True)
    a, b = _upload(client, riya), _upload(client, riya, "b.png"); pid = _post(client, riya, [a])
    other = u(client, "u1")
    r = client.patch(f"/posts/{pid}", headers=riya, json={"media": [{"url": b}]}).json()
    assert r["id"] == pid and (r.get("canvas") or {}).get("mediaVersion", {}).get("n") == 2
    v = client.get(f"/posts/{pid}/versions", headers=riya).json()
    assert v["current"]["n"] == 2 and [i["n"] for i in v["items"]] == [1] and v["items"][0]["media"][0]["url"] == a
    with SessionLocal() as db: assert db.get(M.Post, pid).media_url == b
    assert client.get(f"/posts/{pid}/versions", headers=other).status_code == 404        # the author only
    with SessionLocal() as db: db.get(M.Post, pid).hidden = True; db.commit()
    assert client.get(f"/posts/{pid}/versions", headers=riya).status_code == 404        # taken down: no earlier media either


def test_words_or_the_same_media_make_no_version(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "postVersions", True)
    a = _upload(client, riya); pid = _post(client, riya, [a])
    client.patch(f"/posts/{pid}", headers=riya, json={"text": "changed words"})
    client.patch(f"/posts/{pid}", headers=riya, json={"media": [{"url": a, "alt": "a sunset"}]})
    assert client.get(f"/posts/{pid}/versions", headers=riya).json()["items"] == []
