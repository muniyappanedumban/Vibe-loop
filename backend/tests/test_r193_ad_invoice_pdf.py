"""R193: an advertiser's monthly ad invoice as a PDF (/business/invoices/{id}/pdf). OFF: 404; ON: only the advertiser's own."""
from app.config_resolver import BASE
from tests.conftest import login
from tests import test_ad_billing as T
from tests.test_ad_billing import fake_provider, pytestmark  # noqa: F401


def test_ad_invoice_pdf(client, admin, riya, monkeypatch, fake_provider):
    T.test_monthly_tax_invoice_numbering_journal_and_credit_note(client, admin, riya)
    iid = client.get("/business/invoices", headers=riya).json()["invoices"][0]["id"]
    assert client.get(f"/business/invoices/{iid}/pdf", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "invoicePdf", True); from app.cache import cache; cache.clear()
    r = client.get(f"/business/invoices/{iid}/pdf", headers=riya)
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and "/" not in r.headers["content-disposition"]
    assert client.get(f"/business/invoices/{iid}/pdf", headers=login(client, "u4@demo.vibeloop.app")).status_code in (403, 404)
