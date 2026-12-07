"""R94 AD3: the admin post desk browses and takes down a Glow post through the one takedown (report_desk.take_post)."""
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal


def _post(client, riya, text):
    r = client.post("/posts", headers=riya, json={"kind": "thought", "text": text}); assert r.status_code == 200, r.text
    return r.json()["id"]


def test_off_is_not_there(client, admin):
    assert client.get("/admin/posts/browse", headers=admin).status_code == 404


def test_browse_then_take_down_once(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "adminPostDesk", True); cache.clear()
    pid = _post(client, riya, "desk test post about bicycles")
    items = client.get("/admin/posts/browse", params={"q": "bicycles"}, headers=admin).json()["items"]
    assert any(i["id"] == pid and i["author"]["id"] == "usr_riya" for i in items)
    r = client.post(f"/admin/posts/{pid}/take-down", headers=admin, json={"reason": "spam links in the text"})
    assert r.status_code == 200 and r.json()["hidden"] is True, r.text
    assert client.post(f"/admin/posts/{pid}/take-down", headers=admin, json={"reason": "spam links in the text"}).status_code == 409
    assert all(i["id"] != pid for i in client.get("/admin/posts/browse", params={"q": "bicycles"}, headers=admin).json()["items"])
    with SessionLocal() as db:
        assert db.get(M.Post, pid).hidden is True
        assert db.query(M.Notice).filter(M.Notice.user_id == "usr_riya", M.Notice.title == "Something you shared was taken down").count() >= 1
        assert db.query(M.Audit).filter(M.Audit.action == "speakup.update", M.Audit.detail.like(f"post {pid} action=remove_content%")).count() == 1
    cache.clear()


def test_only_moderators_and_the_words_are_needed(client, riya, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "adminPostDesk", True); cache.clear()
    pid = _post(client, riya, "a post a reader tries to take down")
    assert client.post(f"/admin/posts/{pid}/take-down", headers=riya, json={"reason": "not my call"}).status_code in (401, 403)
    assert client.post(f"/admin/posts/{pid}/take-down", headers=admin, json={"reason": "no"}).status_code == 422      # a reason of at least 5 characters
    cache.clear()
