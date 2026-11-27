"""HGV2-D2 (vlq #147): no physical products; the paid file is shown only to its creator and buyers, via signed links."""
from app.db import SessionLocal
from app import models as M
from app.routes_money import mark_paid
from tests.conftest import login


def _file(owner="usr_riya"):
    db = SessionLocal(); mid = M.nid("f").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id=owner, mime="application/zip", size=10, kind="file")); db.commit(); db.close()
    return f"/media/{mid}.zip"

def test_physical_refused_and_paid_file_locked_until_paid(client, riya, admin, monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
    client.put("/admin/money/settings", headers=admin, json={"money": True, "store": True})
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    assert client.post("/store/products", json={"title": "T-shirt", "price": 49900, "kind": "physical", "mediaUrl": _file()}, headers=riya).status_code == 400
    assert client.post("/store/products", json={"title": "Empty", "price": 9900}, headers=riya).status_code == 400  # paid needs a file
    assert client.post("/store/products", json={"title": "Not mine", "price": 9900, "mediaUrl": _file("u4")}, headers=riya).status_code == 400
    pid = client.post("/store/products", json={"title": "LUT pack", "price": 9900, "mediaUrl": _file(), "rightsDeclared": True}, headers=riya).json()["id"]
    assert client.patch(f"/store/products/{pid}", json={"kind": "physical"}, headers=riya).status_code == 400
    buyer = login(client, "u4@demo.vibeloop.app")
    item = next(p for p in client.get("/store", headers=buyer).json() if p["id"] == pid)
    assert item["mediaUrl"] is None and item["locked"] is True and item["owned"] is False
    assert client.get(f"/store/products/{pid}/access", headers=buyer).status_code == 403
    o = client.post("/store/orders", json={"productId": pid}, headers=buyer).json()
    assert client.get(f"/store/products/{pid}/access", headers=buyer).status_code == 403  # not paid yet
    db = SessionLocal(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); db.close()
    link = client.get(f"/store/products/{pid}/access", headers=buyer).json()["url"]
    assert "sig=" in link and "exp=" in link
    assert client.get(link.split("?")[0], headers={}).status_code in (403, 404)  # the bare file is not public
    assert [p["id"] for p in client.get("/me/purchases", headers=buyer).json()] == [pid]
    assert client.post("/store/orders", json={"productId": pid}, headers=buyer).status_code == 409  # already owned
    assert client.post("/store/orders", json={"productId": pid}, headers=riya).status_code == 400  # own item
    mine = next(p for p in client.get("/store", headers=riya).json() if p["id"] == pid); assert mine["owned"] and mine["mediaUrl"]
