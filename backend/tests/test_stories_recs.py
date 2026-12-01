"""FSI-7: Blink tray privacy + order; suggested Blinks; switch off."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def blink(sid, uid, close=False, age_min=5, text="hi"):
    db = SessionLocal(); db.add(M.Spark(id=sid, author_id=uid, hue=1, text=text, close=close, at=M.now_ms() - age_min * 60000)); db.commit(); db.close()

def tray(c, h): return [s["id"] for s in c.get("/bootstrap", headers=h).json()["social"]["sparks"]]

def test_close_friends_and_private_never_leak(client, riya):
    blink("bk_close", "u6", close=True); blink("bk_open", "u6")
    t = tray(client, riya)
    assert "bk_open" in t and "bk_close" not in t  # riya isn't u6's close friend
    db = SessionLocal(); db.merge(M.Friend(user_id="u6", friend_id="usr_riya", close=True)); db.commit(); db.close()
    assert "bk_close" in tray(client, riya)  # now riya is a close friend

def test_unseen_followed_first_and_suggestions(client, riya):
    blink("bk_f1", "u3", age_min=50); blink("bk_f2", "u4", age_min=40); blink("bk_s1", "u5", age_min=1, text="travel"); blink("bk_s2", "u5", age_min=2)
    db = SessionLocal(); db.add(M.SparkView(spark_id="bk_f2", viewer_id="usr_riya")); db.commit(); db.close()
    t = [x for x in tray(client, riya) if x.startswith("bk_")]
    assert t.index("bk_f1") < t.index("bk_f2") < t.index("bk_s1")  # followed unseen → followed seen → others
    sug = client.get("/blinks/suggested", headers=riya).json()["items"]
    ids = [x["id"] for x in sug]
    assert "bk_f1" not in ids and "bk_s1" in ids and all(x["suggested"] for x in sug)  # only people you don't follow
    client.post("/me/content-prefs", json={"kind": "hide", "targetType": "story", "target": "bk_s1"}, headers=riya)
    assert "bk_s1" not in [x["id"] for x in client.get("/blinks/suggested", headers=riya).json()["items"]]
    client.put("/me/story-prefs", json={"suggestions": False}, headers=riya)
    assert client.get("/blinks/suggested", headers=riya).json() == {"items": [], "off": True}
