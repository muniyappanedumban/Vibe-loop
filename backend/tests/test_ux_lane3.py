"""vibeloop8 UX lane 3 (owner 26 Dec, all OFF): refund steps, asking to cancel, and the other small parts of the shop, Lift and plans."""
import secrets
from app import models as M, models_shop as SM, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.models_recon import Refund
from tests.test_shop_orders import buy, do, k, left, ok, put, shop  # noqa: F401
from tests.test_shop_drivers import driver, go, job, people  # noqa: F401
from tests.test_v6 import upload_png as photo


def test_refund_steps_say_only_what_the_server_knows(client, riya):
    uid = client.get("/me", headers=riya).json()["id"]; oid = f"ord_{secrets.token_hex(6)}"; part = f"sp_{secrets.token_hex(5)}"
    with SessionLocal() as db:
        db.add(M.Order(id=oid, user_id=uid, kind="shop_order", ref_id="x", amount=9000, provider="razorpay", provider_ref="pay_1", status="paid", paid_at=M.now_ms())); db.flush()
        a, b = Refund(order_id=oid, amount=5000, reason="Shop: a", status="processing", requested_by="system:shop", at=1000), Refund(order_id=oid, amount=1000, reason="Shop: b", status="requested", requested_by="system:shop", at=2000); db.add_all([a, b]); db.flush()
        db.add(M.Audit(actor="@staff", action="refund.sending", detail=f"{a.id} via razorpay", at=3000))
        kv_put(db, SP.BACK, part, {"done": {}, "refunds": [{"key": "k1", "refundId": a.id, "at": 900, "gross": 4800, "buyerFee": 200, "state": "asked"}, {"key": "k2", "refundId": b.id, "at": 1900, "gross": 1000, "state": "asked"},
                                                         {"key": "k3", "at": 2500, "gross": 700, "state": "by hand"}, {"key": "k4", "at": 2600, "gross": 1, "state": "nothing was paid"}]}); db.commit()
        rs = SP.refund_steps(db, part)
    assert [(r["amount"], r["asked"], r["sent"], r["done"], r["byHand"]) for r in rs] == [(5000, 900, 3000, None, False), (1000, 1900, None, None, False), (700, 2500, None, None, True)]


def test_asking_to_cancel_waits_for_the_store(shop, monkeypatch):      # noqa: F811
    x = shop; ok(put(x, x.rice, 2)); o = buy(x); p = o["parts"][0]["id"]; url = f"/shop/orders/{o['id']}/parts/{p}/cancel-ask"; do(x, p, "accept")
    assert x.c.post(url, headers=x.buyer, json={"why": ""}).status_code == 404 and "cancelAsk" not in ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]      # OFF: as before
    monkeypatch.setitem(BASE["features"], "shopCancelAsk", True)
    assert ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["canAskCancel"] is True
    assert x.c.post(url, headers=x.other, json={"why": ""}).status_code == 404
    me = ok(x.c.post(url, headers=x.buyer, json={"why": "Ordered twice"}))["parts"][0]; assert me["cancelAsk"]["state"] == "asked" and me["canAskCancel"] is False and me["state"] == "accepted"
    ok(x.c.post(url, headers=x.buyer, json={"why": ""}))      # the same tap again
    assert ok(x.c.get(f"/shop/stores/{x.sid}/orders/{p}", headers=x.seller))["cancelAsk"]["why"] == "Ordered twice"
    do(x, p, "packed", 409, media=[photo(x.c, x.seller)])      # answer first
    ans = f"/shop/stores/{x.sid}/cancel-ask/{p}"; assert x.c.post(ans, headers=x.seller, json={"yes": False}).status_code == 422 and x.c.post(ans, headers=x.buyer, json={"yes": True}).status_code == 404
    assert ok(x.c.post(ans, headers=x.seller, json={"yes": False, "why": "Already cooking"}))["cancelAsk"]["state"] == "no"
    me = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]; assert me["cancelAsk"]["answer"] == "Already cooking" and me["canAskCancel"] is False and x.c.post(url, headers=x.buyer, json={"why": ""}).status_code == 409
    ok(put(x, x.rice, 1)); o2 = buy(x); p2 = o2["parts"][0]["id"]; assert x.c.post(f"/shop/orders/{o2['id']}/parts/{p2}/cancel-ask", headers=x.buyer, json={"why": ""}).status_code == 409      # not yet accepted: cancel it yourself
    do(x, p2, "accept"); ok(x.c.post(f"/shop/orders/{o2['id']}/parts/{p2}/cancel-ask", headers=x.buyer, json={"why": ""})); free = left(x, x.rice)["free"]
    assert ok(x.c.post(f"/shop/stores/{x.sid}/cancel-ask/{p2}", headers=x.seller, json={"yes": True}))["state"] == "cancelled" and left(x, x.rice)["free"] == free + 1


def test_plan_use_and_what_a_smaller_plan_takes(client, riya, monkeypatch):
    from app import plan_now as PN
    assert client.get("/me/plan-usage", headers=riya).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "planUsage", True)
    d = client.get("/me/plan-usage", headers=riya).json(); assert d["lose"] == {} and [x["key"] for x in d["items"]] == ["storage"] and d["items"][0]["limit"] > 0 and d["items"][0]["month"] is False
    with SessionLocal() as db:
        big, small = M.Plan(name="Big", perks=["Priority line", "Same perk"]), M.Plan(name="Small", perks=["Same perk"]); db.add_all([big, small]); db.flush()
        kv_put(db, "plan_features", big.id, {"keys": ["hd_download", "watch_party"]}); kv_put(db, "plan_features", small.id, {"keys": ["hd_download"]}); db.commit()
        assert PN.lose(db, big, small) == ["Watch Party", "Priority line"] and PN.lose(db, small, big) == [] and PN.lose(db, None, small) == []


def test_quick_stock_setup_list_and_reach(shop, monkeypatch):      # noqa: F811
    x = shop; url = lambda pid: f"/shop/stores/{x.sid}/products/{pid}/in-stock"
    assert x.c.put(url(x.rice), headers=x.seller, json={"on": False, "key": k()}).status_code == 404 and x.c.get(f"/shop/stores/{x.sid}/setup", headers=x.seller).status_code == 404 and x.c.get("/shop/addresses/reach", headers=x.buyer).status_code == 404      # OFF
    for f in ("shopQuickStock", "shopSetupList", "shopAddressReach"): monkeypatch.setitem(BASE["features"], f, True)
    ok(x.c.put(url(x.rice), headers=x.seller, json={"on": False, "key": k()})); assert left(x, x.rice)["free"] == 0
    ok(x.c.put(url(x.rice), headers=x.seller, json={"on": True, "key": k()})); assert left(x, x.rice)["free"] == 5      # the count it had comes back
    ok(x.c.put(url(x.dal), headers=x.seller, json={"on": False, "key": k()})); assert x.c.put(url(x.dal), headers=x.seller, json={"on": True, "key": k()}).status_code == 422      # it wasn't counted: how many?
    ok(x.c.put(url(x.dal), headers=x.seller, json={"on": True, "qty": 3, "key": k()})); assert left(x, x.dal)["free"] == 3
    assert x.c.put(url(x.rice), headers=x.buyer, json={"on": False, "key": k()}).status_code in (403, 404)
    d = ok(x.c.get(f"/shop/stores/{x.sid}/setup", headers=x.seller)); got = {i["key"]: i for i in d["items"]}
    assert list(got) == ["look", "hours", "area", "items", "payout"] and d["of"] == 5 and got["look"]["done"] is False and got["hours"]["done"] and got["area"]["done"] and got["items"]["done"]
    assert x.c.get(f"/shop/stores/{x.sid}/setup", headers=x.buyer).status_code in (403, 404)
    assert ok(x.c.get("/shop/addresses/reach", headers=x.buyer))["items"] == []      # nothing in the cart
    ok(x.c.post("/shop/addresses", headers=x.buyer, json={"label": "Far", "name": "Asha", "phone": "9876543210", "text": "1 Hill Road", "pin": "562101", "lat": 13.43, "lng": 77.73}))
    ok(put(x, x.rice, 1)); rs = ok(x.c.get("/shop/addresses/reach", headers=x.buyer))["items"]
    assert [r["stores"][0]["reach"] for r in rs] == ["yes", "yes"] and {r["stores"][0]["id"] for r in rs} == {x.sid}      # "on another day" goes that far too
    with SessionLocal() as db: db.get(SM.ShopStore, x.sid).services = ["quick", "collect"]; db.commit()
    assert sorted(r["stores"][0]["reach"] for r in ok(x.c.get("/shop/addresses/reach", headers=x.buyer))["items"]) == ["far", "yes"]      # Quick only: too far for it


def test_why_it_could_not_be_delivered(client, people, monkeypatch):      # noqa: F811
    from app import shop_drivers as SD
    (h, uid), _, (hb, buyer), _ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); j = job(buyer_id=buyer)
    client.post(f"/shop-jobs/{j}/take", headers=h); go(client, h, j, "picked"); go(client, h, j, "at_door"); back = lambda **b: client.post(f"/shop-jobs/{j}/nobody", headers=h, json={"do": "back", **b})
    assert back(why="refused").status_code == 404      # OFF: as before
    monkeypatch.setitem(BASE["features"], "shopFailReasons", True)
    assert back(why="other", note="no").status_code == 422 and back(why="unsafe").status_code == 200; go(client, h, j, "came_back")
    with SessionLocal() as db: assert SD.fail_words(db.get(SD.ShopJob, j).home) == "It was not safe to deliver"
    assert SD.fail_words({"fail": {"why": "other", "note": "Gate locked"}}) == "Something else. Gate locked" and SD.fail_words(None) is None
