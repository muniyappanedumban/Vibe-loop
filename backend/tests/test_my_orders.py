"""EM-17-110/111/113: the payer's own orders — status from the server only, receipt, retry reuses the same order."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def mk(uid: str, status: str = "created", age_ms: int = 0, amount: int = 4900, kind: str = "tip") -> str:
    with SessionLocal() as db:
        o = M.Order(user_id=uid, kind=kind, ref_id="x", amount=amount, currency="INR", provider="razorpay", pay_url="https://rzp.example/p",
                    status=status, at=M.now_ms() - age_ms, paid_at=M.now_ms() if status == "paid" else None)
        db.add(o); db.commit(); return o.id


def me(c, h): return c.get("/me", headers=h).json()["id"]


def test_history_status_receipt_and_isolation(client, riya):
    uid = me(client, riya)
    with SessionLocal() as db: db.merge(M.KV(ns="legal", key="settings", value={"supportEmail": "help@example.test"})); db.commit()
    pend, paid, failed = mk(uid), mk(uid, "paid", amount=9900), mk(uid, "failed")
    old = mk(uid, age_ms=2 * 86_400_000)
    r = client.get("/me/orders", headers=riya).json()["orders"]
    by = {o["id"]: o for o in r}
    assert by[pend]["status"] == "pending" and by[pend]["canRetry"]
    assert by[paid]["status"] == "paid" and not by[paid]["canRetry"]
    assert by[failed]["status"] == "failed" and by[failed]["restartRoute"] == "CashFlow"      # a page the app has; "Money" was none
    assert by[old]["status"] == "pending" and not by[old]["canRetry"]
    assert [o["id"] for o in client.get("/me/orders?status=paid", headers=riya).json()["orders"]] == [paid]
    d = client.get(f"/me/orders/{paid}", headers=riya).json()
    assert d["receipt"]["paidTotal"] == 9900 and d["receipt"]["isTaxInvoice"] is False and d["support"] == "help@example.test"
    assert client.get(f"/me/orders/{pend}", headers=riya).json()["receipt"] is None
    # someone else's order looks exactly like a missing one
    other = login(client, "admin@vibeloop.app")
    assert client.get(f"/me/orders/{paid}", headers=other).status_code == 404
    assert client.post(f"/me/orders/{pend}/retry", headers=other).status_code == 404
    assert paid not in {o["id"] for o in client.get("/me/orders", headers=other).json()["orders"]}
    assert client.get("/me/orders").status_code == 401


def test_staff_can_limit_how_often_a_payment_is_opened_again(client, riya):
    pend = mk(me(client, riya)); go = lambda: client.post(f"/me/orders/{pend}/retry", headers=riya).status_code
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="payTimes", value={"tip": {"tries": 2}})); db.commit()
    assert [go() for _ in range(3)] == [200, 200, 409]
    client.get(f"/me/orders/{pend}", headers=riya); assert go() == 409      # asking the gateway doesn't start the count again
    with SessionLocal() as db: assert db.get(M.Order, pend).status == "created"

def test_retry_reopens_same_order_only(client, riya):
    uid = me(client, riya)
    pend, paid, failed, old = mk(uid), mk(uid, "paid"), mk(uid, "failed"), mk(uid, age_ms=2 * 86_400_000)
    with SessionLocal() as db: before = db.query(M.Order).count()
    r = client.post(f"/me/orders/{pend}/retry", headers=riya)
    assert r.status_code == 200 and r.json()["orderId"] == pend and r.json()["payUrl"] == "https://rzp.example/p"
    for oid in (paid, failed, old): assert client.post(f"/me/orders/{oid}/retry", headers=riya).status_code == 409
    with SessionLocal() as db: assert db.query(M.Order).count() == before  # no new order, no second charge
