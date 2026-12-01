"""R44 items 6–7: admin per-mode switches for Glow likes, comments and shares. They gate existing behaviour, so ON by default; off = 403
and post JSON says so. Hush chats are not touched."""
import pytest
from app import config
from app.config_resolver import BASE
from tests.conftest import login

pytestmark = pytest.mark.usefixtures("dated")   # commenting and reacting are for known ages (first release)


@pytest.fixture(autouse=True)
def fresh(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def a_post(client, h): return client.post("/posts", headers=h, json={"kind": "thought", "text": "hello"}).json()


def test_on_by_default_because_they_gate_what_exists():
    import app.interactions  # noqa: F401
    assert all(BASE["features"][k] is True for k in ("glowLikes", "glowComments", "glowShares"))


def test_likes_off(client, riya, monkeypatch):
    p = a_post(client, riya); other = login(client, "u2@demo.vibeloop.app")
    r = client.post(f"/posts/{p['id']}/comments", headers=other, json={"text": "nice"}).json()
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db: c = {"id": db.scalar(__import__("sqlalchemy").select(M.Comment.id).where(M.Comment.post_id == p["id"]))}
    monkeypatch.setitem(BASE["features"], "glowLikes", False)
    r = client.post(f"/posts/{p['id']}/react", headers=other, json={"key": "heart"})
    assert r.status_code == 403 and "Likes are turned off" in r.text
    assert client.post(f"/comments/{c['id']}/like", headers=riya).status_code == 403
    j = client.get(f"/posts/{p['id']}", headers=other).json(); assert j["likesOff"] is True and j["commentsOff"] is False


def test_comments_off(client, riya, monkeypatch):
    p = a_post(client, riya); other = login(client, "u2@demo.vibeloop.app")
    monkeypatch.setitem(BASE["features"], "glowComments", False)
    r = client.post(f"/posts/{p['id']}/comments", headers=other, json={"text": "hi"})
    assert r.status_code == 403 and "Comments are turned off" in r.text
    monkeypatch.setitem(BASE["features"], "glowComments", True)
    assert client.post(f"/posts/{p['id']}/comments", headers=other, json={"text": "hi"}).status_code == 200


def test_shares_off(client, riya, monkeypatch):
    p = a_post(client, riya)
    monkeypatch.setitem(BASE["features"], "glowShares", False)
    assert client.post(f"/posts/{p['id']}/share", headers=riya, json={"to": "external"}).status_code == 403


def test_hush_chat_is_not_touched(client, riya, monkeypatch):
    for k in ("glowLikes", "glowComments", "glowShares"): monkeypatch.setitem(BASE["features"], k, False)
    c = client.post("/conv", headers=riya, json={"members": ["u2"]})
    assert c.status_code == 200
    assert client.post(f"/conv/{c.json()['id']}/messages", headers=riya, json={"text": "still here"}).status_code == 200


def test_per_drop_off_is_the_authors_and_needs_the_switch(client, riya, monkeypatch):
    p = a_post(client, riya); other = login(client, "u2@demo.vibeloop.app")
    assert BASE["features"]["postInteractionControls"] is False
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"likesOff": True}).status_code == 403
    monkeypatch.setitem(BASE["features"], "postInteractionControls", True)
    assert client.patch(f"/posts/{p['id']}", headers=other, json={"likesOff": True}).status_code == 404       # not theirs
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"likesOff": True, "commentsOff": True}).status_code == 200
    assert client.post(f"/posts/{p['id']}/react", headers=other, json={"key": "heart"}).status_code == 403
    r = client.post(f"/posts/{p['id']}/comments", headers=other, json={"text": "hi"}); assert r.status_code == 403 and "Comments are turned off" in r.text
    monkeypatch.setitem(BASE["features"], "postInteractionControls", False)       # a Drop's own off stays in force
    assert client.post(f"/posts/{p['id']}/react", headers=other, json={"key": "heart"}).status_code == 403


def test_my_defaults_apply_to_new_drops_while_on(client, riya, monkeypatch):
    assert client.put("/me/post-defaults", headers=riya, json={"commentsOff": True}).status_code == 403
    monkeypatch.setitem(BASE["features"], "postInteractionControls", True)
    assert client.put("/me/post-defaults", headers=riya, json={"commentsOff": True}).status_code == 200
    assert client.get("/me/post-defaults", headers=riya).json() == {"likesOff": False, "commentsOff": True, "available": True}
    p = a_post(client, riya); assert p["commentsOff"] is True and p["likesOff"] is False
