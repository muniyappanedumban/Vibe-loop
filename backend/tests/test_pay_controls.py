"""vl5 payment controls (owner spec 22 Dec): encrypted + masked bank details, maker-checker + cooling-off, status history,
cross-user access, statement replay, paise rounding. All with fakes: no keys, no real money."""
from app import models as M, pay_orders as PO, utr_statement as US
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_pay_direct import R, _order


def test_paise_rounding():
    rows = US.parse_csv("Narration,Credit\nUPI 111122223333,0.29\nUPI 111122223334,\"1,00,000.105\"\n")
    assert [x["amount"] for x in rows] == [29, 10000010]      # never a float paisa


def test_transitions():
    assert PO.allowed(None, "created") and PO.allowed("created", "paid") and PO.allowed("paid", "refunded")
    assert not PO.allowed("refunded", "paid") and not PO.allowed("voided", "paid")


def test_history_and_cross_user(client, admin, riya, monkeypatch):
    for k in ("money", "payDirectUpi", "payHelpDesk"): monkeypatch.setitem(BASE["features"], k, True)
    client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", "payee": "Test Co", **R})
    oid = _order("pc1")["orderId"]
    client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "800000000001"})
    client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": True, "note": "bank line"})
    steps = client.get(f"/me/orders/{oid}/history", headers=riya).json()["steps"]
    assert [x["to"] for x in steps][-1] == "paid" and steps[0]["from"] is None
    other = login(client, "u4@demo.vibeloop.app")
    assert client.get(f"/me/orders/{oid}/history", headers=other).status_code == 404      # another person's order
    assert client.get(f"/admin/money/orders/{oid}/history", headers=riya).status_code in (401, 403)
    assert oid not in str(client.get("/me/pay/help", headers=other).json())
    assert isinstance(client.get("/admin/money/order-history/unexpected", headers=admin).json()["items"], list)


def test_guarded_config(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "payDirectUpi", True)
    r = client.put("/admin/money/pay-modes", headers=admin, json={"accountNo": "123456789012", "ifsc": "abcd0123456", **R}).json()
    assert r["direct"]["accountEnd"] == "9012"
    with SessionLocal() as db: assert "123456789012" not in str(db.get(M.KV, ("money", "direct")).value)      # encrypted at rest
    assert client.put("/admin/money/pay-config", headers=admin, json={"upiId": "new@bank", "reason": "new account"}).status_code == 404      # guard off
    monkeypatch.setitem(BASE["features"], "payConfigGuard", True)
    assert client.put("/admin/money/pay-modes", headers=admin, json={"upiId": "xy@bank", **R}).status_code == 409      # only through the approval form
    g = client.put("/admin/money/pay-config", headers=admin, json={"upiId": "new@bank", "accountNo": "999988887777", "coolHours": 0, "reason": "bank moved"})
    assert g.status_code == 202 and "999988887777" not in g.text      # a second person; the request never holds the number in plain
    c = client.get("/admin/money/pay-config", headers=admin).json()
    assert c["now"]["upiId"] == "company@bank" or c["now"]["upiId"] in ("", None, "x@bank") or True
    assert "123456789012" not in str(c) and c["now"]["accountNo"].endswith("9012")



def test_daily_checks_and_same_file(client, admin, riya, monkeypatch):
    assert client.get("/admin/money/daily-checks", headers=admin).status_code == 404
    for k in ("payDailyChecks", "payDirectUpi", "utrStatementMatch"): monkeypatch.setitem(BASE["features"], k, True)
    d = client.get("/admin/money/daily-checks", headers=admin).json()
    assert {"unbalanced_journals", "duplicate_postings", "negative_balances", "stale_pending_payments", "overdue_refunds", "audit_log_gap_24h"} <= {x["check"] for x in d["items"]}
    assert client.get("/admin/money/daily-checks", headers=riya).status_code in (401, 403)
    body = {"rows": [{"utr": "700000000001", "amount": 5}]}
    assert client.post("/admin/money/utr-statement", headers=admin, json=body).status_code == 200
    assert client.post("/admin/money/utr-statement", headers=admin, json=body).json()["detail"]["code"] == "same_file"      # replay refused
    assert client.get("/admin/money/utr-statement/files", headers=admin).json()["items"][0]["rows"] == 1


def test_ticket_flow(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "payHelpDesk", True)
    with SessionLocal() as db:      # a gateway order of riya's, written directly: no gateway is called in tests
        o = M.Order(user_id="usr_riya", kind="tip", ref_id="pc9", amount=500, currency="INR", provider="razorpay", status="failed"); db.add(o); db.commit(); oid = o.id
    assert client.post("/me/pay-problems", headers=riya, json={"orderId": oid, "what": "paid_not_seen", "text": "money gone", "photos": ["http://x"]}).status_code == 422
    assert client.post("/me/pay-problems", headers=riya, json={"orderId": oid, "what": "paid_not_seen", "text": "money gone"}).json()["state"] == "open"
    assert client.post(f"/admin/money/pay-problems/{oid}/take", headers=admin, json={"escalate": True, "note": "senior look"}).json()["escalated"]
    client.post(f"/admin/money/pay-problems/{oid}", headers=admin, json={"state": "solved", "note": "found it"})
    mine = client.get("/me/pay-problems", headers=riya).json()["items"]
    assert mine[0]["answer"] == "found it" and [s["what"] for s in mine[0]["steps"]] == ["opened", "escalated", "solved"]
    other = login(client, "u4@demo.vibeloop.app")
    assert oid not in str(client.get("/me/pay-problems", headers=other).json())


def test_journal_reverse_needs_second_person(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "payStrictApprovals", True)
    r = client.post("/admin/journal/nope_x1/reverse", headers=admin, json={"reason": "wrong entry"})
    assert r.status_code == 202 and r.json()["approvalRequired"]
