"""R185 (owner, 8 Dec) item 1: access.readOnly (default OFF, enforced in middleware.access_gate, CAT10K M081). When ON, a person who is not staff gets 503 on every write (non-GET),
while reading, health, sign-in and the admin console stay open. Switching it off restores writes at once."""
import pytest
from app import config
from app.cache import cache
from app.config_resolver import BASE
from tests.test_trust_safety import cfg


@pytest.fixture()
def fresh(monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear(); yield; cache.clear()


def test_read_only_refuses_writes_for_people_only(client, admin, riya, fresh):
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "before"}).status_code == 200      # OFF by default
    cfg(client, admin, {"access": {"readOnly": True}}); cache.clear()
    r = client.post("/posts", headers=riya, json={"kind": "thought", "text": "during"})
    assert r.status_code == 503 and "read-only" in r.text, r.text[:200]
    assert client.get("/me", headers=riya).status_code == 200                                    # reading stays open
    assert client.get("/health").status_code == 200                                                 # health stays open
    assert client.post("/auth/otp/request", json={"identifier": "riya@vibeloop.app"}).status_code != 503      # sign-in stays open
    assert client.put("/admin/config/base", json={"access": {"readOnly": True}}, headers=admin).status_code == 200   # the console stays open
    cfg(client, admin, {"access": {"readOnly": False}}); cache.clear()
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "after"}).status_code == 200      # switched back on the same day
