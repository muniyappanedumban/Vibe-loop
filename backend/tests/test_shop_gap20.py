"""Owner audit 20 Dec gaps (vl5): weighed lines, best-before, cake days, the fee rule desk."""
from sqlalchemy import select
from app import models as M, models_shop as S, shop_base as B
from app.config_resolver import BASE
from app.db import SessionLocal
import pytest
from tests.test_shop_orders import shop, ok, put, buy  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated", "on20")


@pytest.fixture
def on20(monkeypatch):
    for k in ("shopBestBefore", "shopCakeDays", "shopRuleDesk", "shopCake"): monkeypatch.setitem(BASE["features"], k, True)


def test_weighed_line_gives_back_the_difference(shop, monkeypatch):
    x = shop
    with SessionLocal() as db: db.get(S.ShopItem, x.rice).grams = 1000; db.commit()
    ok(put(x, x.rice, 2)); o = buy(x); p = o["parts"][0]["id"]
    with SessionLocal() as db: lid = db.scalar(select(S.ShopOrderLine.id).where(S.ShopOrderLine.part_id == p))
    url = f"/shop/stores/{x.sid}/parts/{p}/lines/{lid}/weighed"
    monkeypatch.setitem(BASE["features"], "shopWeighed", False); assert x.c.post(url, headers=x.seller, json={"grams": 1500}).status_code == 404
    monkeypatch.setitem(BASE["features"], "shopWeighed", True)
    assert x.c.post(url, headers=x.buyer, json={"grams": 1500}).status_code == 404
    r = ok(x.c.post(url, headers=x.seller, json={"grams": 1500})); assert r["ordered"] == 2000 and r["back"] == 2500
    assert x.c.post(url, headers=x.seller, json={"grams": 1500}).status_code == 409
    rc = ok(x.c.get(f"/admin/shop/stores/{x.sid}/reconcile", headers=x.admin)); assert rc["rows"][0]["cutBack"] == 2500 and "lookAt" not in rc

def test_old_orders_whose_settlement_misses_what_went_back_are_counted(shop, monkeypatch):
    """Read only: the number is there for an order from before 27 Dec, and not for one of today."""
    from app import shop_pay as SP
    monkeypatch.setitem(BASE["features"], "shopWeighed", True); x = shop
    with SessionLocal() as db: db.get(S.ShopItem, x.rice).grams = 1000; db.commit()
    ok(put(x, x.rice, 2)); p = buy(x)["parts"][0]["id"]
    with SessionLocal() as db: lid = db.scalar(select(S.ShopOrderLine.id).where(S.ShopOrderLine.part_id == p))
    ok(x.c.post(f"/shop/stores/{x.sid}/parts/{p}/lines/{lid}/weighed", headers=x.seller, json={"grams": 1500})); see = lambda: ok(x.c.get(f"/admin/shop/stores/{x.sid}/reconcile", headers=x.admin)).get("lookAt")      # noqa: E731
    with SessionLocal() as db: db.get(S.ShopOrderPart, p).state = "delivered"; db.commit()
    assert see() is None
    with SessionLocal() as db: db.delete(db.get(M.KV, (SP.BACK, p))); db.commit()      # as such an order was kept before
    assert see() == 1
    with SessionLocal() as db: assert db.get(M.KV, (SP.BACK, p)) is None


def test_best_before_and_short_sign(shop):
    x = shop; url = f"/shop/stores/{x.sid}/products/{x.rice}/best-before"
    assert x.c.put(url, headers=x.seller, json={"date": "24-12-2026"}).status_code == 422
    ok(x.c.put(url, headers=x.seller, json={"date": "2099-01-01"}))
    r = ok(x.c.get(f"/shop/products/{x.rice}/best-before", headers=x.buyer)); assert r["date"] == "2099-01-01" and r["short"] is False
    assert ok(x.c.get(f"/shop/stores/{x.sid}/best-before", headers=x.seller))["items"][0]["productId"] == x.rice


def test_cake_day_limit_and_rule_desk(shop, monkeypatch):
    from tests.test_shop_orders import x_add
    x = shop; real = B.rule; cake = x_add(x, "Plum cake", 30000)      # 27 Dec: only a cake takes cake wishes (shop_view.cake_like)
    monkeypatch.setattr(B, "rule", lambda db, n, *a, **k: {"cakesPerDay": 1, "cakeHoursAhead": 0}.get(n) if n in ("cakesPerDay", "cakeHoursAhead") else real(db, n, *a, **k))
    assert put(x, x.rice, 1, cake={"write": "Happy", "day": "2099-01-01"}).status_code == 409      # rice is no cake
    assert put(x, cake, 1, cake={"write": "Happy"}).status_code == 422          # a day is needed once there is a limit
    assert put(x, cake, 1, cake={"write": "Happy", "day": "2000-01-01"}).status_code == 409
    assert put(x, cake, 2, cake={"write": "Happy", "day": "2099-01-01"}).status_code == 409   # two, limit one
    ok(put(x, cake, 1, cake={"write": "Happy", "day": "2099-01-01"}))
    assert ok(x.c.get("/admin/shop/fee-rules/clashes", headers=x.admin))["clashes"] == []
    t = ok(x.c.post("/admin/shop/fee-rules/try", headers=x.admin, json={"kind": "delivery", "where": {"store": x.sid}, "base": 10000, "metres": 2000}))
    assert "line" in t
    assert "drivers" in ok(x.c.get("/admin/shop/driver-earnings", headers=x.admin))


def test_one_engine_gives_the_same_numbers_everywhere(shop, monkeypatch):
    """S20 one pricing engine: the admin's try, the driver's pay on a job, the order's totals, the weighed refund and the store's money check agree."""
    from app import shop_pay as SP
    monkeypatch.setitem(BASE["features"], "shopWeighed", True); x = shop; where = {"state": "KA", "category": "grocery", "service": "quick"}
    with SessionLocal() as db:
        db.add(S.ShopFeeRule(kind="driver_pay", rule={"on": True, "scope": {}, "amount": 3000, "perKm": 1000}, from_at=1, by_id="t")); db.commit()
        pay = SP.driver_pay(db, where=where, km=2.5)
    t = ok(x.c.post("/admin/shop/fee-rules/try", headers=x.admin, json={"kind": "driver_pay", "where": {**where, "side": "driver"}, "metres": 2500}))
    assert t["rule"] and pay is not None and (t["line"] or {}).get("gross", pay) == pay
    with SessionLocal() as db: db.get(S.ShopItem, x.rice).grams = 1000; db.commit()
    ok(put(x, x.rice, 2)); o = buy(x); pid = o["parts"][0]["id"]
    with SessionLocal() as db:
        p = db.get(S.ShopOrderPart, pid); lines = db.scalars(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == pid)).all()
        assert p.total == sum(ln.price * ln.qty for ln in lines) + sum(e.get("gross", 0) for e in (p.quote or {}).get("extra", [])); before, lid = p.total, lines[0].id
    back = ok(x.c.post(f"/shop/stores/{x.sid}/parts/{pid}/lines/{lid}/weighed", headers=x.seller, json={"grams": 1800}))["back"]; assert back > 0
    with SessionLocal() as db: assert db.get(S.ShopOrderPart, pid).total + back == before
    assert ok(x.c.get(f"/admin/shop/stores/{x.sid}/reconcile", headers=x.admin))["rows"][0]["cutBack"] == back
