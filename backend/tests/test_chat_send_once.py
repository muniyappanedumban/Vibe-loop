"""Owner 22 Dec: a double tap, retry or reconnect never makes a second message. The client sends its own message id; the server keeps one copy per id."""
from app import models as M
from app.db import SessionLocal

def test_same_id_twice_is_one_message(client, riya):
    a = client.post("/conv/cv_u1/messages", headers=riya, json={"id": "m_once_1", "text": "hello"}); assert a.status_code == 200, a.text
    b = client.post("/conv/cv_u1/messages", headers=riya, json={"id": "m_once_1", "text": "hello"}); assert b.status_code == 200, b.text
    assert a.json()["id"] == b.json()["id"] == "m_once_1"
    with SessionLocal() as db: assert db.query(M.ChatMsg).filter(M.ChatMsg.id == "m_once_1").count() == 1

def test_a_new_id_is_a_new_message(client, riya):
    for i in ("m_two_1", "m_two_2"): assert client.post("/conv/cv_u1/messages", headers=riya, json={"id": i, "text": "same words"}).status_code == 200
    with SessionLocal() as db: assert db.query(M.ChatMsg).filter(M.ChatMsg.id.in_(["m_two_1", "m_two_2"])).count() == 2
