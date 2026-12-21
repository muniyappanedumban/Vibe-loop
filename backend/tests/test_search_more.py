"""Owner 19 Dec: searchMore OFF; on, search finds only the viewer's own orders by number."""
from app import models as M
from app.db import SessionLocal
from app.models_shop import ShopOrder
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
