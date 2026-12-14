"""L754 Creator Room: OFF = 404; the creator opens a private Hush group with the people who accepted a team role; invited-only people are left out."""
from app import models as M
from app.config_resolver import BASE


def test_creator_room(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    from tests.conftest import login
    db = SessionLocal(); email = db.get(M.User, "u1").email; db.close()
    u1 = login(client, email)
    monkeypatch.setitem(BASE["features"], "creatorTeams", True); cache.clear()
    assert client.post("/me/team/room", headers=riya, json={}).status_code == 404                 # creatorRooms OFF
    monkeypatch.setitem(BASE["features"], "creatorRooms", True); cache.clear()
    assert client.post("/me/team/room", headers=riya, json={}).status_code == 409                 # nobody accepted yet
    client.post("/me/team/invite", headers=riya, json={"userId": "u1", "role": "viewer"})
    assert client.post("/me/team/room", headers=riya, json={}).status_code == 409                 # invited is not enough
    client.post("/me/team/of/usr_riya/accept", headers=u1)
    r = client.post("/me/team/room", headers=riya, json={"title": "Shoot plan"})
    assert r.status_code == 200, r.text
    body = r.json(); ids = {m["id"] if isinstance(m, dict) else m for m in body.get("members", [])}
    assert "u1" in ids or "u1" in str(body)
