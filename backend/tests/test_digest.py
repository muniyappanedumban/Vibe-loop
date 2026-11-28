"""CAT10K M100.A01: daily digest is sent once at 20:00 local to people who chose it, only when something is unread."""
import datetime as dt
from app import models as M
from app.db import SessionLocal
from app.routes_digest import send_digests

def test_digest(client, riya):
    uid = client.get("/me", headers=riya).json()["id"]
    client.put("/me/wellbeing", headers=riya, json={"digest": "daily", "tzOffset": 0})
    at20 = int(dt.datetime(2030, 1, 1, 20, 3, tzinfo=dt.timezone.utc).timestamp() * 1000)
    with SessionLocal() as db:
        db.query(M.Notice).filter(M.Notice.user_id == uid).update({"read": True}); db.commit()
        assert send_digests(db, at20) == 0                                   # nothing unread → nothing sent
        for k in ("comment", "comment", "follow"): db.add(M.Notice(user_id=uid, kind=k, title="x", at=at20 - 3_600_000))
        db.commit()
        from app.routes_wellbeing import WellbeingPrefs
        r = db.get(WellbeingPrefs, uid); r.prefs = {**r.prefs, "digestLast": None}; db.commit()
        assert send_digests(db, at20) == 1 and send_digests(db, at20 + 60_000) == 0
        d = db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.kind == "digest").one()
        assert "2 comments" in d.body and "1 new follower" in d.body
    assert client.get("/me/digest/preview", headers=riya).json()["on"] is True
