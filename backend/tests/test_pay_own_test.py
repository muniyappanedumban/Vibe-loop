"""One real rupee to our own UPI ID by finance (owner, 27 Dec), and the end of a payment there that nobody paid."""
from sqlalchemy import func, select
from app import journal as J, models as M, pay_direct as PD, statements as ST
from app.db import SessionLocal
from tests.test_pay_day_one import UPI, add_upi, day      # noqa: F401
from tests.test_pay_direct import _order, on      # noqa: F401

T = "/admin/money/upi-test"
def ok(r): assert r.status_code == 200, r.text; return r.json()
def books():
    with SessionLocal() as db: assert J.trial_balance(db)["balanced"]; return {**{a: n for a, n in J.balances(db).items() if n}, "_profit": ST.profit_and_loss(db, 0, M.now_ms() + 86_400_000, False)["profit"]}
def moved(was): now = books(); return {a: now.get(a, 0) - was.get(a, 0) for a in {*now, *was} if now.get(a, 0) != was.get(a, 0)}
def number(oid, n=5): return f"{n}{int(oid.encode().hex(), 16) % 10**11:011d}"

def test_one_rupee_from_the_qr_to_the_refund(day, admin, riya, monkeypatch):
    c = day; was = books(); assert ok(c.get(T, headers=admin))["can"] is False and c.post(T, headers=admin, json={}).status_code == 409      # no UPI ID yet
    add_upi(c, admin); assert c.post(T, headers=riya, json={}).status_code in (401, 403) and c.get(T, headers=riya).status_code in (401, 403)
    monkeypatch.setenv("NO_PAYMENTS", "1"); assert c.post(T, headers=admin, json={}).status_code == 403 and ok(c.get(T, headers=admin))["locked"]; monkeypatch.delenv("NO_PAYMENTS")
    d = ok(c.post(T, headers=admin, json={})); t = d["test"]; oid = t["orderId"]; assert (t["amount"], t["status"], t["upiId"]) == (100, "created", UPI) and t["picture"].startswith("data:image/png")
    assert ok(c.post(T, headers=admin, json={}))["test"]["orderId"] == oid      # two taps: one payment
    assert ok(c.get("/app-config", headers=riya))["pay"]["shown"] == []      # nothing opened for people
    with SessionLocal() as db: o = db.get(M.Order, oid); assert (o.kind, o.test_mode, o.provider) == ("upi_test", True, "upi_direct") and "am=1.00" in PD.intent(db, o)["qr"]
    s = ok(c.post(T + "/utr", headers=admin, json={"utr": number(oid)}))["test"]; assert (s["check"], s["status"]) == ("waiting", "created") and "picture" not in s and moved(was) == {}      # the number alone is no money
    row = next(x for x in ok(c.get("/admin/money/utr-checks", headers=admin))["items"] if x["orderId"] == oid); assert row["kind"] == "upi_test"
    ok(c.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": False, "note": "not in the bank"})); assert ok(c.get(T, headers=admin))["test"]["check"] == "refused" and moved(was) == {}
    ok(c.post(T + "/utr", headers=admin, json={"utr": number(oid, 6)})); ok(c.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": True, "note": "seen in the bank"}))
    assert ok(c.get(T, headers=admin))["test"]["status"] == "paid" and moved(was) == {"bank": 100, "to_give_back": -100}      # real money, owed back: no income, no GST
    with SessionLocal() as db: e = db.scalar(select(J.JournalEntry).where(J.JournalEntry.ref == oid)); assert "TEST" in e.memo and e.test_mode is False
    trial = ok(c.get("/admin/money/live", headers=admin))["trial"]; assert (trial["gateway"], trial["reference"], trial["ok"]) == ("upi", oid, True)
    b = ok(c.get(f"/me/invoices/{oid}", headers=admin)); assert b["testMode"] is True and "tax" not in b
    r = ok(c.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "test over"})); ok(c.put(f"/admin/money/refunds/{r['id']}", headers=admin, json={"status": "processed", "note": "sent by hand", "providerRef": number(oid, 7)}))
    t = ok(c.get(T, headers=admin))["test"]; assert (t["status"], t["back"]) == ("refunded", 100) and moved(was) == {}
    assert not [x for x in ok(c.post("/admin/money/reconcile", headers=admin))["issues"] if x.get("orderId") == oid and x.get("severity") == "error"]
    assert ok(c.post(T, headers=admin, json={}))["test"]["orderId"] != oid      # and once more
    ok(c.put("/admin/money/live", headers=admin, json={"on": False})); assert c.post(T, headers=admin, json={}).status_code == 409      # "Stop all payments" holds here too

def test_an_open_payment_ends_after_the_admins_hours(client, admin, riya, on):
    c = client; ok(c.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", "payee": "Test Co", "reason": "test of the end"}))
    ok(c.put("/admin/money/settings", headers=admin, json={"ownUpiHours": 5, "money": True}))      # saving writes the stored switches again: in this test money is on; assert ok(c.get("/admin/money/settings", headers=admin))["ownUpiHours"] == 5 and c.put("/admin/money/settings", headers=admin, json={"ownUpiHours": 0}).status_code in (400, 422)
    status = lambda i: next(iter(ok(c.get(f"/me/orders/{i}", headers=riya)).get(k) for k in ("phase",)))      # noqa: E731
    def older(i, h):
        with SessionLocal() as db: db.get(M.Order, i).at -= h * 3_600_000; db.commit()
    def sweep():
        with SessionLocal() as db: PD.close_old(db)
    try:
        a, b, z = (_order(f"end{n}")["orderId"] for n in range(3)); older(a, 4); sweep(); assert status(a) == "unpaid"      # not yet
        older(b, 9); ok(c.post(f"/me/orders/{b}/utr", headers=riya, json={"utr": number(b)})); older(a, 2); sweep(); assert (status(a), status(b)) == ("expired", "utr")      # a number that waits for us never ends
        ok(c.post(f"/admin/money/utr-checks/{b}", headers=admin, json={"ok": False, "note": "not in the bank"})); sweep(); assert status(b) == "utr_refused"      # told a moment ago: the hours begin again
        assert _order("end0")["orderId"] != a      # the same thing can be bought anew
        ok(c.post(f"/me/orders/{a}/utr", headers=riya, json={"utr": number(a)})); r = ok(c.post(f"/admin/money/utr-checks/{a}", headers=admin, json={"ok": False, "came": 40, "note": "another amount"})); assert r["state"] == "other_amount" and status(a) == "owed"      # late, and too little: it goes back
        older(z, 9); sweep(); ok(c.post(f"/me/orders/{z}/utr", headers=riya, json={"utr": number(z)})); ok(c.post(f"/admin/money/utr-checks/{z}", headers=admin, json={"ok": False, "note": "not in the bank"}))
        assert z in {x["orderId"] for x in ok(c.get("/admin/money/utr-checks?state=refused", headers=admin))["items"]}; ok(c.post(f"/admin/money/utr-checks/{z}", headers=admin, json={"ok": True, "note": "found now"})); assert status(z) == "paid"
    finally: ok(c.put("/admin/money/settings", headers=admin, json={"ownUpiHours": 72, "money": False}))
