"""Where a store's buyers come from, and its growth page (leadDoors, growthView): OFF; one closed word, first door 90 days, asked once, small numbers hidden."""
import pytest
from sqlalchemy import select
from app import export_kv, models as M, models_shop as S, shop_base as B, shop_doors as D, shop_erase, shop_hush as X
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, k, ok, put, shop      # noqa: F401

@pytest.fixture(autouse=True)
def _on(monkeypatch):
    for p in (D.DOORS, D.GROWTH): assert BASE["features"][p] is False; monkeypatch.setitem(BASE["features"], p, True)
def door(x, w, h=None): return x.c.post(f"/shop/stores/{x.sid}/door", headers=h or x.buyer, json={"door": w})
def get(x, p, h=None): return x.c.get(f"/shop/stores/{x.sid}/{p}", headers=h or x.seller)
def rows(ns):
    with SessionLocal() as db: return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == ns))}
def bought(x, h=None): ok(put(x, x.dal, 1, h=h)); return buy(x, h, key=k())

def test_each_switch_closes_its_own_part(shop, monkeypatch):
    x = shop; o = bought(x); p = o["parts"][0]["id"]
    monkeypatch.setitem(BASE["features"], D.DOORS, False); assert door(x, "qr").status_code == 404 and get(x, f"orders/{p}/door").status_code == 404 and ok(x.c.get(f"/shop/orders/{o['id']}/door", headers=x.buyer)) == {"items": []} and ok(get(x, "growth"))["asks"] is False
    monkeypatch.setitem(BASE["features"], D.GROWTH, False); assert get(x, "growth").status_code == 404

def test_the_first_door_counts_and_only_the_word_is_shown(shop):
    x = shop; me = ok(x.c.get("/me", headers=x.buyer))["id"]; assert door(x, "a neighbour's phone").status_code == 422
    ok(door(x, "qr")); ok(door(x, "post")); ok(door(x, "ad", x.seller)); assert {a: v["w"] for a, v in rows(D.FIRST).items()} == {f"{me}:{x.sid}": "qr"}      # the first; never the store's own people
    o = bought(x); p = o["parts"][0]["id"]; assert ok(get(x, f"orders/{p}/door")) == {"door": "qr"} and get(x, f"orders/{p}/door", x.other).status_code == 404
    assert ok(x.c.get(f"/shop/orders/{o['id']}/door", headers=x.buyer)) == {"items": []}      # known already: nobody is asked
    with SessionLocal() as db: r = db.get(M.KV, (D.FIRST, f"{me}:{x.sid}")); r.value = {**r.value, "at": M.now_ms() - D.KEEP - 1}; db.commit()
    o = bought(x); assert ok(get(x, f"orders/{o['parts'][0]['id']}/door")) == {"door": None}; ok(door(x, "post")); assert rows(D.FIRST)[f"{me}:{x.sid}"]["w"] == "post"      # after 90 days it begins again

def test_one_question_after_an_order(shop):
    x = shop; o = bought(x); p = o["parts"][0]["id"]; u = f"/shop/orders/{o['id']}"; assert ok(x.c.get(f"{u}/door", headers=x.buyer))["items"] == [{"part": p, "store": "Selvi Foods"}]
    assert x.c.get(f"{u}/door", headers=x.other).status_code == 404 and x.c.post(f"{u}/parts/{p}/door", headers=x.other, json={"door": "qr"}).status_code == 404
    ok(x.c.post(f"{u}/parts/{p}/door", headers=x.buyer, json={"door": "friend"})); assert ok(x.c.get(f"{u}/door", headers=x.buyer)) == {"items": []} and x.c.post(f"{u}/parts/{p}/door", headers=x.buyer, json={"door": "ad"}).status_code == 404
    assert ok(get(x, f"orders/{p}/door")) == {"door": "friend"}
    o = bought(x); p = o["parts"][0]["id"]; ok(x.c.post(f"/shop/orders/{o['id']}/parts/{p}/door", headers=x.buyer, json={"door": None})); assert ok(x.c.get(f"/shop/orders/{o['id']}/door", headers=x.buyer)) == {"items": []} and ok(get(x, f"orders/{p}/door")) == {"door": None}

def test_their_copy_has_it_and_leaving_takes_it(shop):
    x = shop; me = ok(x.c.get("/me", headers=x.buyer))["id"]; ok(door(x, "chat")); bought(x)
    with SessionLocal() as db:
        got = str(export_kv.export(db, me)[0]); assert "shopdoor" in got and "orderdoor" in got
        shop_erase.erase(db, me); db.commit()
    assert not rows(D.FIRST) and not rows(D.ORDER)

def test_growth_says_not_enough_and_then_counts_people(shop, monkeypatch):
    x = shop; bought(x); g = ok(get(x, "growth")); assert g["buyers"] is None and g["doors"] == [] and g["itself"] is None and g["signs"] == [] and g["least"] == 20
    assert get(x, "growth", x.buyer).status_code == 404
    with SessionLocal() as db:
        us = [M.User(id=f"usr_door{i}", handle=f"@door{i}", name=f"Door {i}", email=f"door{i}@example.test", password_hash="x") for i in range(56)]; db.add_all(us); db.flush(); now = M.now_ms()
        for i, u in enumerate(us):
            for j in range(2 if i < 5 else 1):      # five of them bought twice: still one person each
                o = S.ShopOrder(number=f"LV-D{i}-{j}", buyer_id=u.id, key=f"d{i}{j}", total=100, at=now - B.DAY); db.add(o); db.flush(); p = S.ShopOrderPart(order_id=o.id, store_id=x.sid, seller_id="usr_riya", service="quick", state="delivered", total=100, at=now - B.DAY); db.add(p); db.flush()
                db.add(M.KV(ns=D.ORDER, key=f"{u.id}:{p.id}", value={"w": "qr" if i < 30 else "friend" if i < 54 else "ad", "how": "seen", "at": now}))
        db.commit()
    g = ok(get(x, "growth")); assert g["buyers"] == 60 and "ad" not in str(g["doors"]) and [d["door"] for d in g["doors"]] == ["qr", "other"] and g["itself"] == 45      # 2 came by an ad: hidden, and the group beside it too, so nobody can subtract
    assert {"key": "top", "door": "qr"} in g["signs"] and not any(s["key"] in ("more", "fewer", "same") for s in g["signs"])      # nothing to compare with

def test_a_word_under_a_post_brings_a_buyer_to_the_writers_store(shop):
    x = shop; me = ok(x.c.get("/me", headers=x.buyer))["id"]
    with SessionLocal() as db: D.brought(db, db.get(M.User, me), "usr_riya", "post"); D.brought(db, db.get(M.User, "usr_riya"), "usr_riya", "post"); db.commit()
    assert {k: v["w"] for k, v in rows(D.FIRST).items()} == {f"{me}:{x.sid}": "post"}

def test_a_chat_opened_through_a_door(shop, monkeypatch):
    """The buyer's app says the 1:1 chat with the owner came from a post: the same first door as on the store, the owner's chat bar reads the word, the next order takes it; the owner is no buyer; switch off, nothing."""
    x = shop; me = ok(x.c.get("/me", headers=x.buyer))["id"]; monkeypatch.setitem(BASE["features"], X.PART, True)
    cid = ok(x.c.post(f"/shop/stores/{x.sid}/chat", headers=x.buyer, json={}))["convId"]
    assert x.c.get(f"/conv/{cid}/door", headers=x.buyer).status_code == 404 and ok(x.c.get(f"/conv/{cid}/door", headers=x.seller)) == {"door": None}
    assert ok(x.c.put(f"/conv/{cid}/door", headers=x.buyer, json={"door": "post"})) == {"kept": 1} and rows(D.FIRST)[f"{me}:{x.sid}"]["w"] == "post"
    assert ok(x.c.put(f"/conv/{cid}/door", headers=x.buyer, json={"door": "ad"})) == {"kept": 0} and ok(x.c.get(f"/conv/{cid}/door", headers=x.seller)) == {"door": "post"}      # the first door stands
    o = bought(x); assert ok(get(x, f"orders/{o['parts'][0]['id']}/door")) == {"door": "post"}      # the order takes it
    assert x.c.put(f"/conv/{cid}/door", headers=x.seller, json={"door": "post"}).status_code == 404      # the owner is no buyer of their own store
    monkeypatch.setitem(BASE["features"], D.DOORS, False); assert x.c.put(f"/conv/{cid}/door", headers=x.buyer, json={"door": "post"}).status_code == 404 and x.c.get(f"/conv/{cid}/door", headers=x.seller).status_code == 404
