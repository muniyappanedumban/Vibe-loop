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
    for k in ("money", "payDirectUpi", "utrStatementMatch", "utrStatementOnly"): monkeypatch.setitem(BASE["features"], k, True)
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



def test_a_person_said_no_and_the_bank_says_yes(client, admin, riya, monkeypatch):
    """The file never overrules a person: they are told and look again. And one credit never pays two orders, also when a person used it first."""
    for k in ("money", "payDirectUpi", "utrStatementMatch", "utrStatementOnly"): monkeypatch.setitem(BASE["features"], k, True)
    client.put("/admin/money/pay-modes", headers=admin, json={"modes": {"subscription": "direct"}, "upiId": "company@bank", "payee": "Test Co", **R})
    a = _order("us5", 300)["orderId"]; b = _order("us6", 300)["orderId"]; give = lambda o, n: client.post(f"/me/orders/{o}/utr", headers=riya, json={"utr": n}).status_code; look = lambda o, **k: client.post(f"/admin/money/utr-checks/{o}", headers=admin, json={"note": "looked", **k})      # noqa: E731
    items = lambda s: {x["orderId"]: x for x in client.get(f"/admin/money/utr-checks?state={s}", headers=admin).json()["items"]}; load = lambda *r: client.post("/admin/money/utr-statement", headers=admin, json={"rows": [{"utr": u, "amount": n, "date": d} for u, n, d in r]}).json()      # noqa: E731
    assert give(a, "910000000001") == 200 and look(a, ok=False).status_code == 200 and give(a, "910000000002") == 200 and items("waiting")[a]["inBank"] is None
    r = load(("910000000001", 300, "d1")); assert r["foundLater"] == 1 and r["matched"] == [] and items("waiting")[a]["inBank"] == "910000000001"
    assert any(x["kind"] == "found_later" and a in x["detail"] for x in client.get("/admin/money/utr-statement/alerts", headers=admin).json()["items"])
    assert look(a, ok=True).json()["detail"]["code"] == "no_statement" and look(a, ok=True, utr="910000000001").status_code == 200      # the number the payer sent last is not in the bank, the one before is
    assert give(b, "910000000001") == 200 and look(b, ok=True).json()["detail"]["code"] == "utr_used" and load(("910000000001", 300, "d2"))["alreadyPaid"] == 1
    with SessionLocal() as db: assert db.get(M.Order, a).status == "paid" and db.get(M.Order, b).status == "created"
