"""GET /me/starred: my own starred messages across chats, one call."""
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u


def _send(client, h, text): return client.post("/conv/cv_u1/messages", headers=h, json={"text": text}).json()["id"]


def test_own_stars_label_paging_deleted_left(client, riya):
    db = SessionLocal()      # start from no stars (the seed has some)
    for m in db.query(M.ChatMsg).all(): m.starred_by = []
    db.commit(); db.close()
    ids = [_send(client, riya, f"m{i}") for i in range(4)]
    for i in ids: client.post(f"/messages/{i}/star", headers=riya)
    other = u(client, "u1"); oid = _send(client, other, "theirs"); client.post(f"/messages/{oid}/star", headers=other)
    client.put(f"/messages/{ids[3]}/star-label", headers=riya, json={"label": "Work"})
    r = client.get("/me/starred", headers=riya).json()
    got = [m["id"] for m in r["items"]]
    assert got == list(reversed(ids)) and oid not in got and r["next"] is None      # own stars only, newest first
    assert r["items"][0]["starLabel"] == "Work" and r["items"][0]["convId"] == "cv_u1" and r["items"][0]["convTitle"]
    assert [m["id"] for m in client.get("/me/starred", headers=other).json()["items"]] == [oid]
    p1 = client.get("/me/starred?limit=3", headers=riya).json(); assert len(p1["items"]) == 3 and p1["next"]
    p2 = client.get(f"/me/starred?limit=3&before={p1['next']}", headers=riya).json()
    assert [m["id"] for m in p1["items"] + p2["items"]] == list(reversed(ids)) and p2["next"] is None
    client.delete(f"/messages/{ids[0]}", headers=riya)
    assert ids[0] not in [m["id"] for m in client.get("/me/starred", headers=riya).json()["items"]]
    db = SessionLocal(); c = db.get(M.Conv, "cv_u1"); c.members = [x for x in c.members if x != "usr_riya"]; db.commit(); db.close()
    assert client.get("/me/starred", headers=riya).json()["items"] == []        # left the chat


def test_signed_out(client):
    assert client.get("/me/starred").status_code == 401
