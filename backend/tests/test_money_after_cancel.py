"""Money that comes for a payment that was already cancelled (26 Dec). Before, only a notice was written: the money was not in the books, and the Refunds page refused to give it back."""
import pytest
from app import journal as J, models as M, routes_money as RM
from app.db import SessionLocal

@pytest.mark.parametrize("kind,provider,till", [("subscription", "razorpay", "gateway_clearing"), ("ad_topup", "razorpay", "gateway_clearing"), ("shop_wallet", "razorpay", "gateway_clearing"), ("tip", "upi_direct", "bank")])
def test_it_is_in_the_books_once_and_goes_back_in_parts(client, admin, riya, kind, provider, till):
    oid = f"ord_after_{kind}"; client.put("/admin/approvals/settings", headers=admin, json={"enabled": False})
    def books():
        with SessionLocal() as db: b = J.balances(db, include_test=True); assert J.trial_balance(db, include_test=True)["balanced"]; return {a: n for a, n in b.items() if n}
    page = lambda: client.get(f"/admin/money/orders/{oid}/back", headers=admin).json()      # noqa: E731
    ask = lambda **k: client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "came too late", **k})      # noqa: E731
    was = books(); moved = lambda: {a: books().get(a, 0) - was.get(a, 0) for a in {*books(), *was} if books().get(a, 0) != was.get(a, 0)}      # noqa: E731
    with SessionLocal() as db:
        db.merge(M.Order(id=oid, user_id="usr_riya", kind=kind, ref_id="plus" if kind == "subscription" else "u2", creator_id="u2" if kind == "tip" else None, amount=10_000, currency="INR", status="voided", provider=provider, provider_ref=f"after_{kind}", test_mode=True, at=M.now_ms(), note="")); db.commit()
        RM.late(db, db.get(M.Order, oid)); db.commit()
        assert not moved() and page()["left"] == 0 and ask().status_code == 409                           # an event alone is no proof
        RM.mark_paid(db, oid, provider, 9_999); db.commit(); assert not moved()                            # too little: a person looks at it
        for _ in range(3): assert RM.mark_paid(db, oid, provider, 10_000).status == "voided"; db.commit()      # told three times
    assert moved() == {till: 10_000, "to_give_back": -10_000} and page()["left"] == 10_000
    for amount, left in ((4_000, 6_000), (6_000, 0)):
        rid = ask(amount=amount).json()["id"]; r = client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "processed", "providerRef": f"41234567{amount:04d}"}); assert r.status_code == 200 and r.json()["orderStatus"] == "voided", r.text
        assert moved() == ({till: left, "to_give_back": -left} if left else {}) and page()["left"] == left
    assert ask().status_code == 409 and not [x for x in client.post("/admin/money/reconcile", headers=admin).json()["issues"] if x.get("orderId") == oid and x.get("severity") == "error"]


@pytest.mark.parametrize("way", ["a person", "the bank's file"])
def test_our_own_upi_id_money_found_after_the_cancel_is_kept(client, admin, monkeypatch, way):
    """The answer says "cancelled", and what was written must stay: a refused answer used to undo it."""
    from app import pay_direct as PD
    from app.cache import cache
    from app.config_resolver import BASE
    n = 1 if way == "a person" else 2; oid, utr = f"ord_after_utr_{n}", f"91234567890{n}"; [monkeypatch.setitem(BASE["features"], k, True) for k in ("payDirectUpi", "utrStatementMatch")]; cache.clear()      # the second needs the first
    with SessionLocal() as db:
        db.merge(M.Order(id=oid, user_id="usr_riya", kind="subscription", ref_id="plus", amount=10_000 + n, currency="INR", status="voided", provider=PD.PROVIDER, provider_ref=None, test_mode=False, at=M.now_ms(), note=""))
        db.merge(M.KV(ns=PD.NS, key=oid, value={"utr": utr, "amount": 10_000 + n, "uid": "usr_riya", "state": "waiting", "at": M.now_ms()})); db.commit(); was = J.balances(db)
    if n == 1: r = client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": True, "note": "seen in the bank"}); assert r.status_code == 409 and r.json()["detail"]["code"] == "cancelled", r.text
    else: r = client.post("/admin/money/utr-statement", headers=admin, json={"rows": [{"utr": utr, "amount": 10_000 + n}]}); assert r.status_code == 200 and oid not in r.json()["matched"], r.text
    with SessionLocal() as db:
        now = J.balances(db); assert [now.get(a, 0) - was.get(a, 0) for a in ("bank", "to_give_back")] == [10_000 + n, -10_000 - n]
        assert db.get(M.KV, (PD.NS, oid)).value["state"] == "paid" and db.get(M.Order, oid).status == "voided"      # no longer in the list to check; the number is used up
    assert client.get(f"/admin/money/orders/{oid}/back", headers=admin).json()["left"] == 10_000 + n


@pytest.mark.parametrize("came", [9_900, 12_000])
def test_another_amount_than_the_price_came_to_our_upi_id(client, admin, riya, monkeypatch, came):
    """Too little or too much: it buys nothing, stands in the books as owed to the payer, and exactly that much goes back."""
    from app import pay_direct as PD
    from app.cache import cache
    from app.config_resolver import BASE
    oid, utr = f"ord_other_{came}", f"8123456{came:05d}"; client.put("/admin/approvals/settings", headers=admin, json={"enabled": False})
    with SessionLocal() as db:
        db.merge(M.Order(id=oid, user_id="usr_riya", kind="subscription", ref_id="plus", amount=10_000, currency="INR", status="created", provider=PD.PROVIDER, provider_ref=None, test_mode=False, at=M.now_ms(), note=""))
        db.merge(M.KV(ns=PD.NS, key=oid, value={"utr": utr, "amount": 10_000, "uid": "usr_riya", "state": "waiting", "at": M.now_ms()})); db.commit(); was = J.balances(db)
    say = lambda **k: client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": False, "note": "seen in the bank", **k})      # noqa: E731
    owed = lambda: client.get(f"/admin/money/orders/{oid}/back", headers=admin).json()["left"]      # noqa: E731
    def moved():
        with SessionLocal() as db: now = J.balances(db); return [now.get(a, 0) - was.get(a, 0) for a in ("bank", "to_give_back")]
    assert say(came=10_000).status_code == 422 and say(came=0).status_code == 422 and moved() == [0, 0]      # the right amount is not another amount
    assert say(came=came).json()["state"] == "other_amount" and say(came=came).status_code == 409             # once
    assert moved() == [came, -came] and owed() == came and client.get(f"/me/orders/{oid}", headers=riya).json()["phase"] == "owed"      # not "write to us": we have the money and send it back
    [monkeypatch.setitem(BASE["features"], k, True) for k in ("money", "transactions")]; cache.clear(); t = client.get(f"/me/transactions/{oid}", headers=riya).json(); assert (t.get("phase"), t.get("state")) == ("owed", "waiting"), t      # never "Not paid": the money did come
    assert client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "amount": came + 1, "reason": "too much"}).status_code == 400
    rid = client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "another amount"}).json()["id"]
    assert client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "processed", "providerRef": f"5123456{came:05d}"}).status_code == 200 and moved() == [0, 0] and owed() == 0
    assert not [x for x in client.post("/admin/money/reconcile", headers=admin).json()["issues"] if x.get("orderId") == oid and x.get("severity") == "error"]


def test_the_same_payment_sent_twice_to_our_upi_id(client, admin, riya):
    """The first stays paid. The second is owed to the payer, once, and only it goes back."""
    from app import pay_direct as PD
    oid = "ord_twice_1"; client.put("/admin/approvals/settings", headers=admin, json={"enabled": False})
    with SessionLocal() as db:
        db.merge(M.Order(id=oid, user_id="usr_riya", kind="tip", ref_id="u2", creator_id="u2", amount=10_000, currency="INR", status="created", provider=PD.PROVIDER, provider_ref=None, test_mode=False, at=M.now_ms(), note="")); db.commit()
    send = lambda who=admin, **k: client.post(f"/admin/money/orders/{oid}/extra", headers=who, json={"utr": "712345678901", "amount": 10_000, "note": "twice in the bank", **k})      # noqa: E731
    assert send().status_code == 409                                                                   # not paid once yet
    with SessionLocal() as db: assert RM.mark_paid(db, oid, PD.PROVIDER, 10_000).status == "paid"; db.commit(); was = J.balances(db)
    assert send(riya).status_code in (401, 403) and send(utr="12345").status_code == 422
    new = send().json()["orderId"]; assert send().status_code == 409                                    # one UTR, once
    def moved():
        with SessionLocal() as db: now = J.balances(db); assert db.get(M.Order, oid).status == "paid"; return {a: now.get(a, 0) - was.get(a, 0) for a in {*now, *was} if now.get(a, 0) != was.get(a, 0)}
    assert moved() == {"bank": 10_000, "to_give_back": -10_000} and client.get(f"/me/orders/{new}", headers=riya).json()["phase"] == "owed"
    rid = client.post("/admin/money/refunds", headers=admin, json={"orderId": new, "reason": "paid twice"}).json()["id"]
    assert client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "processed", "providerRef": "712345678999"}).status_code == 200 and moved() == {}


def test_money_that_was_never_a_sale_leaves_the_sales_figures_alone(client, admin, riya, monkeypatch):
    """It goes back to its payer, but it was never counted as sold: taken off the sales it would make the day too small and raise false alarms."""
    import datetime as dt
    from app import finance_close as FC
    from app.cache import cache
    from app.config_resolver import BASE
    [monkeypatch.setitem(BASE["features"], k, True) for k in ("money", "transactions", "personBilling")]; cache.clear(); oid = "ord_never_sold"; client.put("/admin/approvals/settings", headers=admin, json={"enabled": False})
    day = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    def look():
        with SessionLocal() as db: f = FC.figures(db, day)
        return {"day": f, "person": client.get("/admin/users/usr_riya/billing", headers=admin).json().get("totals"), "own": client.get(f"/me/transactions?month={day[:7]}", headers=riya).json()["totals"],
                "alarms": {x["name"]: x["count"] for x in client.get("/admin/money/collected", headers=admin).json().get("checks", [])}}
    was = look(); assert was["person"] is not None and len(was["alarms"]) == 3, was
    with SessionLocal() as db:
        db.merge(M.Order(id=oid, user_id="usr_riya", kind="tip", ref_id="u2", creator_id="u2", amount=10_000, currency="INR", status="voided", provider="upi_direct", provider_ref=None, test_mode=False, at=M.now_ms(), note="")); db.flush()
        assert RM.owe_back(db, db.get(M.Order, oid), 12_000, "too much came"); db.commit()
    rid = client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "reason": "never sold"}).json()["id"]
    assert client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "processed", "providerRef": "612345678901"}).status_code == 200
    now = look(); assert now == was, (was, now)
