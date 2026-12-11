"""Gap L1557 creator team roles: OFF = nothing; the creator invites with a role, the person accepts, may() allows only that role's
permissions; a no can't be asked again; the creator removes, the person leaves; erased with either person and in the download."""
from app import models as M
from app.config_resolver import BASE
from app.creator_team import may, PERMS
from app.erase_extra import BY_PERSON
from app.export_kv import GIVEN


def test_roles_and_may(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    from tests.conftest import login
    db = SessionLocal(); email = db.get(M.User, "u1").email; db.close()
    u1 = login(client, email)
    assert client.post("/me/team/invite", headers=riya, json={"userId": "u1", "role": "analyst"}).status_code == 404     # OFF
    monkeypatch.setitem(BASE["features"], "creatorTeams", True); cache.clear()
    assert client.post("/me/team/invite", headers=riya, json={"userId": "u1", "role": "owner"}).status_code == 422       # only the three roles
    assert client.post("/me/team/invite", headers=riya, json={"userId": "u1", "role": "analyst"}).json()["status"] == "invited"
    db = SessionLocal(); u = db.get(M.User, "u1")
    assert not may(db, "usr_riya", u, "insights.read"); db.close()                                   # not yet accepted
    assert client.post("/me/team/of/usr_riya/accept", headers=u1).json()["role"] == "analyst"
    db = SessionLocal(); u = db.get(M.User, "u1")
    assert may(db, "usr_riya", u, "insights.read") and may(db, "usr_riya", u, "insights.export") and not may(db, "usr_riya", u, "posts.edit")
    assert may(db, "usr_riya", db.get(M.User, "usr_riya"), "posts.edit"); db.close()                # the creator always
    assert client.patch("/me/team/u1", headers=riya, json={"role": "editor"}).json()["role"] == "editor"
    db = SessionLocal(); assert may(db, "usr_riya", db.get(M.User, "u1"), "posts.edit"); db.close()
    assert client.patch("/me/team/usr_riya", headers=u1, json={"role": "editor"}).status_code == 404   # a member can't change the team
    team = client.get("/me/team", headers=riya).json()["team"]; assert [x["id"] for x in team] == ["u1"]
    assert client.get("/me/team", headers=u1).json()["on"][0]["id"] == "usr_riya"
    assert client.delete("/me/team/of/usr_riya", headers=u1).json()["left"] is True                 # leaving
    db = SessionLocal(); assert not may(db, "usr_riya", db.get(M.User, "u1"), "insights.read"); db.close()


def test_a_no_is_not_asked_again_and_the_switch_off_still_lets_people_leave(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    from tests.conftest import login
    db = SessionLocal(); email = db.get(M.User, "u2").email; db.close()
    u2 = login(client, email)
    monkeypatch.setitem(BASE["features"], "creatorTeams", True); cache.clear()
    client.post("/me/team/invite", headers=riya, json={"userId": "u2", "role": "viewer"})
    assert client.delete("/me/team/of/usr_riya", headers=u2).json()["left"] is True                 # a no
    assert client.post("/me/team/invite", headers=riya, json={"userId": "u2", "role": "viewer"}).status_code == 400
    monkeypatch.setitem(BASE["features"], "creatorTeams", False); cache.clear()
    assert client.delete("/me/team/of/usr_riya", headers=u2).status_code == 200                      # clearing their own no: never blocked


def test_roles_only_add_up_and_the_data_follows_the_person():
    assert PERMS["viewer"] < PERMS["analyst"] < PERMS["editor"]
    assert "creator_team" in BY_PERSON and "creator_team" in GIVEN


def test_roles_open_the_insights_and_the_edit_tools(client, riya, dated, monkeypatch):
    """The wiring: an analyst reads a Drop's insights (the creator's own view); a viewer of another creator can't; an editor may_edit."""
    from app.db import SessionLocal
    from app.cache import cache
    from app.vibe_forge import may_edit
    from tests.conftest import login
    db = SessionLocal(); p = db.query(M.Post).filter(M.Post.author_id == "usr_riya").first(); pid = p.id; email = db.get(M.User, "u1").email; db.close()
    u1 = login(client, email)
    for k in ("creatorTeams", "creatorAnalytics"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    assert client.get(f"/posts/{pid}/insights", headers=u1).status_code == 404                     # not on the team
    client.post("/me/team/invite", headers=riya, json={"userId": "u1", "role": "viewer"}); client.post("/me/team/of/usr_riya/accept", headers=u1)
    assert client.get(f"/posts/{pid}/insights", headers=u1).status_code == 200                     # viewer reads insights
    db = SessionLocal(); assert not may_edit(db, db.get(M.Post, pid), db.get(M.User, "u1")); db.close()   # but can't edit
    client.patch("/me/team/u1", headers=riya, json={"role": "editor"})
    db = SessionLocal(); assert may_edit(db, db.get(M.Post, pid), db.get(M.User, "u1")); db.close()


def test_an_invite_accepted_after_a_block_is_refused(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    from tests.conftest import login
    db = SessionLocal(); email = db.get(M.User, "u1").email; db.close()
    u1 = login(client, email)
    monkeypatch.setitem(BASE["features"], "creatorTeams", True); cache.clear()
    client.post("/me/team/invite", headers=riya, json={"userId": "u1", "role": "viewer"})
    monkeypatch.setitem(BASE["features"], "creatorTeams", False); cache.clear()
    assert client.post("/me/team/of/usr_riya/accept", headers=u1).status_code == 404               # creator's switch went off: not accepted
