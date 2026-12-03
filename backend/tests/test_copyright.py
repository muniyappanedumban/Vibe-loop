from app.db import SessionLocal
from app import models as M
from tests.conftest import login

NOTICE = {"claimantName": "Asha Rao", "claimantEmail": "asha@example.com", "work": "My photo series published at example.com/asha",
          "goodFaith": True, "accurate": True, "signature": "Asha Rao"}

def _hidden(pid):
    db = SessionLocal(); h = db.get(M.Post, pid).hidden; db.close(); return h


def test_full_flow(client, riya, admin):
    bob = login(client, "u4@demo.vibeloop.app")
    pid = client.post("/posts", json={"kind": "thought", "text": "copied"}, headers=bob).json()["id"]
    assert client.post("/copyright/notices", json={**NOTICE, "postId": pid, "accurate": False}, headers=riya).status_code == 400
    n = client.post("/copyright/notices", json={**NOTICE, "postId": pid}, headers=riya).json()
    assert n["status"] == "open" and "claimantEmail" not in n and not _hidden(pid)
    assert client.post("/copyright/notices", json={**NOTICE, "postId": pid}, headers=riya).status_code == 409
    assert client.post(f"/admin/copyright/{n['id']}/decide", json={"action": "takedown"}, headers=riya).status_code == 403
    lst = client.get("/admin/copyright?status=open", headers=admin).json()
    assert lst[0]["claimantEmail"] == "asha@example.com"
    d = client.post(f"/admin/copyright/{n['id']}/decide", json={"action": "takedown", "note": "matches"}, headers=admin).json()
    assert d["status"] == "taken_down" and _hidden(pid)
    mine = client.get("/me/copyright", headers=bob).json()["againstMe"]
    assert mine[0]["id"] == n["id"] and "claimantEmail" not in mine[0]
    assert client.post(f"/copyright/notices/{n['id']}/counter", json={"statement": "This is my own original photo, taken 2025.", "signature": "Bob", "consent": True}, headers=riya).status_code == 404
    c = client.post(f"/copyright/notices/{n['id']}/counter", json={"statement": "This is my own original photo, taken 2025.", "signature": "Bob", "consent": True}, headers=bob).json()
    assert c["status"] == "countered"
    assert client.get("/admin/copyright", headers=admin).json()[0]["authorStrikes"] == 1
    r = client.post(f"/admin/copyright/{n['id']}/decide", json={"action": "restore"}, headers=admin).json()
    assert r["status"] == "restored" and not _hidden(pid)
    assert client.post(f"/admin/copyright/{n['id']}/decide", json={"action": "takedown"}, headers=admin).status_code == 409


def test_cannot_target_own_post_or_counter_open_notice(client, riya, admin):
    pid = client.post("/posts", json={"kind": "thought", "text": "mine"}, headers=riya).json()["id"]
    assert client.post("/copyright/notices", json={**NOTICE, "postId": pid}, headers=riya).status_code == 400
    bob = login(client, "u4@demo.vibeloop.app")
    n = client.post("/copyright/notices", json={**NOTICE, "postId": pid}, headers=bob).json()
    assert client.post(f"/copyright/notices/{n['id']}/counter", json={"statement": "x" * 30, "signature": "Riya", "consent": True}, headers=riya).status_code == 409
    assert client.post(f"/admin/copyright/{n['id']}/decide", json={"action": "reject"}, headers=admin).json()["status"] == "rejected"
