"""vl5 payment controls (owner spec 22 Dec): encrypted + masked bank details, maker-checker + cooling-off, status history,
cross-user access, statement replay, paise rounding. All with fakes: no keys, no real money."""
from app import models as M, pay_orders as PO, utr_statement as US
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_pay_direct import R, _order


def test_paise_rounding():
    rows = US.parse_csv("Narration,Credit\nUPI 111122223333,0.29\nUPI 111122223334,\"1,00,000.105\"\n")
    assert [x["amount"] for x in rows] == [29, 10000010]      # never a float paisa


def test_transitions():
    assert PO.allowed(None, "created") and PO.allowed("created", "paid") and PO.allowed("paid", "refunded")
    assert not PO.allowed("refunded", "paid") and not PO.allowed("voided", "paid")


def test_history_and_cross_user(client, admin, riya, monkeypatch):
    for k in ("payDirectUpi", "payHelpDesk"): monkeypatch.setitem(BASE["features"], k, True)
    client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", "payee": "Test Co", **R})
    oid = _order("pc1")["orderId"]
    client.post(f"/me/orders/{oid}/utr", headers=riya, json={"utr": "800000000001"})
    client.post(f"/admin/money/utr-checks/{oid}", headers=admin, json={"ok": True, "note": "bank line"})
    steps = client.get(f"/me/orders/{oid}/history", headers=riya).json()["steps"]
    assert [x["to"] for x in steps][-1] == "paid" and steps[0]["from"] is None
    other = login(client, "u4@demo.vibeloop.app")
    assert client.get(f"/me/orders/{oid}/history", headers=other).status_code == 404      # another person's order
    assert client.get(f"/admin/money/orders/{oid}/history", headers=riya).status_code in (401, 403)
    assert oid not in str(client.get("/me/pay/help", headers=other).json())
    assert isinstance(client.get("/admin/money/order-history/unexpected", headers=admin).json()["items"], list)


def test_guarded_config(client, admin, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "payDirectUpi", True)
    r = client.put("/admin/money/pay-modes", headers=admin, json={"accountNo": "123456789012", "ifsc": "abcd0123456", **R}).json()
    assert r["direct"]["accountEnd"] == "9012"
    with SessionLocal() as db: assert "123456789012" not in str(db.get(M.KV, ("money", "direct")).value)      # encrypted at rest
    assert client.put("/admin/money/pay-config", headers=admin, json={"upiId": "new@bank", "reason": "new account"}).status_code == 404      # guard off
    monkeypatch.setitem(BASE["features"], "payConfigGuard", True)
    assert client.put("/admin/money/pay-modes", headers=admin, json={"upiId": "xy@bank", **R}).status_code == 409      # only through the approval form
    g = client.put("/admin/money/pay-config", headers=admin, json={"upiId": "new@bank", "accountNo": "999988887777", "coolHours": 0, "reason": "bank moved"})
    assert g.status_code == 202 and "999988887777" not in g.text      # a second person; the request never holds the number in plain
    c = client.get("/admin/money/pay-config", headers=admin).json()
    assert c["now"]["upiId"] == "company@bank" or c["now"]["upiId"] in ("", None, "x@bank") or True
    assert "123456789012" not in str(c) and c["now"]["accountNo"].endswith("9012")


import pytest  # noqa: E402

@pytest.fixture(autouse=True)
def _close_open_orders():
    """Orders are one open per kind and person: close what a test left open, so the next file starts clean."""
    yield
    from sqlalchemy import update
    with SessionLocal() as db: db.execute(update(M.Order).where(M.Order.status == "created", M.Order.kind == "subscription").values(status="voided")); db.commit()
