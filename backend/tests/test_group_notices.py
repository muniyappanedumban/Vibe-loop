"""Group message pushes: one, then silence until the group was opened or the time has passed; without words; off by default."""
import pytest
from app import config_resolver as R, group_notices as G, models as M, push, realtime as RT
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login
from tests.test_v6 import expo  # noqa: F401

CV, ME, A, B = "cv_weekend", "usr_riya", "u1", "u4"

@pytest.fixture
def on(client, expo, monkeypatch):  # noqa: F811
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], G.FLAG, True); cache.clear()
    monkeypatch.setattr(push, "SYNC", True); monkeypatch.setattr(RT.hub, "online", lambda uid: False)
    tokens(); yield expo
    cache.clear()

def tokens():
    with SessionLocal() as db:
        for x in (A, B): db.add(M.PushToken(token=f"ExponentPushToken[{x}]", user_id=x, platform="ios", provider="expo")); db.get(M.User, x).settings = {}
        db.commit()

def say(client, riya, text="secret words"):
    r = client.post(f"/conv/{CV}/messages", headers=riya, json={"text": text}); assert r.status_code == 200, r.text; return r.json()["id"]

def got(sent, uid): return [m for s in sent for m in s["json"] if m["to"] == f"ExponentPushToken[{uid}]"]
def state(uid, **kv):
    from app.routes_chat import set_state
    with SessionLocal() as db: set_state(db.get(M.Conv, CV), uid, **kv); db.commit()

def test_off_by_default(client, riya, expo, monkeypatch):  # noqa: F811
    assert G.FLAG == "groupMessagePush"
    monkeypatch.setattr(push, "SYNC", True); tokens(); say(client, riya); assert not got(expo, A)
    with SessionLocal() as db: assert db.get(M.KV, (G.NS, A)) is None

def test_one_then_silence_until_opened_or_later(client, riya, on):
    for _ in range(4): say(client, riya)
    p = got(on, A); assert len(p) == 1 and p[0]["body"] == "New message" and "secret" not in str(p)
    assert client.get(f"/conv/{CV}/messages", headers=login(client, "u1@demo.vibeloop.app")).status_code == 200
    say(client, riya); assert len(got(on, A)) == 2 and len(got(on, B)) == 1                           # A opened it, B didn't
    with SessionLocal() as db: k = db.get(M.KV, (G.NS, B)); k.value = {CV: M.now_ms() - 3_600_000}; db.commit()
    say(client, riya); assert len(got(on, B)) == 2                                                    # the time has passed

@pytest.mark.parametrize("why", ["muted", "request", "blocked by me", "blocked by them", "suspended", "groups off", "mention only"])
def test_not_told_while_others_are(client, riya, on, why):
    with SessionLocal() as db:
        u = db.get(M.User, A)
        if why == "blocked by me": db.add(M.Edge(user_id=ME, kind="block", target=A))
        if why == "blocked by them": db.add(M.Edge(user_id=A, kind="block", target=ME))
        if why == "suspended": u.suspended = True
        if why == "groups off": u.settings = {"hush": {"notif": {"groups": False}}}
        if why == "mention only": u.settings = {"notifRules": {"mentionOnly": [CV]}}
        db.commit()
    if why in ("muted", "request"): state(A, **{why: True})
    say(client, riya); assert not got(on, A) and got(on, B)

def test_a_mention_is_the_push(client, riya, on):
    with SessionLocal() as db: h = db.get(M.User, A).handle
    say(client, riya, f"hey {h}"); say(client, riya)
    assert [p["data"]["kind"] for p in got(on, A)] == ["mention"]

def test_who_is_looking_isnt_told_and_is_told_later(client, riya, on, monkeypatch):
    monkeypatch.setattr(RT.hub, "online", lambda uid: uid == A); state(A, lastRead=M.now_ms())
    say(client, riya); assert not got(on, A) and got(on, B)
    monkeypatch.setattr(RT.hub, "online", lambda uid: False); say(client, riya); assert len(got(on, A)) == 1
