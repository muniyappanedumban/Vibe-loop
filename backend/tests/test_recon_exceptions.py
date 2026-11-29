"""Reconciliation exceptions inbox: issues from the latest run, assign / note / resolve, finance only."""
from tests.test_recon import _order


def test_inbox_flow(client, admin, riya):
    bad = _order(fee=999999)
    client.post("/admin/money/reconcile", headers=admin)
    assert client.get("/admin/money/exceptions", headers=riya).status_code == 403
    box = client.get("/admin/money/exceptions", headers=admin).json()
    item = next(i for i in box["items"] if i["orderId"] == bad)
    assert item["status"] == "open" and item["severity"] == "error" and box["items"][0]["severity"] == "error"
    k = item["key"]
    assert client.put(f"/admin/money/exceptions/{k}", json={"status": "resolved"}, headers=admin).status_code == 400  # needs a note
    r = client.put(f"/admin/money/exceptions/{k}", json={"status": "investigating", "assignee": "finance1", "note": "checking fee"}, headers=admin).json()
    assert r["status"] == "investigating" and r["assignee"] == "finance1" and len(r["notes"]) == 1
    client.post("/admin/money/reconcile", headers=admin)   # a new run keeps the work state
    again = client.get("/admin/money/exceptions?status=investigating", headers=admin).json()["items"]
    assert [i["key"] for i in again] == [k]
    client.put(f"/admin/money/exceptions/{k}", json={"status": "resolved", "note": "fee corrected via journal adjustment"}, headers=admin)
    assert client.get("/admin/money/exceptions?status=resolved", headers=admin).json()["counts"]["resolved"] == 1
    assert client.put("/admin/money/exceptions/nope:x", json={"note": "?"}, headers=admin).status_code == 404
