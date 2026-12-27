"""Where a store's buyers come from, its growth page and the 12 weeks (leadDoors, growthView, contentPlan): OFF; one closed word, first door 90 days, asked once, small numbers hidden, facts only from the store, nothing posted."""
import pytest
from sqlalchemy import select
from app import export_kv, models as M, models_shop as S, shop_base as B, shop_doors as D, shop_erase, shop_plan12 as W
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, k, ok, put, shop      # noqa: F401

@pytest.fixture(autouse=True)
def _on(monkeypatch):
    for p in (D.DOORS, D.GROWTH, W.PART): assert BASE["features"][p] is False; monkeypatch.setitem(BASE["features"], p, True)
def door(x, w, h=None): return x.c.post(f"/shop/stores/{x.sid}/door", headers=h or x.buyer, json={"door": w})
def get(x, p, h=None): return x.c.get(f"/shop/stores/{x.sid}/{p}", headers=h or x.seller)
def rows(ns):
    with SessionLocal() as db: return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == ns))}
def bought(x, h=None): ok(put(x, x.dal, 1, h=h)); return buy(x, h, key=k())

def test_each_switch_closes_its_own_part(shop, monkeypatch):
    x = shop; o = bought(x); p = o["parts"][0]["id"]
    monkeypatch.setitem(BASE["features"], D.DOORS, False); assert door(x, "qr").status_code == 404 and get(x, f"orders/{p}/door").status_code == 404 and ok(x.c.get(f"/shop/orders/{o['id']}/door", headers=x.buyer)) == {"items": []} and ok(get(x, "growth"))["asks"] is False
    monkeypatch.setitem(BASE["features"], D.GROWTH, False); assert get(x, "growth").status_code == 404 and get(x, "plan12").status_code == 200
    monkeypatch.setitem(BASE["features"], W.PART, False); assert get(x, "plan12").status_code == 404 and x.c.post(f"/shop/stores/{x.sid}/plan12", headers=x.seller).status_code == 404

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
    x = shop; me = ok(x.c.get("/me", headers=x.buyer))["id"]; ok(door(x, "chat")); bought(x); own = ok(x.c.get("/me", headers=x.seller))["id"]; ok(x.c.post(f"/shop/stores/{x.sid}/plan12", headers=x.seller))
    with SessionLocal() as db:
        got = str(export_kv.export(db, me)[0]); assert "shopdoor" in got and "orderdoor" in got and "storeplan" in str(export_kv.export(db, own)[0])
        shop_erase.erase(db, me); shop_erase.erase(db, own); db.commit()
    assert not rows(D.FIRST) and not rows(D.ORDER) and not rows(W.NS)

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

def test_twelve_weeks_from_the_store_s_own_facts(shop, monkeypatch):
    x = shop; u = f"/shop/stores/{x.sid}/plan12"; assert ok(x.c.get(u, headers=x.seller))["from"] is None and x.c.get(u, headers=x.buyer).status_code == 404 and x.c.post(f"{u}/1/draft", headers=x.seller, json={}).status_code == 404
    with SessionLocal() as db: posts = len(list(db.scalars(select(M.Post.id))))
    v = ok(x.c.post(u, headers=x.seller)); assert len(v["weeks"]) == 12 and v["weeks"][0]["product"]["name"] in ("Rice", "Dal") and v["weeks"][0]["from"] == v["from"] <= v["today"]
    monkeypatch.setattr("app.rji_models.generate", lambda *a, **q: (_ for _ in ()).throw(RuntimeError("no model")))
    for lang, sign in (("en", "Have you"), ("ta", "எங்க"), ("ml", "ഞങ്ങളുടെ")):
        w = ok(x.c.post(f"{u}/1/draft", headers=x.seller, json={"lang": lang}))["weeks"][0]; assert w["by"] == "words" and sign in w["text"] and w["product"]["name"] in w["text"] and "₹" + W.rupees(w["product"]["price"]) in w["text"] and w["changed"] is False
    pid = w["product"]["id"]; ok(x.c.patch(f"/shop/stores/{x.sid}/products/{pid}", headers=x.seller, json={"price": 5100})); assert ok(x.c.get(u, headers=x.seller))["weeks"][0]["changed"] is True      # the old price stands in the text
    w = ok(x.c.put(f"{u}/2", headers=x.seller, json={"text": "My own words", "done": True}))["weeks"][1]; assert w["text"] == "My own words" and w["by"] == "you" and w["done"]
    assert x.c.put(f"{u}/13", headers=x.seller, json={"done": True}).status_code == 422 and x.c.put(f"{u}/1", headers=x.other, json={"done": True}).status_code == 404
    with SessionLocal() as db: assert len(list(db.scalars(select(M.Post.id)))) == posts      # nothing is posted

def test_raji_keeps_to_the_facts(shop, monkeypatch):
    x = shop; u = f"/shop/stores/{x.sid}/plan12"; ok(x.c.post(u, headers=x.seller)); seen = []
    monkeypatch.setattr("app.rji_ai.gate", lambda *a, **q: {"tier": "free"}); say = lambda t: monkeypatch.setattr("app.rji_models.generate", lambda *a, **q: seen.append(q) or {"text": t, "source": "server", "model": "m"})      # noqa: E731
    say("Come and try it today, only ₹10 this week!"); assert ok(x.c.post(f"{u}/1/draft", headers=x.seller, json={}))["weeks"][0]["by"] == "words"      # a price nobody gave
    say("Fresh in our store today. Come and see it."); w = ok(x.c.post(f"{u}/1/draft", headers=x.seller, json={}))["weeks"][0]; assert w["by"] == "raji" and w["text"].startswith("Fresh") and all(q["prefer"] == "server" for q in seen)

def test_a_festival_week_sells_nothing(shop, monkeypatch):
    x = shop; u = f"/shop/stores/{x.sid}/plan12"; monkeypatch.setattr(W, "festivals", lambda db, u, s: [{"name": "Pongal", "date": W._today().isoformat()}]); v = ok(x.c.post(u, headers=x.seller))["weeks"][0]; assert v["topic"] == "festival" and v["product"] is None and v["festival"]["name"] == "Pongal"
    w = ok(x.c.post(f"{u}/1/draft", headers=x.seller, json={"lang": "ta"}))["weeks"][0]; assert "Pongal" in w["text"] and "₹" not in w["text"]
