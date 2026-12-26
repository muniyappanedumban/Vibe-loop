"""Two repairs of 27 Dec: a fee for a drawn zone counts there, and the GST shown before paying is the GST that is booked. No rate set: no GST line, and finance is told."""
import pytest
from sqlalchemy import select
from app import gst, journal, lift_money as LM, models as M, models_shop as S, shop_pay as SP, tax_rules as T
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_shop_orders import buy, ok, put, shop      # noqa: F401
from tests.test_v6 import u

HERE = {"near": {"name": "Near", "shapes": [{"type": "circle", "lat": 12.98, "lng": 77.6, "km": 3}]}}

@pytest.fixture
def zone(client):
    with SessionLocal() as db: r = db.get(M.KV, ("appcfg", "zones")); was = dict(r.value) if r else None; kv_put(db, "appcfg", "zones", HERE); db.commit()
    yield
    with SessionLocal() as db:
        if was is None: db.delete(db.get(M.KV, ("appcfg", "zones")))
        else: kv_put(db, "appcfg", "zones", was)
        for x in db.scalars(select(S.ShopFeeRule).where(S.ShopFeeRule.by_id == "zg")): x.until_at = 2
        db.commit()

@pytest.fixture
def tax(client, monkeypatch):
    monkeypatch.setitem(BASE["features"], "taxRules", True); keep = {}
    with SessionLocal() as db:
        for k in ("gst", "tax_rules"): r = db.get(M.KV, ("money", k)); keep[k] = dict(r.value) if r else None
        db.commit()
    def put_(rate, **kinds):
        with SessionLocal() as db: kv_put(db, "money", "gst", {**gst.DEFAULTS, "enabled": True, "gstin": "33ABCDE1234F1Z5", "rateBps": rate}); kv_put(db, "money", "tax_rules", {"rateBps": kinds}); db.commit()
    yield put_
    with SessionLocal() as db:
        for k, v in keep.items(): kv_put(db, "money", k, v or {})
        db.commit()

def rule(kind, **r):
    with SessionLocal() as db: x = S.ShopFeeRule(kind=kind, rule={"on": True, "scope": {}, **r}, from_at=1, by_id="zg"); db.add(x); db.commit(); return x.id

def test_a_fee_for_a_zone_counts_in_that_zone(shop, zone):      # noqa: F811
    x = shop; rule("packing", amount=100); rule("packing", amount=900, scope={"zone": ["near"]})
    ok(put(x, x.dal, 1)); c = ok(x.c.get("/shop/cart", headers=x.buyer)); assert [k["amount"] for k in c["costs"] if k["key"] == "packing"] == [900], c
    o = buy(x)
    with SessionLocal() as db: assert db.get(S.ShopOrder, o["id"]).zone_id == "near"
    far = ok(x.c.post("/shop/addresses", headers=x.buyer, json={"label": "Work", "name": "Asha", "phone": "9876543210", "text": "9 Hill Road", "pin": "560001", "lat": 12.93, "lng": 77.58}))
    ok(put(x, x.dal, 1)); ok(x.c.put("/shop/cart", headers=x.buyer, json={"addressId": far["id"]})); c = ok(x.c.get("/shop/cart", headers=x.buyer)); assert [k["amount"] for k in c["costs"] if k["key"] == "packing"] == [100]

def test_every_price_asks_for_the_zone(client, zone, monkeypatch):
    monkeypatch.setattr(SP, "sold", lambda *a: True); at = (12.98, 77.6); rule("lift_person", amount=700, scope={"zone": ["near"]})
    with SessionLocal() as db:
        me = db.scalar(select(M.User).limit(1)); assert LM.person_fee(db, me, "bike", 5000, "KA", None, at=at)["amount"] == 700
        assert (LM.person_fee(db, me, "bike", 5000, "KA", None, at=(9.0, 77.0)) or {}).get("amount") != 700
        s = S.ShopStore(owner_id=me.id, name="Zone Store", kind="grocery", state="open", address="1 Car Street", pin="560001", town="Bengaluru", district="KA:x", state_code="KA", services=[], order_ways=[], lat=at[0], lng=at[1]); db.add(s); db.flush()
        assert SP.where_of(s, me.id)["zone"] == "near"
        rid = S.ShopFeeRule(kind="driver_pay", rule={"on": True, "scope": {"zone": ["near"]}, "amount": 2500}, from_at=1, by_id="zg"); db.add(rid); db.flush()
        assert SP.driver_pay(db, where={"state": "KA", **SP.zone_at(db, *at)}, km=1) == 2500; db.rollback()

def test_shown_before_paying_is_what_is_booked(client, tax):
    from app import join_fee as JF, price_book as PB
    tax(1800, subscription=500, service=1200, join_fee=500, ad_spend=2800, shop_fee=500)
    with SessionLocal() as db:
        for kind, shown in (("subscription", T.rate_for(db, "subscription")), ("service", PB._gst(db, 11200)["rateBps"]), ("join_fee", round(JF._tax(db, 10500)[1] * 100)), ("shop_fee", SP.our_gst(db)), ("tip", T.rate_for(db, "tip"))):
            assert gst.snapshot(db, "platform", f"same:{kind}", 100_000, None, category=kind).rate_bps == shown, kind
        assert PB._gst(db, 12800, "ad_spend")["rateBps"] == 2800; db.rollback()
    plans = client.get("/plans", headers=u(client, "u1"))
    if plans.status_code == 200:
        for p in plans.json() if isinstance(plans.json(), list) else []: assert (p.get("gst") or {}).get("rateBps") in (500, None)

def test_no_rate_no_gst_line_and_finance_is_told(client, admin, tax, monkeypatch):
    from app import price_book as PB
    from app.shop_base import fee_rules
    tax(None, gift=500); fid = rule("buyer_fee", amount=1180)
    with SessionLocal() as db:
        assert gst.on(db) and gst.snapshot(db, "platform", "none:1", 11800, None, category="tip") is None and gst.snapshot(db, "platform", "none:2", 10500, None, category="gift").rate_bps == 500
        assert PB._gst(db, 100)["applied"] is False and next(r for r in fee_rules(db) if r["id"] == fid)["gstBps"] == 0
        assert journal._gst(db, "platform", "none:3", 11800, None, False, "tip") == 0; db.rollback()
        db.get(S.ShopFeeRule, fid).until_at = 2; db.commit()
    g = ok(client.get("/admin/gst/settings", headers=admin)); assert g["on"] and "Props (tips)" in g["noRate"] and "Gifts" not in g["noRate"]
    assert "Props (tips)" in ok(client.get("/admin/finance/tax-rules", headers=admin))["noRate"]
    with SessionLocal() as db: kv_put(db, "money", "gst", {**gst.DEFAULTS}); db.commit()
    assert ok(client.get("/admin/gst/settings", headers=admin))["noRate"] == []      # GST is off: nothing to tell

def test_an_old_bill_keeps_its_rate(client, tax):
    tax(1800)
    with SessionLocal() as db: a = gst.snapshot(db, "platform", "old:1", 11800, None, category="tip"); db.commit(); assert a.rate_bps == 1800
    tax(None)
    with SessionLocal() as db:
        cn = gst.credit_note(db, "old:1", "old:1:back", 11800); assert (cn.rate_bps, gst.total_tax(cn)) == (1800, -1800); db.rollback()
        db.delete(db.scalar(select(gst.TaxSnapshot).where(gst.TaxSnapshot.ref == "old:1"))); db.commit()

def test_the_book_of_reverse_charge_wants_a_rate(client, admin, monkeypatch):
    monkeypatch.setitem(BASE["features"], "rcmBook", True)
    assert client.post("/admin/gst/rcm", headers=admin, json={"supplier": "Paper shop", "amount": 10000, "reason": "bill of the paper shop"}).status_code == 422
