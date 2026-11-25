"""Glow activity notices + push v2 (categories, prefs, channels, receipts)."""
import pytest
from app import push
from app import models as M
from app.db import SessionLocal
from tests.test_v6 import u, expo, FakeResp  # noqa: F401


def notices(client, h, kind=None):
    return [n for n in client.get("/notices", headers=h).json()["items"] if kind is None or n["kind"] == kind]


def mkpost(client, h, text="hello world"):
    r = client.post("/posts", headers=h, json={"kind": "thought", "text": text}); assert r.status_code == 200, r.text; return r.json()


def test_reaction_comment_reply_mention_follow(client, riya):
    a1, a3 = u(client, "u1"), u(client, "u3")
    p = mkpost(client, riya)
    client.post(f"/posts/{p['id']}/react", headers=a1, json={"key": "heart"})
    n = notices(client, riya, "reaction"); assert n and "reacted to your Drop" in n[0]["title"] and n[0]["params"]["id"] == p["id"]
    c = client.post(f"/posts/{p['id']}/comments", headers=a1, json={"text": "love this"}).json()["comment"]["id"]
    assert any("commented on your Drop" in x["title"] for x in notices(client, riya, "comment"))
    h3 = client.get("/me", headers=a3).json()["handle"].lstrip("@")
    client.post(f"/posts/{p['id']}/comments", headers=riya, json={"text": f"thanks! cc @{h3}", "replyTo": c})
    assert any("replied to your comment" in x["title"] for x in notices(client, a1, "comment"))
    assert any("mentioned you in a comment" in x["title"] for x in notices(client, a3, "mention"))
    client.post(f"/comments/{c}/like", headers=riya)
    assert any("liked your comment" in x["title"] for x in notices(client, a1, "like"))
    client.post("/edges/follow/usr_riya", headers=a3)
    assert any("started following you" in x["title"] for x in notices(client, riya, "follow"))


def test_no_self_blocked_or_opted_out(client, riya):
    a1 = u(client, "u1")
    p = mkpost(client, riya)
    before = len(notices(client, riya))
    client.post(f"/posts/{p['id']}/react", headers=riya, json={"key": "fire"})            # own post
    db = SessionLocal(); db.add(M.Edge(user_id="usr_riya", kind="block", target="u1")); db.commit(); db.close()
    client.post(f"/posts/{p['id']}/comments", headers=a1, json={"text": "hi"})             # blocked → no notice (may 404)
    assert len(notices(client, riya)) == before
    db = SessionLocal(); x = db.get(M.User, "u3"); x.settings = {**(x.settings or {}), "activity": {"follow": False}}; db.commit(); db.close()
    client.post("/edges/follow/u3", headers=riya)
    assert notices(client, u(client, "u3"), "follow") == []


def test_push_categories_prefs_and_channel(client, riya, expo):
    a1 = u(client, "u1")
    client.post("/push/token", headers=riya, json={"token": "ExponentPushToken[riya]", "platform": "android"})
    p = mkpost(client, riya)
    client.post(f"/posts/{p['id']}/react", headers=a1, json={"key": "heart"})
    m = [x for b in expo for x in b["json"] if x["data"]["kind"] == "reaction"]
    assert m and m[0]["channelId"] == "social" and m[0]["data"]["route"] == "PostDetail"
    assert client.put("/me/push-prefs", headers=riya, json={"social": False}).json()["categories"]["social"] is False
    n = len(expo)
    client.post(f"/posts/{p['id']}/comments", headers=a1, json={"text": "nice"})
    assert len(expo) == n                                                           # social off → no push (notice still there)
    assert notices(client, riya, "comment")
    assert client.get("/me/push-prefs", headers=riya).json()["categories"] == {"messages": True, "calls": True, "social": False, "money": True, "location": True, "account": True}


def test_receipts_mark_delivered_or_failed(client, riya, monkeypatch):
    db = SessionLocal()
    a = M.PushSend(user_id="usr_riya", kind="test", provider="expo", status="sent", error="")
    b = M.PushSend(user_id="usr_riya", kind="test", provider="expo", status="sent", error="")
    db.add_all([a, b, M.PushToken(token="ExponentPushToken[gone]", user_id="usr_riya", platform="android", provider="expo")]); db.commit(); ia, ib = a.id, b.id; db.close()
    monkeypatch.setattr(push.httpx, "request", lambda *a_, **k: FakeResp(200, {"data": {"t1": {"status": "ok"}, "t2": {"status": "error", "details": {"error": "DeviceNotRegistered"}}}}))
    push._receipts([(ia, "t1", "ExponentPushToken[x]"), (ib, "t2", "ExponentPushToken[gone]")], {})
    db = SessionLocal()
    assert db.get(M.PushSend, ia).status == "delivered" and db.get(M.PushSend, ib).status == "failed" and db.get(M.PushSend, ib).error == "DeviceNotRegistered"
    assert db.get(M.PushToken, "ExponentPushToken[gone]") is None; db.close()
