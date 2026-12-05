"""R164 L1275 Plan Bubble (features.planBubble, OFF): a message becomes a task or event in my own planner."""
import pytest
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config, catalog10k as CAT
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "planBubble", True)
    monkeypatch.setattr(CAT, "enabled", lambda *a, **k: True)      # the planner's own catalogue entries
    cache.clear(); yield; cache.clear()


def test_off(client, riya):
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "dinner on friday"}).json()
    assert client.post(f"/messages/{m['id']}/plan", headers=riya, json={"kind": "task"}).status_code == 404


def test_task_and_event_from_a_message(client, riya, on):
    m = client.post("/conv/cv_u1/messages", headers=u(client, "u1"), json={"text": "dinner on friday"}).json()
    t = client.post(f"/messages/{m['id']}/plan", headers=riya, json={"kind": "task"}); assert t.status_code == 200, t.text
    assert t.json()["title"] == "dinner on friday" and t.json()["fromMessage"]["convId"] == "cv_u1"
    assert client.post(f"/messages/{m['id']}/plan", headers=riya, json={"kind": "event"}).status_code == 400
    assert client.post(f"/messages/{m['id']}/plan", headers=riya, json={"kind": "event", "at": 1893456000000}).status_code == 200
    assert client.post(f"/messages/{m['id']}/plan", headers=u(client, "u5"), json={"kind": "task"}).status_code == 404      # not in the chat


def test_not_from_a_fading_message(client, riya, on):
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "secret plan", "expireAfterSec": 3600}).json()
    assert client.post(f"/messages/{m['id']}/plan", headers=riya, json={"kind": "task"}).status_code == 409
