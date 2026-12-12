"""R193 §13: finance can stop new payments of one kind; other kinds go on, and paid ones keep their receipts."""
from tests.conftest import login
from tests.test_earn import on, fake_provider  # noqa: F401
from tests.test_refund_requests import paid_tip


def test_pause_one_kind(client, admin, riya):
    payer = login(client, "u4@demo.vibeloop.app")
    oid = paid_tip(client, admin, payer)                                                    # a tip paid before the pause
    put = lambda paused: client.put("/admin/money/pauses", headers=admin, json={"what": "buy.tip", "paused": paused, "reason": "test: gateway issue"})
    assert client.put("/admin/money/pauses", headers=payer, json={"what": "buy.tip", "paused": True, "reason": "nope nope"}).status_code == 403
    assert client.put("/admin/money/pauses", headers=admin, json={"what": "buy.nothing", "paused": True, "reason": "bad kind"}).status_code == 422
    assert put(True).status_code == 200
    assert any(x["what"] == "buy.tip" and x["paused"] for x in client.get("/admin/money/pauses", headers=admin).json())
    r = client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=payer); assert r.status_code == 409
    assert client.get(f"/me/invoices/{oid}", headers=payer).status_code == 200              # what was paid keeps its receipt
    assert put(False).status_code == 200
    assert client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=payer).status_code == 200
