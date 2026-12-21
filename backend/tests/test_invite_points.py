"""Idea 9: invite points (features.invitePoints, OFF). Points only, never cash; a use waits for an admin."""
import pytest
from app import invite_links as IL
from app.config_resolver import BASE
from app.cache import cache


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("inviteAttribution", "inviteRewards", "invitePoints"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear(); yield; cache.clear()


def test_off(client, riya):
    assert client.get("/me/invite/points", headers=riya).status_code == 404
    assert client.post("/me/invite/points/use", headers=riya, json={"what": "adCredit"}).status_code == 404


def test_points_use_and_admin(client, riya, admin, on, monkeypatch):
    monkeypatch.setattr(IL, "real_friends", lambda db, uid: 6)
    assert client.get("/me/invite", headers=riya).status_code == 200
    r = client.get("/me/invite/points", headers=riya).json()
    assert r["points"] == 60 and r["left"] == 60 and {x["id"] for x in r["uses"]} == {"adCredit", "partyExtra"}
    assert client.post("/me/invite/points/use", headers=riya, json={"what": "cash"}).status_code == 422
    r = client.post("/me/invite/points/use", headers=riya, json={"what": "adCredit"}).json(); assert r["left"] == 10
    assert client.post("/me/invite/points/use", headers=riya, json={"what": "partyExtra"}).status_code == 409
    assert client.get("/admin/invite-points/asks", headers=riya).status_code == 403
    items = client.get("/admin/invite-points/asks", headers=admin).json()["items"]; assert items[0]["what"] == "adCredit"
    assert client.post(f"/admin/invite-points/asks/{items[0]['key'].replace(':', '/')}", headers=admin, json={"done": True}).json()["ok"]
