"""R193 part 1: a receipt as a PDF. OFF: 404. ON: only the payer's own confirmed orders, made from the saved record."""
from app.config_resolver import BASE
from tests.test_r67_my_invoices import order


def test_invoice_pdf(client, riya, monkeypatch):
    mine, other = order("usr_riya"), order("u4")
    assert client.get(f"/me/invoices/{mine}/pdf", headers=riya).status_code == 404            # switch OFF
    monkeypatch.setitem(BASE["features"], "invoicePdf", True); from app.cache import cache; cache.clear()
    r = client.get(f"/me/invoices/{mine}/pdf", headers=riya)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF")
    assert "no-store" in r.headers["cache-control"]
    assert client.get(f"/me/invoices/{other}/pdf", headers=riya).status_code == 404            # never someone else's
