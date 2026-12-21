"""A store hidden or blocked by a kitchen-hygiene decision leaves the buyer's lists (vl7's shop_hygiene.hidden)."""
from app import models_shop as S
from app.db import SessionLocal
from tests.test_shop_orders import shop, ok  # noqa: F401  (fixture)


def _set(sid, h):
    with SessionLocal() as db:
        s = db.get(S.ShopStore, sid); s.settings = {**(s.settings or {}), "hygiene": h}; db.commit()


def test_hidden_store_leaves_search(shop):
    x = shop; q = lambda: ok(x.c.get("/shop/search?q=rice", headers=x.buyer))["total"]
    assert q() == 1
    _set(x.sid, {"hidden": True}); assert q() == 0
    _set(x.sid, {"blocked": True}); assert q() == 0
    _set(x.sid, {"hidden": False}); assert q() == 1
