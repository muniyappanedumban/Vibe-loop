"""People search priority: exact @ID first, then people you know, then popularity — never a famous stranger first."""
from app.db import SessionLocal
from app import models as M


def _mk(db, uid, handle, name, verified=True):
    db.add(M.User(id=uid, email=f"{uid}@t.example", handle=handle, name=name, role="creator", verified=verified, password_hash="!x"))


def test_exact_then_known_then_popular(client, riya):
    db = SessionLocal()
    _mk(db, "sr_exact", "@chai", "Someone Else"); _mk(db, "sr_star", "@chai.star", "Chai Star"); _mk(db, "sr_friend", "@chai.buddy", "Chai Buddy")
    db.flush()
    for i in range(30): _mk(db, f"sr_f{i}", f"@fan{i}x", f"Fan {i}", False)
    db.flush()
    db.add_all([M.Edge(user_id=f"sr_f{i}", kind="follow", target="sr_star") for i in range(30)])
    db.add_all([M.Friend(user_id="usr_riya", friend_id="sr_friend"), M.Friend(user_id="sr_friend", friend_id="usr_riya")])
    db.commit(); db.close()
    r = client.get("/search/v2?q=chai&type=people", headers=riya)
    assert r.status_code == 200, r.text
    d = r.json(); ppl = d.get("people") or d.get("items") or []
    handles = [p["handle"] for p in ppl]
    assert handles[0] == "@chai"                                   # exact @ID wins
    assert handles.index("@chai.buddy") < handles.index("@chai.star")   # your friend beats a popular stranger
