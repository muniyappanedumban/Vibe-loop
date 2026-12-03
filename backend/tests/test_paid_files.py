"""HGV2-23: rights declaration, public preview vs paid file, access history, watermark label, revoke / restore."""
from app.db import SessionLocal
from app import models as M
from app.routes_money import mark_paid
from tests.conftest import login
from tests.test_store_access import _file


def setup(client, admin, monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
    client.put("/admin/money/settings", headers=admin, json={"money": True, "store": True})
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)

def buy(client, h, pid):
    o = client.post("/store/orders", headers=h, json={"productId": pid}).json()
    with SessionLocal() as db: mark_paid(db, o["orderId"], "razorpay"); db.commit()
    return o["orderId"]


def test_rights_preview_history_watermark_revoke(client, riya, admin, monkeypatch):
    setup(client, admin, monkeypatch)
    body = {"title": "LUT pack", "price": 9900, "mediaUrl": _file(), "previewUrl": _file()}
    r = client.post("/store/products", headers=riya, json=body)
    assert r.status_code == 400 and "rights" in r.json()["detail"]
    p = client.post("/store/products", headers=riya, json={**body, "rightsDeclared": True}).json()
    assert p["rightsDeclared"] and p["previewUrl"]
    buyer = login(client, "u4@demo.vibeloop.app")
    assert client.get(f"/store/products/{p['id']}/access", headers=buyer).status_code == 403
    oid = buy(client, buyer, p["id"])
    a = client.get(f"/store/products/{p['id']}/access?mode=download", headers=buyer).json()
    assert a["mode"] == "download" and a["watermark"].startswith("Licensed to @") and a["watermark"].endswith(oid)
    client.get(f"/store/products/{p['id']}/access", headers=buyer)
    h = client.get(f"/me/purchases/{p['id']}/history", headers=buyer).json()
    assert [x["mode"] for x in h] == ["open", "download"]
    b = client.get(f"/store/products/{p['id']}/buyers", headers=riya).json()
    assert b[0]["userId"] == "u4" and b[0]["opens"] == 2 and not b[0]["revoked"]
    assert client.get(f"/store/products/{p['id']}/buyers", headers=buyer).status_code == 403
    assert client.post(f"/store/products/{p['id']}/revoke", headers=buyer, json={"userId": "u4", "reason": "nope nope"}).status_code == 403
    assert client.post(f"/store/products/{p['id']}/revoke", headers=riya, json={"userId": "u4", "reason": "chargeback filed"}).json()["ok"]
    assert client.get(f"/store/products/{p['id']}/access", headers=buyer).status_code == 403
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.user_id == "u4", M.Notice.title == "Access removed").count() == 1
    client.post(f"/store/products/{p['id']}/restore", headers=riya, json={"userId": "u4"})
    assert client.get(f"/store/products/{p['id']}/access", headers=buyer).status_code == 200


def test_patch_to_paid_needs_rights(client, riya, admin, monkeypatch):
    setup(client, admin, monkeypatch)
    p = client.post("/store/products", headers=riya, json={"title": "Free guide", "price": 0, "mediaUrl": _file()}).json()
    assert client.patch(f"/store/products/{p['id']}", headers=riya, json={"price": 4900}).status_code == 400
    assert client.patch(f"/store/products/{p['id']}", headers=riya, json={"price": 4900, "rightsDeclared": True}).json()["rightsDeclared"]


def test_only_a_buyer_can_lose_access_and_staff_removals_stay(client, riya, admin, monkeypatch):
    setup(client, admin, monkeypatch)
    pid = client.post("/store/products", headers=riya, json={"title": "LUT pack", "price": 9900, "mediaUrl": _file(), "rightsDeclared": True}).json()["id"]
    go = lambda h, what, **j: client.post(f"/store/products/{pid}/{what}", headers=h, json={"userId": "u4", **j})      # noqa: E731
    assert go(riya, "revoke", reason="you never bought this").status_code == 404
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.user_id == "u4", M.Notice.title == "Access removed").count() == 0
    for x in ("u4", "u5"): buy(client, login(client, f"{x}@demo.vibeloop.app"), pid)
    assert go(riya, "revoke", reason="call me on 9876543210 now").status_code in (400, 422)
    one = client.get(f"/store/products/{pid}/buyers?limit=1", headers=riya).json(); two = client.get(f"/store/products/{pid}/buyers?limit=1&after={one[0]['userId']}", headers=riya).json()
    assert [x["userId"] for x in one + two] == ["u4", "u5"]
    assert go(admin, "revoke", reason="chargeback filed").json()["ok"] and client.get(f"/store/products/{pid}/buyers", headers=riya).json()[0]["canRestore"] is False
    assert go(riya, "restore").status_code == 403 and go(admin, "restore").status_code == 200
    assert go(riya, "revoke", reason="chargeback filed").json()["ok"] and go(riya, "restore").status_code == 200
