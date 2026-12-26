from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def test_creator_analytics_counts_own_posts(client, riya):
    bob = login(client, "u4@demo.vibeloop.app")
    pid = client.post("/posts", json={"kind": "thought", "text": "hello analytics"}, headers=riya).json()["id"]
    db = SessionLocal()
    p = db.get(M.Post, pid); p.views = 10; p.shares = 1
    db.add(M.PostReaction(user_id="u4", post_id=pid, key="love")); db.add(M.Comment(post_id=pid, by="u4", text="nice"))
    db.add(M.Comment(post_id=pid, by="u4", text="held", held=True)); db.add(M.Edge(user_id="u4", kind="save", target=pid))
    db.add(M.Order(id="ord_ins_1", user_id="u4", kind="tip", ref_id="x", creator_id="usr_riya", amount=5000, fee=400, provider="razorpay", status="paid", test_mode=False, paid_at=M.now_ms()))
    db.add(M.Order(id="ord_ins_2", user_id="u4", kind="tip", ref_id="x", creator_id="usr_riya", amount=9999, provider="razorpay", status="paid", test_mode=True, paid_at=M.now_ms()))
    db.commit(); db.close()
    r = client.get("/me/creator/analytics?days=7", headers=riya).json()
    top = next(x for x in r["topPosts"] if x["id"] == pid)
    assert (top["views"], top["reactions"], top["comments"], top["shares"], top["saves"], top["engagement"]) == (10, 1, 1, 1, 1, 4)
    assert top["engagementRate"] == 0.4
    assert r["earnings"] == {"gross": 5000, "fees": 400, "orders": 1, "currency": "INR", "net": 4600}  # test-mode excluded
    assert r["followers"]["total"] >= 0
    other = client.get("/me/creator/analytics?days=7", headers=bob).json()
    assert all(x["id"] != pid for x in other["topPosts"])


def test_privacy_dashboard(client, riya):
    sid = client.post("/sparks", json={"hue": 1, "text": "seen", "hours": 1}, headers=riya).json()["id"]
    db = SessionLocal(); db.add(M.SparkView(spark_id=sid, viewer_id="u4")); db.commit(); db.close()
    r = client.get("/me/privacy/dashboard", headers=riya).json()
    assert r["data"]["blinks"] >= 1 and r["data"]["following"] >= 3
    assert {s["key"] for s in r["settings"]} >= {"privateProfile", "whoCanMessage", "twoFactor"}
    assert next(b for b in r["blinkViews"] if b["id"] == sid)["viewers"] == 1
    assert len(r["sessions"]) >= 1
    db = SessionLocal(); cid = db.query(M.Conv.id).limit(1).scalar()      # 26 Dec: what I wrote in Hush is counted (not only the small old chat); a message I took back is not
    db.add(M.ChatMsg(conv_id=cid, sender="usr_riya", text="one")); db.add(M.ChatMsg(conv_id=cid, sender="usr_riya", text="", deleted=True)); db.commit(); db.close()
    assert client.get("/me/privacy/dashboard", headers=riya).json()["data"]["chatMessages"] == r["data"]["chatMessages"] + 1
    assert client.get("/me/privacy/dashboard").status_code == 401
