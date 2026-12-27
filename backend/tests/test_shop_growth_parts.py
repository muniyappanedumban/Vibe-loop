"""Came from, the growth view and the content plan (leadDoors, growthView, contentPlan OFF; lead_doors.py, growth_view.py, content_plan.py)."""
from app.config_resolver import BASE
from tests.test_shop_orders import buy, ok, put, shop      # noqa: F401

def on(monkeypatch, *keys):
    for k in keys: monkeypatch.setitem(BASE["features"], k, True)
def chat_of(x): return ok(x.c.post(f"/shop/stores/{x.sid}/chat", headers=x.buyer, json={}))["convId"]

def test_all_three_are_gone_while_off(shop):      # noqa: F811
    x = shop; cid = chat_of(x)
    assert ok(x.c.put(f"/conv/{cid}/door", headers=x.buyer, json={"door": "post"}))["kept"] is False
    assert x.c.get("/me/doors", headers=x.seller).status_code == 404 and x.c.get("/me/biz-growth", headers=x.seller).status_code == 404
    assert x.c.get("/me/content-plan", headers=x.seller).status_code == 404
    assert put(x, x.rice, 1).status_code == 200; o = buy(x); assert ok(x.c.get(f"/shop/orders/{o['id']}/heard", headers=x.buyer))["ask"] is False

def test_the_first_door_counts_and_the_buyer_may_say_once(shop, monkeypatch):      # noqa: F811
    x = shop; on(monkeypatch, "leadDoors", "growthView"); cid = chat_of(x)      # opened from the store's page: "store"
    assert ok(x.c.put(f"/conv/{cid}/door", headers=x.buyer, json={"door": "post"}))["kept"] is False      # a later door changes nothing
    assert x.c.put(f"/conv/{cid}/door", headers=x.buyer, json={"door": "word"}).status_code == 422      # only the app's own doors come from the app
    assert put(x, x.rice, 1).status_code == 200; o = buy(x)
    assert ok(x.c.get("/me/doors", headers=x.seller, params={"orders": o["id"], "chats": cid})) == {"orders": {o["id"]: "store"}, "chats": {cid: "store"}}
    h = ok(x.c.get(f"/shop/orders/{o['id']}/heard", headers=x.buyer)); assert h["ask"] is True and "friend" in [a["id"] for a in h["options"]]
    assert x.c.get(f"/shop/orders/{o['id']}/heard", headers=x.seller).status_code == 404      # only the buyer is asked
    ok(x.c.post(f"/shop/orders/{o['id']}/heard", headers=x.buyer, json={"door": "friend"}))
    assert x.c.post(f"/shop/orders/{o['id']}/heard", headers=x.buyer, json={"door": "ad"}).status_code == 409      # once per business
    assert ok(x.c.get(f"/shop/orders/{o['id']}/heard", headers=x.buyer))["ask"] is False
    assert ok(x.c.get("/me/doors", headers=x.seller, params={"orders": o["id"], "chats": cid})) == {"orders": {o["id"]: "friend"}, "chats": {cid: "friend"}}
    assert ok(x.c.get("/me/doors", headers=x.buyer, params={"orders": o["id"]}))["orders"] == {}      # not the buyer's own store: left out
    g = ok(x.c.get("/me/biz-growth", headers=x.seller, params={"days": 30}))
    row = next(r for r in g["doors"] if r["door"] == "friend")
    assert row["chats"] == 1 and row["orders"] == 1 and row["per100"] == 100 and row["sales"] == g["total"]["sales"] > 0 and g["best"] == "friend"
    assert x.c.get("/me/biz-growth", headers=x.seller, params={"days": 15}).status_code == 422

def test_the_plan_has_twelve_weeks_drafts_and_states(shop, monkeypatch):      # noqa: F811
    x = shop; on(monkeypatch, "contentPlan")
    p = ok(x.c.get("/me/content-plan", headers=x.seller)); assert len(p["weeks"]) == 12 and all(len(w["slots"]) == 3 for w in p["weeks"])
    assert [w["phase"] for w in p["weeks"]][::4] == ["teach", "prove", "invite"] and p["week"] == 1 and p["counts"]["planned"] == 36
    assert "Behind the counter at" in p["weeks"][1]["slots"][2]["title"]
    p = ok(x.c.put("/me/content-plan/2/3", headers=x.seller, json={"state": "posted", "title": "Our counter, early morning"}))
    assert p["counts"]["posted"] == 1 and p["weeks"][1]["slots"][2]["title"] == "Our counter, early morning"
    again = ok(x.c.get("/me/content-plan", headers=x.seller)); assert again["counts"]["posted"] == 1 and again["weeks"][1]["slots"][2]["title"] == "Our counter, early morning"      # kept, not only answered
    d = ok(x.c.post("/me/content-plan/1/1/draft", headers=x.seller)); assert d["by"] == "template" and d["text"] and d["plan"]["weeks"][0]["slots"][0]["state"] == "drafted"
    assert ok(x.c.get("/me/content-plan", headers=x.seller))["weeks"][0]["slots"][0]["text"] == d["text"]
    assert x.c.post("/me/content-plan/1/1/remind", headers=x.seller, json={"at": 0}).status_code == 404      # reminders need RAJI scheduling
    assert x.c.put("/me/content-plan/13/1", headers=x.seller, json={"state": "posted"}).status_code == 404
    assert ok(x.c.delete("/me/content-plan", headers=x.seller))["counts"]["planned"] == 36
