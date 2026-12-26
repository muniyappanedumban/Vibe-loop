"""The one price (owner, 27 Dec): the shop's calculation gives today's sums for every rule that exists, and the new fees only add when the admin wrote them."""
import hashlib, json, random
import pytest
from fastapi import HTTPException
from app import shop_money as S


# --- golden: made with the code before 27 Dec (commit 59b73704d); it may never change
def golden() -> str:
    from app import shop_money as S
    import hashlib, json, random
    rnd = random.Random(27); out = hashlib.sha256()
    for n in range(1500):
        sc = lambda: rnd.choice([{}, {"state": "TN"}, {"city": ["TN:salem"]}, {"service": rnd.choice(["quick", "standard", "collect"])}, {"store": "a"}, {"plan": "p1", "state": "TN"}, {"way": ["loopvib"]}, {"pin": "636701"}])
        R = []
        for i, k in enumerate(("delivery", "delivery", "packing", "buyer_fee", "buyer_fee", "sale_fee", "sale_fee", "night", "festival", "demand", "extra_most", "quick_cost", "courier")):
            if rnd.random() < .35: continue
            r = {"id": f"r{i}", "kind": k, "on": rnd.random() < .9, "scope": sc() if k != "quick_cost" else {}, "from": rnd.randint(0, 5), "gstBps": rnd.choice([0, 500, 1800]), "gstOnTop": rnd.random() < .3}
            for f, m in (("amount", 9000), ("bps", 2000), ("perKm", 900), ("perKg", 300)):
                if rnd.random() < .5: r[f] = rnd.randint(0, m)
            if rnd.random() < .3: r["freeFrom"] = rnd.randint(1, 90_000)
            if rnd.random() < .3: r["steps"] = [{"from": 0, "upTo": 3000, "amount": 2500}, {"from": 19_900, "upTo": None, "amount": rnd.choice([0, 1500])}]
            if rnd.random() < .2: r["hours"] = rnd.choice([[1320, 360], [600, 900]])
            if rnd.random() < .2: r["days"] = rnd.choice([["sat", "sun"], ["2026-12-27"]])
            R.append(S.check_rule(r))
        parts = [{"store": s, "plan": rnd.choice([None, "p1"]), "service": rnd.choice(["quick", "standard", "courier", "collect"]), "selfDelivery": rnd.random() < .4, "gst": rnd.random() < .7, "metres": rnd.randint(0, 9000), "grams": rnd.randint(0, 9000),
                  "items": [{"id": f"i{j}", "qty": rnd.randint(1, 4), "price": rnd.randint(1, 40_000), "gstBps": rnd.choice([0, 500, 1800])} for j in range(rnd.randint(1, 3))]} for s in rnd.sample(["a", "b", "c"], rnd.randint(1, 2))]
        offers = [{"id": "o1", "on": True, "bps": rnd.randint(1, 3000), "most": 5000, "by": rnd.choice(["store", "loopvib"])}, {"id": "o2", "on": True, "freeDelivery": True, "leastOrder": 20_000, "by": "loopvib"}][:rnd.randint(0, 2)]
        q = S.quote(parts, R, {"person": "u", "state": rnd.choice(["TN", "KL"]), "city": "TN:salem", "pin": "636701"}, 1_798_300_000_000 + n * 3_600_000, offers)
        got = [q, [S.settle(p, cash_with=rnd.choice(["gateway", "driver", "store"]), tcs_bps=50, tds_bps=10) for p in q["parts"]], [S.refund(p, {p["items"][0]["id"]: 1}, None, True) for p in q["parts"]]]
        out.update(json.dumps(got, sort_keys=True).encode())
    return out.hexdigest()
# --- golden end


def test_todays_prices_stay_to_the_paisa():
    """1,500 made-up orders with today's kinds of rules: quote, settlement and money back give the very sums of the code before 27 Dec."""
    assert golden() == "ce5db4435debcf5293cf2e0b55d8a329bb461975c071bd929bd42825f210c808"
