import datetime as dt
from app.db import SessionLocal
from app import models as M
from app.routes_money import mark_paid
from tests.conftest import login


def money_on(c, admin, **x):
    verified_kyc()
    assert c.put("/admin/money/settings", json={"money": True, "tips": True, "store": True, "platformFees": True, "feePercent": 8.0, "holdDays": 0, **x}, headers=admin).status_code == 200

def paid_order(amount, creator="usr_riya", kind="tip", provider="razorpay"):
    db = SessionLocal(); o = M.Order(id=M.nid("ord"), user_id="u4", kind=kind, ref_id="x", creator_id=creator, amount=amount, provider=provider, test_mode=False)
    db.add(o); db.commit(); mark_paid(db, o.id, provider); db.commit(); oid = o.id; db.close(); return oid

def payout(c, riya, rupees):
    t = c.post("/approvals", headers=riya, json={"action": "payout", "payload": f"{rupees:g}"}).json()["token"]
    return c.post("/payouts", headers=riya, json={"amount": rupees, "approvalToken": t})

def decide(c, admin, pid, decision):
    at = c.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{pid}:{decision}"}).json()["token"]
    return c.post(f"/admin/payouts/{pid}/decide", headers=admin, json={"decision": decision, "approvalToken": at}).json()


def test_payout_lifecycle_on_ledger(client, riya, admin):
    money_on(client, admin)
    paid_order(100000)  # ₹1000 tip → creator ₹920 after the 8% fallback fee
    assert client.get("/me/earnings", headers=riya).json()["available"] == 92000
    assert payout(client, riya, 1000).status_code == 400  # more than available
    p = payout(client, riya, 600).json()
    e = client.get("/me/earnings", headers=riya).json()
    assert e["available"] == 32000 and e["payoutRequested"] == 60000
    assert client.post(f"/admin/payouts/{p['id']}/paid", headers=admin, json={"reference": "UTR123"}).status_code == 409  # not approved yet
    decide(client, admin, p["id"], "approved")
    assert client.post(f"/admin/payouts/{p['id']}/paid", headers=riya, json={"reference": "UTR123"}).status_code == 403
    r = client.post(f"/admin/payouts/{p['id']}/paid", headers=admin, json={"reference": "UTR123"}).json()
    assert r["status"] == "paid" and r["reference"] == "UTR123"
    e = client.get("/me/earnings", headers=riya).json()
    assert e["available"] == 32000 and e["paid"] == 60000 and e["payoutRequested"] == 0
    # a bounced transfer returns the money
    client.post(f"/admin/payouts/{p['id']}/failed", headers=admin, json={"reason": "bank rejected"})
    assert client.get("/me/earnings", headers=riya).json()["available"] == 92000


def test_rejected_payout_and_hold(client, riya, admin):
    money_on(client, admin)
    paid_order(100000)
    p = payout(client, riya, 500).json()
    decide(client, admin, p["id"], "rejected")
    assert client.get("/me/earnings", headers=riya).json()["available"] == 92000
    client.post("/admin/ledger/holds", headers=admin, json={"creatorId": "usr_riya", "hold": True, "reason": "review"})
    assert payout(client, riya, 500).status_code == 403


def test_liability_statement_settlement(client, riya, admin):
    money_on(client, admin)
    o1 = paid_order(100000)
    o2 = paid_order(50000, provider="cashfree", kind="product")
    r = client.post("/admin/money/refunds", json={"orderId": o2, "amount": 10000}, headers=admin).json()
    client.put(f"/admin/money/refunds/{r['id']}", json={"status": "processed", "providerRef": "rf"}, headers=admin)
    payout(client, riya, 500)
    li = client.get("/admin/books/liability", headers=admin).json()
    row = next(x for x in li["creators"] if x["creatorId"] == "usr_riya")
    assert row["payoutRequested"] == 50000 and row["owed"] == 92000 + 46000 - 9200 and row["available"] == row["owed"] - 50000
    csv = client.get("/admin/books/liability?format=csv", headers=admin)
    assert csv.headers["content-type"].startswith("text/csv") and "usr_riya" in csv.text
    st = client.get("/me/earnings/statement", headers=riya).json()
    assert st["opening"] == 0 and st["totalsByKind"]["tip"] == 92000 and st["totalsByKind"]["payout"] == -50000
    assert st["closing"] == 92000 + 46000 - 9200 - 50000
    assert client.get("/me/earnings/statement?month=2026-13", headers=riya).status_code == 400
    assert "orderId" in client.get("/me/earnings/statement?format=csv", headers=riya).text
    assert client.get("/admin/books/statements/usr_riya", headers=riya).status_code == 403
    now = M.now_ms()
    s = client.get(f"/admin/books/settlement?fromMs={now - 86400000}&toMs={now + 1000}", headers=admin).json()
    rows = {x["orderId"]: x for x in s["rows"]}
    assert rows[o1]["creatorShare"] == 92000 and rows[o1]["platformNet"] == 8000
    assert rows[o2]["refunded"] == 10000 and rows[o2]["creatorShare"] == 46000 - 9200
    assert client.get(f"/admin/books/settlement?fromMs={now - 86400000}&toMs={now + 1000}&provider=razorpay", headers=admin).json()["orders"] == 1


def test_money_me_income_from_ledger(client, riya, admin):
    money_on(client, admin)
    paid_order(100000)
    inc = client.get("/money/me", headers=riya).json()["income"]
    assert inc["tips"] == 100000 and inc["fees"] == 8000 and inc["net"] == 92000 and inc["balance"]["available"] == 92000


def verified_kyc(uid="usr_riya"):
    """Payout requests need verified KYC (money/kyc.required)."""
    from app.payouts import CreatorKyc
    from app import crypto_store as C
    db = SessionLocal(); db.merge(CreatorKyc(creator_id=uid, legal_name="Test Creator", pan_enc=C.encrypt("ABCDE1234F"), vpa_enc=C.encrypt("test@upi"), status="verified")); db.commit(); db.close()
