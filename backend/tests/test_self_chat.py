"""R164 "Message yourself" (features.selfChat, OFF): one chat per person, only them in it, no notice or unread; switched off it stays readable, nothing new goes in."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "selfChat", True); cache.clear(); yield; cache.clear()


def test_off_is_not_there(client, riya):
    assert client.post("/conv/self", headers=riya).status_code == 404


def test_one_chat_only_me_and_quiet(client, riya, on, monkeypatch):
    c = client.post("/conv/self", headers=riya).json(); assert client.post("/conv/self", headers=riya).json()["id"] == c["id"]
    assert c["members"] == [] and c["title"] == "Message yourself" and c["group"] is False
    assert c["self"] is True and c["e2ee"] is False and not any(x.get("self") for x in client.get("/conv", headers=riya).json() if x["id"] != c["id"])      # the app sends here without encryption also with Sealed on
    with SessionLocal() as db: before = db.query(M.Notice).count()
    m = client.post(f"/conv/{c['id']}/messages", headers=riya, json={"text": "remember the milk"}); assert m.status_code == 200, m.text
    with SessionLocal() as db: assert db.query(M.Notice).count() == before
    row = next(x for x in client.get("/conv", headers=riya).json() if x["id"] == c["id"])
    assert row["unread"] == 0 and row["last"]["text"] == "remember the milk"
    assert client.get(f"/conv/{c['id']}/messages", headers=u(client, "u1")).status_code == 404      # nobody else
    monkeypatch.setitem(BASE["features"], "selfChat", False); cache.clear()
    assert client.get(f"/conv/{c['id']}/messages", headers=riya).json()[-1]["text"] == "remember the milk"
    assert client.post(f"/conv/{c['id']}/messages", headers=riya, json={"text": "more"}).status_code == 403
