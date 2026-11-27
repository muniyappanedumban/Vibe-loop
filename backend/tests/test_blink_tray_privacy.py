"""Bootstrap Blink tray must not leak close-friends-only Blinks (or private accounts' Blinks) to other people."""
from app.db import SessionLocal
from app import models as M


def blink(sid, uid, close=False):
    db = SessionLocal(); db.add(M.Spark(id=sid, author_id=uid, hue=1, text="hi", close=close, at=M.now_ms() - 60000)); db.commit(); db.close()

def tray(c, h): return [s["id"] for s in c.get("/bootstrap", headers=h).json()["social"]["sparks"]]

def test_close_friends_blink_only_for_close_friends(client, riya):
    blink("bk_close", "u5", close=True); blink("bk_open", "u5")
    t = tray(client, riya); assert "bk_open" in t and "bk_close" not in t
    db = SessionLocal(); db.merge(M.Friend(user_id="u5", friend_id="usr_riya", close=True)); db.commit(); db.close()
    assert "bk_close" in tray(client, riya)
