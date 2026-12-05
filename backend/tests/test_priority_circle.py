"""R164 L1282 Priority Circle (features.priorityCircle, OFF): a friend I pick still reaches me through a muted chat."""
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


def test_off_cannot_be_set(client, riya):
    assert client.patch("/me/hush-settings", headers=riya, json={"priorityFrom": ["u1"]}).status_code == 403
    assert client.patch("/me/hush-settings", headers=riya, json={"priorityFrom": []}).status_code == 200


def test_a_chosen_friend_reaches_me_through_mute(client, riya, on):
    a1 = u(client, "u1")
    assert client.patch("/conv/cv_u1", headers=riya, json={"muted": True}).status_code == 200
    n = notices("usr_riya"); client.post("/conv/cv_u1/messages", headers=a1, json={"text": "muted one"}); assert notices("usr_riya") == n      # muted: nothing
    r = client.patch("/me/hush-settings", headers=riya, json={"priorityFrom": ["u1", "nobody_here"]}); assert r.status_code == 200
    with SessionLocal() as db: assert db.get(M.User, "usr_riya").settings["hush"]["priorityFrom"] == ["u1"]      # friends only
    client.post("/conv/cv_u1/messages", headers=a1, json={"text": "priority one"}); assert notices("usr_riya") == n + 1
    client.post("/edges/block/u1", headers=riya, json={"on": True})
    with SessionLocal() as db: assert db.get(M.User, "usr_riya").settings["hush"]["priorityFrom"] == ["u1"]
    from app.routes_chat import priority
    with SessionLocal() as db: assert priority(db, "usr_riya", "u1") is False      # a block ends it, asked at sending time
