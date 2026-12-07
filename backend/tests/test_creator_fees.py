"""R137 creator fees: OFF by default, the percentage shown is the one the sale books, only the person's own month."""
from tests.test_books import money_on, paid_order


def test_creator_fees(client, riya, admin):
    url = "/me/earnings/fees"
    assert client.get(url).status_code == 401 and client.get(url, headers=riya).status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"creatorFees": True}}).status_code == 200
    assert client.get(url, headers=riya).status_code == 404      # money itself is off
    money_on(client, admin)
    assert client.post("/admin/commission/rules", headers=admin, json={"scope": "product", "product": "gift", "creatorSharePct": 80}).status_code == 200
    paid_order(100000); oid = paid_order(50000, kind="product")
    r = client.post("/admin/money/refunds", json={"orderId": oid, "amount": 50000}, headers=admin).json()
    client.put(f"/admin/money/refunds/{r['id']}", json={"status": "processed", "providerRef": "rf"}, headers=admin)
    d = client.get(url, headers=riya).json(); pct = {x["kind"]: (x["feePct"], x["youKeepPct"]) for x in d["fees"]}
    assert pct["tip"] == (8.0, 92.0) and pct["gift"] == (20.0, 80.0) and set(pct) == {"tip", "gift", "membership", "digital"}
    assert {k: d["month"][k] for k in ("earned", "fee", "sales", "refunds")} == {"earned": 92000, "fee": 8000, "sales": 2, "refunds": 1}
