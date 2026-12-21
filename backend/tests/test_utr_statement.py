"""vl5 direct UPI paid only on the bank statement: OFF = 404; CSV match pays; amount different / twice in file alert; statement-only blocks the button."""
from app import models as M, utr_statement as US
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_pay_direct import R, _order


def test_csv_parse():
    rows = US.parse_csv("Date,Narration,Withdrawal,Deposit\n22/12/2026,UPI/555566667777/riya,,\"1,234.50\"\n22/12/2026,NEFT nothing,,10\n")
    assert rows == [{"utr": "555566667777", "amount": 123450, "date": "22/12/2026"}]


def test_off(client, admin):
    assert client.post("/admin/money/utr-statement", headers=admin, json={"rows": []}).status_code == 404


def test_match_and_only(client, admin, riya, monkeypatch):
    for k in ("payDirectUpi", "utrStatementMatch", "utrStatementOnly"): monkeypatch.setitem(BASE["features"], k, True)
    client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", "payee": "Test Co", **R})
    a = _order("us1", 100)["orderId"]; b = _order("us2", 200)["orderId"]
    client.post(f"/me/orders/{a}/utr", headers=riya, json={"utr": "900000000001"}); client.post(f"/me/orders/{b}/utr", headers=riya, json={"utr": "900000000002"})
    assert client.post(f"/admin/money/utr-checks/{a}", headers=admin, json={"ok": True, "note": "looks right"}).json()["detail"]["code"] == "no_statement"
    r = client.post("/admin/money/utr-statement", headers=admin, json={"rows": [{"utr": "900000000001", "amount": 100}, {"utr": "900000000002", "amount": 999}, {"utr": "900000000003", "amount": 5}, {"utr": "900000000003", "amount": 5}]}).json()
    assert r["matched"] == [a] and r["amountDifferent"] == 1 and r["duplicates"] == 2
    with SessionLocal() as db: assert db.get(M.Order, a).status == "paid" and db.get(M.Order, b).status == "created"
    assert client.post("/admin/money/utr-statement", headers=admin, json={"rows": [{"utr": "900000000001", "amount": 100}]}).json()["alreadyPaid"] == 1
    kinds = {x["kind"] for x in client.get("/admin/money/utr-statement/alerts", headers=admin).json()["items"]}
    assert {"amount_different", "twice_in_file"} <= kinds


import pytest  # noqa: E402

@pytest.fixture(autouse=True)
def _close_open_orders():
    """Orders are one open per kind and person: close what a test left open, so the next file starts clean."""
    yield
    from sqlalchemy import update
    with SessionLocal() as db: db.execute(update(M.Order).where(M.Order.status == "created", M.Order.kind == "subscription").values(status="voided")); db.commit()
