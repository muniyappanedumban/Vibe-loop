"""vlq #369: message info — who got / read my message, reciprocal with read-receipt settings."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_trust_safety import cfg


def test_off_by_default_and_sender_only(client, riya, admin):
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "one"}).json()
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


def test_a_blocked_member_is_not_named(client, riya, admin):
    """R114 port (vibeloop2): someone blocked either way is left out of the list and the counts."""
    cfg(client, admin, {"features": {"messageInfo": True}})
    a1 = login(client, "u1@demo.vibeloop.app")
    m = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "one"}).json(); client.get("/conv/cv_u1/messages", headers=a1)
    assert client.get(f"/messages/{m['id']}/info", headers=riya).json()["deliveredCount"] == 1
    db = SessionLocal(); db.add(M.Edge(user_id="u1", kind="block", target="usr_riya")); db.commit(); db.close()
    d = client.get(f"/messages/{m['id']}/info", headers=riya)
    assert d.status_code in (200, 403, 404) and (d.status_code != 200 or (d.json()["items"] == [] and d.json()["deliveredCount"] == 0))


def test_the_chat_list_marks_new_messages_delivered_not_read(client, riya, admin):
    """A phone in the background holds no live connection: what came meanwhile is delivered once the app fetches its chat list."""
    cfg(client, admin, {"features": {"messageInfo": True}}); a1 = login(client, "u1@demo.vibeloop.app")
    ids = [client.post("/conv/cv_u1/messages", headers=riya, json={"text": t}).json()["id"] for t in ("one", "two")]
    unread = lambda: next(c["unread"] for c in client.get("/conv", headers=a1).json() if c["id"] == "cv_u1")
    n = unread(); assert n >= 2 and unread() == n          # still unread
    for i in ids:
        d = client.get(f"/messages/{i}/info", headers=riya).json(); assert d["deliveredCount"] == 1 and d["readCount"] == 0
