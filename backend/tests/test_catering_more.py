"""The catering engine swept across many inputs, and the routes' walls (vibeloop14, 28 Dec). The scenario numbers are in test_catering_prices.py; here the
properties that must hold for every input: nothing negative, the lines add up to the total, GST counted once, info lines outside the sums, the order of LINES,
the same inputs give the same lines, rules count only where and when they say. Then the routes: a person switched off, another customer, another provider,
wrong moves, one free day under two requests at once, a frozen price after a rule change, admin steps and the audit log."""
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from datetime import date, timedelta
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import catering as C, models as M, models_shop as S, shop_money as MO
from app.db import SessionLocal
from tests.test_catering_prices import ALL, NEED, NOW, RULES, SAT, SETUP, WED, WHERE, R, by
from tests.test_catering_routes import DAY, SETUP as ROUTE_SETUP, book, key, step, world  # noqa: F401  (the fixture)
from tests.test_shop_orders import ALWAYS, ok, u

pytestmark = pytest.mark.usefixtures("dated")
OPEN = {**SETUP, "guests": {}, "menus": [{**SETUP["menus"][0], "slabs": [*SETUP["menus"][0]["slabs"], {"from": 201, "to": None, "veg": 30000, "nonveg": 40000}]}, SETUP["menus"][1]]}      # any count, and an open-ended slab
EDGES = sorted({1, 2, 24, 25, 26, 49, 50, 51, 99, 100, 101, 102, 199, 200, 201, 202, 499, 500, 501, 502, 999, 1000, 1001, 1002, 1199, 1200} | set(range(3, 1200, 37)))
def money(q): return [l for l in q["lines"] if not l.get("info")]
def price(need=NEED, setup=OPEN, rules=RULES, at=SAT, km=32, gst=500, parts=ALL, **k): return C.price(setup, need, rules, WHERE, at, NOW, km=km, gst_bps=gst, parts=parts, **k)
def guests(n, veg_share=2 / 3): v = round(n * veg_share); return {"veg": v, "nonveg": n - v}

def holds(q):
    """What every price must satisfy, whatever went in."""
    L = by(q); keys = [l["key"] for l in q["lines"]]
    assert keys == sorted(keys, key=C.LINES.index) and len(keys) == len(set(keys)), keys
    assert q["total"] >= 0 and q["fees"] >= 0 and q["owed"] >= 0 and q["advance"] >= 0 and q["balance"] >= 0
    assert all(l["amount"] >= 0 for l in money(q) if l["key"] not in ("discount", "slab_adjust")) and all(l["amount"] != 0 for l in money(q)), "an empty money line is not written; only a discount or a cheaper slab takes away"
    assert q["total"] == sum(l["amount"] for l in money(q) if l["to"] == "provider" and l["payer"] == "customer"), "the total is what the customer pays the provider"
    assert q["fees"] == sum(l["amount"] for l in money(q) if l["payer"] == "customer" and l["to"] == "loopvib") and q["owed"] == sum(l["amount"] for l in money(q) if l["payer"] == "provider")
    assert q["total"] + q["fees"] + q["owed"] == sum(l["amount"] for l in money(q)), "every money line is counted once, in exactly one of the three sums"
    assert L["gst"]["amount"] == sum(l["tax"] for l in money(q)) and all(l["tax"] <= abs(l["amount"]) for l in money(q)), "GST sits inside the lines and is shown once"
    assert q["advance"] + q["balance"] == q["total"] == L["advance"]["amount"] + L["balance"]["amount"] and L["refund"]["amount"] == 0
    assert all(l.get("info") for k, l in L.items() if k in C.INFO) and not any(l.get("info") for l in money(q))
    assert q["perGuest"] == MO.half_up(q["total"], q["guests"]["billed"]) and q["guests"]["billed"] >= q["guests"]["veg"] + q["guests"]["nonveg"]
    return L


# ---------------------------------------------------------------- sweeps of the pure engine
@pytest.mark.parametrize("n", EDGES)
def test_every_guest_count_adds_up(n):
    for share in (1.0, 2 / 3, 0.0):
        g = guests(n, share); q = price({**NEED, "guests": g}); L = holds(q)
        assert q["guests"] == {**g, "billed": n} and (("veg_food" in L) == (g["veg"] > 0)) and (("nonveg_food" in L) == (g["nonveg"] > 0))
        s = C.slab_of(OPEN["menus"][0], n); assert ("slab_adjust" in L) == (s is not None and s.get("veg") is not None), (n, s)
        assert price({**NEED, "guests": g}) == q, "the same inputs twice give the same lines"

def test_the_slab_edges_switch_exactly_at_the_band():
    m = OPEN["menus"][0]
    for a, z in ((100, 101), (200, 201)):
        lo, hi = by(price({**NEED, "guests": {"veg": a, "nonveg": 0}})), by(price({**NEED, "guests": {"veg": z, "nonveg": 0}}))
        assert lo["veg_food"]["amount"] == a * 35000 and hi["veg_food"]["amount"] == z * 35000
        want = z * ((C.slab_of(m, z)["veg"]) - 35000); have = hi["slab_adjust"]["amount"]; assert have == want and have < 0, (z, have, want)
        assert ("slab_adjust" not in lo) if a == 100 else lo["slab_adjust"]["amount"] == a * (32000 - 35000)
    assert by(price({**NEED, "guests": {"veg": 1200, "nonveg": 0}}))["slab_adjust"]["amount"] == 1200 * (30000 - 35000), "the open-ended last band has no upper edge"

def test_gst_is_never_counted_twice():
    plain, inside, on_top = price(gst=None), price(gst=1800), price(setup={**OPEN, "gstOnTop": True}, gst=1800)
    ours = lambda q: sum(l["tax"] for l in money(q) if l["to"] == "loopvib")      # noqa: E731  LoopVib's fee lines carry their own GST from the fee rules, whatever the provider's number
    assert all(l["tax"] == 0 for l in money(plain) if l["to"] == "provider") and by(plain)["gst"]["amount"] == ours(plain), "no GST number: the provider's lines take none; the fee lines keep theirs"
    assert inside["total"] == plain["total"] and by(inside)["gst"]["amount"] == ours(inside) + sum(MO.tax_in(l["amount"], 1800) for l in money(plain) if l["to"] == "provider") > ours(plain), "inside: the same total, the tax is part of it"
    for a, b in zip(money(plain), money(on_top)):
        if a["to"] == "provider": assert b["amount"] == a["amount"] + MO.half_up(a["amount"] * 1800, 10_000) and b["tax"] == b["amount"] - a["amount"], a["key"]
    assert on_top["total"] == plain["total"] + sum(l["tax"] for l in money(on_top) if l["to"] == "provider"), "on top: the total grows by exactly the tax, once"
    holds(inside); holds(on_top)

def test_a_discount_never_makes_a_negative_total():
    for off in (1, 10_000_000, 10**12):
        q = price(discount=off); L = holds(q); assert L["discount"]["amount"] == -min(off, price()["total"]) and q["total"] == price()["total"] - min(off, price()["total"])
    assert price(discount=10**12)["total"] == 0 and price(discount=10**12)["advance"] == 0
    q = price(discount=10**12, gst=1800); assert q["total"] == 0 and abs(holds(q)["gst"]["amount"] - sum(l["tax"] for l in money(q) if l["to"] == "loopvib")) <= len(money(q)), "a discount that eats the lines takes their GST with it, to the rounding paise; only the fee lines' GST stays"

def test_the_fee_switch_moves_only_loopvibs_lines():
    full, none = price(), price(parts={"staff": True, "travel": True})
    assert full["total"] == none["total"] and none["fees"] == 0 and none["owed"] == 0 and not {l["key"] for l in none["lines"]} & {"booking_fee", "fee_buyer", "fee_store", "commission"}
    assert full["fees"] > 0 and full["owed"] > 0 and all(l["to"] == "loopvib" for l in full["lines"] if l["key"] in ("booking_fee", "fee_buyer", "fee_store", "commission"))

def test_a_rule_counts_only_where_it_says():
    here = R("cater_commission", bps=1000, gstBps=1800, scope={"store": "sst_1"}); there = R("cater_commission", bps=2500, gstBps=1800, scope={"store": "sst_other"}); there["id"] = "r_other"
    wedding = R("cater_booking", amount=50_000, scope={"category": ["wedding"]}); birthday = {**R("cater_booking", amount=90_000, scope={"category": ["birthday"]}), "id": "r_bday"}
    q = price(rules=[here, there, wedding, birthday]); L = holds(q)
    assert L["commission"]["amount"] == MO.half_up(q["total"] * 1000, 10_000) and L["booking_fee"]["amount"] == 50_000, "the store's own rule and the wedding rule, not the other store's or the birthday's"
    q2 = C.price(OPEN, NEED, [here, there, wedding, birthday], {"store": "sst_other", "category": ["catering", "birthday", "buffet"]}, SAT, NOW, km=32, gst_bps=500, parts=ALL); L2 = holds(q2)
    assert L2["commission"]["amount"] == MO.half_up(q2["total"] * 2500, 10_000) and L2["booking_fee"]["amount"] == 90_000
    q3 = C.price(OPEN, NEED, [here, there, wedding, birthday], {"store": "sst_3", "category": ["catering", "house"]}, SAT, NOW, km=32, gst_bps=500, parts=ALL)
    assert not {"commission", "booking_fee"} & set(by(q3)), "no rule fits a third store and a house function: no LoopVib line at all"

def test_the_closest_rule_wins_over_the_general_one():
    general = R("cater_advance", bps=2000); mine = {**R("cater_advance", bps=5000, scope={"store": "sst_1"}), "id": "r_mine"}; ranked = {**R("cater_advance", bps=1000, rank=9), "id": "r_rank"}
    q = price(rules=[general, mine]); assert q["advance"] == MO.half_up(q["total"] * 5000, 10_000), "the store-scoped rule beats the general one"
    q = price(rules=[general, mine, ranked]); assert q["advance"] == MO.half_up(q["total"] * 1000, 10_000), "a typed rank beats closeness"

def test_a_rule_that_ended_yesterday_no_longer_counts():
    gone = R("cater_booking", amount=29_900, until=SAT - C.DAY); coming = {**R("cater_booking", amount=19_900), "id": "r_soon", "from": SAT + C.DAY}; live = {**R("cater_booking", amount=9_900), "id": "r_live", "from": SAT - C.DAY, "until": SAT + C.DAY}
    assert "booking_fee" not in by(price(rules=[gone])) and "booking_fee" not in by(price(rules=[coming])) and by(price(rules=[live]))["booking_fee"]["amount"] == 9_900
    assert by(price(rules=[gone, coming, live]))["booking_fee"]["amount"] == 9_900 and by(price(rules=[gone], at=SAT - 2 * C.DAY))["booking_fee"]["amount"] == 29_900, "two days earlier the ended rule was still live"
    frame_gone = R("cater_travel", on=False, until=SAT - C.DAY); assert "travel" in by(price(rules=[frame_gone])) and "travel" not in by(price(rules=[{**frame_gone, "until": None}])), "an ended OFF frame no longer switches travel off"

def test_the_weekday_rule_only_on_its_days():
    assert "special" in by(price(at=SAT)) and "special" not in by(price(at=WED)) and holds(price(at=WED))

def test_commission_steps_at_every_edge():
    steps = [{"from": 1, "bps": 1000}, {"from": 101, "bps": 800}, {"from": 501, "bps": 500}]; r = R("cater_commission", bps=9999, gstBps=1800, guestSteps=steps)
    for n, want in ((1, 1000), (100, 1000), (101, 800), (500, 800), (501, 500), (1200, 500)):
        q = price({**NEED, "guests": {"veg": n, "nonveg": 0}}, rules=[r]); assert by(q)["commission"]["amount"] == MO.half_up(q["total"] * want, 10_000), n
    assert C.guest_step({**r, "guestSteps": [{"from": 50, "bps": 700}]}, 10) == {**r, "guestSteps": [{"from": 50, "bps": 700}], "bps": None, "amount": None}, "below the first step: no commission"
    with pytest.raises(HTTPException): C.check_rule({"kind": "cater_commission", "on": True, "guestSteps": [{"from": 1, "bps": 100}, {"from": 1, "bps": 200}]})
    with pytest.raises(HTTPException): C.check_rule({"kind": "cater_cancel", "on": True, "cancelSteps": [{"hoursBefore": 1, "bps": 10_001}]})

@pytest.mark.parametrize("hours", [0, 1, 23.9, 24, 167, 168, 169, 999, 1000, 1001, 10_000])
def test_a_refund_is_never_below_zero_nor_above_what_was_paid(hours):
    r = R("cater_cancel", cancelSteps=[{"hoursBefore": 24, "bps": 10_000}, {"hoursBefore": 168, "bps": 5000}, {"hoursBefore": 1000, "amount": 50_000}])
    for total, paid in ((1_000_000, 300_000), (1_000_000, 1_000_000), (1_000_000, 0), (10_000, 10_000), (20_000, 50_000)):
        x = C.refund_for(total, paid, hours, [r], WHERE, SAT)
        assert 0 <= x["keeps"] <= min(total, paid) and x["back"] == paid - x["keeps"] >= 0 and x["paid"] == paid, (hours, total, paid, x)
        if hours >= 1000: assert x["keeps"] == 0
        elif hours >= 168: assert x["keeps"] == min(50_000, total, paid)
        elif hours >= 24: assert x["keeps"] == min(MO.half_up(total * 5000, 10_000), paid)
        else: assert x["keeps"] == min(total, paid)
    assert C.refund_for(1_000_000, 400_000, hours, [], WHERE, SAT) == {"paid": 400_000, "keeps": 0, "back": 400_000}, "no rule: everything back"

def test_staff_and_travel_lines_scale_and_never_go_negative():
    for count, hours in ((1, 1), (1, 4), (3, 9), (40, 12), (120, 24)):
        q = price({**NEED, "staff": [{"role": "server", "count": count, "hours": hours}]}); L = holds(q); h = max(hours, 4); over = max(0, h - 8)
        assert L["serving_staff"]["amount"] == count * (25_000 * (h - over) + MO.half_up(25_000 * over * 15_000, 10_000)) and q["staff"]["chosen"][0]["hours"] == h
    for km in (0, 5, 10, 10.4, 11, 60, 61, 500):
        q = price(km=km); L = holds(q); frame = next(r for r in RULES if r["kind"] == "cater_travel")
        assert L["travel"]["amount"] == min(max(MO.half_up(max(0, round(km * 1000) - 10_000) * 2500, 1000), frame["least"]), frame["most"]), km
        assert ("outstation" in L) == (km > C.TIMES["caterOutstationKm"][0]) and q["km"] == km and q["estimated"] is True
    assert "travel" not in by(price(km=None)) and price(km=None)["estimated"] is False


# ---------------------------------------------------------------- the routes' walls
def uid_of(handle):
    with SessionLocal() as db: return db.scalar(select(M.User.id).where(M.User.email == f"{handle}@demo.vibeloop.app"))

def test_one_person_switched_off_sees_nothing_while_others_go_on(world):
    x = world; v, _ = book(x); bid = v["id"]
    ok(x.c.put(f"/admin/config/user:{uid_of('u1')}", headers=x.admin, json={"features": {C.PART: False}}))
    assert ok(x.c.get("/catering/start", headers=x.buyer)) == {"on": False}
    for path in ("/catering/providers", f"/catering/providers/{x.sid}", "/catering/bookings", "/catering/saved", "/catering/compare?ids=" + bid): assert x.c.get(path, headers=x.buyer).status_code == 404, path
    assert x.c.post(f"/catering/providers/{x.sid}/price", headers=x.buyer, json=x.need).status_code == 404
    assert ok(x.c.get("/catering/start", headers=x.other))["on"] is True and ok(x.c.get(f"/catering/providers/{x.sid}", headers=x.other))["id"] == x.sid, "the switch is off for one person only"
    assert ok(x.c.get(f"/catering/bookings/{bid}", headers=x.seller))["state"] == "asked" and step(x, bid, "yes", x.seller)["state"] == "pay", "the provider's running booking goes on"
    ok(x.c.put(f"/admin/config/user:{uid_of('u2')}", headers=x.admin, json={"features": {C.PARTS["quotes"]: False}}))
    later = (date.fromisoformat(DAY) + timedelta(days=5)).isoformat()
    assert x.c.post(f"/catering/providers/{x.sid}/book", headers=x.other, json={**x.need, "day": later, "key": key(), "total": 1, "quote": True}).status_code == 404 and x.c.get("/catering/compare", headers=x.other, params={"ids": bid}).status_code == 404
    q = ok(x.c.post(f"/catering/providers/{x.sid}/price", headers=x.other, json={**x.need, "day": later})); assert q["total"] > 0, "only the quotes part is off for u2; a plain price still comes"

def test_another_customer_and_another_provider_see_nothing(world):
    x = world; v, _ = book(x); bid = v["id"]
    assert x.c.get(f"/catering/bookings/{bid}", headers=x.other).status_code == 404 and x.c.post(f"/catering/bookings/{bid}/cancel", headers=x.other, json={}).status_code == 404
    assert x.c.post(f"/catering/bookings/{bid}/yes", headers=x.other, json={}).status_code == 404 and x.c.post(f"/catering/bookings/{bid}/accept", headers=x.other, json={}).status_code == 404
    assert [b["id"] for b in ok(x.c.get("/catering/bookings", headers=x.other))["rows"]] == [] and [b["id"] for b in ok(x.c.get("/catering/bookings", headers=x.buyer))["rows"]] == [bid]
    s2 = ok(x.c.post("/shop/stores", headers=x.other, json={"name": "Second Caterers", "kind": "catering", "address": "2 Gandhi Road", "pin": "560002", "lat": 12.96, "lng": 77.58, "hours": ALWAYS, "services": ["collect"], "orderWays": ["loopvib"]}))
    with SessionLocal() as db: st = db.get(S.ShopStore, s2["id"]); st.state = "open"; db.commit()
    ok(x.c.put(f"/catering/stores/{s2['id']}", headers=x.other, json=ROUTE_SETUP))
    assert x.c.get("/catering/bookings", headers=x.other, params={"side": "store", "storeId": x.sid}).status_code == 404, "another provider cannot list this store's bookings"
    assert x.c.get(f"/catering/bookings/{bid}", headers=x.other).status_code == 404 and x.c.get(f"/catering/stores/{x.sid}/desk", headers=x.other).status_code == 404 and x.c.get(f"/catering/stores/{x.sid}", headers=x.other).status_code == 404
    assert x.c.put(f"/catering/stores/{x.sid}", headers=x.other, json={"perDay": 50}).status_code == 404 and ok(x.c.get(f"/catering/stores/{x.sid}", headers=x.seller))["setup"]["perDay"] == 1
    assert ok(x.c.get("/catering/bookings", headers=x.other, params={"side": "store", "storeId": s2["id"]}))["rows"] == [] and ok(x.c.get(f"/catering/bookings/{bid}", headers=x.seller))["customer"]["name"]
    assert not any("phone" in t for t in ok(x.c.get(f"/catering/providers/{x.sid}", headers=x.buyer))["team"]), "the team's phones stay with the owner"

def test_wrong_moves_are_refused_at_every_state(world):
    x = world; v, _ = book(x); bid = v["id"]; assert v["state"] == "asked" and set(v["moves"]) == {"cancel"}
    for who, s in ((x.buyer, "accept"), (x.buyer, "paid"), (x.buyer, "review"), (x.seller, "prep"), (x.seller, "ready"), (x.seller, "done"), (x.seller, "got"), (x.seller, "accept"), (x.buyer, "yes"), (x.buyer, "quote")):
        assert x.c.post(f"/catering/bookings/{bid}/{s}", headers=who, json={"which": "advance"}).status_code == 409, (s, "from asked")
    assert x.c.post(f"/catering/bookings/{bid}/nonsense", headers=x.seller, json={}).status_code == 422
    assert step(x, bid, "yes", x.seller)["state"] == "pay"
    for who, s in ((x.seller, "yes"), (x.seller, "quote"), (x.seller, "prep"), (x.buyer, "accept"), (x.seller, "got")): assert x.c.post(f"/catering/bookings/{bid}/{s}", headers=who, json={}).status_code == 409, (s, "from pay")
    assert x.c.post(f"/catering/bookings/{bid}/paid", headers=x.buyer, json={}).status_code == 422, "which payment"
    assert step(x, bid, "paid", x.buyer, which="advance")["state"] == "paying" and x.c.post(f"/catering/bookings/{bid}/paid", headers=x.buyer, json={"which": "advance"}).status_code == 409, "said once"
    assert step(x, bid, "got", x.seller)["state"] == "yes"
    for s in ("yes", "quote", "got", "ready", "done"): assert x.c.post(f"/catering/bookings/{bid}/{s}", headers=x.seller, json={"note": "why not"}).status_code == 409, (s, "from yes")
    v = ok(x.c.get(f"/catering/bookings/{bid}", headers=x.buyer)); assert [k for k, _ in groupby(h["state"] for h in v["history"])] == ["asked", "pay", "paying", "yes"] and all(h["by"] in ("customer", "provider") and h["at"] for h in v["history"])

def test_one_free_day_under_two_requests_at_once(world):
    x = world; q = ok(x.c.post(f"/catering/providers/{x.sid}/price", headers=x.buyer, json=x.need)); third = u(x.c, "u3")
    bodies = [(h, {**x.need, "key": key(), "total": q["total"]}) for h in (x.buyer, x.other, third)]
    with ThreadPoolExecutor(3) as ex: rs = list(ex.map(lambda hb: x.c.post(f"/catering/providers/{x.sid}/book", headers=hb[0], json=hb[1]), bodies))
    codes = sorted(r.status_code for r in rs); assert codes == [200, 409, 409], [(r.status_code, r.text[:80]) for r in rs]
    assert all("fully booked" in r.text for r in rs if r.status_code == 409)
    assert len(ok(x.c.get("/catering/bookings", headers=x.seller, params={"side": "store", "storeId": x.sid}))["rows"]) == 1, "perDay 1: exactly one booking stands"
    day = next(d for d in ok(x.c.get(f"/catering/providers/{x.sid}/days", headers=x.buyer, params={"month": DAY[:7]}))["days"] if d["day"] == DAY); assert day["free"] is False and "fully booked" in day["why"]
    ok(x.c.put(f"/catering/stores/{x.sid}", headers=x.seller, json={"perDay": 2})); v2, _ = book(x, who=x.other); assert v2["state"] == "asked", "with two a day, the second one goes in"

def test_a_frozen_price_keeps_its_numbers_after_the_rules_change(world):
    x = world; v, q = book(x); bid = v["id"]; p0 = v["price"]; assert p0["total"] == q["total"] and p0["advance"] == q["advance"] == MO.half_up(q["total"] * 3000, 10_000) and "commission" not in by(p0), "the customer's copy: the provider's own LoopVib lines are not shown"
    with SessionLocal() as db:
        now = M.now_ms()      # newer rules of the same kind and closeness win; from_at now, the event is later
        for kind, rule in (("cater_commission", {"on": True, "bps": 2500, "gstBps": 1800}), ("cater_advance", {"on": True, "bps": 6000}), ("cater_adjust", {"on": True, "bps": 2000})): db.add(S.ShopFeeRule(kind=kind, rule=rule, from_at=now, by_id="admin"))
        db.commit()
    fresh = ok(x.c.post(f"/catering/providers/{x.sid}/price", headers=x.buyer, json={**x.need, "day": (date.fromisoformat(DAY) + timedelta(days=2)).isoformat()}))
    assert fresh["total"] > q["total"] and fresh["advance"] == MO.half_up(fresh["total"] * 6000, 10_000) and by(fresh).get("commission", {"amount": MO.half_up(fresh["total"] * 2500, 10_000)})["amount"] == MO.half_up(fresh["total"] * 2500, 10_000), "a new price feels the new rules"
    kept = ok(x.c.get(f"/catering/bookings/{bid}", headers=x.buyer))["price"]; assert kept == p0, "the booking's price does not move"
    v = step(x, bid, "yes", x.seller); same = lambda pr: [(l["key"], l["amount"], l["tax"]) for l in pr["lines"] if l["to"] == "provider"]      # noqa: E731  the provider's copy adds its own LoopVib lines and owed
    assert v["state"] == "pay" and same(v["price"]) == same(p0) and (v["price"]["total"], v["price"]["advance"]) == (p0["total"], p0["advance"]) and v["pay"]["advance"] == q["advance"], "the provider's yes freezes what the customer saw, not today's rules"
    assert step(x, bid, "paid", x.buyer, which="advance")["pay"]["said"]["advance"]["amount"] == q["advance"]
    assert x.c.post(f"/catering/providers/{x.sid}/book", headers=x.other, json={**x.need, "day": (date.fromisoformat(DAY) + timedelta(days=2)).isoformat(), "key": key(), "total": q["total"]}).status_code == 409, "a stale total is refused: price_changed"

def test_admin_steps_need_the_right_and_the_audit_log_has_every_step(world):
    x = world; v, _ = book(x); bid = v["id"]; step(x, bid, "yes", x.seller); step(x, bid, "cancel", x.buyer, note="we moved the date")
    for path in ("/admin/catering/overview", "/admin/catering/providers", "/admin/catering/kinds", "/admin/catering/bookings", "/admin/catering/money?month=" + DAY[:7], "/admin/catering/audit"):
        assert x.c.get(path, headers=x.buyer).status_code in (401, 403) and x.c.get(path, headers=x.seller).status_code in (401, 403), path
    assert x.c.post(f"/admin/catering/bookings/{bid}/refund", headers=x.seller, json={"note": "x"}).status_code in (401, 403) and x.c.put("/admin/catering/kinds", headers=x.buyer, json={"events": {"x": "X"}}).status_code in (401, 403)
    assert x.c.post(f"/admin/catering/bookings/{bid}/refund", headers=x.admin, json={"note": "nothing was paid"}).status_code in (200, 409) and x.c.post(f"/admin/catering/bookings/{bid}/nonsense", headers=x.admin, json={}).status_code == 422
    a = ok(x.c.get("/admin/catering/audit", headers=x.admin, params={"bid": bid})); whats = [r["what"] for r in a["rows"]]
    assert "cater.book" in whats and "cater.yes" in whats and "cater.cancel" in whats and all(r["bid"] == bid and r["storeId"] == x.sid and r["who"] and r["at"] for r in a["rows"]), whats
    yes = next(r for r in a["rows"] if r["what"] == "cater.yes"); off = next(r for r in a["rows"] if r["what"] == "cater.cancel")
    assert (yes["old"], yes["new"]) == ("asked", "pay") and off["old"] == "pay" and off["reason"] == "we moved the date" and a["rows"] == sorted(a["rows"], key=lambda r: -r["at"])
    assert ok(x.c.get("/admin/catering/audit", headers=x.admin, params={"storeId": x.sid}))["total"] >= 3 and ok(x.c.get("/admin/catering/audit", headers=x.admin, params={"bid": "bk_nothing"}))["rows"] == []
