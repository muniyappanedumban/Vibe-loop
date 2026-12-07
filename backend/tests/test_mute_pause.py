"""Curated #033/#038: mute a chat for a while; pause all notifications with an end time (security still gets through)."""
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u, expo  # noqa: F401


def test_timed_mute_then_expiry(client, riya, expo):
    a1 = u(client, "u1"); client.post("/push/token", headers=a1, json={"token": "ExponentPushToken[m1]", "platform": "ios"})
    r = client.patch("/conv/cv_u1", headers=a1, json={"muteForMin": 480}).json()
    assert r["muted"] is True and r["mutedUntil"] > M.now_ms()
    n = len(expo); client.post("/conv/cv_u1/messages", headers=riya, json={"text": "shh"}); assert len(expo) == n  # muted: no push
    with SessionLocal() as db:  # time passes
        c = db.get(M.Conv, "cv_u1"); st = {k: dict(v) for k, v in c.state.items()}; st["u1"]["mutedUntil"] = M.now_ms() - 1; c.state = st; db.commit()
    assert next(x for x in client.get("/conv", headers=a1).json() if x["id"] == "cv_u1")["muted"] is False
    client.post("/conv/cv_u1/messages", headers=riya, json={"text": "back"}); assert len(expo) == n + 1
    assert client.patch("/conv/cv_u1", headers=a1, json={"muteForMin": 0}).status_code == 422


def test_pause_all_with_end_time(client, riya, expo):
    a1 = u(client, "u1"); client.post("/push/token", headers=a1, json={"token": "ExponentPushToken[m2]", "platform": "ios"})
    until = client.put("/me/push-pause", headers=a1, json={"minutes": 60}).json()["pausedUntil"]
    assert until > M.now_ms() and client.get("/me/push-prefs", headers=a1).json()["pausedUntil"] == until
    n = len(expo); client.post("/conv/cv_u1/messages", headers=riya, json={"text": "later"}); assert len(expo) == n
    assert client.put("/me/push-pause", headers=a1, json={}).json()["pausedUntil"] is None
    client.post("/conv/cv_u1/messages", headers=riya, json={"text": "now"}); assert len(expo) == n + 1


def test_pause_lets_account_alerts_through(client, riya, expo):
    """Review fix: a pause never drops account/security pushes (new-device sign-in, 2FA changes)."""
    a1 = u(client, "u1"); client.post("/push/token", headers=a1, json={"token": "ExponentPushToken[m3]", "platform": "ios"})
    client.put("/me/push-pause", headers=a1, json={"minutes": 60})
    from app.push import _send
    n = len(expo); _send("u1", "security", "New sign-in", "Was this you?", {}); assert len(expo) == n + 1
    n = len(expo); client.post("/conv/cv_u1/messages", headers=riya, json={"text": "still paused"}); assert len(expo) == n
    client.put("/me/push-pause", headers=a1, json={})


def test_a_muted_chat_is_quiet_for_what_people_start_in_it_too(client):
    from app import push as P
    with SessionLocal() as db:
        c = db.get(M.Conv, "cv_u1"); old = c.state; c.state = {**(old or {}), "u1": {**((old or {}).get("u1") or {}), "muted": True, "mutedUntil": None}}; db.commit()
        assert P._muted(db, "u1", {"params": {"convId": "cv_u1"}}) and not P._muted(db, "usr_riya", {"params": {"convId": "cv_u1"}})
        assert not P._muted(db, "u1", {"params": {"id": "cv_u1"}}) and not P._muted(db, "u1", {})
        db.get(M.Conv, "cv_u1").state = old; db.commit()
