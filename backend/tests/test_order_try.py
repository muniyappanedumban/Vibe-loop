"""A whole order tried before a fee is published: OFF is not there, the sums are the shop's own, a new fee is tried and not kept, and the owner's ready questions."""
import pytest
from sqlalchemy import func, select
from app import models as M, models_shop as S, order_try as T, shop_money as MO, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_pay import on, shop      # noqa: F401  Riya's store in Dharmapuri
U = "/admin/shop/order-try"
RS = [{"id": "sale", "kind": "sale_fee", "bps": 1000, "gstBps": 1800}, {"id": "bring", "kind": "delivery", "gstBps": 1800, "steps": [{"from": 0, "amount": 4000}, {"from": 50000, "amount": 0}]}, {"id": "ours", "kind": "buyer_fee", "amount": 500, "gstBps": 1800}, {"id": "pack", "kind": "packing", "amount": 1000},
      {"id": "lim", "kind": "limits", "leastOrder": 10000, "mostMetres": 5000}, {"id": "z", "kind": "delivery", "amount": 6000, "scope": {"zone": "z1"}}, {"id": "man", "kind": "driver_pay", "amount": 3000, "scope": {"side": "driver"}}, {"id": "day", "kind": "festival", "amount": 700, "days": ["2027-01-14"], "payer": "buyer"}]
RS = [{**r, "on": True, "from": 0} for r in RS]
AT = 1_800_000_000_000      # 15 Jan 2027, daytime in India

@pytest.fixture
def ask(client, admin, shop, on):
    on.setitem(BASE["features"], "shopRuleDesk", True); on.setattr("app.shop_base.fee_rules", lambda db: [dict(r) for r in RS]); on.setattr(SP, "tax_rates", lambda db: (None, None))
    def go(want=200, ask=False, **k): r = client.post(U + ("?ask=true" if ask else ""), headers=admin, json={"amount": 20000, "pieces": 2, "at": AT, **k}); assert r.status_code == want, r.text; return r.json()
    go.on = on; go.shop = shop; return go

def test_off_is_not_there(client, admin, riya):
    assert client.get(U, headers=admin).status_code == 404 and client.post(U, headers=admin, json={"amount": 100}).status_code == 404 and client.post(U, headers=riya, json={}).status_code == 403

def test_the_sums_are_those_of_a_real_order(ask):
    x = ask(metres=3000, goodsGstBps=500); q = MO.quote([{"store": "x", "service": "standard", "metres": 3000, "items": [{"id": "g", "qty": 2, "price": 10000, "gstBps": 500}]}], RS, {}, AT)
    assert x["total"] == q["total"] == 25500 and {l["kind"]: (l["gross"], l["who"]) for l in x["lines"]} == {"packing": (1000, "buyer"), "delivery": (4000, "buyer"), "buyer_fee": (500, "buyer"), "sale_fee": (2000, "store")}
    st = MO.settle(q["parts"][0]); assert x["store"] == st["toStore"] == 19000 and x["driver"] == 3000 and x["adds"] is True and x["store"] + x["driver"] + x["gstToPay"] + x["loopvib"] == x["paid"] == 25500
    assert next(l for l in x["lines"] if l["kind"] == "delivery")["step"]["amount"] == 4000 and x["outside"] is None
    assert ask(amount=9000)["outside"]["why"] == "least" and ask(metres=5001)["outside"]["why"] == "far" and next(l for l in ask(zone="z1")["lines"] if l["kind"] == "delivery")["gross"] == 6000

def test_failed_sent_back_and_called_off(ask):
    f = ask(then="failed"); assert (f["paid"], f["back"], f["store"], f["loopvib"], f["gstToPay"]) == (0, 0, 0, 0, 0)
    p = ask(then="part_back"); assert p["back"] == 10000 and p["store"] == 20000 - 10000 + 1000 - 1000
    a = ask(then="all_back"); assert a["back"] == a["paid"] == 25500 and a["store"] == 0 and a["loopvib"] == 0
    ask.on.setattr("app.cancel_rules.on", lambda db: True); ask.on.setattr("app.cancel_rules._near", lambda db, *a: {"freeMin": 10, "backBps": 5000}); c = ask(then="cancelled"); assert c["kept"] == 0
    c = ask(then="cancelled", hoursAfter=1); assert (c["kept"], c["back"]) == (12750, 12750) and c["adds"] is None

def test_a_new_fee_is_tried_and_not_kept(ask):
    with SessionLocal() as db: n = db.scalar(select(func.count()).select_from(S.ShopFeeRule))
    v = {"kind": "buyer_fee", "amount": 900}; x = ask(draft={"side": "store", "values": v}); assert x["total"] == 25900 and x["new"] == {"name": "LoopVib fee", "counts": True, "before": 25500} or x["new"]["before"] == 25500 and x["new"]["counts"]
    assert ask(draft={"side": "store", "values": {**v, "for_state": "KL"}})["new"]["counts"] is False and ask(422, draft={"side": "store", "values": {"kind": "nothing"}}) and ask(404, waiting="apq_nobody")
    from app.makerchecker import ApprovalRequest as R
    with SessionLocal() as db: r = R(action="commission", target="shop.fee", payload={"side": "store", "rid": "new", "action": "add", "reason": "try it", "values": v}, summary="shop fee: add", status="pending", requested_by="u1", requested_handle="u1"); db.add(r); db.commit(); rid = r.id
    try: assert ask(waiting=rid)["total"] == 25900
    finally:
        with SessionLocal() as db: db.delete(db.get(R, rid)); db.commit()
    with SessionLocal() as db: assert db.scalar(select(func.count()).select_from(S.ShopFeeRule)) == n

def test_codes_say_why_and_who_pays_them(ask):
    now = M.now_ms(); mk = lambda code, **k: S.ShopOffer(code=code, name=f"Offer {code}", rule={"amount": 3000, "scope": {}, **k.pop("rule", {})}, state=k.pop("state", "live"), from_at=1, **k)
    with SessionLocal() as db: rows = [mk("TRYOURS"), mk("TRYSTORE", store_id=ask.shop["id"]), mk("TRYPLACE", rule={"scope": {"state": ["KL"]}}), mk("TRYSMALL", rule={"leastOrder": 30000}), mk("TRYPAUSE", state="paused"), mk("TRYENDED", until_at=2), mk("TRYLIFT", rule={"for": "lift"})]; db.add_all(rows); db.commit(); ids = [r.id for r in rows]
    try:
        x = ask(code="tryours"); assert x["total"] == 22500 and x["offer"]["loopvib"] == 3000 and x["offer"]["store"] == 0 and x["store"] == 19000 and x["code"] is None and x["adds"] is True
        x = ask(code="TRYSTORE", store=ask.shop["id"]); assert x["offer"]["store"] == 3000 and x["store"] == 17000 + 1000 - 1700 and x["adds"] is True
        assert {c: ask(code=c, state="TN")["code"]["why"] for c in ("TRYSTORE", "TRYPLACE", "TRYSMALL", "TRYPAUSE", "TRYENDED", "TRYLIFT", "NOTHINGLIKEIT")} == {"TRYSTORE": "store", "TRYPLACE": "place", "TRYSMALL": "small", "TRYPAUSE": "paused", "TRYENDED": "ended", "TRYLIFT": "other", "NOTHINGLIKEIT": "none"}
        assert ask(code="TRYSMALL")["code"]["text"] == "Buy for ₹100.00 more to use this code"
        assert not [c for c in ask(ask=True, zone="z1", metres=100)["cases"] if c["ok"] is False]
    finally:
        with SessionLocal() as db:
            for i in ids: db.delete(db.get(S.ShopOffer, i))
            db.commit()

def test_the_ready_questions_and_the_other_kinds(ask):
    cs = {c["name"]: c for c in ask(ask=True, zone="z1", metres=100, state="TN")["cases"]}; assert len(cs) == 14 and not [c for c in cs.values() if c["ok"] is False], cs
    assert all(cs[n]["ok"] for n in ("Smallest order", "Longest way", "Edge of the zone", "Special date", "Wrong code", "Payment that failed", "All money back", "Part of the money back", "Order for later", "Order called off", "The sums add up")) and "Free" in cs["Opening a store"]["text"]
    RS2 = [*RS, {"id": "t", "kind": "table_fee", "on": True, "from": 0, "amount": 5000, "perGuest": 1000, "freeGuests": 2}, {"id": "l", "kind": "lift_person", "on": True, "from": 0, "amount": 700, "scope": {"service": "auto"}}, {"id": "o", "kind": "checking", "on": True, "from": 0, "amount": 9900, "scope": {"side": "driver"}}]; ask.on.setattr("app.shop_base.fee_rules", lambda db: RS2)
    assert ask(what="booking", guests=5)["total"] == 8000 and ask(what="lift", vehicle="auto")["total"] == 700 and ask(what="lift", vehicle="bike")["total"] == 0 and ask(what="open", side="driver")["total"] == 9900 and ask(what="open")["free"] is True and ask(422, amount=0)
