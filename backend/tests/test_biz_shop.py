"""LoopVib Business steps 2 and 3: the owner's catalogue, the orders list, enquiries, bookings and what a chat shows. Nothing is ever paid."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.erase_extra import _biz_orders
from tests.conftest import login
from tests.test_adworks import business, on as ads_on
from tests.test_biz_tools import chat, parts
pytestmark = pytest.mark.usefixtures("dated")
RIYA = "/businesses/usr_riya"; POT = {"title": "Clay pot", "price": 25000, "kind": "physical"}


def test_catalogue_without_the_money_shop(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app")
    assert client.get("/me/catalogue", headers=riya).status_code == 404
    parts(monkeypatch, "bizCatalog"); client.put("/admin/money/settings", json={"store": False}, headers=admin)      # payments closed: the list still works
    pid = client.post("/store/products", headers=riya, json=POT).json()["id"]
    assert client.get("/me/catalogue", headers=u1).status_code == 403 and client.patch(f"/store/products/{pid}", headers=u1, json={"price": 1}).status_code in (403, 404)
    assert client.patch(f"/store/products/{pid}", headers=riya, json={"price": 30000, "stock": 4}).json()["price"]
    assert client.patch(f"/store/products/{pid}", headers=riya, json={"kind": "digital"}).status_code != 200      # no way round the closed shop
    assert client.post("/store/products", headers=riya, json={"title": "File", "price": 0}).status_code != 200
    assert [(x["price"], x["stock"]) for x in client.get("/me/catalogue", headers=riya).json() if x["id"] == pid] == [(30000, 4)]
    client.patch(f"/store/products/{pid}", headers=riya, json={"active": False})
    assert pid not in [x["id"] for x in client.get(f"{RIYA}/catalogue", headers=u1).json()]
    assert [x["active"] for x in client.get("/me/catalogue", headers=riya).json() if x["id"] == pid] == [False]


def test_orders_list_enquiry_and_price_on_request(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya); parts(monkeypatch, "bizCatalog"); u1 = login(client, "u1@demo.vibeloop.app")
    pid = client.post("/store/products", headers=riya, json=POT).json()["id"]; ask = client.post("/store/products", headers=riya, json={**POT, "title": "Big pot", "price": 0}).json()["id"]
    assert client.put(f"{RIYA}/cart", headers=u1, json={"items": [{"productId": ask, "qty": 1}]}).status_code == 409
    cid = client.post(f"{RIYA}/enquiry", headers=u1, json={"productId": ask, "text": "What does it cost?"}).json()["convId"]
    m = client.get(f"/conv/{cid}/messages", headers=riya).json(); m = m if isinstance(m, list) else m["items"]
    assert any(x.get("text") == "What does it cost?" and (x.get("ref") or {}).get("catalogue", {}).get("ask") for x in m)
    client.put(f"{RIYA}/cart", headers=u1, json={"items": [{"productId": pid, "qty": 2}]}); oid = client.post(f"{RIYA}/cart/order", headers=u1).json()["orderId"]
    shop = client.get("/me/biz-orders", headers=riya).json()["items"][0]; mine = client.get("/me/biz-orders?side=buyer", headers=u1).json()["items"][0]
    assert shop["id"] == mine["id"] == oid and shop["moves"] == ["accepted", "cancelled"] and mine["moves"] == ["cancelled"] and shop["items"] == [{"title": "Clay pot", "qty": 2}]
    assert oid not in [x["id"] for s in ("shop", "buyer") for x in client.get(f"/me/biz-orders?side={s}", headers=login(client, "u2@demo.vibeloop.app")).json()["items"]]
    assert client.get("/me/biz-orders?limit=1", headers=riya).json()["items"][0]["id"] == oid


def test_bookings(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app"); parts(monkeypatch, "bizBooking"); now = M.now_ms(); H = 3_600_000
    ask = lambda ms, h=u1, note="": client.post(f"{RIYA}/booking", headers=h, json={"when": ms, "note": note})      # noqa: E731
    assert ask(now + H).status_code == 404                                  # the business hasn't opened it
    assert client.put("/me/biz-tools", headers=riya, json={"booking": {"on": True, "text": "Haircut 30 minutes"}}).json()["booking"]["on"]
    assert ask(now - H).status_code == 400 and ask(now + 90 * 86_400_000).status_code == 400 and ask(now + H, riya).status_code == 400
    r = ask(now + H, note="Two people").json(); oid = r["orderId"]
    assert ask(now + H).status_code == 409 and ask(now + 2 * H).status_code == 200 and ask(now + 3 * H).status_code == 200 and ask(now + 4 * H).status_code == 409
    o = client.get(f"/biz-orders/{oid}", headers=riya).json(); assert o["kind"] == "booking" and o["when"] == now + H and o["moves"] == ["accepted", "cancelled"]
    st = lambda h, s: client.post(f"/biz-orders/{oid}/status", headers=h, json={"status": s}).status_code      # noqa: E731
    assert st(u1, "accepted") == 409 and st(riya, "accepted") == 200 and st(riya, "ready") == 409 and st(riya, "done") == 200
    m = client.get(f"/conv/{r['convId']}/messages", headers=u1).json(); m = m if isinstance(m, list) else m["items"]
    assert any((x.get("text") or "").startswith("Booking accepted · ") for x in m) and not any("₹" in (x.get("text") or "") for x in m if "Booking" in (x.get("text") or ""))
    assert not any(x.get("automatic") for x in m)      # a person accepted it: not an automatic reply
    with SessionLocal() as db:
        _biz_orders(db, "u1"); db.commit(); v = db.get(M.KV, ("bizorder", oid)).value
    assert v["buyer"] is None and "note" not in v
    assert client.get("/me/biz-orders", headers=riya).json()["items"][0]["with"] is None


def test_what_a_chat_shows(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya); u1 = login(client, "u1@demo.vibeloop.app"); cid = chat("u1", "usr_riya")
    assert client.get(f"/conv/{cid}/business", headers=u1).json() == {"mine": None, "shop": None}
    parts(monkeypatch, "bizLabels", "bizReplies", "bizBroadcast")
    assert client.get(f"/conv/{cid}/business", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404
    client.put("/me/biz-tools", headers=riya, json={"labels": [{"id": "new", "name": "New"}], "replies": [{"short": "hi", "text": "Hello"}]}); client.put(f"/conv/{cid}/biz-labels", headers=riya, json={"labels": ["new"]})
    mine = client.get(f"/conv/{cid}/business", headers=riya).json()["mine"]; assert mine["picked"] == ["new"] and mine["replies"][0]["short"] == "hi"
    assert client.get(f"/conv/{cid}/business", headers=u1).json()["mine"] is None                          # labels are the business's own
    client.put("/me/broadcast-lists/vip", headers=riya, json={"name": "VIP", "members": []})
    assert client.get(f"/conv/{cid}/business", headers=u1).json()["shop"]["optedIn"] is False
    client.put(f"{RIYA}/broadcasts", headers=u1, json={"on": True})
    assert client.get(f"/conv/{cid}/business", headers=u1).json()["shop"]["optedIn"] is True
    assert "u1" in [p["id"] for p in client.get("/me/broadcast-lists", headers=riya).json()["people"]]
