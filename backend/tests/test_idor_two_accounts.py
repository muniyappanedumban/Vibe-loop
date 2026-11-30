"""Security sweep (vibeloop1, 1 Dec): A's object, B's request. Every id-taking route of these families answers as if the object weren't there (404, or 403
where the route always says so) and changes nothing. Ids are taken from A's own answers or rows, never guessed."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login

B = "u1@demo.vibeloop.app"


def test_a_draft_is_its_owners_only(client, riya):
    b = login(client, B)
    assert client.put("/me/drafts/d_idor_1", json={"kind": "post", "body": {"text": "mine"}}, headers=riya).status_code == 200
    assert client.put("/me/drafts/d_idor_1", json={"kind": "post", "body": {"text": "taken"}, "force": True}, headers=b).status_code == 404
    assert client.delete("/me/drafts/d_idor_1", headers=b).status_code == 404
    assert "d_idor_1" not in str(client.get("/me/drafts", headers=b).json())
    items = client.get("/me/drafts", headers=riya).json()["items"]; assert [d["body"]["text"] for d in items if d["id"] == "d_idor_1"] == ["mine"]


@pytest.fixture()
def conv():
    with SessionLocal() as db:
        c = M.Conv(members=["usr_riya", "u2"], created_by="usr_riya", state={"usr_riya": {}, "u2": {}}); db.add(c); db.flush()
        db.add(M.ChatMsg(conv_id=c.id, sender="usr_riya", kind="text", text="only for u2")); db.commit(); return c.id
@pytest.mark.parametrize("method,path,body", [("GET", "/conv/{c}/messages", None), ("POST", "/conv/{c}/messages", {"text": "hi"}), ("POST", "/conv/{c}/read", {"upTo": "x"})])
def test_a_chat_is_its_members_only(client, conv, method, path, body):
    b = login(client, B); r = client.request(method, path.format(c=conv), headers=b, json=body)
    assert r.status_code in (403, 404) and "only for u2" not in r.text, (path, r.status_code, r.text[:120])
    with SessionLocal() as db:
        assert db.query(M.ChatMsg).filter_by(conv_id=conv).count() == 1
        ids = [m.id for m in db.query(M.ChatMsg).filter_by(conv_id=conv)]
        assert db.query(M.MessageReceipt).filter(M.MessageReceipt.user_id == "u1", M.MessageReceipt.message_id.in_(ids)).count() == 0      # no read mark in this chat either
