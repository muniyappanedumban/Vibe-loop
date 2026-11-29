"""vlq #369: message info — who got / read my message, reciprocal with read-receipt settings."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_trust_safety import cfg


def test_off_by_default_and_sender_only(client, riya, admin):
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "one"}).json()
    from app.config_resolver import BASE
    assert BASE["features"]["messageInfo"] is False
    assert client.get(f"/messages/{m['id']}/info", headers=riya).status_code == 403
    cfg(client, admin, {"features": {"messageInfo": True}})
    a1 = login(client, "u1@demo.vibeloop.app")
    assert client.get(f"/messages/{m['id']}/info", headers=a1).status_code == 404     # not the sender


def test_delivered_then_read_and_reciprocal(client, riya, admin):
    cfg(client, admin, {"features": {"messageInfo": True}})
    a1 = login(client, "u1@demo.vibeloop.app")
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "one"}).json()
    d = client.get(f"/messages/{m['id']}/info", headers=riya).json(); assert d["deliveredCount"] == 0 and d["readCount"] == 0
    client.get("/conv/cv_u1/messages", headers=a1)
    d = client.get(f"/messages/{m['id']}/info", headers=riya).json(); assert d["deliveredCount"] == 1 and d["readCount"] == 0
    client.post("/conv/cv_u1/read", headers=a1, json={"upTo": m["id"]})
    d = client.get(f"/messages/{m['id']}/info", headers=riya).json(); assert d["readCount"] == 1 and d["items"][0]["readAt"]
    db = SessionLocal(); x = db.get(M.User, "usr_riya"); x.profile = {**(x.profile or {}), "chat_read_receipts": False}; db.commit(); db.close()
    d = client.get(f"/messages/{m['id']}/info", headers=riya).json(); assert d["readCount"] == 0 and not d["youSeeRead"] and d["deliveredCount"] == 1
