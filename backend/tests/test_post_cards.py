"""Post cards (17 Dec 2026; features.postCards, OFF): whose post may stand on a story card, and when the story leaves with it."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

U4 = "u4@demo.vibeloop.app"


@pytest.fixture
def on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def set_(*ks):
        for k in ks: monkeypatch.setitem(BASE["features"], k, True)
        cache.clear()
    return set_


def _post(c, h, **k):
    r = c.post("/posts", headers=h, json={"kind": "thought", "text": "We open at nine", "audience": "public", **k}); assert r.status_code == 200, r.text
    return r.json()["id"]


def _allow(pid, yes=True):
    with SessionLocal() as db: p = db.get(M.Post, pid); p.canvas = {**(p.canvas or {}), "allowReposts": yes}; db.commit()


def _picture(c, h):
    import io
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (54, 96), "#2F6BFF").save(b, "PNG")
    r = c.post("/media", headers=h, files={"file": ("card.png", b.getvalue(), "image/png")}); assert r.status_code == 200, r.text
    return r.json()["url"]


def _tray(c, h): return {s["id"]: s for s in c.get("/bootstrap", headers=h).json()["social"]["sparks"]}


def test_off_by_default(client, riya):
    from app.config_resolver import BASE
    from app.feature_center import META, USER_OFF
    assert BASE["features"]["postCards"] is False and META["postCards"][3] == ["storyMaker"] and "postCards" in USER_OFF
    assert client.get("/sparks/cards/me", headers=riya).status_code == 403
    pid = _post(client, riya)
    assert client.post("/sparks", headers=riya, json={"mediaUrl": _picture(client, riya), "cardOf": pid}).status_code == 403


def test_the_name_handle_and_mark_are_the_accounts_own(client, riya, on):
    on("storyMaker", "postCards")
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); want = (u.name, u.handle, bool(u.badge))
    me = client.get("/sparks/cards/me", headers=riya).json(); assert (me["name"], me["handle"], me["mark"]) == want
    d = client.get(f"/sparks/cards/{_post(client, riya)}", headers=riya).json(); assert (d["name"], d["handle"], d["mark"]) == want and d["mine"] and d["text"] == "We open at nine"


def test_somebody_elses_post_only_when_its_author_allows_it(client, riya, on):
    on("storyMaker", "postCards"); zoya = login(client, U4); pid = _post(client, riya)
    get = lambda: client.get(f"/sparks/cards/{pid}", headers=zoya).status_code  # noqa: E731
    assert get() == 404
    _allow(pid); assert get() == 200
    with SessionLocal() as db: db.get(M.Post, pid).audience = "circle"; db.commit()
    assert get() == 404
    with SessionLocal() as db: db.get(M.Post, pid).audience = "public"; db.merge(M.KV(ns="adult_post", key=pid, value={"cat": "adult"})); db.commit()
    assert get() == 404 and client.get(f"/sparks/cards/{pid}", headers=riya).status_code == 404      # marked for adults: on nobody's card
    with SessionLocal() as db: db.delete(db.get(M.KV, ("adult_post", pid))); db.get(M.Post, pid).hidden = True; db.commit()
    assert get() == 404


def test_a_card_opens_its_post_and_leaves_with_it(client, riya, on):
    on("storyMaker", "postCards"); zoya = login(client, U4); pid = _post(client, riya); _allow(pid)
    assert client.post("/sparks", headers=zoya, json={"text": "x", "cardOf": pid}).status_code == 400      # no picture, no card
    r = client.post("/sparks", headers=zoya, json={"mediaUrl": _picture(client, zoya), "cardOf": pid}); assert r.status_code == 200, r.text
    sid = r.json()["id"]; assert r.json()["card"] == {"of": pid}
    assert _tray(client, zoya)[sid]["card"] == {"of": pid} and "repost" not in _tray(client, zoya)[sid]
    _allow(pid, False); assert sid not in _tray(client, zoya)      # the author stopped it
    _allow(pid); assert sid in _tray(client, zoya)
    with SessionLocal() as db: db.get(M.Post, pid).hidden = True; db.commit()
    assert sid not in _tray(client, zoya) and sid not in _tray(client, riya)


def test_my_own_post_needs_no_permission_but_must_be_public(client, riya, on):
    on("storyMaker", "postCards", "blinkReposts"); pid = _post(client, riya)
    r = client.post("/sparks", headers=riya, json={"mediaUrl": _picture(client, riya), "cardOf": pid}); assert r.status_code == 200, r.text
    sid = r.json()["id"]; zoya = login(client, U4); assert sid in _tray(client, riya)
    assert client.post(f"/sparks/{sid}/repost", headers=zoya, json={}).status_code == 404      # a card over a post is not passed on as a Blink
    with SessionLocal() as db: db.get(M.Post, pid).audience = "circle"; db.commit()
    assert sid not in _tray(client, riya) and client.get(f"/sparks/cards/{pid}", headers=riya).status_code == 404


def test_a_cropped_photo_is_left_out(client, riya, on):
    on("storyMaker", "postCards"); a, b = _picture(client, riya), _picture(client, riya); pid = _post(client, riya)
    with SessionLocal() as db: p = db.get(M.Post, pid); p.media = [{"url": a, "kind": "image"}, {"url": b, "kind": "image", "edit": {"crop": {"x": 0, "y": 0, "w": .5, "h": .5}}}]; db.commit()
    assert client.get(f"/sparks/cards/{pid}", headers=riya).json()["pictures"] == [a]
