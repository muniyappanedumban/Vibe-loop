"""R164 L1277 Drop Request (features.dropRequest, OFF): ask a chat member for a file; their file sent as a reply marks it sent."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "dropRequest", True); monkeypatch.setitem(BASE["features"], "chatMedia", BASE["features"].get("chatMedia")); cache.clear(); yield; cache.clear()


def test_off(client, riya):
    assert client.post("/conv/cv_u1/file-request", headers=riya, json={"text": "the ticket pdf please"}).status_code == 404


def test_asked_and_answered(client, riya, on):
    a1 = u(client, "u1")
    q = client.post("/conv/cv_u1/file-request", headers=riya, json={"text": "the ticket pdf please"}).json()
    assert q["ref"] == {"type": "filereq", "status": "open"}
    from tests.test_hardening import PNG
    BASE["features"]["chatMedia"] = True; cache.clear()
    up = client.post("/media", headers=a1, files={"file": ("t.png", PNG, "image/png")}).json()
    r = client.post("/conv/cv_u1/messages", headers=a1, json={"attachment": {"url": up["url"]}, "replyTo": q["id"]}); assert r.status_code == 200, r.text
    with SessionLocal() as db: assert db.get(M.ChatMsg, q["id"]).ref["status"] == "sent"
    assert client.post("/conv/self/file-request", headers=riya, json={"text": "x"}).status_code == 404      # only a chat I'm in
