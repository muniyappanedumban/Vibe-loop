"""Circle Bridge (features.circleBridge OFF): invite chosen chat friends into a Hood; each through the one invite's rules; friends only."""
import pytest
from app.config_resolver import BASE
from app.cache import cache
from app.db import SessionLocal
from app import models as M


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "circleBridge", True); cache.clear(); yield; cache.clear()


def test_off(client, riya):
    assert client.post("/towns/x/invite-friends", headers=riya, json={"to": ["u1"]}).status_code == 404


def test_friends_get_invited_strangers_do_not(client, riya, on):
    t = client.post("/towns", headers=riya, json={"name": "Bridge Hood"}).json()
    with SessionLocal() as db:
        friends = [f for f in db.scalars(__import__("sqlalchemy").select(M.Friend.friend_id).where(M.Friend.user_id == "usr_riya")).all()][:2]
    assert friends, "seed has friends of riya"
    r = client.post(f"/towns/{t['id']}/invite-friends", headers=riya, json={"to": [*friends, "nobody_x"]}); assert r.status_code == 200, r.text
    j = r.json(); assert set(j["invited"]) | {x["id"] for x in j["refused"] if x["id"] != "nobody_x"} == set(friends)
    assert {"id": "nobody_x", "why": "Only friends"} in j["refused"]
    assert j["invited"], j      # at least one friend took the invitation
