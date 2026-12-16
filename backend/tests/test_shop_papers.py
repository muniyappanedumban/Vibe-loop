"""Bills, credit notes and reports of the shop: the papers add up to the price the buyer saw, GST only from who may take it, and sales never mix with our income."""
import random
import pytest
from fastapi import HTTPException
from app import shop_money as S, shop_papers as P
from tests.test_shop_money import no, part, rule
STORE = {"name": "Kaveri Foods", "address": "Dharmapuri", "gstin": "33AAAAA0000A1Z5", "state": "33"}; SMALL = {"name": "Selvi", "address": "Salem", "state": "33"}; US = {"name": "LoopVib", "address": "", "gstin": "33BBBBB0000B1Z5", "state": "33"}
BUYER = {"name": "Riya", "address": "Salem", "state": "33"}; ALL = {"kaveri": STORE, "selvi": SMALL, "loopvib": US}
R = [rule("delivery", amount=2000, gstBps=1800), rule("packing", amount=300, gstBps=1800), rule("buyer_fee", amount=500, gstBps=1800), rule("sale_fee", bps=200)]

def test_no_fee_when_the_order_goes_straight_to_the_store():
    q = S.quote([part(way="store", selfDelivery=True)], R, {}, 1); p = q["parts"][0]; assert q["buyerFee"] is None and p["saleFee"] is None and S.settle(p, cash_with="store")["toStore"] == 0
    named = [*R, rule("sale_fee", "d", bps=100, scope={"way": "store"}), rule("buyer_fee", "b", amount=100, scope={"way": ["store"]})]; q = S.quote([part(way="store")], named, {}, 1); assert q["parts"][0]["saleFee"]["rule"] == "d" and q["buyerFee"]["gross"] == 100
    both = S.quote([part(way="store"), part("selvi")], R, {}, 1); assert both["buyerFee"]["gross"] == 500 and [bool(p["saleFee"]) for p in both["parts"]] == [False, True]
    assert S.quote([part(way="outside")], R, {}, 1)["buyerFee"] is None and S.quote([part()], R, {}, 1)["parts"][0]["saleFee"]; no(422, S.quote, [part(way="x")], R, {}, 1); no(422, rule, "sale_fee", scope={"way": "x"})

def test_bills_by_seller():
    q = S.quote([part(), part("selvi", gst=False, selfDelivery=True)], R, {}, 1); a, b, c = P.bills(q, "LV-1", 5, ALL, BUYER, {"kaveri": "KF/26-27/0001"}, test=True)
    assert [x["title"] for x in (a, b, c)] == ["Tax invoice", "Bill", "Receipt with tax details"] and [r["id"] for r in a["rows"]] == ["c", "packing"] and [r["id"] for r in b["rows"]] == ["c", "packing", "delivery"] and [r["id"] for r in c["rows"]] == ["delivery:kaveri", "buyer_fee"]
    assert a["total"] + b["total"] + c["total"] == q["total"] and a["tax"] + c["tax"] == q["tax"] and not b["taxes"] and "no GST number" in " ".join(P.words(b)) and "TEST" in P.words(a)[-1]
    assert [t["bps"] for t in a["taxes"]] == [500, 1800] and all(t["cgst"] + t["sgst"] == t["tax"] and not t["igst"] for t in a["taxes"]) and P.bills(q, "x", 5, ALL, {**BUYER, "state": "29"})[0]["taxes"][0]["cgst"] == 0
    no(409, P.bills, q, "LV-1", 5, {**ALL, "kaveri": SMALL}, BUYER); no(409, P.bills, q, "LV-1", 5, {"kaveri": STORE}, BUYER)
    free = S.quote([part(items=[{"id": "m", "qty": 1, "price": 4000, "noReturn": True, "name": "Milk"}])], [], {}, 1); m, = P.bills(free, "LV-2", 5, ALL, BUYER, {"kaveri": "KF/2"}); assert m["title"] == "Bill of supply" and "damaged" in P.words(m)[-1] and "Milk" in P.words(m)[-1]

def test_credit_notes_add_up_to_the_bill():
    rnd = random.Random(4)
    for _ in range(300):
        items = [{"id": str(n), "qty": rnd.randint(1, 5), "price": rnd.randint(1, 9999), "gstBps": rnd.choice((0, 500, 1800))} for n in range(3)]; q = S.quote([part(items=items)], R, {}, 1, [{"id": "o", "on": True, "bps": rnd.randint(0, 3000)}]); p = q["parts"][0]
        mine, ours = P.bills(q, "LV-3", 5, ALL, BUYER, {"kaveri": "KF/3"}); assert mine["total"] + ours["total"] == q["total"]; done, notes = {}, []
        while any(done.get(i["id"], 0) < i["qty"] for i in items):
            i = rnd.choice([i for i in items if done.get(i["id"], 0) < i["qty"]]); b = S.refund(p, {i["id"]: 1}, done); done[i["id"]] = done.get(i["id"], 0) + 1; notes.append(P.credit_note(mine, b, 6, "CN/1", "Came broken", notes))
        e = {**S.refund(p, {}, done, extras=True), "store": "kaveri"}; notes.append(P.credit_note(mine, e, 6, "CN/2", "Came broken", notes)); o = P.credit_note(ours, e, 6, None, "Came broken"); assert [r["id"] for r in o["rows"]] == ["delivery:kaveri"] and o["title"] == "Money back receipt"
        assert sum(n["total"] for n in notes) == mine["total"]
        for t in mine["taxes"]:
            for k in ("taxable", "tax", "cgst", "sgst"): assert sum(x[k] for n in notes for x in n["taxes"] if x["bps"] == t["bps"]) == t[k], k
        assert all(sum(r[k] for r in P.gst_rows([mine, *notes])) == 0 for k in ("taxable", "cgst", "sgst", "igst"))
    assert notes[0]["title"] == "Credit note" and "KF/3" in P.words(notes[0])[1]; no(409, P.credit_note, mine, b, 7, "CN/9", "Again", notes); no(422, P.credit_note, mine, b, 7, "CN/9", " "); no(409, P.credit_note, notes[0], b, 7, "x", "Wrong")

def test_periods_are_indian_days():
    day = 86_400_000; a, b = P.period("day", "2026-12-16"); assert b - a == day and a == 1797359400000
    assert P.period("week", "2026-12-16")[0] == a - 2 * day and P.period("month", "2026-12-16")[1] == P.period("day", "2027-01-01")[0] and P.period("gstyear", "2026-03-31")[0] == P.period("day", "2025-04-01")[0]
    assert P.period("year", "2028-02-29")[1] == P.period("day", "2029-01-01")[0] and P.period("dates", "2026-12-16", "2026-12-17") == (a, a + 2 * day)
    for bad in (("dates", "2026-12-17", "2026-12-16"), ("dates", "2026-12-17"), ("hour", "2026-12-17"), ("day", "17/12/2026")): no(422, P.period, *bad)

def test_reports():
    rows = P.by_service([{"service": "Stores", "sold": 10_000, "fee": 200, "feeTax": 36, "back": 50}, {"service": "Stores", "sold": 5000, "fee": 100, "feeTax": 18, "cost": 30}, {"service": "Drivers", "fee": 500, "feeTax": 90}])
    t = P.table("services", rows); assert t["rows"] == [["Drivers", "", "5.00", "0.90", "0.00", "0.00", "5.00"], ["Stores", "150.00", "3.00", "0.54", "0.50", "0.30", "2.70"]] and t["total"] == ["Total", "150.00", "8.00", "1.44", "0.50", "0.30", "7.70"]
    c = P.table("cash_book", [{"at": 1797359400000, "what": "=HYPERLINK(1)", "out": 5}]); assert c["rows"] == [["16 Dec 2026, 00:00", "'=HYPERLINK(1)", "", "", "0.05"]] and c["total"][0] == "Total"
    for k, (_t, cols) in P.REPORTS.items(): e = P.table(k, []); assert len(e["header"]) == len(e["total"]) == len(set(e["header"])) and {x[2] for x in cols} <= {"text", "money", "count", "rate", "time"}
    assert P.rupees(-5) == "-0.05"; no(404, P.table, "x", [])
