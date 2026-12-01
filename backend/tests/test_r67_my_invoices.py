"""R67 part 3: a person sees receipts only for their own orders that the provider confirmed; GST lines only when the sale was taxed when it
was booked (never recomputed), never for a test-mode order; credit notes only for completed refunds. Nobody else's receipt opens."""
from app.db import SessionLocal
from app import models as M

def order(uid, status="paid", test=False, kind="tip", amount=10000):
    with SessionLocal() as db:
        o = M.Order(id=M.nid("ord"), user_id=uid, kind=kind, ref_id="x", creator_id="u4", amount=amount, provider="razorpay", status=status,
                    test_mode=test, paid_at=M.now_ms() if status in ("paid", "refunded") else None); db.add(o); db.commit(); return o.id

def test_only_my_confirmed_orders(client, riya):
    mine, pending, other = order("usr_riya"), order("usr_riya", status="created"), order("u4")
    ids = [x["orderId"] for x in client.get("/me/invoices", headers=riya).json()["items"]]
    assert mine in ids and pending not in ids and other not in ids
    r = client.get(f"/me/invoices/{mine}", headers=riya).json()
    assert r["id"].startswith("RCPT-") and r["taxInvoice"] is False and "tax" not in r and r["creditNotes"] == []
    assert client.get(f"/me/invoices/{other}", headers=riya).status_code == 404 and client.get(f"/me/invoices/{pending}", headers=riya).status_code == 404

def test_tax_lines_come_from_the_booked_snapshot(client, riya):
    from app.gst import TaxSnapshot
    oid, test_oid = order("usr_riya"), order("usr_riya", test=True)
    with SessionLocal() as db:
        db.merge(M.KV(ns="money", key="gst", value={"enabled": True, "gstin": "33ABCDE1234F1Z5", "rateBps": 1800}))
        for o in (oid, test_oid): db.add(TaxSnapshot(source="platform_sale", ref=f"sale:{o}", party_id="usr_riya", place_of_supply="33", gross=10000, taxable=8475, rate_bps=1800, cgst=762, sgst=763, igst=0))
        db.commit()
    r = client.get(f"/me/invoices/{oid}", headers=riya).json()
    assert r["taxDetails"] is True and r["taxInvoice"] is False and r["document"] == "Receipt with tax details" and r["tax"]["taxable"] == 8475 and r["tax"]["cgst"] + r["tax"]["sgst"] == 1525 and r["tax"]["number"] is None
    assert client.get(f"/me/invoices/{test_oid}", headers=riya).json()["taxInvoice"] is False          # test money is never a tax invoice
