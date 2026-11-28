"""EM-17-114/115: the payer asks for a refund; finance approves (existing refund path) or rejects with a reason."""
from app.db import SessionLocal
from app import models as M
from app.routes_money import mark_paid
from tests.conftest import login
from tests.test_earn import on, fake_provider  # noqa: F401


def paid_tip(client, admin, payer):
    on(client, admin)
    o = client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=payer).json()
    with SessionLocal() as db: mark_paid(db, o["orderId"], "razorpay"); db.commit()
    return o["orderId"]


def test_request_approve_and_status(client, admin, riya):
    fan = login(client, "u4@demo.vibeloop.app")
    oid = paid_tip(client, admin, fan)
    assert client.post("/me/refund-requests", headers=riya, json={"orderId": oid, "reason": "accidental"}).status_code == 404  # not your order
    r = client.post("/me/refund-requests", headers=fan, json={"orderId": oid, "reason": "accidental", "note": "tapped twice"}).json()
    assert r["status"] == "requested" and r["reason"] == "accidental"
    assert client.post("/me/refund-requests", headers=fan, json={"orderId": oid, "reason": "other"}).status_code == 409  # one open request
    assert client.post(f"/admin/money/refund-requests/{r['id']}/approve", headers=fan, json={}).status_code == 403
    q = client.get("/admin/money/refund-requests", headers=admin).json(); assert q[0]["note"] == "tapped twice"
    a = client.post(f"/admin/money/refund-requests/{r['id']}/approve", headers=admin, json={}).json()
    assert a["status"] == "approved" and a["refund"]["amount"] == 5000
    mine = client.get("/me/refund-requests", headers=fan).json()[0]
    assert mine["status"] == "approved" and "returned" in mine["message"]
    assert client.post(f"/admin/money/refund-requests/{r['id']}/approve", headers=admin, json={}).status_code == 409


def test_reject_window_and_settings(client, admin, riya):
    fan = login(client, "u4@demo.vibeloop.app")
    oid = paid_tip(client, admin, fan)
    r = client.post("/me/refund-requests", headers=fan, json={"orderId": oid, "reason": "not_as_described"}).json()
    assert client.post(f"/admin/money/refund-requests/{r['id']}/reject", headers=admin, json={"reason": "no"}).status_code == 422
    x = client.post(f"/admin/money/refund-requests/{r['id']}/reject", headers=admin, json={"reason": "Tips aren't refundable after delivery"}).json()
    assert x["status"] == "rejected" and "Not approved" in client.get("/me/refund-requests", headers=fan).json()[0]["message"]
    oid2 = paid_tip(client, admin, fan)
    with SessionLocal() as db: db.get(M.Order, oid2).paid_at = M.now_ms() - 10 * 86_400_000; db.commit()
    assert "within 7 days" in client.post("/me/refund-requests", headers=fan, json={"orderId": oid2, "reason": "other"}).json()["detail"]
    client.put("/admin/money/refund-requests/settings", headers=admin, json={"windowDays": 30})
    assert client.post("/me/refund-requests", headers=fan, json={"orderId": oid2, "reason": "other"}).status_code == 200
