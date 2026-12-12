"""R193 part 4: finance's invoice register (/admin/finance/invoices). OFF: 404; finance only; wallet deposits are receipts, never invoices."""
from app.config_resolver import BASE
from tests.test_r67_my_invoices import order


def test_register(client, admin, riya, monkeypatch):
    import time
    o, dep = order("usr_riya"), order("usr_riya", kind="ad_topup")
    m = time.strftime("%Y-%m")
    assert client.get(f"/admin/finance/invoices?from={m}&to={m}", headers=admin).status_code == 404
    monkeypatch.setitem(BASE["features"], "invoiceRegister", True); from app.cache import cache; cache.clear()
    r = client.get(f"/admin/finance/invoices?from={m}&to={m}", headers=admin).json()
    by = {x["ref"]: x for x in r["items"]}
    assert by[o]["document"] == "Receipt" and by[dep]["document"] == "Wallet deposit receipt"
    c = client.get(f"/admin/finance/invoices?from={m}&to={m}&format=csv", headers=admin)
    assert c.status_code == 200 and c.text.startswith("date,category") and dep in c.text
    assert client.get(f"/admin/finance/invoices?from={m}&to={m}", headers=riya).status_code in (401, 403)
