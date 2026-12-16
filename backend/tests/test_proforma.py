"""A payment that is started and not paid yet has a proforma invoice; a paid one has its receipt. Both open through a 15-minute link."""
from app import gst, models as M, routes_my_orders as RO
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_r67_my_invoices import order


def unpaid(uid, age=0, status="created"):
    with SessionLocal() as db:
        o = M.Order(user_id=uid, kind="product", ref_id="p", amount=11800, currency="INR", provider="razorpay", status=status, test_mode=True, at=M.now_ms() - age); db.add(o); db.commit(); return o.id

def path(r): return "/pay/document/" + r.json()["url"].split("/pay/document/")[1]

def test_proforma_and_receipt_links(client, riya, monkeypatch):
    mine, other, old, paid = unpaid("usr_riya"), unpaid("u4"), unpaid("usr_riya", 90 * 86_400_000), order("usr_riya")
    for oid in (mine, paid): assert client.post(f"/me/invoices/{oid}/link", headers=riya).status_code == 404      # both switches OFF
    monkeypatch.setitem(BASE["features"], "proformaInvoice", True); monkeypatch.setitem(BASE["features"], "invoicePdf", True); cache.clear()
    for oid in (other, old, unpaid("usr_riya", status="failed")): assert client.post(f"/me/invoices/{oid}/link", headers=riya).status_code == 404
    for oid in (mine, paid):
        p = path(client.post(f"/me/invoices/{oid}/link", headers=riya)); r = client.get(p)
        assert r.status_code == 200 and r.content.startswith(b"%PDF") and "no-store" in r.headers["cache-control"]
        assert client.get(p[:-1] + ("0" if p[-1] != "0" else "1")).status_code == 404 and client.get(p.replace(oid, other)).status_code == 404
    end = M.now_ms() - 1; assert client.get(f"/pay/document/{mine}?e={end}&t={RO._doc_sig(mine, end)}").status_code == 404
    monkeypatch.setitem(BASE["features"], "proformaInvoice", False); cache.clear()
    assert client.post(f"/me/invoices/{mine}/link", headers=riya).status_code == 404


def test_a_numbered_sale_without_gst_is_a_bill_of_supply(client, monkeypatch):
    from app import gst_series
    monkeypatch.setattr(gst_series, "number_for", lambda db, ref: "LV/26-27/1")
    for rate, want, tax in ((1800, "Tax invoice", True), (0, "Bill of supply", False)):
        oid = order("usr_riya")
        with SessionLocal() as db:
            o = db.get(M.Order, oid); o.test_mode = False
            s = db.query(gst.TaxSnapshot).filter_by(ref=f"sale:{oid}").first() or gst.TaxSnapshot(source="subscription", ref=f"sale:{oid}", party_id="usr_riya", place_of_supply="29", gross=o.amount, taxable=o.amount, rate_bps=rate)
            s.rate_bps = rate; db.add(s); db.flush(); d = RO._doc(db, o, True); lst = RO._doc(db, o, False, {f"sale:{oid}"}); db.rollback()
        assert d["document"] == lst["document"] == want and d["taxInvoice"] is tax
