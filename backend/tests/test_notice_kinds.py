"""screenshot + collection notices push, once, under the person's existing switches."""
import pytest
from app import models as M, push
from app.db import SessionLocal
from tests.conftest import login
from tests.test_trust_safety import cfg


@pytest.fixture
def sent(client, admin, monkeypatch):
    cfg(client, admin, {"features": {"push": True}})
    out = []
    class R:
        status_code = 200
        def __init__(self, n): self.n = n
        def json(self): return {"data": [{"status": "ok"}] * self.n}
    monkeypatch.setattr(push, "SYNC", True)
    monkeypatch.setattr(push.httpx, "post", lambda url, json=None, **k: (out.extend(json), R(len(json)))[1])
    with SessionLocal() as db:
        for i in ("usr_riya", "u1"): db.add(M.PushToken(token=f"ExponentPushToken[{i}]", user_id=i, platform="android", provider="expo"))
        db.commit()
    return out


def _kinds(sent, kind, to): return [m for m in sent if m["data"].get("kind") == kind and to in m["to"]]


def _snap():
    with SessionLocal() as db:
        m = M.ChatMsg(conv_id="cv_u1", sender="usr_riya", kind="viewonce", text=""); db.add(m); db.commit(); return m.id


def _shot(client, mid): return client.post(f"/messages/{mid}/screenshot", headers=login(client, "u1@demo.vibeloop.app"))


def test_screenshot_pushes_once_per_person_per_message(client, sent):
    mid = _snap()
    for _ in range(3): assert _shot(client, mid).status_code == 200
    got = _kinds(sent, "screenshot", "usr_riya"); assert len(got) == 1 and got[0]["channelId"] == "messages"
    assert _shot(client, _snap()).status_code == 200 and len(_kinds(sent, "screenshot", "usr_riya")) == 2


@pytest.mark.parametrize("off", [{"push": {"messages": False}}, {"hush": {"notif": {"messages": False}}}])
def test_screenshot_follows_existing_switches_but_keeps_the_notice(client, riya, sent, off):
    with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), **off}; db.commit()
    _shot(client, _snap())
    assert not _kinds(sent, "screenshot", "usr_riya")
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id="usr_riya", kind="screenshot").count() == 1


@pytest.mark.parametrize("a,b", [("usr_riya", "u1"), ("u1", "usr_riya")])
def test_screenshot_silent_across_a_block(client, sent, a, b):
    mid = _snap()
    with SessionLocal() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
    _shot(client, mid)
    assert not _kinds(sent, "screenshot", "usr_riya")


def _collection(client, riya):
    with SessionLocal() as db:
        c = M.Collection(owner_id="usr_riya", name="Chai spots"); db.add(c)
        if not db.get(M.Friend, ("usr_riya", "u1")): db.add_all([M.Friend(user_id="usr_riya", friend_id="u1"), M.Friend(user_id="u1", friend_id="usr_riya")])
        db.commit(); return c.id


def test_collection_pushes_only_when_really_added(client, riya, sent):
    cid = _collection(client, riya)
    for _ in range(3): assert client.post(f"/collections/{cid}/members", headers=riya, json={"userId": "u1"}).status_code == 200
    got = _kinds(sent, "collection", "u1"); assert len(got) == 1 and got[0]["channelId"] == "social"


def test_collection_follows_the_social_switch(client, riya, sent):
    with SessionLocal() as db: u = db.get(M.User, "u1"); u.settings = {**(u.settings or {}), "push": {"social": False}}; db.commit()
    client.post(f"/collections/{_collection(client, riya)}/members", headers=riya, json={"userId": "u1"})
    assert not _kinds(sent, "collection", "u1")


def test_channel_posts_still_do_not_push():
    assert "channel" not in push.CATEGORY      # needs its own batched sender first
