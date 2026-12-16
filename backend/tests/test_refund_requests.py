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


def test_parts_of_payments_can_be_paused(client, admin, riya):
    fan = login(client, "u4@demo.vibeloop.app"); oid = paid_tip(client, admin, fan)
    def put(what, on, h=admin): return client.put("/admin/money/pauses", headers=h, json={"what": what, "paused": on, "reason": "for the test"}).status_code
    tip = lambda: client.post("/money/tips", json={"to": "usr_riya", "amount": 7000}, headers=fan)  # noqa: E731
    ask = lambda: client.post("/me/refund-requests", headers=fan, json={"orderId": oid, "reason": "accidental"}).status_code  # noqa: E731
    look = lambda: client.get(f"/me/invoices/{oid}", headers=fan).status_code  # noqa: E731
    assert put("purchases", True, riya) == 403 and look() == 200
    try:
        for w in ("purchases", "refundRequests", "receipts"): assert put(w, True) == 200
        assert tip().status_code == 409 and "paused" in tip().json()["detail"] and ask() == 409 and look() == 409
        assert client.get("/me/invoices", headers=fan).status_code == 200                # the list stays
        assert [x["what"] for x in client.get("/admin/money/pauses", headers=admin).json() if x["paused"]] == ["purchases", "refundRequests", "receipts"]
    finally:
        for w in ("purchases", "refundRequests", "receipts"): put(w, False)
    assert tip().status_code == 200 and ask() == 200 and look() == 200

def test_renewals_pause_on_their_own(client, admin):
    import pytest
    from fastapi import HTTPException
    from app import money_pauses as P
    with SessionLocal() as db:
        db.merge(M.KV(ns="money", key="pauses", value={"renewals": {}})); db.flush()
        P.check_order(db, "subscription", ""); P.check_order(db, "tip", "renewal:x")
        with pytest.raises(HTTPException): P.check_order(db, "subscription", "renewal:sub_1")
        db.rollback()


def test_a_request_is_paid_back_once(client, admin):
    from tests.test_makerchecker import finance_staff, on as two_people
    fan = login(client, "u4@demo.vibeloop.app"); oid = paid_tip(client, admin, fan); two_people(client, admin, refundAbove=1000); fin = finance_staff(client)
    rid = client.post("/me/refund-requests", headers=fan, json={"orderId": oid, "reason": "accidental"}).json()["id"]; url = f"/admin/money/refund-requests/{rid}/approve"
    ask = client.post(url, headers=admin, json={"amount": 2000}); assert ask.status_code == 202
    assert client.get("/admin/money/refund-requests", headers=admin).json()[0]["waiting"] is True
    assert client.post(url, headers=admin, json={"amount": 2000}).status_code == 409                      # one at a time
    done = client.post(f"/admin/approvals/requests/{ask.json()['request']['id']}/approve", headers=fin, json={"note": "checked"}).json(); assert done["status"] == "executed", done
    assert client.get("/me/refund-requests", headers=fan).json()[0]["status"] == "approved"                # closed with the refund
    assert client.post(url, headers=admin, json={"amount": 2000}).status_code == 409 and len(client.get(f"/admin/money/refunds?orderId={oid}", headers=admin).json()) == 1

def test_refunded_by_hand_closes_the_request(client, admin):
    fan = login(client, "u4@demo.vibeloop.app"); oid = paid_tip(client, admin, fan)
    client.post("/me/refund-requests", headers=fan, json={"orderId": oid, "reason": "accidental"})
    assert client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "by hand"}).status_code == 200
    assert client.get("/me/refund-requests", headers=fan).json()[0]["status"] == "approved"

def test_two_requests_at_the_same_moment_make_one_ticket(client, admin):
    from tests.test_unclear_races import together
    fan = login(client, "u4@demo.vibeloop.app")
    for _ in range(4):
        oid = paid_tip(client, admin, fan); ask = lambda: client.post("/me/refund-requests", headers=fan, json={"orderId": oid, "reason": "accidental"}).status_code      # noqa: B023,E731
        assert sorted(together(ask, ask, ask)) == [200, 409, 409]
        with SessionLocal() as db: assert db.query(M.Ticket).filter_by(category="refund", target_id=oid).count() == 1
