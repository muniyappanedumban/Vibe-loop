from app.db import SessionLocal
from app import models as M
from app import ledger as L
from app import models_recon as R
from app.routes_money import mark_paid
from tests.conftest import login

H, DAY = 3_600_000, 86_400_000


def money(c, admin):
    c.put("/admin/money/settings", json={"money": True, "tips": True, "platformFees": True, "holdDays": 0}, headers=admin)

def order(payer, creator, amount=1000, kind="tip", at=None):
    db = SessionLocal(); o = M.Order(id=M.nid("ord"), user_id=payer, kind=kind, ref_id="x", creator_id=creator, amount=amount, provider="razorpay", test_mode=False)
    db.add(o); db.commit(); mark_paid(db, o.id, "razorpay")
    if at: o.paid_at = at
    db.commit(); oid = o.id; db.close(); return oid

def flags(c, admin, **q): return c.get("/admin/risk/flags", params=q, headers=admin).json()


def test_velocity_and_dedupe(client, admin, riya):
    money(client, admin)
    client.put("/admin/risk/settings", json={"velocityOrdersPerHour": 3}, headers=admin)
    for _ in range(3): order("u4", "usr_riya")
    assert client.post("/admin/risk/scan", headers=riya).status_code == 403
    r = client.post("/admin/risk/scan", headers=admin).json()
    assert r["byKind"].get("payment_velocity") == 1
    assert client.post("/admin/risk/scan", headers=admin).json()["newFlags"] == 0  # same day → deduped
    f = flags(client, admin, kind="payment_velocity")[0]
    assert f["subjectId"] == "u4" and f["evidence"]["ordersLastHour"] == 3


def test_circular_tipping_auto_holds_and_dismiss_releases(client, admin, riya):
    money(client, admin)
    order("u4", "usr_riya"); order("usr_riya", "u4")
    r = client.post("/admin/risk/scan", headers=admin).json()
    assert r["byKind"]["circular_money"] == 2 and r["autoHolds"] == 2
    assert client.get("/admin/ledger/creators/usr_riya", headers=admin).json()["onHold"] is True
    f = next(x for x in flags(client, admin, kind="circular_money") if x["subjectId"] == "usr_riya")
    assert f["action"] == "auto_hold"
    client.post(f"/admin/risk/flags/{f['id']}/resolve", json={"action": "dismiss", "note": "siblings, legit"}, headers=admin)
    assert client.get("/admin/ledger/creators/usr_riya", headers=admin).json()["onHold"] is False
    s = client.get("/admin/risk/summary", headers=admin).json()
    assert s["riskHolds"] == 1 and s["open"]["high"] == 1  # the other side still open + held


def test_creator_refund_ratio_and_repeat_refunds(client, admin):
    money(client, admin)
    client.put("/admin/risk/settings", json={"creatorRefundMinSales": 3, "creatorRefundRatio": 0.5, "repeatRefunds30d": 2, "autoHoldOnHigh": False}, headers=admin)
    oids = [order("u4", "u1") for _ in range(4)]
    db = SessionLocal()
    for oid in oids[:2]: db.add(R.Refund(order_id=oid, amount=1000, status="processed", requested_by="t"))
    db.commit(); db.close()
    r = client.post("/admin/risk/scan", headers=admin).json()
    assert r["byKind"]["creator_refunds"] == 1 and r["byKind"]["repeat_refunds"] == 1 and r["autoHolds"] == 0


def test_shared_device_and_new_account_spike(client, admin):
    money(client, admin)
    client.put("/admin/risk/settings", json={"newAccountEarnings": 5000, "autoHoldOnHigh": False}, headers=admin)
    db = SessionLocal()
    for uid in ("u4", "u5"): db.add(M.AuthSession(user_id=uid, device_id="dev-shared-1"))
    u5 = db.get(M.User, "u5"); u5.created_at = M.now_ms() - DAY; db.commit(); db.close()
    order("u4", "u5", amount=10000)
    r = client.post("/admin/risk/scan", headers=admin).json()
    assert r["byKind"]["shared_device"] == 1 and r["byKind"]["earnings_spike"] >= 1


def test_fake_engagement_and_suspend(client, admin, riya):
    client.put("/admin/risk/settings", json={"fakeEngagementMinReactions": 3}, headers=admin)
    pid = client.post("/posts", json={"kind": "thought", "text": "boost me"}, headers=riya).json()["id"]
    db = SessionLocal()
    for i in range(4):
        db.add(M.User(id=f"bot{i}", email=f"bot{i}@x.test", handle=f"@bot{i}", name=f"Bot {i}", role="fan", hue=1, password_hash="x", created_at=M.now_ms() - H))
        db.flush(); db.add(M.PostReaction(user_id=f"bot{i}", post_id=pid, key="heart"))
    db.commit(); db.close()
    r = client.post("/admin/risk/scan", headers=admin).json()
    assert r["byKind"]["fake_engagement"] == 1
    f = flags(client, admin, kind="fake_engagement")[0]
    assert f["evidence"]["authorId"] == "usr_riya"
    assert client.post(f"/admin/risk/flags/{f['id']}/resolve", json={"action": "suspend", "note": "bought likes"}, headers=admin).json()["status"] == "confirmed"
    db = SessionLocal(); assert db.get(M.User, "usr_riya").suspended; db.close()


def test_settings_validation(client, admin):
    assert client.put("/admin/risk/settings", json={"bogus": 1}, headers=admin).status_code == 400
    assert client.put("/admin/risk/settings", json={"creatorRefundRatio": 2}, headers=admin).status_code == 400
    assert client.put("/admin/risk/settings", json={"scanEveryMin": 1}, headers=admin).status_code == 400
    assert client.put("/admin/risk/settings", json={"enabled": False}, headers=admin).json()["enabled"] is False
