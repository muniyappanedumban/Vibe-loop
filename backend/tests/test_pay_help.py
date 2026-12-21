"""vl5 payment help centre + bank transfer details: OFF = 404; own records only, no references; bank account only for people it is on for."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_pay_direct import R, _order


def test_off(client, riya):
    for p in ("/me/pay/help", "/rji/pay/help", "/me/pay/bank-transfer"): assert client.get(p, headers=riya).status_code == 404


def test_help_and_bank(client, admin, riya, monkeypatch):
    for k in ("payHelpDesk", "payDirectUpi", "payBankTransfer"): monkeypatch.setitem(BASE["features"], k, True)
    client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", "payee": "Test Co", **R})
    oid = _order("ph1")["orderId"]
    h = client.get("/me/pay/help", headers=riya).json()
    o = next(x for x in h["orders"] if x["id"] == oid); assert o["status"] == "created" and o["why"] and "provider_ref" not in str(h)
    assert client.get("/rji/pay/help", headers=riya).status_code == 404      # RAJI part off
    assert client.get("/me/pay/bank-transfer", headers=riya).status_code == 404      # not typed yet
    assert client.put("/admin/money/pay-modes", headers=admin, json={"accountNo": "12ab", **R}).status_code == 422
    assert client.put("/admin/money/pay-modes", headers=admin, json={"accountNo": "123456789012", "ifsc": "abcd0123456", "bank": "Test Bank", **R}).json()["direct"]["accountEnd"] == "9012"
    assert client.get("/me/pay/bank-transfer", headers=riya).json()["ifsc"] == "ABCD0123456"


import pytest  # noqa: E402

@pytest.fixture(autouse=True)
def _close_open_orders():
    """Orders are one open per kind and person: close what a test left open, so the next file starts clean."""
    yield
    from sqlalchemy import update
    with SessionLocal() as db: db.execute(update(M.Order).where(M.Order.status == "created", M.Order.kind == "subscription").values(status="voided")); db.commit()
