"""Proposal P05 quiet escalation: only if the recipient allows it; rings through quiet hours/pause; ≤ 3 a day."""
from tests.test_v6 import u, expo  # noqa: F401
from tests.test_hush_enforce import set_hush
from app.db import SessionLocal
from app import models as M


def test_urgent(client, riya, expo):
    a1 = u(client, "u1"); client.post("/push/token", headers=a1, json={"token": "ExponentPushToken[ur]", "platform": "ios"})
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "pls call", "urgent": True}).status_code == 403  # not opted in
    set_hush("u1", allowUrgent="friends")
    with SessionLocal() as db: x = db.get(M.User, "u1"); s = dict(x.settings or {}); s["pushPausedUntil"] = M.now_ms() + 3_600_000; x.settings = s; db.commit()
    n = len(expo)
    client.post("/conv/cv_u1/messages", headers=riya, json={"text": "normal"}); assert len(expo) == n  # paused
    r = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "pls call", "urgent": True}); assert r.status_code == 200, r.text
    assert len(expo) == n + 1 and expo[-1]["json"][0]["title"].startswith("Urgent")
    for _ in range(2): client.post("/conv/cv_u1/messages", headers=riya, json={"text": "again", "urgent": True})
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "4th", "urgent": True}).status_code == 429
    set_hush("u1", allowUrgent="nobody")
