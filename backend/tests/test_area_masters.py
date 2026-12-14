"""R185 item 2 (owner, 8 Dec): area masters are parents over the existing switches. A master OFF refuses NEW actions in its area (post,
send, create, start) and leaves the person's own exits open: leaving, archiving, deleting their own data, reading what they have, export.
Messaging: sending, creating and planning messages. Discovery: the discovery surfaces. Both default ON (released)."""
import pytest
from app import config
from app.cache import cache
from tests.test_trust_safety import cfg


@pytest.fixture()
def fresh(monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear(); yield; cache.clear()


def test_messaging_master_refuses_new_messages_and_keeps_exits_open(client, admin, riya, fresh):
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "before"}).status_code == 200      # ON by default
    cfg(client, admin, {"features": {"messaging": False}}); cache.clear()
    r = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "during"})
    assert r.status_code == 403 and "switched off" in r.text, r.text[:200]
    assert client.get("/conv", headers=riya).status_code == 200                       # reading stays open
    assert client.post("/conv/cv_u1/archive", headers=riya).status_code != 403        # the person's own exits stay open
    assert client.post("/conv/cv_u1/leave", headers=riya).status_code != 403
    cfg(client, admin, {"features": {"messaging": True}}); cache.clear()
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "after"}).status_code == 200


def test_discovery_master_refuses_the_discovery_surfaces(client, admin, riya, fresh):
    per = {"loopPulse": True, "timeBox": True, "moodDiscovery": True}      # the discovery surfaces' own switches on; the master is the parent over them
    cfg(client, admin, {"features": per}); cache.clear()
    assert client.get("/discovery/pulse", headers=riya).status_code == 200, client.get("/discovery/pulse", headers=riya).text[:200]      # ON by default
    cfg(client, admin, {"features": {**per, "discovery": False}}); cache.clear()
    r = client.get("/discovery/pulse", headers=riya)
    assert r.status_code == 403 and "switched off" in r.text, r.text[:200]
    assert client.get("/me", headers=riya).status_code == 200                         # the person's own account stays open
    cfg(client, admin, {"features": {**per, "discovery": True}}); cache.clear()
    back = client.get("/discovery/pulse", headers=riya)
    assert back.status_code == 200, back.text[:300]
