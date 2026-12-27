"""More ways to write a fee (feeMore). OFF: such a rule doesn't count and every price is as before."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import fee_more as FM, lift_money as LM, models as M, models_shop as S, shop_base as B, shop_money as MO, shop_papers as PA, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, ok, put, shop      # noqa: F401
W = {"person": "u"}
R = lambda id_, kind, **r: MO.check_rule({"id": id_, "kind": kind, "on": True, "scope": {}, "from": 1, **r})  # noqa: E731
def part(service="standard", **p): return {"store": "a", "service": service, "items": [{"id": "i", "qty": 3, "price": 10_000}], **p}

@pytest.fixture
def more(client, monkeypatch):
    from app.cache import cache; monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); cache.clear(); monkeypatch.setitem(BASE["features"], "feeMore", True); yield
    cache.clear()
    with SessionLocal() as db:
        for x in db.scalars(select(S.ShopFeeRule).where(S.ShopFeeRule.until_at.is_(None))): x.until_at = 2
        db.commit()

def test_a_minute_a_guest_a_piece():
    r = R("r", "convenience", perMinute=100, freeMinutes=10, perGuest=500, freeGuests=2, perItem=50, amount=1000)
    assert MO.fee(r, minutes=25, guests=5, pieces=3) == 1000 + 1500 + 1500 + 150 and MO.fee(r, minutes=5, guests=1) == 1000

def test_the_priority_counts_first_then_the_closest():
    rs = [R("wide", "packing", amount=100, rank=5), R("near", "packing", amount=900, scope={"store": "a"})]
    assert MO.pick(rs, "packing", {"store": "a"}, 9)["id"] == "wide" and MO.pick([{**rs[0], "rank": None}, rs[1]], "packing", {"store": "a"}, 9)["id"] == "near"

def test_two_fees_that_dont_go_together():
    rs = [R("b", "buyer_fee", amount=500), R("c", "convenience", amount=700, notWith=["buyer_fee"], rank=3), R("p", "packing", amount=100)]
    q = MO.quote([part()], rs, W, 9); assert q["buyerFee"]["gross"] == 700 and q["notTaken"] == [{"kind": "buyer_fee", "because": "convenience"}] and q["total"] == 30_000 + 700 + 100
    q = MO.quote([part()], [rs[0], {**rs[1], "rank": None}, rs[2]], W, 9); assert q["buyerFee"]["gross"] == 500 and q["notTaken"] == [{"kind": "convenience", "because": "buyer_fee"}]
    with pytest.raises(HTTPException): R("x", "packing", amount=1, notWith=["packing"])

def test_the_way_of_paying_and_the_lines_of_the_bill():
    rs = [R("b", "buyer_fee", amount=1180, gstBps=1800), R("c", "convenience", bps=100, gstBps=1800, scope={"payWay": ["cards"]}, name="Card fee", refundable=False)]
    a, b = MO.quote([part()], rs, {**W, "payWay": "upi"}, 9), MO.quote([part()], rs, {**W, "payWay": "cards"}, 9)
    assert a["buyerFee"]["gross"] == 1180 and "lines" not in a["buyerFee"] and b["buyerFee"]["gross"] == 1180 + 300 and b["seen"] != a["seen"]
    assert b["buyerFee"]["tax"] == sum(l["tax"] for l in b["buyerFee"]["lines"]) and b["buyerFee"]["lines"][1]["stays"]
    ds = PA.bills(b, "N", 1, {"a": {"name": "S", "state": "33"}, "loopvib": {"name": "L", "gstin": "33ABCDE1234F1Z5"}}, {}); assert [r["name"] for r in ds[-1]["rows"]] == ["LoopVib fee", "Card fee"] and sum(d["total"] for d in ds) == b["total"]

def test_collecting_is_the_stores_own_fee():
    q = MO.quote([part("collect", pickup=True)], [R("k", "pickup", amount=600)], W, 9); p = q["parts"][0]
    assert p["total"] == 30_600 and MO.settle(p)["toStore"] == 30_600 and MO.quote([part("collect")], [R("k", "pickup", amount=600)], W, 9)["total"] == 30_000

def test_off_the_rule_rests_and_on_it_counts(shop, client, admin, monkeypatch, more):      # noqa: F811
    x = shop; desk = lambda **v: x.c.post("/admin/shop/desks/fees/new", headers=x.admin, json={"action": "add", "reason": "checked for the test", "values": v})  # noqa: E731
    r = desk(kind="packing", on=True, perItem=300, name="Careful packing", keep=True, rank=9); assert r.status_code == 200, r.text
    ok(put(x, x.dal, 2)); c = ok(x.c.get("/shop/cart", headers=x.buyer)); row = next(k for k in c["costs"] if k["key"] == "packing"); assert (row["amount"], row["name"], row["stays"]) == (600, "Careful packing", True)
    monkeypatch.setitem(BASE["features"], "feeMore", False); c = ok(x.c.get("/shop/cart", headers=x.buyer)); assert c["total"] == 16_000 and not any(k["key"] == "packing" for k in c["costs"])
    assert "perItem" not in str(ok(x.c.get("/admin/shop/desks/fees/new", headers=x.admin))); assert desk(kind="convenience", on=True, amount=5).status_code == 422
    monkeypatch.setitem(BASE["features"], "feeMore", True); o = buy(x); monkeypatch.setitem(BASE["features"], "feeMore", False); assert o["total"] == 16_600 and ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["total"] == 16_600      # an order keeps its price

def test_the_cart_reads_how_it_is_paid(shop, monkeypatch, more):      # noqa: F811
    x = shop
    with SessionLocal() as db: db.add(S.ShopFeeRule(kind="convenience", rule={"on": True, "scope": {"payWay": ["cash"]}, "amount": 400}, from_at=1, by_id="fm")); db.commit()
    monkeypatch.setattr(SP, "sold", lambda *a: True); ok(put(x, x.dal, 1)); t = lambda pay: ok(x.c.get(f"/shop/cart{pay}", headers=x.buyer))      # noqa: E731
    assert t("")["total"] == 8000 and t("?pay=upi")["total"] == 8000 and t("?pay=cash")["total"] == 8400
    old = t("")["mark"]; r = x.c.post("/shop/orders", headers=x.buyer, json={"key": "fee-more-key-0001", "payWay": "cash", "mark": old}); assert r.status_code == 409 and r.json()["detail"]["cart"]["total"] == 8400      # the old price is never taken for the new one
    assert ok(x.c.post("/shop/orders", headers=x.buyer, json={"key": "fee-more-key-0002", "payWay": "cash", "mark": t("?pay=cash")["mark"]}))["total"] == 8400

def test_steps_for_a_lift_and_the_kind_of_account(client, admin, more, monkeypatch):
    monkeypatch.setattr(SP, "sold", lambda *a: True)
    r = client.post("/admin/shop/desks/lift-fees/new", headers=admin, json={"action": "add", "reason": "checked for the test", "values": {"kind": "lift_person", "on": True, "steps": "0, 5, 10; 0, any, 25"}}); assert r.status_code in (200, 404), r.text
    with SessionLocal() as db:
        db.add(S.ShopFeeRule(kind="lift_person", rule={"on": True, "scope": {"service": ["car"]}, "steps": [{"from": 0, "upTo": 5000, "amount": 1000}, {"from": 0, "upTo": None, "amount": 2500}]}, from_at=1, by_id="fm")); db.flush()
        me = db.scalar(select(M.User).limit(1)); fee = lambda km: LM.person_fee(db, me, "car", 5000, "TN", None, km=km)["amount"]; assert LM.person_fee(db, me, "car", 5000, "TN", None, km=3), [r for r in B.fee_rules(db) if r["kind"] == "lift_person"]      # noqa: E731
        assert (fee(3), fee(12)) == (1000, 2500); kind = FM.accounts(db, me)[0]; db.add(S.ShopFeeRule(kind="lift_person", rule={"on": True, "scope": {"service": ["car"], "account": [kind]}, "amount": 300}, from_at=1, by_id="fm")); db.flush(); assert fee(12) == 300
        BASE["features"]["feeMore"] = False; db.info.clear(); assert not [r for r in B.fee_rules(db) if r["kind"] == "lift_person" and ("steps" in r or "account" in (r.get("scope") or {}))]; BASE["features"]["feeMore"] = True; db.rollback()
