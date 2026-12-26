"""Owner 19 Dec: searchMore OFF; on, search finds only the viewer's own orders by number."""
from app import models as M
from app.db import SessionLocal
from app.models_shop import ShopOrder
from tests.test_more_parts import sw      # noqa: F401  (fixture)
from tests.test_v5 import set_features


def ask(c, h, q, **kw): return c.get("/search/all", headers=h, params={"q": q, **kw})


def test_own_orders_only_and_off_by_default(client, riya, admin):
    with SessionLocal() as db:
        if not db.get(M.User, "sm_other"): db.add(M.User(id="sm_other", email="sm_other@t.example", handle="@smother", name="Other", role="user", password_hash="!x"))
        db.flush()
        db.add_all([ShopOrder(number="SMQ7701", buyer_id="usr_riya", key="smq-own-1"), ShopOrder(number="SMQ7702", buyer_id="sm_other", key="smq-other-1")]); db.commit()
    set_features(client, admin, unifiedSearch=True)
    try:
        r = ask(client, riya, "smq77", cats="orders,helpers"); assert r.status_code == 200, r.text
        assert r.json()["results"].get("orders", []) == [] and r.json()["results"].get("helpers", []) == []
        set_features(client, admin, searchMore=True)
        got = [o["number"] for o in ask(client, riya, "smq77", cats="orders").json()["results"]["orders"]]
        assert got == ["SMQ7701"]
    finally:
        set_features(client, admin, unifiedSearch=False, searchMore=False)
        with SessionLocal() as db: db.query(ShopOrder).filter(ShopOrder.number.in_(["SMQ7701", "SMQ7702"])).delete(); db.commit()


def test_things_and_stores_of_the_shop(client, riya, sw):      # noqa: F811
    from sqlalchemy import delete
    from app import models_shop as S
    with SessionLocal() as db:
        db.merge(S.ShopKind(id="smk", name="Smk", asks=[], needs=[])); db.merge(S.ShopStore(id="sst_sm", owner_id="u2", name="Smq corner", kind="fashion", state="open", state_code="TN", town="Salem")); db.flush()
        for i, st in (("smp_1", "live"), ("smp_2", "draft")): db.merge(M.Product(id=i, creator_id="u2", title="Smqlamp " + i, price=49900, active=st == "live")); db.flush(); db.merge(S.ShopItem(product_id=i, store_id="sst_sm", kind_id="smk", state=st, find="smqlamp"))
        db.commit()
    try:
        for k in ("unifiedSearch", "shop", "money", "store"): sw(k, True)
        find = lambda **k: ask(client, riya, "smqlamp", **k).json()["results"]      # noqa: E731
        assert not find().get("items")      # searchMore is off
        sw("searchMore", True); d = find(); assert [(x["id"], x["price"], x["store"]) for x in d["items"]] == [("smp_1", 49900, "Smq corner")] and not d.get("products")      # said once, and no draft
        assert [x["id"] for x in ask(client, riya, "smq corn").json()["results"]["stores"]] == ["sst_sm"]
        sw("shop", False); d = find(); assert not d.get("items") and not ask(client, riya, "smq corn").json()["results"].get("stores")
    finally:
        with SessionLocal() as db:
            db.execute(delete(S.ShopItem).where(S.ShopItem.store_id == "sst_sm")); db.execute(delete(M.Product).where(M.Product.id.in_(("smp_1", "smp_2")))); db.execute(delete(S.ShopStore).where(S.ShopStore.id == "sst_sm")); db.execute(delete(S.ShopKind).where(S.ShopKind.id == "smk")); db.commit()
