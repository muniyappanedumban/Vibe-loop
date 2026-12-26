# Profile notes (profileNotes, OFF): 24 h, everyone or Inner Circle, each person can hide others' notes.
from app import models as M
from app.db import SessionLocal
from tests.test_v5 import set_features

def me(c, h): return c.get("/me", headers=h).json()["id"]

def test_off_by_default(client, riya):
    assert client.put("/me/profile-note", headers=riya, json={"text": "hi"}).status_code == 404

def test_note_everyone_close_and_hide(client, riya, admin):
    set_features(client, admin, profileNotes=True)
    other = admin
    rid = me(client, riya)
    r = client.put("/me/profile-note", headers=riya, json={"text": "Chai at 5?"}); assert r.status_code == 200, r.text
    assert client.get(f"/users/{rid}/profile-note", headers=other).json()["note"]["text"] == "Chai at 5?"
    assert client.put("/me/profile-note", headers=riya, json={"text": "x" * 61}).status_code == 422
    client.put("/me/profile-note", headers=riya, json={"text": "Only close", "audience": "close"})
    assert client.get(f"/users/{rid}/profile-note", headers=other).json()["note"] is None
    oid = me(client, other)
    with SessionLocal() as db:
        f = db.get(M.Friend, (rid, oid)) or M.Friend(user_id=rid, friend_id=oid); f.close = True; db.merge(f); db.commit()
    assert client.get(f"/users/{rid}/profile-note", headers=other).json()["note"]["text"] == "Only close"
    assert client.get(f"/users/{rid}/profile-note", headers=riya).json()["note"]["text"] == "Only close"
    assert client.put("/me/profile-note/pref", headers=other, json={"show": False}).json()["show"] is False
    assert client.get(f"/users/{rid}/profile-note", headers=other).json()["note"] is None
    client.put("/me/profile-note/pref", headers=other, json={"show": True})
    gone = client.delete("/me/profile-note", headers=riya); assert gone.status_code == 200
    assert client.get(f"/users/{rid}/profile-note", headers=riya).json()["note"] is None
    set_features(client, admin, profileNotes=False)
