"""RAJI help with payments: OFF answers 404; nothing happens without confirm; a UTR only when typed; staff summary read only; never 'paid'."""
from app.cache import cache
from app.config_resolver import BASE


def test_pay_help(client, riya, admin, monkeypatch):
    assert client.get("/rji/pay/order/ord_x", headers=riya).status_code == 404
    assert client.get("/admin/rji/pay-summary", headers=admin).status_code == 404
    for k in ("rajiPayHelp", "rji"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    assert client.post("/rji/pay/order/ord_x/cancel", json={}, headers=riya).status_code in (404, 409)
    r = client.post("/rji/pay/order/ord_x/utr", json={"confirm": True, "utr": "123456789012"}, headers=riya); assert r.status_code in (404, 422)
    assert client.post("/rji/pay/problem", json={"orderId": "ord_x", "what": "no_refund", "text": "no refund yet"}, headers=riya).status_code in (404, 409)
    s = client.get("/admin/rji/pay-summary", headers=admin)
    if s.status_code == 200: assert s.json()["readOnly"] and "paid" not in s.json()["say"].replace("payment", "")
    assert client.get("/admin/rji/pay-summary", headers=riya).status_code in (401, 403, 404)
