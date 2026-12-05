"""R167.5 VibeCircle (features.vibeCircle, OFF): my circle = my close friends (one list), friends only, one-tap circle chat."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "vibeCircle", True); cache.clear(); yield; cache.clear()


def test_off(client, riya):
    assert client.get("/vibe-circle", headers=riya).status_code == 404


def test_friends_only_one_list_and_a_chat(client, riya, on):
    assert client.put("/vibe-circle/u5", headers=riya, json={"in": True}).status_code == 404        # not a friend
    r = client.put("/vibe-circle/u1", headers=riya, json={"in": True}); assert r.status_code == 200, r.text
    assert "u1" in [m["id"] for m in r.json()["members"]]
    with SessionLocal() as db: assert db.get(M.Friend, ("usr_riya", "u1")).close is True              # the same close-friends row Drops and Moods read
    c = client.post("/vibe-circle/chat", headers=riya); assert c.status_code == 200 and c.json()["title"] == "My Circle"
    assert "u1" not in [m["id"] for m in client.put("/vibe-circle/u1", headers=riya, json={"in": False}).json()["members"]]
