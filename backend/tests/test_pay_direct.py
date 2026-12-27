"""Pay way per kind (owner 21 Dec): the company's UPI ID with a UTR that finance checks. OFF: every kind stays on the gateway."""
import pytest
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M, pay_direct as PD
from app.routes_money import create_order

R = {"reason": "test of the pay ways"}

@pytest.fixture
def on(monkeypatch):
    for k in ("money", "payDirectUpi"): monkeypatch.setitem(BASE["features"], k, True)      # the main money switch holds for our own UPI ID too

def _order(ref="pd1", amount=100):
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")      # the seed gives riya's address to two accounts (usr_riya_chat too): pick the one the riya fixture signs in as
        return create_order(db, u, kind="subscription", ref_id=ref, creator_id=None, amount=amount, currency="INR", provider=None, description="plan")

def test_off_or_unset_keeps_the_gateway(client, admin):
    with SessionLocal() as db: assert PD.mode(db, None, "subscription") == "gateway"
    assert client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, **R}).status_code == 200
    with SessionLocal() as db: assert PD.mode(db, None, "subscription") == "gateway"      # switch OFF

def test_company_upi_utr_and_a_finance_check(client, admin, riya, on):
    assert client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "bad", **R}).status_code == 422
    assert client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"nope": "direct"}, **R}).status_code == 422
    assert client.put("/admin/money/pay-modes", headers=riya, json={"modes": {}, **R}).status_code in (401, 403)
    with SessionLocal() as db: assert PD.mode(db, None, "subscription") == "gateway"      # no UPI ID yet
    assert client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", "payee": "Test Co", **R}).status_code == 200
    a = _order(); b = _order()
    assert a["orderId"] == b["orderId"] and a["direct"]["intent"].startswith("upi://pay?pa=company%40bank") and "am=1.00" in a["direct"]["intent"]      # ₹1 too; one order
    oid = a["orderId"]
    assert client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "12345678901x"}).status_code == 422
    assert client.post(f"/me/orders/{oid}/utr", headers=admin, json={"utr": "123456789012"}).status_code == 404      # not theirs
    _r = client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "123456789012"}); assert _r.json().get("state") == "waiting", _r.text
    assert client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "123456789013"}).status_code == 409
    assert [x["orderId"] for x in client.get("/admin/money/utr-checks", headers=admin).json()["items"]] == [oid]
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "created"      # the payer's word alone pays nothing
    assert client.post(f"/admin/money/utr-checks/{oid}", headers=riya, json={"ok": True, "note": "seen"}).status_code in (401, 403)
    assert client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": True, "note": "in the bank statement"}).json()["state"] == "paid"
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "paid"
    assert client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": True, "note": "again"}).status_code == 409
    c = _order("pd2")["orderId"]; client.post(f"/me/orders/{c}/utr", headers=riya, json={"utr": "123456789012"})
    assert client.post(f"/admin/money/utr-checks/{c}", headers=admin, json={"ok": True, "note": "same utr"}).json()["detail"]["code"] == "utr_used"
    assert client.post(f"/admin/money/utr-checks/{c}", headers=admin, json={"ok": False, "note": "not in the statement"}).json()["state"] == "refused"
    with SessionLocal() as db: assert db.get(M.Order, c).status == "created"

from tests.test_shop_orders import shop, ok, put, k  # noqa: E402,F401

def test_a_shop_order_paid_to_the_stores_own_upi(shop, monkeypatch):
    x = shop
    for f in ("shopUpi", "paySellerUpi"): monkeypatch.setitem(BASE["features"], f, True)
    ways = lambda: [w["id"] for w in ok(x.c.get("/shop/pay-ways", headers=x.buyer))]      # noqa: E731
    ok(put(x, x.dal, 1)); assert "seller_upi" not in ways()      # the admin hasn't chosen it
    ok(x.c.put("/admin/money/pay-modes", headers=x.admin, json={"modes": {"shop_order": "seller"}, **R}))
    assert "seller_upi" not in ways()      # the store has no UPI ID yet
    ok(x.c.put("/me/upi-id", headers=x.seller, json={"upiId": "selvi@bank"}))
    assert "seller_upi" in ways()
    c = ok(x.c.get("/shop/cart", headers=x.buyer)); o = ok(x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "seller_upi", "mark": c["mark"]}))
    got = ok(x.c.get(f"/shop/orders/{o['id']}/seller-upi", headers=x.buyer)); assert got["intent"].startswith("upi://pay?pa=selvi%40bank") and "am=80.00" in got["intent"]
    assert x.c.get(f"/shop/orders/{o['id']}/seller-upi", headers=x.other).status_code == 404
    from app import shop_pay as SP
    with SessionLocal() as db:
        from app.models_shop import ShopOrder as O, ShopOrderPart as P
        oo = db.get(O, o["id"]); p = db.scalars(__import__("sqlalchemy").select(P).where(P.order_id == oo.id)).first(); assert SP._cash(oo, p) == "store" and oo.pay_state != "paid"      # the store has the money; it owes our fee

def test_an_unpaid_payment_can_be_cancelled_and_never_paid_after(client, admin, riya, on):
    from app.routes_money import mark_paid
    ok(client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", **R}))
    oid = _order("pd3")["orderId"]
    assert client.post(f"/me/orders/{oid}/cancel", headers=admin, json={}).status_code == 404      # nobody else's
    assert ok(client.post(f"/me/orders/{oid}/cancel", headers=riya, json={}))["status"] == "voided"
    assert client.post(f"/me/orders/{oid}/cancel", headers=riya, json={}).status_code == 409
    with SessionLocal() as db: mark_paid(db, oid, PD.PROVIDER, 100); db.commit()
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "voided"      # money that comes anyway is an alert to give back, never "paid"
    p = _order("pd4")["orderId"]
    assert client.post(f"/admin/money/orders/{p}/void", headers=riya, json={"why": "test"}).status_code in (401, 403)
    assert ok(client.post(f"/admin/money/orders/{p}/void", headers=admin, json={"why": "buyer asked"}))["status"] == "voided"

def test_the_bank_statement_shows_which_utr_came(client, admin, riya, on):
    import datetime as dt
    ok(client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", **R}))
    oid = _order("pd5", 250)["orderId"]; ok(client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "555566667777"}))
    day = dt.date.today().isoformat()
    r = ok(client.post("/admin/money/bank-check", headers=admin, json={"rows": [{"date": day, "amount": 250, "text": "UPI/555566667777/riya"}, {"date": day, "amount": 251, "text": "UPI/555566667777"}]}))
    assert r["utrSeen"] == [{"orderId": oid, "utr": "555566667777", "amount": 250, "state": "waiting"}]
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "created"      # shown only: finance still marks it
    now = M.now_ms(); assert "555566667777" in client.get(f"/admin/money/files/utr-checks?from={now - 86_400_000}&to={now + 1000}", headers=admin).text

def test_gstr3b_adds_sales_and_takes_off_credit_notes(client, admin):
    from app.gst import TaxSnapshot as T
    with SessionLocal() as db:
        db.add_all([T(source="subscription", ref="t3b:1", gross=11800, taxable=10000, rate_bps=1800, cgst=900, sgst=900, igst=0, place_of_supply="33", test_mode=False),
                    T(source="subscription", ref="t3b:2", gross=1180, taxable=1000, rate_bps=1800, cgst=0, sgst=0, igst=180, place_of_supply="29", test_mode=False),
                    T(source="refund", ref="t3b:3", gross=-1180, taxable=-1000, rate_bps=1800, cgst=-90, sgst=-90, igst=0, place_of_supply="33", test_mode=False),
                    T(source="subscription", ref="t3b:4", gross=999, taxable=999, rate_bps=1800, cgst=1, sgst=1, igst=0, place_of_supply="33", test_mode=True)]); db.commit()
    now = M.now_ms(); rows = client.get(f"/admin/money/files/gstr3b?from={now - 60_000}&to={now + 60_000}", headers=admin).text.strip().splitlines()
    assert "3.1(a) outward taxable,18,,,100.00,1.80,8.10,8.10" in rows and "\"3.2 to unregistered, other state\",18,29,,10.00,1.80,0.00,0.00" in rows      # test sales left out

def test_a_problem_with_a_upi_payment(client, admin, riya, on):
    ok(client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", **R}))
    oid = _order("pd6")["orderId"]; body = {"orderId": oid, "what": "paid_not_seen", "utr": "999988887777", "text": "Paid at 10, still pending"}
    assert client.post("/me/pay-problems", headers=admin, json=body).status_code == 404
    assert client.post("/me/pay-problems", headers=riya, json={**body, "what": "x"}).status_code == 422
    assert ok(client.post("/me/pay-problems", headers=riya, json=body))["state"] == "open"
    assert client.post("/me/pay-problems", headers=riya, json=body).status_code == 409
    assert oid in [x["orderId"] for x in ok(client.get("/admin/money/pay-problems", headers=admin))["items"]]
    assert client.post(f"/admin/money/pay-problems/{oid}", headers=riya, json={"state": "solved", "note": "found"}).status_code in (401, 403)
    assert ok(client.post(f"/admin/money/pay-problems/{oid}", headers=admin, json={"state": "solved", "note": "Found in the bank; marked paid"}))["state"] == "solved"
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "created"      # answering moves no money

def test_the_payer_and_finance_see_the_whole_payment(client, admin, riya, on, monkeypatch):
    """Owner, 27 Dec: who paid, to whom, the bank number and every step with its time. Being checked never reads as paid."""
    for f in ("transactions", "txLines"): monkeypatch.setitem(BASE["features"], f, True)
    ok(client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", "payee": "Test Co", **R}))
    oid = _order("pd7", 300)["orderId"]; see = lambda: ok(client.get(f"/me/transactions/{oid}", headers=riya))["detail"]; keys = lambda: [s["key"] for s in see()["steps"]]      # noqa: E731
    d = see(); assert d["to"] == {"name": "Test Co", "upiId": "company@bank"} and d["utr"] is None and not d["checking"] and keys() == ["started"]
    ok(client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "111122223333"}))
    d = see(); assert d["checking"] and d["utr"] == "111122223333" and d["way"] is None and keys() == ["started", "sent", "checking"]
    me = ok(client.get("/me", headers=riya)); assert d["by"] == {"name": me["name"], "handle": me["handle"]}
    x = next(x for x in ok(client.get("/admin/money/utr-checks", headers=admin))["items"] if x["orderId"] == oid); assert (x["payerName"], x["payerHandle"]) == (me["name"], me["handle"])
    assert client.get("/admin/money/utr-checks", headers=riya).status_code in (401, 403)
    o = ok(client.get(f"/admin/money/orders?q={oid}", headers=admin))["orders"][0]; assert o["payerHandle"] == me["handle"]
    now = M.now_ms(); assert me["handle"] in next(r for r in client.get(f"/admin/money/files/utr-checks?from={now - 86_400_000}&to={now + 1000}", headers=admin).text.splitlines() if oid in r)
    ok(client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": False, "note": "not in the bank"})); assert keys() == ["started", "sent", "not_found"] and not see()["checking"]
    ok(client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "111122223334"})); assert keys() == ["started", "sent", "not_found", "sent", "checking"]
    ok(client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": True, "note": "in the bank now"}))
    d = see(); assert keys() == ["started", "sent", "not_found", "sent", "paid"] and d["utr"] == "111122223334" and d["steps"][-1]["at"] == d["at"]
    find = lambda q: [o["id"] for o in ok(client.get("/admin/money/orders", params={"q": q}, headers=admin))["orders"]]      # noqa: E731
    assert find("111122223334") == [oid] and oid in find(me["handle"]) and oid in find(me["name"].upper()) and find("000011112222") == []      # by bank number, @ID or name
    assert ok(client.get(f"/me/orders/{oid}", headers=riya))["providerRef"] == "111122223334"
    from app.invoice_pdf import bill_lines
    from app.routes_my_orders import _doc
    with SessionLocal() as db: doc = _doc(db, db.get(M.Order, oid), True); mine, others = (str(bill_lines(doc, {}, "x", s)["below"]) for s in (False, True))
    assert "111122223334" in mine and "company@bank" in mine and "team with the bank" in others and "111122223334" not in others and "provider" not in mine + others
    assert client.get(f"/me/transactions/{oid}", headers=admin).status_code == 404 and "111122223334" not in str(ok(client.get(f"/me/transactions/{oid}", headers=riya))["shared"])

def test_the_name_in_the_upi_link_is_the_seller_when_none_is_typed(client, admin, riya, on, monkeypatch):
    from app import gst
    ok(client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", "payee": "", **R}))
    with SessionLocal() as db: name = gst.seller_now(db)["legalName"]; assert PD.seller(db) == name
    d = _order("pd8", 400)["direct"]; assert d["payee"] == name and f"pn={name.replace(' ', '+')}" in d["intent"] and ok(client.get("/admin/money/upis", headers=admin))["seller"] == name
    from app import transactions as T
    with SessionLocal() as db:      # the receipt names the same seller, also without a GST line
        o = db.scalars(__import__("sqlalchemy").select(M.Order).where(M.Order.ref_id == "pd8")).first(); o.status, o.paid_at = "paid", M.now_ms(); u = db.get(M.User, "usr_riya"); db.flush()
        assert T.lines(db, u, {"id": o.id, "test": False}, False)["left"][0] == name; db.rollback()
    monkeypatch.setattr(gst, "seller_now", lambda db: {"legalName": " "})
    with SessionLocal() as db: assert PD.seller(db) == "LoopVib"
