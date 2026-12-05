"""R164 L1282 Priority Circle (features.priorityCircle, OFF): my priority contacts (notifRules.priority, the one list) also reach me through a muted chat."""
import pytest
from sqlalchemy import select, func
from app import models as M
from app.db import SessionLocal
from app.config_resolver import BASE
from app.cache import cache
from tests.test_v2 import u


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "priorityCircle", True); cache.clear(); yield; cache.clear()


def notices(uid):
    with SessionLocal() as db: return db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.user_id == uid, M.Notice.kind == "message"))


def priority_list(ids):
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.settings = {**(x.settings or {}), "notifRules": {"priority": ids}}; db.commit()


def test_off_mute_wins(client, riya):
    a1 = u(client, "u1"); priority_list(["u1"]); client.patch("/conv/cv_u1", headers=riya, json={"muted": True})
    n = notices("usr_riya"); client.post("/conv/cv_u1/messages", headers=a1, json={"text": "x"}); assert notices("usr_riya") == n


def test_a_priority_friend_reaches_me_through_mute(client, riya, on):
    a1 = u(client, "u1")
    assert client.patch("/conv/cv_u1", headers=riya, json={"muted": True}).status_code == 200
    n = notices("usr_riya"); client.post("/conv/cv_u1/messages", headers=a1, json={"text": "muted one"}); assert notices("usr_riya") == n
    priority_list(["u1"])
    client.post("/conv/cv_u1/messages", headers=a1, json={"text": "priority one"}); assert notices("usr_riya") == n + 1
    client.post("/edges/block/u1", headers=riya, json={"on": True})
    from app.routes_chat import priority
    with SessionLocal() as db: assert priority(db, "usr_riya", "u1") is False      # a block ends it, asked at sending time
