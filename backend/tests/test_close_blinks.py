"""A Blink for close friends: its file opens for them and the author only."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_hardening import PNG


def _setup(client, riya, close=True):
    url = client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).json()["url"]
    r = client.post("/sparks", headers=riya, json={"text": "close one", "mediaUrl": url, "close": close}); assert r.status_code == 200, r.text
    with SessionLocal() as db:
        for uid, cl in (("u4", True), ("u5", False)):
            f = db.get(M.Friend, ("usr_riya", uid)) or M.Friend(user_id="usr_riya", friend_id=uid); f.close = cl; db.merge(f)
        db.commit()
    return url, r.json()


def _seen(client, h, sid): return next((s for s in client.get("/bootstrap", headers=h).json()["social"]["sparks"] if s["id"] == sid), None)


def test_the_bare_address_opens_for_nobody_but_the_author(client, riya):
    url, _ = _setup(client, riya)
    assert client.get(url).status_code == 404 and client.get(url, headers=riya).status_code == 200
    for u in ("u4", "u5"): assert client.get(url, headers=login(client, f"{u}@demo.vibeloop.app")).status_code == 404


def test_a_close_friend_gets_a_link_that_opens(client, riya):
    _, s = _setup(client, riya); x = _seen(client, login(client, "u4@demo.vibeloop.app"), s["id"])
    assert x and "sig=" in x["mediaUrl"] and client.get(x["mediaUrl"]).status_code == 200


def test_others_do_not_see_it(client, riya):
    _, s = _setup(client, riya); assert _seen(client, login(client, "u5@demo.vibeloop.app"), s["id"]) is None


def test_the_author_gets_links_everywhere(client, riya):
    _, s = _setup(client, riya); assert client.get(s["mediaUrl"]).status_code == 200
    assert client.get(_seen(client, riya, s["id"])["mediaUrl"]).status_code == 200
    again = client.post("/sparks", headers=riya, json={"id": s["id"], "text": "close one"}).json(); assert client.get(again["mediaUrl"]).status_code == 200


def test_chain_and_highlights_give_links_too(client, riya):
    _, s = _setup(client, riya); r = client.get(f"/chains/{s['id']}", headers=riya); assert r.status_code == 200 and r.json()["frames"]
    assert all(client.get(f["mediaUrl"]).status_code == 200 for f in r.json()["frames"] if f.get("mediaUrl"))
    h = client.post("/me/highlights", headers=riya, json={"title": "H", "sparkIds": [s["id"]], "hue": 10})
    assert h.status_code == 200 and "sig=" in h.text


def test_a_public_file_cannot_become_a_close_blink(client, riya):
    url = client.post("/media", headers=riya, files={"file": ("a.png", PNG, "image/png")}).json()["url"]
    client.post("/posts", headers=riya, json={"kind": "photo", "text": "x", "mediaUrl": url})
    assert client.post("/sparks", headers=riya, json={"text": "x", "mediaUrl": url, "close": True}).status_code == 400


def test_an_ordinary_blink_is_as_before(client, riya):
    url, s = _setup(client, riya, close=False); assert s["mediaUrl"] == url and client.get(url).status_code == 200
