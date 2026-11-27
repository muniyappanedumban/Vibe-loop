"""HGV2-17 Peekvault: view-once text with 3 opens per person, or a time window; counted atomically on the server."""
from sqlalchemy import update
from app.db import SessionLocal
from app import models as M
from tests.test_v2 import u


def test_three_views_then_closed(client, riya):
    u1 = u(client, "u1")
    v = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "pin 4242", "viewOnce": True, "viewLimit": 3}).json()
    seen = next(x for x in client.get("/conv/cv_u1/messages", headers=u1).json() if x["id"] == v["id"])
    assert seen["text"] == "" and seen["viewsLeft"] == 3
    for left in (2, 1, 0):
        o = client.post(f"/messages/{v['id']}/open", headers=u1).json(); assert o["text"] == "pin 4242" and o["viewsLeft"] == left
    assert client.post(f"/messages/{v['id']}/open", headers=u1).status_code == 409
    mine = next(x for x in client.get("/conv/cv_u1/messages", headers=riya).json() if x["id"] == v["id"])
    assert mine["views"] == 3


def test_time_window_closes(client, riya):
    u1 = u(client, "u1")
    v = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "temp", "viewOnce": True, "viewForSec": 60}).json()
    db = SessionLocal(); m = db.get(M.ChatMsg, v["id"]); m.ref = {**m.ref, "until": 1}; db.commit(); db.close()
    assert client.post(f"/messages/{v['id']}/open", headers=u1).status_code == 410


def test_plain_view_once_unchanged(client, riya):
    u1 = u(client, "u1")
    v = client.post("/conv/cv_u1/messages", headers=riya, json={"text": "once", "viewOnce": True}).json()
    assert v["ref"] is None
    assert client.post(f"/messages/{v['id']}/open", headers=u1).json()["viewsLeft"] == 0
    assert client.post(f"/messages/{v['id']}/open", headers=u1).status_code == 409
