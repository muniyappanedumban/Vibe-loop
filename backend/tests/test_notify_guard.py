"""India-only admin spec §11 (vibeloop4): notification sandbox never sends; daily cap on social pushes, essentials uncapped."""
from app import push, models as M
from app.db import SessionLocal
from tests.test_v6 import expo  # noqa: F401
from tests.test_trust_safety import cfg

def uid(client, h): return client.get("/me", headers=h).json()["id"]

def test_sandbox_records_but_never_sends(client, admin, riya, expo):
    client.post("/push/token", headers=riya, json={"token": "ExponentPushToken[riya]", "platform": "android"})
    cfg(client, admin, {"safety": {"pushSandbox": True}})
    push._send(uid(client, riya), "comment", "Aanya commented", "nice", {})
    push._send(uid(client, riya), "message", "New message", "hi", {}, force=True)       # even forced/essential
    assert expo == []
    with SessionLocal() as db:
        assert db.query(M.PushSend).filter_by(user_id=uid(client, riya), status="sandboxed").count() == 2

def test_daily_cap_on_social_only(client, admin, riya, expo):
    client.post("/push/token", headers=riya, json={"token": "ExponentPushToken[riya]", "platform": "android"})
    cfg(client, admin, {"limits": {"pushDailyCapSocial": 2}})
    me = uid(client, riya)
    for _ in range(4): push._send(me, "comment", "social-c", "b", {})
    for _ in range(3): push._send(me, "message", "msg-m", "b", {})
    sent = [x for b in expo for x in b["json"]]      # R125: with previews OFF a Glow push carries a fixed line, not the title written here
    social_sent = [x for x in sent if x.get("body") == "New comment"]
    msgs = [x for x in sent if x.get("body") != "New comment"]
    assert len(social_sent) == 2 and len(msgs) == 3
    with SessionLocal() as db: assert db.query(M.PushSend).filter_by(user_id=me, status="capped").count() == 2

def test_money_push_has_no_financial_detail(client, riya, expo):
    client.post("/push/token", headers=riya, json={"token": "ExponentPushToken[riya]", "platform": "android"})
    push._send(uid(client, riya), "payment", "₹4,900 received from Aanya", "Order ord_123 paid via UPI", {})
    m = [x for b in expo for x in b["json"]][-1]
    assert "₹" not in m["title"] + m["body"] and "Aanya" not in m["body"] and m["channelId"] == "money"

def test_notification_types(client, riya, expo):
    t = client.get("/me/notification-types", headers=riya).json()["categories"]
    assert any(x["kind"] == "comment" and x["on"] for x in t["social"]) and any(x["kind"] == "call" and x["locked"] for x in t["calls"])
    assert client.put("/me/notification-types", headers=riya, json={"types": {"call": False}}).status_code == 400   # essentials stay on
    assert client.put("/me/notification-types", headers=riya, json={"types": {"nope": False}}).status_code == 400
    client.put("/me/notification-types", headers=riya, json={"types": {"comment": False}})
    client.post("/push/token", headers=riya, json={"token": "ExponentPushToken[riya]", "platform": "android"})
    n = len(expo); push._send(uid(client, riya), "comment", "c", "b", {}); assert len(expo) == n        # comment pushes off
    push._send(uid(client, riya), "follow", "f", "b", {}); assert len(expo) == n + 1                    # others still on

def test_a_delivered_push_still_counts(client, admin, riya, expo):
    """About 20 seconds later "sent" becomes "delivered": the limits and the statistics must still see it."""
    client.post("/push/token", headers=riya, json={"token": "ExponentPushToken[riya]", "platform": "android"}); me = uid(client, riya)
    def after(send):
        send()
        with SessionLocal() as db: n = db.query(M.PushSend).filter_by(user_id=me, status="sent").update({"status": "delivered"}); db.commit(); return n
    cfg(client, admin, {"limits": {"pushDailyCapSocial": 1}})
    assert after(lambda: push._send(me, "comment", "a", "b", {})) == 1 and after(lambda: push._send(me, "comment", "a", "b", {})) == 0
    cfg(client, admin, {"limits": {"pushDailyCapSocial": 0}})
    assert client.put("/me/push-prefs", headers=riya, json={"budgetPerHour": 1}).status_code == 200
    assert after(lambda: push._send(me, "message", "a", "b", {})) == 0      # the hour's one push went out already
    d = client.get("/admin/push/stats", headers=admin).json(); assert d["last24h"]["sent"] >= 1 and d["last24h"]["delivered"] >= 1 and d["last24h"]["heldBack"] >= 1
    assert [r["ok"] for r in d["recent"] if r["userId"] == me and r["status"] == "delivered"] == [True]

def test_calls_and_alerts_dont_use_up_the_hourly_limit(client, riya, expo):
    client.post("/push/token", headers=riya, json={"token": "ExponentPushToken[riya]", "platform": "android"}); me = uid(client, riya)
    assert client.put("/me/push-prefs", headers=riya, json={"budgetPerHour": 1}).status_code == 200
    with SessionLocal() as db: db.add_all([M.PushSend(user_id=me, kind=k, provider="expo", status="delivered") for k in ("call", "security", "reminder", "addon")]); db.commit()
    n = len(expo); push._send(me, "message", "a", "b", {}); assert len(expo) == n + 1      # the first one that counts
    push._send(me, "message", "a", "b", {}); assert len(expo) == n + 1
