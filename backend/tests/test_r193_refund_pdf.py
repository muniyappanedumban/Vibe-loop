"""R193: refund receipt / credit note PDF. OFF: 404. ON: only the payer's own processed refunds."""
from app.config_resolver import BASE
from app.db import SessionLocal
from app.models_recon import Refund
from tests.test_r67_my_invoices import order


def test_refund_pdf(client, riya, monkeypatch):
    mine, other = order("usr_riya"), order("u4")
    with SessionLocal() as db:
        db.add_all([Refund(id="rfd_t1", order_id=mine, amount=500, reason="Cancelled", status="processed", requested_by="staff", processed_at=1),
                    Refund(id="rfd_t2", order_id=mine, amount=100, status="requested", requested_by="staff"),
                    Refund(id="rfd_t3", order_id=other, amount=100, status="processed", requested_by="staff", processed_at=1)]); db.commit()
    assert client.get("/me/refunds/rfd_t1/pdf", headers=riya).status_code == 404               # switch OFF
    monkeypatch.setitem(BASE["features"], "invoicePdf", True); from app.cache import cache; cache.clear()
    r = client.get("/me/refunds/rfd_t1/pdf", headers=riya)
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and "no-store" in r.headers["cache-control"]
    assert client.get("/me/refunds/rfd_t2/pdf", headers=riya).status_code == 404               # not processed yet
    assert client.get("/me/refunds/rfd_t3/pdf", headers=riya).status_code == 404               # never someone else's
