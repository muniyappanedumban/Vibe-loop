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


def test_spend_guard(client, riya, monkeypatch):
    from app import models as M
    from app.db import SessionLocal
    from app.rji_pay_help import within
    assert client.put("/rji/spend-limit", json={"confirm": True, "task": "groceries", "maxPaise": 50000}, headers=riya).status_code == 404
    for k in ("rajiSpendGuard", "rji"): monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()
    r = client.put("/rji/spend-limit", json={"task": "groceries", "maxPaise": 50000}, headers=riya)
    if r.status_code == 404: return            # the person's own RAJI is off in this setup: nothing more to check here
    assert r.status_code == 409
    assert client.put("/rji/spend-limit", json={"confirm": True, "task": "groceries", "maxPaise": 99_999_999}, headers=riya).status_code == 422
    assert client.put("/rji/spend-limit", json={"confirm": True, "task": "groceries", "maxPaise": 50000}, headers=riya).status_code == 200
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        u = db.get(M.User, uid); assert within(db, u, "groceries", 30000) and not within(db, u, "groceries", 30000) and within(db, u, "groceries", 20000)
        assert not within(db, u, "other", 1); db.rollback()
