"""Two refunds of different amounts fail on one payment, and staff record one of them again (26 Dec). The books must know which one is still missing: guessing by the sums told the payer the wrong amount."""
from app import models as M, models_recon as R, routes_money as RM
from app.db import SessionLocal
from app.routes_recon import over


def test_the_refund_recorded_again_takes_the_place_of_the_one_it_names(client, admin):
    client.put("/admin/approvals/settings", headers=admin, json={"enabled": False}); ids = {}
    ask = lambda oid, n, **k: client.post("/admin/money/refunds", headers=admin, json={"orderId": oid, "amount": n, "reason": "back", **k})      # noqa: E731
    fails = lambda rid, **k: client.put(f"/admin/money/refunds/{rid}", headers=admin, json={"status": "failed", **k}).status_code == 200      # noqa: E731
    def waits(oid):
        with SessionLocal() as db: done = over(db, [oid]); return sorted(r.amount for r in db.query(R.Refund).filter_by(order_id=oid, status="failed") if r.id not in done)
    for oid in ("ord_again_a", "ord_again_b"):
        with SessionLocal() as db:
            db.merge(M.Order(id=oid, user_id="usr_riya", kind="tip", ref_id="u2", creator_id="u2", amount=10_000, currency="INR", status="created", provider="razorpay", provider_ref=f"sbx_{oid}", pay_url="https://x", test_mode=True, at=M.now_ms(), note="")); db.commit()
            assert RM.mark_paid(db, oid, "razorpay").status == "paid"; db.commit()
        if oid == "ord_again_b": break
        for n in (3_000, 2_000): ids[n] = ask(oid, n).json()["id"]; assert fails(ids[n])
    a = "ord_again_a"; assert 2_000 in waits(a)
    new = ask(a, 2_000, again=ids[2_000]).json()["id"]; assert waits(a) == [3_000]      # before: 2,000 was still "missing" and the 3,000 counted as given back
    assert fails(new, mistake=True) and 2_000 in waits(a)                                # that one was written down by mistake: the old one waits again
    new = ask(a, 2_000, again=ids[2_000]).json()["id"]; assert fails(new) and waits(a) == [2_000, 3_000]      # it failed too: missing once, not twice
    last = ask(a, 2_000, again=new).json()["id"]; assert waits(a) == [3_000]
    assert ask("ord_again_b", 2_000, again=ids[2_000]).status_code == 409 and ask(a, 2_000, again=last).status_code == 409      # of another payment; not a failed one
    ask(a, 3_000, again=ids[3_000]); assert waits(a) == []
