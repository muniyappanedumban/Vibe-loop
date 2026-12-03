"""B5 the author is told about a screenshot of a Blink (features.blinkShots, OFF)."""
import pytest
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal

U = "/sparks/{}/screenshot"


@pytest.fixture()
def on(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "blinkShots", True); cache.clear(); yield; cache.clear()


def blink(sid, uid, **kw):
    with SessionLocal() as db: db.add(M.Spark(id=sid, author_id=uid, hue=1, text="hi", at=M.now_ms() - 60000, **kw)); db.commit()
def told(uid):
    with SessionLocal() as db: return db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.title.like("%screenshot of your Blink")).count()


def test_off_by_default(client, riya): blink("bs1", "u5"); assert client.post(U.format("bs1"), headers=riya).status_code == 403 and told("u5") == 0


def test_once_per_person_and_blink(client, riya, on):
    blink("bs1", "u5"); blink("bs2", "usr_riya")
    assert [client.post(U.format("bs1"), headers=riya).status_code for _ in range(3)] == [200] * 3 and told("u5") == 1
    assert client.post(U.format("bs2"), headers=riya).status_code == 200 and told("usr_riya") == 0      # one's own


def test_only_a_blink_one_can_see(client, riya, on):
    blink("bs1", "u5", close=True); assert client.post(U.format("bs1"), headers=riya).status_code == 404 and client.post(U.format("nope"), headers=riya).status_code == 404 and told("u5") == 0


def test_looking_unseen_stays_unseen(client, riya, on):
    blink("bs1", "u5")
    with SessionLocal() as db: x = db.get(M.User, "usr_riya"); x.settings = {**(x.settings or {}), "hush": {**((x.settings or {}).get("hush") or {}), "blinkUnseen": True}}; db.commit()
    assert client.post(U.format("bs1"), headers=riya).status_code == 200 and told("u5") == 0
