"""All prices at once and honest prices (shopPriceMany): shown before it counts, never over the MRP, once for one tap, put back, and only for who may."""
import pytest
from sqlalchemy import delete, select
from app import models as M, models_shop as S, shop_price_many as G
from app.config_resolver import BASE
from app.db import SessionLocal

pytestmark = pytest.mark.usefixtures("dated")

@pytest.fixture
def store(client, riya, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "shop", True); monkeypatch.setitem(BASE["features"], G.PART, True)
    me = client.get("/me", headers=riya).json()["id"]; now = M.now_ms(); ids = ["prd_pm_a", "prd_pm_b", "prd_pm_c"]
    with SessionLocal() as db:
        s = S.ShopStore(owner_id=me, name="Price corner", state="open", kind="home", state_code="TN"); db.add(s); db.flush(); sid = s.id
        for pid, price, was in zip(ids, (10000, 9900, 5000), (None, 10000, None)):
            db.add(M.Product(id=pid, creator_id=me, title=pid[-1].upper(), desc="", price=price, kind="physical", active=True)); db.flush()
            db.add(S.ShopItem(product_id=pid, store_id=sid, state="live", was=was, pictures=[], videos=[], details=[], combo=[], bulk=[]))
        db.flush(); db.add(S.ShopVariant(id="svr_pm", product_id=ids[2], name="Big", options={}, price=8000, active=True))
        for days, price in ((50, 7000), (40, 8000), (20, 12000), (5, 10000)): db.add(S.ShopPrice(product_id=ids[0], variant_id="", price=price, at=now - days * G.DAY))
        db.commit()
    yield sid
    with SessionLocal() as db:
        db.execute(delete(S.ShopPrice).where(S.ShopPrice.product_id.in_(ids))); db.execute(delete(S.ShopVariant).where(S.ShopVariant.product_id.in_(ids))); db.execute(delete(S.ShopItem).where(S.ShopItem.product_id.in_(ids)))
        db.execute(delete(M.Product).where(M.Product.id.in_(ids))); db.execute(delete(M.KV).where(M.KV.ns == G.NS)); db.execute(delete(S.ShopStore).where(S.ShopStore.id == sid)); db.commit()

def test_the_lowest_price_counts_what_it_cost_when_the_month_began(client, riya, store):
    r = client.get(f"/shop/stores/{store}/prices", headers=riya).json(); assert "items" in r, r; a = next(x for x in r["items"] if x["name"] == "A")
    assert a["price"] == 10000 and a["low"] == 8000 and [c["price"] for c in a["changes"]] == [12000, 10000] and r["undo"] is None      # 7000 was gone before the 30 days

def test_shown_first_then_changed_once_and_put_back(client, riya, store):
    u = f"/shop/stores/{store}/prices"; b = {"percent": 10, "key": "tap-00000001"}; look = client.post(f"{u}/change", json=b, headers=riya).json()
    assert {(x["name"], x["new"]) for x in look["items"]} == {("A", 11000), ("C", 5500), ("C, Big", 8800)} and [x["name"] for x in look["stay"]] == ["B"] and not look["done"]
    assert client.get(u, headers=riya).json()["items"][0]["price"] == 10000      # looking changes nothing
    assert client.post(f"{u}/change", json={**b, "seen": "x"}, headers=riya).status_code == 409
    for _ in range(2): assert client.post(f"{u}/change", json={**b, "seen": look["seen"]}, headers=riya).json() == {"done": True, "n": 3}
    now = client.get(u, headers=riya).json(); assert {x["name"]: x["price"] for x in now["items"]} == {"A": 11000, "B": 9900, "C": 5500} and now["undo"]["n"] == 3
    with SessionLocal() as db: assert db.get(S.ShopVariant, "svr_pm").price == 8800; db.get(M.Product, "prd_pm_c").price = 6000; db.commit()      # by hand since
    assert client.post(f"{u}/undo", headers=riya).json() == {"n": 2, "left": 1} and client.post(f"{u}/undo", headers=riya).status_code == 409
    assert {x["name"]: x["price"] for x in client.get(u, headers=riya).json()["items"]} == {"A": 10000, "B": 9900, "C": 6000}

def test_not_for_others_and_not_while_off(client, riya, store, monkeypatch):
    from app.security import make_access
    from tests.test_shop_cases import staff
    uid = staff(1)[0]
    with SessionLocal() as db: arjun = {"Authorization": f"Bearer {make_access(db.get(M.User, uid))}"}
    u = f"/shop/stores/{store}/prices"; b = {"percent": 10, "key": "tap-00000002"}
    assert client.get(u, headers=arjun).status_code in (403, 404) and client.post(f"{u}/change", json=b, headers=arjun).status_code in (403, 404)
    assert client.post(f"{u}/change", json={**b, "percent": 90}, headers=riya).status_code == 422 and client.post(f"{u}/change", json={**b, "percent": 0}, headers=riya).status_code == 422
    monkeypatch.setitem(BASE["features"], G.PART, False); assert client.get(u, headers=riya).status_code in (403, 404) and client.post(f"{u}/change", json=b, headers=riya).status_code in (403, 404)

def test_who_leaves_takes_the_list_along(store):
    with SessionLocal() as db: owner = db.get(S.ShopStore, store).owner_id; db.add(M.KV(ns=G.NS, key=store, value={"rows": []})); db.commit(); G.erase(db, owner); db.commit(); assert not db.scalar(select(M.KV.key).where(M.KV.ns == G.NS))

def test_a_big_jump_of_all_prices_is_seen_by_staff_too(client, riya, store, monkeypatch):
    from app import shop_base as B, shop_checks as CK
    monkeypatch.setitem(BASE["features"], "priceJump", True); real = B.rule; monkeypatch.setattr(B, "rule", lambda db, k, *a: 20 if k == "priceJumpPct" else real(db, k, *a))
    u = f"/shop/stores/{store}/prices/change"; b = {"percent": 40, "key": "tap-00000003"}; look = client.post(u, json=b, headers=riya).json(); assert client.post(u, json={**b, "seen": look["seen"]}, headers=riya).status_code == 200
    with SessionLocal() as db: assert CK.flag(db, "prd_pm_a")["now"] == 14000; db.execute(delete(M.KV).where(M.KV.ns == CK.JUMP, M.KV.key.like("prd_pm_%"))); db.commit()
