"""Proposal P06: a single message can expire after 1 h / 1 day / 1 week."""
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u


def test_message_expiry(client, riya):
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "wifi password: chai123", "expireAfterSec": 3600}).json()
    assert m["expiresAt"] and 3_500_000 < m["expiresAt"] - M.now_ms() <= 3_600_000
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": "x", "expireAfterSec": 60}).status_code == 422
    with SessionLocal() as db: db.get(M.ChatMsg, m["id"]).expires_at = M.now_ms() - 1; db.commit()
    assert m["id"] not in [x["id"] for x in client.get("/conv/cv_u1/messages", headers=u(client, "u1")).json()]
