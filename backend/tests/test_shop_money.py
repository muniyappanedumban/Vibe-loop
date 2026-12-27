"""The shop's money rules: to the paisa, safe to repeat, nothing charged that the admin hasn't set, no penalty without a person."""
import random
import pytest
from fastapi import HTTPException
from app import shop_money as S
DAY = 86_400_000
def no(code, f, *a, **k):
    with pytest.raises(HTTPException) as e: f(*a, **k)
    assert e.value.status_code == code, e.value.detail
    return e.value.detail
def rule(kind, i="r", on=True, **k): return S.check_rule({"id": i, "kind": kind, "on": on, **k})
def part(store="kaveri", service="standard", **k): return {"store": store, "service": service, "items": [{"id": "c", "qty": 2, "price": 5400, "mrp": 6000, "gstBps": 500}], **k}

def test_the_closest_rule_counts_also_when_it_is_off():
    R = [rule("delivery", "all", amount=100), rule("delivery", "tn", amount=90, scope={"state": "TN"}), rule("delivery", "quick", amount=200, scope={"state": "TN", "service": "quick"}),
         rule("delivery", "kaveri", on=False, scope={"store": "kaveri"}), rule("delivery", "old", amount=1, scope={"state": "KL"}, until=50)]
    got = lambda **w: (S.pick(R, "delivery", w, 100) or {}).get("id")
    assert [got(state="MH"), got(state="TN"), got(state="TN", service="quick"), got(state="TN", store="kaveri"), got(state="KL")] == ["all", "tn", "quick", None, "all"]
    assert S.pick(R, "packing", {}, 100) is None and S.pick([*R, rule("delivery", "new", amount=5, **{"from": 60})], "delivery", {}, 100)["id"] == "new"
    for bad in ({"kind": "gift"}, {"amount": -1}, {"amount": 1.5}, {"amount": True}, {"scope": {"caste": "x"}}, {"least": 9, "most": 3}, {"bps": 10_001}, {"from": 5, "until": 5}): no(422, rule, **{"kind": "delivery", **bad})

def test_fee_sums():
    assert S.fee(rule("delivery", amount=2000, perKm=500, freeMetres=2000), metres=3500) == 2750 and S.fee(rule("delivery", amount=2000, freeFrom=50_000), base=50_000) == 0
    assert S.fee(rule("sale_fee", bps=250, least=100, most=900), base=1000) == 100 and S.fee(rule("sale_fee", bps=250, most=900), base=10**6) == 900 and S.fee(rule("sale_fee", bps=250), base=20) == 1
    top, inside = (S.line([rule("opening", amount=10_000, gstBps=1800, gstOnTop=t)], "opening", {}, 1) for t in (True, False)); assert (top["gross"], top["tax"], inside["gross"], inside["tax"]) == (11_800, 1800, 10_000, 1525)

def test_whole_price_is_shown_and_agreed():
    R = [rule("delivery", amount=2000, gstBps=1800), rule("packing"), rule("buyer_fee", amount=500, gstBps=1800), rule("sale_fee", bps=200, gstBps=1800, gstOnTop=True)]
    q = S.quote([part(), part("selvi", items=[{"id": "s", "qty": 1, "price": 89_000, "gstBps": 500, "noReturn": True}])], R, {"state": "TN"}, 1)
    assert (q["full"], q["goods"], q["extra"], q["total"]) == (101_000, 99_800, 4000, 104_300) and q["notSet"] == ["packing"]
    assert q["total"] == sum(p["total"] for p in q["parts"]) + q["buyerFee"]["gross"] and "full" not in q["buyerFee"]
    assert "no return" in no(400, S.agreed, q, q["seen"], False); S.agreed(q, q["seen"], True)
    dear = S.quote([part(items=[{"id": "c", "qty": 2, "price": 5401, "mrp": 6000, "gstBps": 500}]), part("selvi")], R, {"state": "TN"}, 2); no(409, S.agreed, dear, q["seen"], True)
    same = S.quote([part()], R, {}, 1); later = S.quote([part()], R, {}, 99); assert same["seen"] == later["seen"]
    no(422, S.quote, [part(items=[{"id": "c", "qty": 1, "price": 61, "mrp": 60}])], R, {}, 1); no(422, S.quote, [part(), part()], R, {}, 1); no(400, S.quote, [], R, {}, 1); no(422, S.quote, [part(service="drone")], R, {}, 1)
    assert S.quote([part()], [], {}, 1)["total"] == 10_800 and S.quote([part(service="collect")], R, {}, 1)["extra"] == 0
    assert S.by_state(101, "33", "33") == {"cgst": 50, "sgst": 51, "igst": 0} and S.by_state(101, "33", "29")["igst"] == 101

def test_offers_by_place_code_and_limit():
    tn = {"id": "a", "on": True, "bps": 1000, "most": 900, "scope": {"city": ["dharmapuri", "salem"]}}; code = {"id": "b", "on": True, "amount": 5000, "code": "FIRST"}; free = {"id": "f", "on": True, "freeDelivery": True, "by": "loopvib"}
    R = [rule("delivery", amount=2000)]; go = lambda offers, city="salem", **k: S.quote([part()], R, {"city": city}, 5, offers, **k)["parts"][0]
    assert go([tn])["off"] == 900 and go([tn], "chennai")["offer"] is None and go([tn, code], code="FIRST")["off"] == 5000 and go([tn, code])["off"] == 900
    assert go([tn, free])["offer"]["id"] == "f" and go([free])["total"] == 10_800 and go([{**tn, "left": 0}])["off"] == 0 and go([{**tn, "leastOrder": 10_801}])["off"] == 0 and go([{**tn, "until": 5}])["off"] == 0
    assert go([{**code, "code": None, "amount": 10**6}])["total"] == 2000      # never below nothing

def test_every_paisa_is_somewhere():
    """Random orders: what the buyer paid is what the store, the carrier, the tax people and LoopVib hold; many small refunds make exactly the whole."""
    rnd = random.Random(16)
    for _ in range(600):
        items = [{"id": str(n), "qty": rnd.randint(1, 7), "price": rnd.randint(1, 99_999), "gstBps": rnd.choice((0, 500, 1200, 1800))} for n in range(rnd.randint(1, 5))]
        R = [rule("delivery", amount=rnd.randint(0, 9000), gstBps=1800), rule("packing", amount=rnd.randint(0, 900)), rule("sale_fee", bps=rnd.randint(0, 2000), gstBps=1800, gstOnTop=rnd.random() < .5)]
        o = {"id": "o", "on": True, "bps": rnd.randint(0, 5000), "by": rnd.choice(("store", "loopvib")), "freeDelivery": rnd.random() < .5}
        p = S.quote([part(items=items)], R, {}, 1, [o])["parts"][0]; mine, cash = rnd.random() < .5, rnd.choice(("gateway", "driver", "store")); ours = p["offer"] and p["offer"]["by"] == "loopvib"
        def adds(paid, refunds, gone_free=0):
            s = S.settle(p, self_delivery=mine, cash_with=cash, refunds=refunds, tcs_bps=50, tds_bps=10); gave = s["gift"] + (p["freeDelivery"] if ours else 0)
            assert paid + gave == s["toStore"] + s["tookCash"] + s["fee"] + s["tcs"] + s["tds"] + s["forCarrying"], (s, p)
            return s
        adds(p["total"], []); assert sum(i["pay"] for i in p["items"]) == p["goods"] - p["off"]
        done, backs = {}, []
        while any(done.get(i["id"], 0) < i["qty"] for i in p["items"]):
            i = rnd.choice([i for i in p["items"] if done.get(i["id"], 0) < i["qty"]]); n = rnd.randint(1, i["qty"] - done.get(i["id"], 0))
            backs.append(S.refund(p, {i["id"]: n}, done)); done[i["id"]] = done.get(i["id"], 0) + n; adds(p["total"] - sum(b["gross"] for b in backs), backs)
        backs.append(S.refund(p, {}, done, extras=True)); assert sum(b["gross"] for b in backs) == p["total"] and sum(b["tax"] for b in backs) == sum(i["tax"] for i in p["items"]) + sum(l["tax"] for l in p["extra"])
        end = adds(0, backs); assert end["fee"] == end["sold"] == end["tcs"] == 0
        no(409, S.refund, p, {p["items"][0]["id"]: 1}, done)
    no(404, S.refund, p, {"x": 1}); no(400, S.refund, p, {}); no(422, S.refund, p, {"0": 0})

def test_opening_is_one_sum_and_comes_back():
    R = [rule("first", amount=10_000, gstBps=1800, gstOnTop=True), rule("checking", on=False, amount=1), rule("plan", "week", scope={"plan": "week"}, amount=5000), rule("opening")]
    o = S.to_open(R, {"plan": "week"}, 1); assert (o["total"], o["tax"], o["backIfNo"], o["notSet"]) == (16_800, 1800, 16_800, ["opening"]) and [l["kind"] for l in o["lines"]] == ["first", "opening", "plan"]
    no(422, S.to_open, R, {}, 1, ("delivery",))

def test_wallet_repeats_owes_and_goes_back():
    w = []
    def put(*a, **k):
        x, new = S.put(w, *a, **k)
        if new: w.append(x)
        return x
    a = put("add", 30_000, "pay:1", 1); assert put("add", 30_000, "pay:1", 2) is a and len(w) == 1; no(409, put, "add", 30_001, "pay:1", 2)
    put("plan", 15_000, "plan:dec", 2); no(409, put, "plan", 15_001, "plan:jan", 3); no(422, put, "send", 1, "x", 3); no(422, put, "add", 0, "y", 3); no(422, put, "add", 1, "", 3)
    no(403, put, "penalty", 100, "p", 3, by="system", ref="c"); put("fee", 16_000, "fee:1", 4); assert S.left(w) == -1000 == w[-1]["after"]
    assert S.may_open(w, True, None) == {"ok": False, "have": -1000, "smallest": 0, "add": 1000} and S.may_open(w, False, 500)["ok"] and S.may_open(w, True, 10_000)["add"] == 11_000
    assert "10.00" in no(409, S.leave, w, 5, 0, "u"); put("give_back", 6000, "gb:1", 5, ref="fee:1", by="staff"); no(409, put, "give_back", 10_001, "gb:2", 5, ref="fee:1"); no(404, put, "give_back", 1, "gb:3", 5, ref="pay:1")
    no(409, S.leave, w, 6, 2, "u"); x, new = S.leave(w, 6, 0, "u"); w.append(x); assert new and x["amount"] == -5000 and S.left(w) == 0 and S.leave(w, 7, 0, "u") == (x, False); no(409, put, "add", 1, "late", 8)
    assert S.leave([], 1, 0, "u") == (None, False)

def test_a_penalty_needs_warnings_proof_time_and_a_person():
    c = {"id": "c1", "warnings": [1], "toldAt": DAY, "amount": 6000, "most": 6000, "why": "Left at a wrong door"}; at = 20 * DAY
    for add, word in (({}, "warnings"), ({"warnings": [1, 2]}, "Proof"), ({"proof": ["f"]}, "person has to"), ({"decidedBy": "system", "decidedAt": at}, "person has to"), ({"decidedBy": "staff1"}, None)):
        c.update(add); got = S.may_penalise(c, at); assert (got is None) if word is None else word in got
    assert "7 days" in S.may_penalise(c, 3 * DAY) and S.may_penalise({**c, "answer": "It was the right door"}, 3 * DAY) is None and "not set" in S.may_penalise({**c, "most": None}, at) and "More" in S.may_penalise({**c, "amount": 6001}, at)
    w = []; x, new = S.penalise(w, c, at); w.append(x); assert new and x["by"] == "staff1" and S.penalise(w, c, at + 1) == (x, False); no(409, S.penalise, w, {**c, "id": "c2", "proof": []}, at)

def test_cash_book():
    L = [{"kind": "cash_in", "amount": 500, "at": 1}, {"kind": "cash_in", "amount": 148_000, "at": 10}, {"kind": "cash_out", "amount": 36_000, "at": 11}, {"kind": "we_owe", "who": "Anbu", "amount": 420_000, "at": 2},
         {"kind": "we_paid", "who": "Anbu", "amount": 20_000, "at": 12}, {"kind": "owes_us", "who": "Mani", "amount": 900, "at": 3}, {"kind": "paid_us", "who": "Mani", "amount": 900, "at": 13}, {"kind": "cash_in", "amount": 7, "at": 20}]
    assert S.cash_day(L, 10, 20) == {"before": 500, "in": 148_900, "out": 56_000, "box": 93_400, "weOwe": {"Anbu": 400_000}, "owedToUs": {}}; no(422, S.cash_day, [{"kind": "we_owe", "amount": 1, "at": 1}], 0, 9)


# ---- Vibe Store (owner, 16 Dec): steps, hours, who pays, limits ----
def ist(h, m=0, day="2026-12-19"):
    from datetime import datetime
    return int(datetime.strptime(f"{day} {h:02d}:{m:02d}", "%Y-%m-%d %H:%M").replace(tzinfo=S.IST).timestamp() * 1000)
STEPS = [{"from": 0, "upTo": 3000, "amount": 2500}, {"from": 0, "upTo": 6000, "amount": 4000}, {"from": 19_900, "upTo": 3000, "amount": 1500}, {"from": 40_000, "upTo": None, "amount": 0}]

def test_price_steps_by_order_value_and_distance():
    r = rule("delivery", steps=STEPS, amount=9900, perKm=100); f = lambda base, metres: S.fee(r, base, metres)
    assert [f(5000, 3000), f(5000, 3001), f(19_900, 2000), f(40_000, 90_000), f(39_999, 5000)] == [2500 + 300, 4000 + 300, 1500 + 200, 0, 4000 + 500]
    assert f(5000, 7000) == 9900 + 700      # no step reaches it: the rule's own amount
    w = {"service": "quick"}; assert S.next_step([r], "delivery", w, 1, 5000, 2000) == {"more": 14_900, "fee": 1700} and S.next_step([r], "delivery", w, 1, 20_000, 2000) == {"more": 20_000, "fee": 0} and S.next_step([r], "delivery", w, 1, 50_000, 2000) is None
    for bad in ([], [{"from": 0, "upTo": 0, "amount": 1}], [{"from": 0, "amount": -1}], [{"from": 0, "amount": 1.5}], [{"from": 0, "amount": 1}] * 2, [{"from": 0, "amount": 1, "to": 2}], "0,3,25"): no(422, rule, "delivery", steps=bad)
    no(422, rule, "lift_person", amount=1, busyFrom=3)      # steps, hours and days of a lift: only with feeMore (fee_more.plain)

def test_hours_days_and_busy_times():
    R = [rule("delivery", "day", freeFrom=19_900, amount=2000), rule("delivery", "night", freeFrom=49_900, amount=3000, hours=[1320, 360]), rule("delivery", "pongal", amount=500, days=["2027-01-14"]), rule("delivery", "busy", amount=4000, busyFrom=3)]
    at = lambda t, **w: S.pick(R, "delivery", w, t)["id"]
    assert [at(ist(21, 59)), at(ist(22)), at(ist(5, 59)), at(ist(6)), at(ist(12, day="2027-01-14")), at(ist(12), busy=2), at(ist(12), busy=3)] == ["day", "night", "night", "day", "pongal", "day", "busy"]
    assert S.now_is(rule("night", days=["sat"], amount=1), {}, ist(0)) and not S.now_is(rule("night", days=["sat"], amount=1), {}, ist(23, 59, "2026-12-18"))
    for bad in ({"hours": [5, 5]}, {"hours": [0, 1441]}, {"hours": "22-6"}, {"days": []}, {"days": ["someday"]}, {"days": ["2027-02-30"]}, {"busyFrom": -1}): no(422, rule, "delivery", **bad)

def test_the_store_pays_the_rest_of_a_quick_delivery():
    R = [rule("delivery", steps=STEPS, scope={"service": "quick"}), rule("quick_cost", amount=2000, perKm=700, gstBps=1800), rule("night", amount=1500), rule("sale_fee", amount=1000), rule("delivery", "n", amount=3000)]
    q = S.quote([part(service="quick", metres=2000)], R, {}, 1); p = q["parts"][0]
    assert [l["kind"] for l in p["extra"]] == ["delivery"] and q["total"] == 10_800 + 2500 and [(l["kind"], l["gross"]) for l in p["storePays"]] == [("quick_cost", 900), ("night", 1500)]
    x = S.settle(p); assert x["storePays"] == 2400 and x["toStore"] == 10_800 - 1000 - 2400 and x["forCarrying"] == 2500 + 2400 and x["toStore"] + x["fee"] + x["forCarrying"] == q["total"]
    n = S.quote([part(metres=2000)], R, {}, 1); assert [(l["kind"], l["gross"]) for l in n["parts"][0]["extra"]] == [("delivery", 3000), ("night", 1500)] and "storePays" not in n["parts"][0] and n["seen"] != S.quote([part(metres=2000)], R[:2] + R[3:], {}, 1)["seen"]
    f = S.quote([part(service="quick", metres=2000)], R, {}, 1, [{"id": "f", "by": "store", "on": True, "freeDelivery": True}]); x = S.settle(f["parts"][0]); assert f["total"] == 10_800 and x["toStore"] == 10_800 - 1000 - 2500 - 2400 and x["toStore"] + x["fee"] + x["forCarrying"] == f["total"]
    own = S.quote([part(service="quick", selfDelivery=True, metres=2000)], [rule("delivery", steps=STEPS, ownFree=True), *R[1:4]], {}, 1); assert own["total"] == 10_800 and "storePays" not in own["parts"][0]
    c = S.quote([part(service="collect")], R, {}, 1); assert c["total"] == 10_800 and "storePays" not in c["parts"][0]
    no(422, rule, "quick_cost", amount=1, scope={"service": "standard"}); no(422, rule, "delivery", amount=1, payer="store")

def test_the_most_for_all_extra_charges_together():
    R = [rule("night", amount=1500, gstBps=1800, payer="buyer"), rule("weather", amount=1000), rule("festival", amount=500, on=False), rule("extra_most", amount=1000)]
    p = S.quote([part(service="quick")], R, {}, 1)["parts"][0]; assert p["extra"] == [{"kind": "night", "gross": 600, "tax": 92, "bps": 1800, "rule": "r"}] and [(l["kind"], l["gross"]) for l in p["storePays"]] == [("weather", 400)]

def test_order_limits():
    R = [rule("limits", leastOrder=9900, mostOrder=200_000, mostMetres=5000, perHour=20), rule("limits", "q", leastOrder=4900, scope={"service": "quick"})]; lim = S.limits(R, {"service": "standard"}, 1)
    assert S.limits(R, {"service": "quick"}, 1) == {"leastOrder": 4900} and S.limits([], {}, 1) == {} and S.outside({}, 0, 10**6) is None
    assert S.outside(lim, 9000, 10) == {"why": "least", "amount": 9900, "more": 900} and S.outside(lim, 9900, 5000) is None and S.outside(lim, 200_001, 0)["why"] == "most" and S.outside(lim, 9900, 5001)["why"] == "far" and S.outside(lim, 9900, 5001, True) is None
    no(422, rule, "limits"); no(422, rule, "limits", leastOrder=5, mostOrder=4); no(422, rule, "delivery", amount=1, perHour=3)

def test_steps_and_hours_as_the_admin_types_them():
    from app import shop_pay_desks as D
    assert D.read_steps("0, 3, 25; ₹199, 3, 15.50;400, any, 0") == [{"from": 0, "upTo": 3000, "amount": 2500}, {"from": 19_900, "upTo": 3000, "amount": 1550}, {"from": 40_000, "upTo": None, "amount": 0}]
    assert D._read_more({"hours": "22:00-06:00", "days": "Saturday, 2027-01-14", "payer": "store"}) == {"hours": [1320, 360], "days": ["sat", "2027-01-14"], "payer": "store"}
    assert "free" in D.say_steps(STEPS) and D.say_hours([1320, 360]) == "22:00-06:00"
    for bad in ("0, 3", "a, 3, 5", "0, 3, 1.234", "0, x, 5"): no(422, D.read_steps, bad)
    no(422, D._read_more, {"hours": "10pm-6am"}); no(422, D._read_more, {"hours": "22:70-06:00"})
