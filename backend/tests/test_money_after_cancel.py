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
