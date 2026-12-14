"""L1257 Script Together: OFF = 404; only the owner and creator-team editors (not analysts) open and save; a stale save gets 409 with the
latest text; only the owner deletes; erased and exported with the owner."""
from app import models as M
from app.config_resolver import BASE
from app.erase_extra import BY_PERSON
from app.export_kv import GIVEN


def test_write_together(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app.cache import cache
    from tests.conftest import login
    db = SessionLocal(); email = db.get(M.User, "u1").email; db.close()
    u1 = login(client, email)
    assert client.post("/scripts", headers=riya, json={"title": "Diwali vlog"}).status_code == 404          # OFF
    for k in ("scriptTogether", "creatorTeams"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    s = client.post("/scripts", headers=riya, json={"title": "Diwali vlog", "text": "Open on diyas"}).json()
    path = f"/scripts/usr_riya/{s['id']}"
    assert client.get(path, headers=u1).status_code == 404                                                  # not on the team
    client.post("/me/team/invite", headers=riya, json={"userId": "u1", "role": "analyst"})
    client.post("/me/team/of/usr_riya/accept", headers=u1)
    assert client.get(path, headers=u1).status_code == 404                                                  # analysts don't write
    client.patch("/me/team/u1", headers=riya, json={"role": "editor"})
    assert client.get("/scripts", headers=u1).json()["shared"][0]["id"] == s["id"]
    r = client.put(path, headers=u1, json={"text": "Open on diyas, then rangoli", "version": 1}); assert r.json()["version"] == 2
    stale = client.put(path, headers=riya, json={"text": "mine", "version": 1}); assert stale.status_code == 409
    assert stale.json()["detail"]["latest"]["text"] == "Open on diyas, then rangoli"
    got = client.get(path, headers=riya).json(); assert got["by"] == "u1" and [x["version"] for x in got["log"]] == [1, 2]
    assert client.delete(path, headers=u1).status_code == 404 and client.delete(path, headers=riya).json()["removed"] is True


def test_data_follows_the_owner():
    assert "script" in BY_PERSON and "script" in GIVEN
