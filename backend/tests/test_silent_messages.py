"""audit-A H8 silent messages (vibeloop2 server; vibeloop7 app): features.silentMessages, OFF, with a switch per section. A silent message is
stored and delivered (the chat and its unread count show it, flagged silent), but it makes no notice and no push."""
from app import config, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_v6 import u, expo  # noqa: F401


def test_off_when_switched_off(client, riya, monkeypatch):
    import app.config_resolver as _CR; [monkeypatch.setitem(_CR.BASE["features"], _k, False) for _k in ("silentMessages",)]   # R112 put these ON in BASE; this test checks the switch when OFF
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "quiet", "silent": True}).status_code == 403


def test_silent_is_delivered_without_notice_or_push(client, riya, expo, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    monkeypatch.setitem(BASE["features"], "silentMessages", True); monkeypatch.setitem(BASE["features"], "hush.silentMessages", True)
    a1 = u(client, "u1"); client.post("/push/token", headers=a1, json={"token": "ExponentPushToken[s1]", "platform": "ios"})
    with SessionLocal() as db: before = db.query(M.Notice).filter_by(user_id="usr_u1").count()
    n = len(expo)
    r = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "quiet one", "silent": True}); assert r.status_code == 200, r.text
    assert r.json()["silent"] is True and r.json()["ref"] is None
    assert len(expo) == n                                                                   # no push
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id="usr_u1").count() == before   # no notice
    msgs = client.get("/conv/cv_u1/messages", headers=a1).json()
    got = [m for m in (msgs if isinstance(msgs, list) else msgs.get("items", [])) if m["text"] == "quiet one"]; assert got and got[0]["silent"] is True   # the chat shows it
    client.post("/conv/cv_u1/messages", headers=riya, json={"text": "loud one"}); assert len(expo) == n + 1   # an ordinary message still pushes
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "both", "silent": True, "urgent": True}).status_code in (400, 403)
