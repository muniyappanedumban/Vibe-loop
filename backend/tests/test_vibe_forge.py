"""R167-06 VibeForge: OFF = nothing; the author invites, the person accepts, may_edit() lets only them in; a no can't be asked
again; leaving always works; a person's own off ends what's open and blocks new invitations."""
from app import models as M
from app.config_resolver import BASE
from app.vibe_forge import may_edit


def test_roles_and_may_edit(client, riya, dated, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    from tests.conftest import login
    db = SessionLocal(); p = db.query(M.Post).filter(M.Post.author_id == "usr_riya").first(); pid = p.id; email = db.get(M.User, "u1").email; db.close()
    u1 = login(client, email)
    assert client.post(f"/posts/{pid}/forge/invite", headers=riya, json={"userId": "u1"}).status_code == 404        # OFF
    monkeypatch.setitem(BASE["features"], "vibeForge", True); cache.clear()
    assert client.post(f"/posts/{pid}/forge/invite", headers=riya, json={"userId": "u1"}).json()["status"] == "invited"
    db = SessionLocal(); assert not may_edit(db, db.get(M.Post, pid), db.get(M.User, "u1")); db.close()     # not yet accepted
    assert client.post(f"/posts/{pid}/forge/accept", headers=u1).json()["status"] == "accepted"
    db = SessionLocal(); assert may_edit(db, db.get(M.Post, pid), db.get(M.User, "u1")) and not may_edit(db, db.get(M.Post, pid), db.get(M.User, "u2")); db.close()
    assert client.post(f"/posts/{pid}/forge/invite", headers=u1, json={"userId": "u2"}).status_code == 404         # only the author invites
    assert client.put("/me/forge", headers=u1, json={"off": True}).json()["off"] is True                           # their own off ends it
    db = SessionLocal(); assert not may_edit(db, db.get(M.Post, pid), db.get(M.User, "u1")); db.close()
    assert client.post(f"/posts/{pid}/forge/invite", headers=riya, json={"userId": "u1"}).status_code == 400
    client.put("/me/forge", headers=u1, json={"off": False})
    assert client.post(f"/posts/{pid}/forge/invite", headers=riya, json={"userId": "u1"}).status_code == 200
    monkeypatch.setitem(BASE["features"], "vibeForge", False); cache.clear()
    assert client.delete(f"/posts/{pid}/forge/u1", headers=u1).json()["removed"] is True                           # a no, even with the switch OFF
    monkeypatch.setitem(BASE["features"], "vibeForge", True); cache.clear()
    assert client.post(f"/posts/{pid}/forge/invite", headers=riya, json={"userId": "u1"}).status_code == 400       # not asked again
    assert client.delete(f"/posts/{pid}/forge/u1", headers=riya).status_code == 404                                # the author can't wipe a "no"
    db = SessionLocal(); h = db.get(M.User, "u2").handle; db.close()
    assert client.post(f"/posts/{pid}/forge/invite", headers=riya, json={"handle": h}).json()["status"] == "invited"   # by @ID, verified or not
    assert client.post(f"/posts/{pid}/forge/invite", headers=riya, json={"handle": "@nobody.here.x"}).status_code == 400


def test_editor_may_change_photo_edits_only(client, riya, dated, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    from tests.conftest import login
    monkeypatch.setitem(BASE["features"], "vibeForge", True); cache.clear()
    db = SessionLocal(); p = db.query(M.Post).filter(M.Post.author_id == "usr_riya").first(); pid = p.id; email = db.get(M.User, "u3").email; db.close()
    u3 = login(client, email)
    assert client.patch(f"/posts/{pid}", headers=u3, json={"text": "mine now"}).status_code == 404          # not on the team
    client.post(f"/posts/{pid}/forge/invite", headers=riya, json={"userId": "u3"}); client.post(f"/posts/{pid}/forge/accept", headers=u3)
    assert client.patch(f"/posts/{pid}", headers=u3, json={"text": "mine now"}).status_code == 403          # the caption stays the author's
    assert client.patch(f"/posts/{pid}", headers=u3, json={"audience": "quiet"}).status_code == 403
