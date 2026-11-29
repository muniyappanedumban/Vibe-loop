"""vlq #379: notification sound on/off (settings.push.sound) — calls and account alerts keep their own sound."""
import pytest
from app import models as M, push
from app.db import SessionLocal
from tests.test_trust_safety import cfg


@pytest.fixture
def sent(client, admin, monkeypatch):
    cfg(client, admin, {"features": {"push": True}})
    out = []
    class R:
        status_code = 200
        def __init__(self, n): self.n = n
        def json(self): return {"data": [{"status": "ok"}] * self.n}
    def post(url, json=None, **k): out.extend(json); return R(len(json))
    monkeypatch.setattr(push, "SYNC", True); monkeypatch.setattr(push.httpx, "post", post)
    with SessionLocal() as db: db.add(M.PushToken(token="ExponentPushToken[sound]", user_id="usr_riya", platform="android", provider="expo")); db.commit()
    return out


def _one(sent, kind, **k):
    sent.clear(); push.queue("usr_riya", kind, "t", "b", **k); assert len(sent) == 1, sent; return sent[0]


def test_default_on_then_off_then_on(client, riya, sent):
    assert client.get("/me/push-prefs", headers=riya).json()["sound"] is True
    m = _one(sent, "comment"); assert m["sound"] == "default" and m["channelId"] == "social" and not m["data"].get("silent")
    r = client.put("/me/push-prefs", headers=riya, json={"sound": False}).json(); assert r["sound"] is False and r["categories"]["social"] is True
    m = _one(sent, "comment"); assert m["sound"] is None and m["channelId"] == "social-silent" and m["data"]["silent"] is True
    client.put("/me/push-prefs", headers=riya, json={"sound": True}); assert _one(sent, "comment")["channelId"] == "social"


@pytest.mark.parametrize("kind,channel", [("call", "calls"), ("copyright", "account"), ("security", "account")])
def test_calls_and_account_still_sound(client, riya, sent, kind, channel):
    client.put("/me/push-prefs", headers=riya, json={"sound": False})
    for k in ({}, {"force": True}):
        m = _one(sent, kind, **k); assert m["sound"] == "default" and m["channelId"] == channel


def test_forced_digest_respects_the_switch(client, riya, sent):
    client.put("/me/push-prefs", headers=riya, json={"sound": False}); assert _one(sent, "digest", force=True)["sound"] is None


def test_admin_default_applies_until_the_person_chooses(client, admin, riya, sent):
    cfg(client, admin, {"defaults": {"pushSound": False}})
    assert client.get("/me/push-prefs", headers=riya).json()["sound"] is False and _one(sent, "comment")["sound"] is None
    client.put("/me/push-prefs", headers=riya, json={"sound": True}); assert _one(sent, "comment")["sound"] == "default"
