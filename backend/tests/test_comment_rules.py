"""Who can mention me, and slow mode on my Drops (features.commentRules, OFF)."""
import pytest
from app import models as M, social_notify as SN
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.ratelimit import limiter

pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture()
def on(client, dated, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "commentRules", True); cache.clear()
    yield; cache.clear()

@pytest.fixture()
def drop(client):
    """A public Drop of u1's, with nothing from riya on it."""
    with SessionLocal() as db: p = M.Post(id="p_rules", author_id="u1", kind="text", text="Hello", at=M.now_ms()); db.add(p); db.commit()
    return "p_rules"

def rule(uid, **v):
    with SessionLocal() as db: db.merge(M.KV(ns="comment_rules", key=uid, value=v)); db.commit()
def say(c, h, p, t="Nice"): limiter.reset(); return c.post(f"/posts/{p}/comments", json={"text": t}, headers=h)
def put(c, h, **v): return c.put("/me/comment-rules", json=v, headers=h)


def test_off_by_default_and_the_defaults_can_always_be_restored(client, riya, drop):
    assert put(client, riya, slowSec=30).status_code == 503
    rule("usr_riya", slowSec=30); rule("u1", slowSec=900); assert put(client, riya).status_code == 200
    assert client.get("/me/comment-rules", headers=riya).json() == {"mentionsFrom": "everyone", "slowSec": 0, "tagsFrom": "everyone", "on": False}
    assert [say(client, riya, drop).status_code for _ in "ab"] == [200, 200]

def test_saved_and_only_the_offered_values(client, riya, on):
    assert put(client, riya, mentionsFrom="nobody", slowSec=60).json() == {"mentionsFrom": "nobody", "slowSec": 60, "tagsFrom": "everyone", "on": True}
    assert put(client, riya, slowSec=7).status_code == 422 and put(client, riya, mentionsFrom="x").status_code == 422

def test_slow_mode(client, riya, admin, on, drop):
    rule("u1", slowSec=60); assert say(client, riya, drop).status_code == 200
    r = say(client, riya, drop); assert r.status_code == 429 and 0 < int(r.headers["retry-after"]) <= 60
    assert say(client, admin, drop).status_code == 200      # each person by themselves
    with SessionLocal() as db:
        for c in db.query(M.Comment).filter_by(post_id=drop, by="usr_riya"): c.at -= 61_000
        db.commit()
    assert say(client, riya, drop).status_code == 200

def test_the_same_comment_sent_again_is_no_second_one(client, riya, on, drop):
    rule("u1", slowSec=60); limiter.reset(); b = {"id": "cm_again1", "text": "Nice"}
    assert [client.post(f"/posts/{drop}/comments", json=b, headers=riya).status_code for _ in "ab"] == [200, 200]

def test_ones_own_drop_has_no_slow_mode(client, riya, on):
    with SessionLocal() as db: db.add(M.Post(id="p_mine", author_id="usr_riya", kind="text", text="Mine", at=M.now_ms())); db.commit()
    rule("usr_riya", slowSec=900); assert [say(client, riya, "p_mine").status_code for _ in "ab"] == [200, 200]

@pytest.mark.parametrize("who,follows,told", [("everyone", False, 1), ("following", False, 0), ("following", True, 1), ("nobody", True, 0)])
def test_who_can_mention_me(client, on, drop, who, follows, told):
    rule("u2", mentionsFrom=who)
    with SessionLocal() as db:
        db.query(M.Edge).filter_by(user_id="u2", target="usr_riya").delete()
        if follows: db.add(M.Edge(user_id="u2", kind="follow", target="usr_riya"))
        db.flush(); t = db.get(M.User, "u2")
        assert SN.mentions(db, f"Look {t.handle}", db.get(M.User, "usr_riya"), db.get(M.Post, drop), "in a comment") == told
