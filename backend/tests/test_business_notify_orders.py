"""R169 s11 end to end on vibeloop3's shop orders (biz_tools): order notices behind bizNotifyOrders, OFF."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login
from tests.test_adworks import business, on as ads_on
from tests.test_biz_tools import parts
from tests.test_v5 import set_features
pytestmark = pytest.mark.usefixtures("dated")


def told(uid):
    with SessionLocal() as db: return [n.title for n in db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.kind == "biz_order").order_by(M.Notice.at)]


def test_order_steps_tell_the_other_side(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya); client.put("/admin/money/settings", json={"store": True}, headers=admin)
    parts(monkeypatch, "bizCatalog")
    pid = client.post("/store/products", headers=riya, json={"title": "Kolhapuri chappal", "price": 89900, "kind": "physical", "stock": 9}).json()["id"]
    u1 = login(client, "u1@demo.vibeloop.app"); buyer = client.get("/me", headers=u1).json()["id"]
    def order():
        client.put("/businesses/usr_riya/cart", headers=u1, json={"items": [{"productId": pid, "qty": 1}]})
        return client.post("/businesses/usr_riya/cart/order", headers=u1).json()["orderId"]
    st = lambda h, o, s: client.post(f"/biz-orders/{o}/status", headers=h, json={"status": s}).status_code      # noqa: E731
    o = order(); assert told("usr_riya") == []                                    # switch OFF: nothing
    set_features(client, admin, bizNotifyOrders=True)
    o = order(); assert len(told("usr_riya")) == 1                                # new: the shop
    assert st(riya, o, "accepted") == 200 and st(riya, o, "ready") == 200 and st(riya, o, "done") == 200
    assert len(told(buyer)) == 3
    o = order(); assert st(u1, o, "cancelled") == 200 and len(told("usr_riya")) == 3 and len(told(buyer)) == 3   # the buyer cancelled: only the shop
    o = order(); assert st(riya, o, "cancelled") == 200 and len(told(buyer)) == 4                                  # the shop cancelled: the buyer
