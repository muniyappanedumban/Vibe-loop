"""The catering price engine against sample scenarios (owner 28 Dec: tested before anything is live). Pure functions: every expected number here is written out by hand, not read back from the engine.
Owner's money rule: food, staff, travel and items go to the provider (the customer pays directly); booking fee, platform fee on each side and commission go to LoopVib."""
from datetime import datetime
import pytest
from fastapi import HTTPException
from app import catering as C, shop_money as MO
from app.shop_base import IST

SAT = int(datetime(2027, 1, 16, 18, 0, tzinfo=IST).timestamp() * 1000); WED = int(datetime(2027, 1, 20, 18, 0, tzinfo=IST).timestamp() * 1000); NOW = SAT - 10 * C.DAY
SETUP = {"kind": "catering", "guests": {"least": 50, "most": 1000},
         "menus": [{"id": "m1", "name": "Wedding feast", "perGuest": {"veg": 35000, "nonveg": 45000}, "slabs": [{"from": 1, "to": 100}, {"from": 101, "to": 200, "veg": 32000, "nonveg": 42000}]}, {"id": "m2", "name": "Temple lunch", "perGuest": {"veg": 20000}}],
         "items": [{"id": "i1", "name": "Welcome drinks", "group": "beverages", "amount": 2000, "per": "guest"}, {"id": "i2", "name": "Chaat counter", "group": "live_counters", "amount": 1_500_000, "per": "event"},
                   {"id": "i3", "name": "Round tables", "group": "equipment", "amount": 50_000, "per": "unit"}, {"id": "i4", "name": "Stage set-up", "group": "setup", "amount": 300_000, "per": "event"}, {"id": "i5", "name": "Clean-up team", "group": "cleanup", "amount": 200_000, "per": "event"}],
         "staffRates": {"server": {"perHour": 25_000, "minHours": 4, "overtimeAfterH": 8, "overtimeBps": 5000}, "chef": {"perHour": 50_000, "minHours": 4, "meals": 10_000}, "supervisor": {"perHour": 40_000}},
         "travel": {"perKm": 2500, "freeKm": 10, "vehicle": 150_000, "outstationPerDay": 500_000, "stayPerNight": 80_000}}
NEED = {"event": "wedding", "style": "buffet", "guests": {"veg": 120, "nonveg": 60}, "menuId": "m1", "items": [{"id": "i1"}, {"id": "i2"}, {"id": "i3", "qty": 4}, {"id": "i4"}, {"id": "i5"}],
        "staff": [{"role": "server", "count": 8, "hours": 6}, {"role": "chef", "count": 2, "hours": 8}, {"role": "supervisor", "count": 1, "hours": 8}]}
ALL = {"staff": True, "travel": True, "fees": True}; WHERE = {"store": "sst_1", "category": ["catering", "wedding", "buffet"]}
def R(kind, **k): return {"id": f"r_{kind}", "kind": kind, "on": True, "from": 0, **k}
RULES = [R("cater_adjust", name="Weekend", bps=500, days=["sat", "sun"]), R("cater_booking", amount=29_900, gstBps=1800, gstOnTop=True), R("cater_fee_buyer", bps=200, gstBps=1800), R("cater_fee_store", bps=300, gstBps=1800),
         R("cater_commission", bps=1000, gstBps=1800, guestSteps=[{"from": 1, "bps": 1000}, {"from": 101, "bps": 800}, {"from": 501, "bps": 500}]), R("cater_advance", bps=3000), R("cater_travel", least=20_000, most=500_000)]
def by(q): return {l["key"]: l for l in q["lines"]}
def price(need=NEED, setup=SETUP, rules=RULES, at=SAT, km=32, gst=500, **k): return C.price(setup, need, rules, WHERE, at, NOW, km=km, gst_bps=gst, parts=ALL, **k)

def test_the_wedding_for_180_guests_line_by_line():
    q = price(); L = by(q)
    veg, nonveg, slab = 120 * 35_000, 60 * 45_000, 120 * (32_000 - 35_000) + 60 * (42_000 - 45_000); food = veg + nonveg + slab
    want = {"veg_food": veg, "nonveg_food": nonveg, "slab_adjust": slab, "beverages": 2000 * 180, "live_counters": 1_500_000, "equipment": 4 * 50_000, "setup": 300_000, "cleanup": 200_000,
            "serving_staff": 8 * 6 * 25_000, "chef_kitchen": 2 * (8 * 50_000 + 10_000), "supervisor": 8 * 40_000, "travel": (32 - 10) * 2500, "vehicle": 150_000, "special": MO.half_up(food * 500, 10_000)}
    for k, v in want.items(): assert L[k]["amount"] == v, k; assert L[k]["payer"] == "customer" and L[k]["to"] == "provider", k; assert L[k]["tax"] == C.tax_in(v, 500), k
    total = sum(want.values()); assert q["total"] == total == 11_783_000 and q["perGuest"] == MO.half_up(total, 180) and q["guests"] == {"veg": 120, "nonveg": 60, "billed": 180}
    assert L["booking_fee"]["amount"] == 29_900 + MO.half_up(29_900 * 1800, 10_000) and L["booking_fee"]["payer"] == "customer" and L["booking_fee"]["to"] == "loopvib"
    assert L["fee_buyer"]["amount"] == MO.half_up(total * 200, 10_000) and L["fee_buyer"]["tax"] == MO.tax_in(L["fee_buyer"]["amount"], 1800) and L["fee_buyer"]["payer"] == "customer"
    assert L["fee_store"]["amount"] == MO.half_up(total * 300, 10_000) and L["fee_store"]["payer"] == "provider" and L["fee_store"]["to"] == "loopvib"
    assert L["commission"]["amount"] == MO.half_up(total * 800, 10_000) and L["commission"]["payer"] == "provider"      # 180 guests: the 101+ step, 8 %
    assert q["fees"] == L["booking_fee"]["amount"] + L["fee_buyer"]["amount"] and q["owed"] == L["fee_store"]["amount"] + L["commission"]["amount"]
    assert L["advance"]["amount"] == q["advance"] == MO.half_up(total * 3000, 10_000) and L["balance"]["amount"] == q["balance"] == total - q["advance"] and L["refund"]["amount"] == 0
    assert L["gst"]["amount"] == sum(l["tax"] for l in q["lines"] if not l.get("info")) and all(l.get("info") for k, l in L.items() if k in C.INFO) and q["estimated"] is True and q["km"] == 32
    assert [l["key"] for l in q["lines"]] == sorted((l["key"] for l in q["lines"]), key=C.LINES.index) and "32 km, estimated" in L["travel"]["basis"] and L["special"]["basis"] == "Weekend"
    assert q["staff"]["suggested"] == [{"role": "server", "count": 8}, {"role": "chef", "count": 2}, {"role": "supervisor", "count": 2}] and sum(c["amount"] for c in q["staff"]["chosen"]) == want["serving_staff"] + want["chef_kitchen"] + want["supervisor"]
    assert price() == q      # the same numbers in, the same lines out: a frozen quote can be checked later

def test_what_is_refused_before_any_money():
    with pytest.raises(HTTPException) as e: price({**NEED, "guests": {"veg": 0, "nonveg": 0}})
    assert e.value.status_code == 422
    with pytest.raises(HTTPException) as e: price({**NEED, "menuId": "m2"})
    assert e.value.status_code == 422 and "vegetarian only" in e.value.detail
    with pytest.raises(HTTPException) as e: price({**NEED, "guests": {"veg": 30, "nonveg": 0}})
    assert e.value.status_code == 409 and "at least 50" in e.value.detail
    with pytest.raises(HTTPException) as e: price({**NEED, "guests": {"veg": 1001, "nonveg": 0}})
    assert e.value.status_code == 409 and "up to 1000" in e.value.detail
    with pytest.raises(HTTPException) as e: price({**NEED, "menuId": "nope"})
    assert e.value.status_code == 404
    with pytest.raises(HTTPException) as e: price({**NEED, "items": [{"id": "gone"}]})
    assert e.value.status_code == 404
    with pytest.raises(HTTPException) as e: price({**NEED, "staff": [{"role": "kitchen", "count": 1, "hours": 4}]})
    assert e.value.status_code == 409 and "no rate for kitchen helpers" in e.value.detail
    with pytest.raises(HTTPException) as e: price(setup={**SETUP, "minValue": 20_000_000})
    assert e.value.status_code == 409 and "smallest order is ₹200,000" in e.value.detail
    with pytest.raises(HTTPException) as e: price({**NEED, "menuId": None, "custom": [{"name": "Pongal", "veg": True}]})
    assert e.value.status_code == 409 and "Ask for a quote" in e.value.detail
    q = price({**NEED, "menuId": None, "custom": [{"name": "Pongal", "veg": True}]}, setup={**SETUP, "rates": {"veg": 30_000, "nonveg": 40_000}}); L = by(q)
    assert L["veg_food"]["amount"] == 120 * 30_000 and L["nonveg_food"]["amount"] == 60 * 40_000 and "slab_adjust" not in L and L["veg_food"]["basis"].startswith("Custom menu")

def test_the_guest_count_fixed_at_the_deadline():
    L = by(price(fixed=150, rules=[*RULES, R("cater_extra_guest", perGuest=5000)]))      # 30 more came than fixed: paid at the plain rate plus the admin's extra-guest charge
    assert L["veg_food"]["amount"] == 120 * 35_000 and L["nonveg_food"]["amount"] == 30 * 45_000 and L["extra_guests"]["amount"] == 30 * 45_000 + 30 * 5000 and "30 more than the 150 fixed" in L["extra_guests"]["basis"]
    q = price(fixed=200); L = by(q)      # 20 fewer came than fixed: the fixed count is paid
    assert L["veg_food"]["amount"] == 140 * 35_000 and L["nonveg_food"]["amount"] == 60 * 45_000 and L["slab_adjust"]["amount"] == 140 * -3000 + 60 * -3000 and q["guests"]["billed"] == 200 and q["explain"] == ["The count was fixed at 200 guests; 180 are coming, 200 are paid"]
    assert by(price(fixed=180)) == by(price())      # exactly as fixed: nothing changes

def test_staff_hours_overtime_and_the_suggestion():
    L = by(price({**NEED, "staff": [{"role": "server", "count": 2, "hours": 10}, {"role": "chef", "count": 1, "hours": 2}]}))
    assert L["serving_staff"]["amount"] == 2 * (8 * 25_000 + MO.half_up(25_000 * 2 * 15_000, 10_000)) and "2 h overtime" in L["serving_staff"]["basis"]
    assert L["chef_kitchen"]["amount"] == 4 * 50_000 + 10_000 and "1 × 4 h" in L["chef_kitchen"]["basis"]      # below the shortest shift: 4 hours are paid
    q = C.price(SETUP, NEED, RULES, WHERE, SAT, NOW, km=32, gst_bps=500, parts={"travel": True, "fees": True}); L = by(q)      # staff part off: no staff lines, the suggestion still shows
    assert not {"serving_staff", "chef_kitchen", "supervisor"} & set(L) and q["staff"]["chosen"] == [] and q["staff"]["suggested"][0] == {"role": "server", "count": 8}
    assert C.suggest(C.KINDS_BASE, "served", 100) == [{"role": "server", "count": 7}, {"role": "chef", "count": 1}, {"role": "supervisor", "count": 1}] and C.suggest(C.KINDS_BASE, None, 100) == [] and C.suggest({"staffing": {"buffet": {"server": 0}}}, "buffet", 10) == []

def test_travel_inside_the_admins_frame():
    L = by(price(rules=[r for r in RULES if r["kind"] != "cater_travel"])); assert L["travel"]["amount"] == 22 * 2500      # no admin rule: the provider's own numbers
    L = by(price(rules=[*[r for r in RULES if r["kind"] != "cater_travel"], R("cater_travel", perKm=3000, freeMetres=5000, most=60_000)])); assert L["travel"]["amount"] == 60_000      # the admin's per km and free distance win, then the cap
    q = price(rules=[*[r for r in RULES if r["kind"] != "cater_travel"], {**R("cater_travel"), "on": False}]); assert "travel" not in by(q) and "Travel is switched off here" in q["explain"] and "vehicle" in by(q)
    L = by(price(rules=[*RULES, R("cater_vehicle", most=100_000)])); assert L["vehicle"]["amount"] == 100_000
    q = price(km=None); assert not {"travel", "vehicle"} & set(by(q)) and q["estimated"] is False and q["km"] is None
    q = C.price(SETUP, NEED, RULES, WHERE, SAT, NOW, km=32, gst_bps=500, parts={"staff": True, "fees": True}); assert not {"travel", "vehicle"} & set(by(q))      # travel part off
    L = by(price(km=150)); assert L["travel"]["amount"] == 140 * 2500 and L["outstation"]["amount"] == 500_000 and L["stay"]["amount"] == 11 * 80_000 and "11 people, one night" in L["stay"]["basis"]
    L = by(price(km=150, times={"caterOutstationKm": 200})); assert not {"outstation", "stay"} & set(L)
    assert C.framed([], "cater_travel", WHERE, SAT, {"perKm": None, "freeMetres": None, "amount": None}, base=0, metres=5000) == 0

def test_the_weekend_rule_counts_on_saturday_only_and_the_commission_steps():
    assert "special" not in by(price(at=WED))
    L = by(price(at=WED, rules=[*RULES, R("cater_adjust", name="Wedding season", perGuest=1000, scope={"category": "wedding"}, rank=1)])); assert L["special"]["amount"] == 180 * 1000 and L["special"]["basis"] == "Wedding season"
    assert by(price({**NEED, "guests": {"veg": 600, "nonveg": 0}}))["commission"]["amount"] == MO.half_up(price({**NEED, "guests": {"veg": 600, "nonveg": 0}})["total"] * 500, 10_000)
    assert by(price({**NEED, "guests": {"veg": 50, "nonveg": 0}}))["commission"]["amount"] == MO.half_up(price({**NEED, "guests": {"veg": 50, "nonveg": 0}})["total"] * 1000, 10_000)
    plain = [r if r["kind"] != "cater_commission" else {**r, "guestSteps": None} for r in RULES]; assert by(price(rules=plain))["commission"]["amount"] == MO.half_up(price()["total"] * 1000, 10_000)
    assert C.guest_step({"kind": "cater_commission", "guestSteps": [{"from": 100, "bps": 500}]}, 50) == {"kind": "cater_commission", "guestSteps": [{"from": 100, "bps": 500}], "bps": None, "amount": None}
    q = C.price(SETUP, NEED, RULES, WHERE, SAT, NOW, km=32, gst_bps=500, parts={"staff": True, "travel": True}); assert not {"booking_fee", "fee_buyer", "fee_store", "commission"} & set(by(q)) and q["fees"] == q["owed"] == 0      # fees part off: LoopVib takes nothing
    none = [r for r in RULES if r["kind"] not in C.OURS]; q = price(rules=none); assert q["fees"] == q["owed"] == 0      # no rule with an amount: nothing is taken

def test_gst_only_with_a_number_and_on_top_when_the_provider_says_so():
    q = price(gst=None); L = by(q)
    assert all(l["tax"] == 0 for l in q["lines"] if l["to"] == "provider" and not l.get("info")) and L["fee_buyer"]["tax"] > 0 and L["gst"]["amount"] == sum(l["tax"] for l in q["lines"] if l["to"] == "loopvib") and q["total"] == 11_783_000
    q = price(setup={**SETUP, "gstOnTop": True}); L = by(q)
    assert L["veg_food"]["tax"] == MO.half_up(120 * 35_000 * 500, 10_000) and L["veg_food"]["amount"] == 120 * 35_000 + L["veg_food"]["tax"] and L["slab_adjust"]["amount"] == -540_000 + MO.half_up(-540_000 * 500, 10_000)
    assert q["total"] == sum(l["amount"] for l in q["lines"] if l["to"] == "provider" and not l.get("info"))
    assert C.tax_in(-540_000, 500) == -MO.tax_in(540_000, 500) and by(price())["slab_adjust"]["tax"] == -MO.tax_in(540_000, 500)

def test_a_discount_an_offer_and_an_event_planner_without_food():
    L = by(price(discount=100_000)); assert L["discount"]["amount"] == -100_000 and L["discount"]["basis"] == "Agreed with the provider"
    L = by(price(discount=100_000, offer={"off": 50_000, "name": "Winter"})); assert L["discount"]["amount"] == -150_000 and L["discount"]["basis"] == "Winter"
    L = by(price({**NEED, "extras": [{"name": "Ice cream counter", "amount": 400_000}, {"name": "Nothing", "amount": 0}]})); assert L["extra_items"]["amount"] == 400_000 and L["extra_items"]["basis"] == "Ice cream counter ₹4,000" and L["extra_items"]["to"] == "provider"
    planner = {"kind": "event_plan", "items": [{"id": "d1", "name": "Mandap and flowers", "group": "decoration", "amount": 2_000_000, "per": "event"}, {"id": "p1", "name": "Photo and video team", "group": "photo", "amount": 1_500_000, "per": "event"},
                                               {"id": "c1", "name": "Guest cars", "group": "transport", "amount": 250_000, "per": "unit"}, {"id": "x1", "name": "Return gifts", "group": "other", "amount": 15_000, "per": "guest"}]}
    q = C.price(planner, {"event": "wedding", "guests": {"veg": 180}, "items": [{"id": "d1"}, {"id": "p1"}, {"id": "c1", "qty": 3}, {"id": "x1"}]}, RULES, WHERE, WED, NOW, km=None, gst_bps=None, parts=ALL); L = by(q)
    assert not {"veg_food", "nonveg_food", "slab_adjust"} & set(L) and L["decoration"]["amount"] == 2_000_000 and L["photo_video"]["amount"] == 1_500_000 and L["transport"]["amount"] == 3 * 250_000 and L["extra_items"]["amount"] == 180 * 15_000
    assert q["total"] == 2_000_000 + 1_500_000 + 750_000 + 2_700_000 and q["perGuest"] == MO.half_up(q["total"], 180) and L["booking_fee"]["amount"] == 29_900 + 5382
    assert [l["key"] for l in q["lines"]] == sorted((l["key"] for l in q["lines"]), key=C.LINES.index)

def test_refund_deadlines_lead_time_and_the_admins_steps():
    steps = [R("cater_cancel", cancelSteps=[{"hoursBefore": 24, "bps": 10_000}, {"hoursBefore": 72, "bps": 5000}, {"hoursBefore": 168, "bps": 2000}])]; total, paid = 11_783_000, 3_534_900
    assert C.refund_for(total, paid, 10, steps, WHERE, SAT) == {"paid": paid, "keeps": paid, "back": 0}      # within a day: everything paid stays
    assert C.refund_for(total, paid, 48, steps, WHERE, SAT) == {"paid": paid, "keeps": paid, "back": 0}      # half of the total is more than was paid
    assert C.refund_for(total, paid, 100, steps, WHERE, SAT) == {"paid": paid, "keeps": MO.half_up(total * 2000, 10_000), "back": paid - MO.half_up(total * 2000, 10_000)}
    assert C.refund_for(total, paid, 500, steps, WHERE, SAT) == {"paid": paid, "keeps": 0, "back": paid}
    assert C.refund_for(total, paid, 500, [R("cater_cancel", bps=1000)], WHERE, SAT)["keeps"] == MO.half_up(total * 1000, 10_000) and C.refund_for(total, paid, 500, [], WHERE, SAT)["back"] == paid and C.refund_for(total, 0, 1, steps, WHERE, SAT)["back"] == 0
    d = C.deadlines({}, SAT, SAT + 4 * C.HOUR, NOW, None)
    assert d["menuFinal"] == SAT - 72 * C.HOUR and d["guestsFinal"] == SAT - 48 * C.HOUR and d["advanceBy"] == NOW + 24 * C.HOUR and d["finalBy"] == SAT - 24 * C.HOUR and d["prepStart"] == SAT - 12 * C.HOUR
    assert d["arrive"] == SAT - 90 * C.MIN and d["setupDone"] == SAT - 15 * C.MIN and d["serveFrom"] == SAT and d["serveTo"] == SAT + 4 * C.HOUR and d["cleanupBy"] == SAT + 5 * C.HOUR and d["urgent"] is False
    d = C.deadlines({"caterMenuFinalH": 24, "caterAdvanceH": 6}, SAT, SAT, SAT - 2 * C.HOUR, SAT - C.HOUR); assert d["menuFinal"] == SAT - 24 * C.HOUR and d["advanceBy"] == SAT + 5 * C.HOUR and d["urgent"] is True
    C.lead_ok({}, SAT, NOW)
    with pytest.raises(HTTPException) as e: C.lead_ok({}, SAT, SAT - 10 * C.HOUR)
    assert e.value.status_code == 409 and "48 hours" in e.value.detail
    C.lead_ok({}, SAT, SAT - 10 * C.HOUR, urgent_ok=True); C.lead_ok({"caterAheadH": 2}, SAT, SAT - 3 * C.HOUR)
    assert C.check_rule({"kind": "cater_commission", "on": True, "bps": 1000, "guestSteps": [{"from": 1, "bps": 1000}, {"from": 101, "bps": 800}]})["kind"] == "cater_commission" and MO.check_rule is C.check_rule
    for bad in ([{"from": 1, "bps": 1000}, {"from": 1, "bps": 500}], [{"bps": 1000}], [{"from": 1, "pct": 10}], [], [{"from": 1, "bps": 10_001}]):
        with pytest.raises(HTTPException) as e: C.check_rule({"kind": "cater_commission", "on": True, "guestSteps": bad})
        assert e.value.status_code == 422
    with pytest.raises(HTTPException): C.check_rule({"kind": "cater_cancel", "on": True, "cancelSteps": [{"hoursBefore": 24, "bps": 10_000}, {"hoursBefore": 24, "bps": 5000}]})
    with pytest.raises(HTTPException): C.check_rule({"kind": "cater_nothing", "on": True})
    assert all(k in MO.KINDS for k in C.FEES) and all(C.NAMES[k] for k in C.LINES) and set(C.ROLE_LINE.values()) <= set(C.LINES) and set(C.GROUPS.values()) <= set(C.LINES)
