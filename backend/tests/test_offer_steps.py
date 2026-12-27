"""shopOfferMore (OFF): offers in steps by order value, and pieces free (buy 2, get 1). The free piece comes off its own line, so the bill, the GST and money back stay right."""
import pytest
from fastapi import HTTPException
from app import models_shop as S, shop_money as MO
from app.db import SessionLocal
from tests.test_offer_more import cart, x      # noqa: F401
from tests.test_shop_orders import ok, put, shop      # noqa: F401
T = {"id": "t", "name": "Steps", "on": True, "by": "store", "scope": {}, "tiers": [[50000, 5000], [100000, 12000]]}
B = {"id": "b", "name": "Free", "on": True, "by": "store", "scope": {}, "buy": {"n": 2, "get": 1, "products": ["rice"]}}
def q(o, *lines): return MO.quote([{"store": "s", "service": "collect", "items": [{"id": f"{p}:{i}", "pid": p, "qty": n, "price": c, "gstBps": 500} for i, (p, n, c) in enumerate(lines)]}], [], {}, 5, [o])["parts"][0]

def test_the_highest_step_reached_counts():
    assert [q(T, ("a", 1, c))["off"] for c in (49999, 50000, 99999, 100000, 900000)] == [0, 5000, 5000, 12000, 12000]

def test_free_pieces_come_off_their_own_line_only():
    p = q(B, ("rice", 7, 1000), ("dal", 3, 5000)); assert p["off"] == 2000 and [i["off"] for i in p["items"]] == [2000, 0] and [i["pay"] for i in p["items"]] == [5000, 15000]      # 7 pieces: two times three, so two free
    assert q(B, ("rice", 2, 1000))["off"] == 0 and q(B, ("dal", 9, 1000))["off"] == 0 and q({**B, "buy": {"n": 1, "get": 1}}, ("dal", 2, 700), ("rice", 2, 300))["off"] == 1000
    assert q(B, ("rice", 2, 1000), ("rice", 1, 1200))["off"] == 0      # two sizes are not one product
    assert MO.offer_off(B, 9000, {}, 5) == 0      # nobody said which lines: nothing is given

def test_money_back_gives_what_was_paid():
    p = q({**B, "buy": {"n": 2, "get": 1}}, ("rice", 3, 1000)); k = p["items"][0]["id"]; done, sums = {}, []
    for n in range(3): b = MO.refund(p, {k: 1}, done); sums.append(b["gross"]); done[k] = n + 1
    assert sum(sums) == 2000 and max(sums) - min(sums) <= 1

@pytest.mark.parametrize("rule, own", [({"tiers": [[50000, 5000]]}, True), ({"tiers": [[50000, 5000], [40000, 6000]]}, True), ({"tiers": [[50000, 5000], [60000, 5000]]}, True), ({"tiers": [[100, 200], [300, 250]]}, True), ({"tiers": T["tiers"], "bps": 100}, True),
                                       ({"buy": {"n": 0, "get": 1}}, True), ({"buy": {"n": 2, "get": 1}}, False), ({"buy": {"n": 2, "get": 1, "products": []}}, True), ({"buy": {"n": 2, "get": 1}, "amount": 5}, True), ({"buy": {"n": 2, "get": 1}, "for": "table"}, True)])
def test_wrong_rules_are_refused(rule, own):
    with pytest.raises(HTTPException) as e: MO.check_offer(rule, own)
    assert e.value.status_code == 422

def test_a_store_makes_one_and_the_cart_counts_it(x):
    add = lambda rule: x.c.post(f"/shop/stores/{x.sid}/offers", headers=x.seller, json={"name": "Two and one", "rule": rule})      # noqa: E731
    r = {"buy": {"n": 2, "get": 1, "products": [x.rice]}}; assert add(r).status_code == 409      # switch off
    x.on("shopOfferMore"); o = ok(add(r)); x.act("offers", o["id"], "yes"); ok(put(x, x.rice, 2)); two = cart(x)["total"]; ok(put(x, x.rice, 3)); assert cart(x)["total"] == two      # the third one is free

def test_staff_type_steps_and_off_hides_them(x, monkeypatch):
    x.new(409, name="Steps", tiers="50=5, 80=12"); x.on("shopOfferMore"); x.new(422, name="Steps", tiers="fifty"); i = x.new(name="Steps", tiers="50=5, 80=12")["id"]
    with SessionLocal() as db: assert db.get(S.ShopOffer, i).rule["tiers"] == [[5000, 500], [8000, 1200]]
    ok(put(x, x.rice, 2)); assert cart(x)["total"] == 10000 - 1200
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "shopOfferMore", False); cache.clear(); assert cart(x)["total"] == 10000
