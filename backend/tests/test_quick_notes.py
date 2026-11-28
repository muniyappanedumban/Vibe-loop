"""CAT10K M094.A02 quick notes: private CRUD, pin, search, reminders fire once."""
from app import models as M
from app.db import SessionLocal
from app.routes_quick_notes import remind
from tests.test_v6 import u

def test_notes(client, riya):
    soon = M.now_ms() + 60_000
    a = client.post("/me/notes", headers=riya, json={"text": "Buy milk", "remindAt": soon}).json()
    b = client.post("/me/notes", headers=riya, json={"text": "Call Amma"}).json()
    assert client.post("/me/notes", headers=riya, json={"text": "past", "remindAt": 1}).status_code == 400
    client.put(f"/me/notes/{b['id']}", headers=riya, json={"pinned": True})
    assert [n["id"] for n in client.get("/me/notes", headers=riya).json()["items"]] == [b["id"], a["id"]]
    assert [n["id"] for n in client.get("/me/notes?q=milk", headers=riya).json()["items"]] == [a["id"]]
    assert client.get("/me/notes", headers=u(client, "u1")).json()["items"] == []          # private
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        assert remind(db, soon - 1) == 0 and remind(db, soon + 1) == 1 and remind(db, soon + 120_000) == 0
        assert db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.body == "Buy milk").count() == 1
    client.delete(f"/me/notes/{a['id']}", headers=riya); assert len(client.get("/me/notes", headers=riya).json()["items"]) == 1
