"""The shop's money rules (owner, 16 Dec: the shop). Plain functions: no table, no address, no gateway. Whoever calls them keeps the result.

Money is in paise, whole numbers, rounded half up. An amount the admin hasn't set is None: that fee is not charged and `notSet` names it. No price is written here.
  Fee rules   pick() finds the one rule that counts for a person, store, brand, plan, kind, place or way of delivery; fee() works it out. The closest rule wins,
              also when it is OFF, so a fee can be off for one store only. Commission rules on creators' sales stay in ledger.py; GST sums stay in gst.py.
              A rule may have steps (by order value and distance) and may work only at some hours, on some days or while many orders wait.
  EXTRA       night, festival, weather, demand: each its own line, from the store in Quick and from the buyer elsewhere, or as the rule says; all together never above extra_most.
  quick_cost  what bringing a Quick order costs. The store pays what the buyer did not (owner, 16 Dec: Vibe Store).
  quote()     the whole price before paying, by store and together. agreed() refuses when anything changed since the buyer saw it.
  to_open()   what a store or driver pays to begin. The whole sum goes back when the answer is no.
  settle()    what a store gets for its part. refund() what goes back, with the GST for the credit note: parts always add up to the whole.
  Wallet      one list of lines, oldest first, only LoopVib's own plans and fees. put() is safe to repeat. A penalty needs a person's decision."""
import hashlib, json, re
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from .gst import split_inclusive

EXTRA = ("night", "festival", "weather", "demand"); LIMITS = ("leastOrder", "mostOrder", "mostMetres", "perHour")
BUYER, OPENING = ("buyer_fee", "packing", "delivery", "courier", "pickup", *EXTRA), ("first", "checking", "opening", "plan", "self_delivery")
KINDS = (*BUYER, *OPENING, "sale_fee", "late_renewal", "post_fee", "first_place", "banner", "lift_person", "lift_driver", "lift_open", "driver_pay", "quick_cost", "extra_most", "limits")      # driver_pay: the one amount here that goes to somebody, see shop_pay.driver_pay
MORE = ("convenience", "cancel_fee")      # 27 Dec, fee_more.py (switch feeMore): convenience is ours, by the way of paying; cancel_fee is asked by cancel_rules.py. A booking's fee is table_fee (shop_book_more.py)
KINDS = (*KINDS, *MORE)
LIFT = ("lift_person", "lift_driver", "lift_open")      # lift_money.py
WEIGHT = {"person": 512, "store": 256, "product": 192, "brand": 128, "plan": 64, "category": 32, "pin": 16, "city": 8, "zone": 4, "state": 2, "way": 1, "service": 1, "side": 0.5, "level": 96, "slot": 40, "size": 0.25, "media": 0.125, "unit": 0.0625, "area": 4, "account": 24, "payWay": 0.4}
SERVICES = ("standard", "quick", "courier", "collect", "bike", "auto", "car", "way", "parcel")      # the last five: Lift
WAYS = ("loopvib", "outside", "store")      # paid in LoopVib; on the store's own website or app; straight to the store
OURS = ("sale_fee", "buyer_fee", "convenience")      # no payment through us: none of these, unless a rule names that way
HOME = ("packing", "pickup")      # what the store itself does: its own sale, on its own bill, paid to it
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun"); IST = timezone(timedelta(minutes=330))
MOST = 10_000_000_00      # one crore rupees: a slip of the finger, not a price

def whole(v, name: str, least: int = 0, most: int = MOST) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not least <= v <= most: raise HTTPException(422, f"{name}: a whole number from {least} to {most}")
    return v

def half_up(a: int, b: int) -> int: return (2 * a + b) // (2 * b) if a >= 0 else -half_up(-a, b)

def share(total: int, parts: list[int]) -> list[int]:
    """total over parts by size, to the paisa: what is left over goes to the biggest remainders, the first one first."""
    s = sum(parts)
    if not s: return [0] * len(parts)
    out = [total * p // s for p in parts]; order = sorted(range(len(parts)), key=lambda i: (-(total * parts[i] % s), i))
    for i in order[:total - sum(out)]: out[i] += 1
    return out

def tax_in(gross: int, bps: int) -> int: return split_inclusive(gross, bps)[1]

# ---- fee rules ----
NUMBERS = {"amount": MOST, "bps": 10_000, "least": MOST, "most": MOST, "freeFrom": MOST, "perKm": MOST, "freeMetres": 1_000_000, "perKg": MOST, "freeGrams": 10_000_000, "gstBps": 4_000, "busyFrom": 100_000, "leastOrder": MOST, "mostOrder": MOST, "mostMetres": 1_000_000, "perHour": 100_000,
           "perMinute": MOST, "freeMinutes": 100_000, "perGuest": MOST, "freeGuests": 10_000, "perItem": MOST, "freeItems": 10_000, "rank": 1000}

def check_rule(r: dict) -> dict:
    """A rule as the admin saves it, or 422. A saved rule never changes: end it (until) and make another, so an old order keeps its own."""
    if r.get("kind") not in KINDS: raise HTTPException(422, "Unknown fee")
    for k, most in NUMBERS.items():
        if r.get(k) is not None: whole(r[k], k, 0, most)
    if bad := set(r.get("scope") or {}) - set(WEIGHT): raise HTTPException(422, f"Unknown place or group: {sorted(bad)[0]}")
    if (s := (r.get("scope") or {}).get("service")) and not set([s] if isinstance(s, str) else s) <= set(SERVICES): raise HTTPException(422, "Unknown way of delivery")
    if (s := (r.get("scope") or {}).get("way")) and not set([s] if isinstance(s, str) else s) <= set(WAYS): raise HTTPException(422, "Unknown way to order")
    if r.get("least") is not None and r.get("most") is not None and r["least"] > r["most"]: raise HTTPException(422, "The smallest fee is more than the biggest")
    if r.get("leastOrder") is not None and r.get("mostOrder") is not None and r["leastOrder"] > r["mostOrder"]: raise HTTPException(422, "The smallest order is more than the biggest")
    if r["kind"] == "limits" and not any(r.get(k) is not None for k in LIMITS) and r.get("on") is True: raise HTTPException(422, "Give at least one limit")
    if r["kind"] != "limits" and any(r.get(k) is not None for k in LIMITS): raise HTTPException(422, "Smallest and biggest order, distance and orders an hour belong to Order limits")
    if r["kind"] in LIFT and r.get("busyFrom") is not None: raise HTTPException(422, "Waiting orders are for the shop's fees")
    if r.get("notWith") is not None and not (isinstance(r["notWith"], list) and 0 < len(r["notWith"]) <= len(KINDS) and set(r["notWith"]) <= set(KINDS) - {r["kind"]}): raise HTTPException(422, "Not together with: choose other fees from the list")
    if r["kind"] != "banner" and r.get("name") is not None and not (isinstance(r["name"], str) and 2 <= len(r["name"].strip()) <= 40): raise HTTPException(422, "The name of a fee has 2 to 40 letters")
    if r.get("steps") is not None: check_steps(r["steps"])
    check_when(r)
    if r.get("payer") not in (None, "store", "buyer") or (r.get("payer") and r["kind"] not in EXTRA): raise HTTPException(422, "Who pays: the store or the buyer, for night, festival, weather and demand")
    if r["kind"] == "quick_cost" and (r.get("scope") or {}).get("service") not in (None, "quick", ["quick"]): raise HTTPException(422, "The store pays the delivery only in Quick")
    if r.get("until") and r["until"] <= r.get("from", 0): raise HTTPException(422, "It ends before it starts")
    return r

TIMED = ("hours", "days", "busyFrom")
def check_when(r: dict) -> None:
    """The hours and days of a fee, and of an offer."""
    if r.get("hours") is not None and not (isinstance(r["hours"], (list, tuple)) and len(r["hours"]) == 2 and all(isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 1440 for x in r["hours"]) and r["hours"][0] != r["hours"][1]): raise HTTPException(422, "Hours: like 22:00-06:00")
    if r.get("kind") != "banner" and r.get("days") is not None and not (isinstance(r["days"], list) and 0 < len(r["days"]) <= 60 and all(isinstance(d, str) and (d in DAYS or _date(d)) for d in r["days"])): raise HTTPException(422, "Days: mon, tue, ... or dates like 2027-01-14")

def _date(d: str) -> bool:
    try: return bool(re.fullmatch(r"\d{4}-\d\d-\d\d", d)) and bool(datetime.strptime(d, "%Y-%m-%d"))
    except ValueError: return False

def check_steps(ss) -> None:
    """Price steps: [{from: order value, upTo: metres or None for any distance, amount}]. The same step twice would leave it open which one counts."""
    if not isinstance(ss, list) or not 0 < len(ss) <= 60: raise HTTPException(422, "Give 1 to 60 steps")
    for x in ss:
        if not isinstance(x, dict) or set(x) - {"from", "upTo", "amount"}: raise HTTPException(422, "A step is: order value, distance, price")
        whole(x.get("from"), "Order value"); whole(x.get("amount"), "Price of the step")
        if x.get("upTo") is not None: whole(x["upTo"], "Distance", 1, 1_000_000)
    if len({(x["from"], x.get("upTo")) for x in ss}) != len(ss): raise HTTPException(422, "The same step is there twice")

def step(ss: list[dict], base: int, metres: int) -> dict | None:
    """The step that counts: of those that reach this far, the highest order value that is met, then the shortest distance. None: no step reaches it."""
    ok = [x for x in ss if x["from"] <= base and (x.get("upTo") is None or metres <= x["upTo"])]
    return min(ok, key=lambda x: (-x["from"], x["upTo"] if x.get("upTo") is not None else MOST), default=None)

def now_is(r: dict, where: dict, at: int) -> bool:
    """Hours (India, also over midnight), days, and how many orders wait for each free delivery person. Nothing given: always."""
    if r.get("kind") == "banner": return True      # "days" of a banner package is how many days it has
    t = datetime.fromtimestamp(at / 1000, IST) if r.get("hours") or r.get("days") else None
    if h := r.get("hours"):
        m = t.hour * 60 + t.minute
        if not (h[0] <= m < h[1] if h[0] < h[1] else m >= h[0] or m < h[1]): return False
    if (d := r.get("days")) and DAYS[t.weekday()] not in d and t.strftime("%Y-%m-%d") not in d: return False
    return r.get("busyFrom") is None or (where.get("busy") or 0) >= r["busyFrom"]

def fits(scope: dict | None, where: dict) -> bool:
    for k, want in (scope or {}).items():
        have = where.get(k); have = set(have) if isinstance(have, (list, tuple, set)) else {have}
        if not have & set(want if isinstance(want, (list, tuple, set)) else [want]): return False
    return True

def _live(x: dict, at: int) -> bool: return x.get("from", 0) <= at and (not x.get("until") or at < x["until"])

def pick(rules: list[dict], kind: str, where: dict, at: int) -> dict | None:
    """The rule that counts: the highest priority the admin typed (rank, nothing typed = 0), then the closest, then the newer. An OFF rule counts: it switches the fee off there."""
    ok = [r for r in rules if r["kind"] == kind and _live(r, at) and fits(r.get("scope"), where) and now_is(r, where, at)]
    if kind in OURS and "loopvib" not in (w if isinstance(w := where.get("way", "loopvib"), (list, tuple, set)) else (w,)): ok = [r for r in ok if (r.get("scope") or {}).get("way")]
    r = max(ok, key=lambda r: (r.get("rank") or 0, sum(WEIGHT[k] for k in r.get("scope") or {}) + sum(0.03 for k in TIMED if r.get(k) is not None), r.get("from", 0), str(r.get("id"))), default=None)
    return r if r and r.get("on") is True else None

def is_set(r: dict) -> bool: return any(r.get(k) is not None for k in ("amount", "bps", "perKm", "perKg", "steps", "perMinute", "perGuest", "perItem"))

def fee(r: dict | None, base: int = 0, metres: int = 0, grams: int = 0, minutes: int = 0, guests: int = 0, pieces: int = 0) -> int:
    """The fee as the admin wrote it, before GST is added where the rule says it comes on top."""
    if not r or not is_set(r) or (r.get("freeFrom") is not None and base >= r["freeFrom"]): return 0
    s = step(r["steps"], base, metres) if r.get("steps") else None
    if s and s["amount"] == 0: return 0      # a free step is free, whatever else the rule has
    n = (s["amount"] if s else r.get("amount") or 0) + half_up(base * (r.get("bps") or 0), 10_000)
    n += half_up(max(0, metres - (r.get("freeMetres") or 0)) * (r.get("perKm") or 0), 1000) + half_up(max(0, grams - (r.get("freeGrams") or 0)) * (r.get("perKg") or 0), 1000)
    n += sum(max(0, have - (r.get(free) or 0)) * (r.get(per) or 0) for have, free, per in ((minutes, "freeMinutes", "perMinute"), (guests, "freeGuests", "perGuest"), (pieces, "freeItems", "perItem")))
    if r.get("least") is not None: n = max(n, r["least"])
    return min(n, r["most"]) if r.get("most") is not None else n

def line(rules: list[dict], kind: str, where: dict, at: int, gst: bool = True, **on) -> dict | None:
    """One fee with its GST: {kind, gross, tax, bps, rule}. gross is always what is paid, GST inside. gst=False: the seller has no GST number, so it may not take any."""
    r = pick(rules, kind, where, at)
    if not r: return None
    if not is_set(r): return {"kind": kind, "gross": 0, "tax": 0, "bps": 0, "rule": r.get("id"), "notSet": True}
    if r.get("ownFree") and where.get("own"): return {"kind": kind, "gross": 0, "tax": 0, "bps": 0, "rule": r.get("id")}      # the store brings it itself: no delivery charge
    n, bps = fee(r, **on), (r.get("gstBps") or 0) if gst else 0; tax = half_up(n * bps, 10_000) if r.get("gstOnTop") else tax_in(n, bps)
    return {"kind": kind, "gross": n + tax if r.get("gstOnTop") else n, "tax": tax, "bps": bps, "rule": r.get("id"), **({"name": r["name"]} if r.get("name") else {}), **({"stays": True} if r.get("refundable") is False else {}), **({"taxBy": US} if r.get("taxBy") == US else {})}      # stays: the admin marked it as not coming back when the person cancels

US = "loopvib"      # taxBy on a line: LoopVib pays this GST to the government, not who sells (tax_rules.shop_rules). Kept with the order
def by_us(l: dict) -> bool: return l.get("taxBy") == US
def riders(rules: list[dict], bps: int | None) -> list[dict]:
    """The delivery of our delivery person at the rate for GST that LoopVib pays. None: the fee rules stay as they are."""
    return rules if bps is None else [{**r, "gstBps": bps, "taxBy": US} if r["kind"] in ("delivery", *EXTRA) else r for r in rules]
def piece_bps(step: dict, paid: int, qty: int) -> int:
    """The rate by the price of one piece: what the buyer pays for it after the discount, GST inside. At the limit the lower part still counts."""
    return step["bps"] if paid <= step["upTo"] * qty else step["aboveBps"]

def _times(rules: list[dict], w: dict, at: int, on: dict) -> tuple[list[dict], list[dict]]:
    """Night, festival, weather, demand: (what the buyer pays, what the store pays). Together never above extra_most, and each stays its own line."""
    got = [({**l, "payer": r.get("payer") or ("store" if w.get("service") == "quick" else "buyer")}) for k in EXTRA if (r := pick(rules, k, w, at)) and (l := line(rules, k, w, at, **on)) and l["gross"]]
    cap = pick(rules, "extra_most", w, at); most = fee(cap, **on) if cap and is_set(cap) else None
    if most is not None and sum(l["gross"] for l in got) > most:
        for l, n in zip(got, share(most, [l["gross"] for l in got])): l["tax"] = half_up(l["tax"] * n, l["gross"]); l["gross"] = n
    got = [l for l in got if l["gross"]]; cut = lambda who: [{k: v for k, v in l.items() if k != "payer"} for l in got if l["payer"] == who]  # noqa: E731
    return cut("buyer"), cut("store")

def limits(rules: list[dict], where: dict, at: int) -> dict:
    r = pick(rules, "limits", where, at); return {k: r[k] for k in LIMITS if r.get(k) is not None} if r else {}

def outside(lim: dict, goods: int, metres: int, collect: bool = False) -> dict | None:
    """Why this part is outside the admin's limits: {why, amount}. Collecting has no distance."""
    if lim.get("leastOrder") and goods < lim["leastOrder"]: return {"why": "least", "amount": lim["leastOrder"], "more": lim["leastOrder"] - goods}
    if lim.get("mostOrder") is not None and goods > lim["mostOrder"]: return {"why": "most", "amount": lim["mostOrder"]}
    if not collect and lim.get("mostMetres") is not None and metres > lim["mostMetres"]: return {"why": "far", "metres": lim["mostMetres"]}
    return None

def next_step(rules: list[dict], kind: str, where: dict, at: int, base: int, metres: int, grams: int = 0) -> dict | None:
    """How much more to buy for a cheaper or free delivery: {more, fee}. None: nothing better comes."""
    r = pick(rules, kind, where, at)
    if not r or not is_set(r) or (r.get("ownFree") and where.get("own")): return None
    now = fee(r, base, metres, grams); marks = sorted({x["from"] for x in r.get("steps") or [] if x["from"] > base} | ({r["freeFrom"]} if (r.get("freeFrom") or 0) > base else set()))
    return next(({"more": m - base, "fee": f} for m in marks if (f := fee(r, m, metres, grams)) < now), None)

# ---- offers ----
def free_pieces(o: dict, items) -> list[int]:
    """buy {n, get, products?} (switch shopOfferMore): for each line, the price of the free pieces. Of the same product and size; without a list, of every product."""
    b = o["buy"]; only = b.get("products"); return [i["qty"] // (b["n"] + b["get"]) * b["get"] * i["price"] if not only or i.get("pid") in only else 0 for i in items or ()]

def offer_off(o: dict, goods: int, where: dict, at: int, items=None) -> int:
    """What an offer takes off the goods. left: uses that remain (None: no limit). Free delivery is worked out in quote(). items: the lines, for "buy 2, get 1 free"; without them such an offer gives nothing."""
    if o.get("on") is not True or not _live(o, at) or not fits(o.get("scope"), where) or not now_is(o, where, at) or goods < (o.get("leastOrder") or 0) or (o.get("left") is not None and o["left"] <= 0): return 0
    n = (o.get("amount") or 0) + half_up(goods * (o.get("bps") or 0), 10_000) + max((off for least, off in o.get("tiers") or () if goods >= least), default=0) + (sum(free_pieces(o, items)) if o.get("buy") else 0)
    return min(n, goods, o["most"] if o.get("most") is not None else n)

def check_offer(r: dict, own: bool) -> dict:
    """What an offer gives, or 422. own: a store's own offer, so it is about its own products only."""
    if bad := set(r) - {"amount", "bps", "most", "leastOrder", "freeDelivery", "scope", "perPerson", "budget", "groups", "firstOnly", "for", "arrive", "arriveM", "hours", "days", "storeBps", "tag", "tiers", "buy"}: raise HTTPException(422, f"Unknown: {sorted(bad)[0][:40]}")
    for k, most in (("amount", MOST), ("bps", 10_000), ("most", MOST), ("leastOrder", MOST)):
        if r.get(k) is not None: whole(r[k], k, 1, most)
    if r.get("perPerson") is not None: whole(r["perPerson"], "Uses for one person", 1, 1000)
    if r.get("budget") is not None: whole(r["budget"], "Budget", 1, MOST * 100)
    if r.get("for") == "table" and (not own or r.get("freeDelivery") is True): raise HTTPException(422, "Only a store's own offer can be for its booking fee, and nothing is delivered")
    if r.get("for") not in (None, "shop", "lift", "table") or (own and r.get("for") == "lift") or (r.get("for") == "lift" and r.get("freeDelivery") is True): raise HTTPException(422, "An offer is for the shop, or for LoopVib's fee of a lift")
    if r.get("arrive") is not None or r.get("arriveM") is not None:      # next phase #24 walk-and-unlock (walk_unlock.py): a store's own offer only
        if not own or r.get("arrive") is not True: raise HTTPException(422, "Only a store's own offer can open on arrival")
        if r.get("arriveM") is not None: whole(r["arriveM"], "Metres from the store", 50, 500)
    if r.get("groups") is not None:
        from . import people_groups as G
        if not isinstance(r["groups"], list) or not 0 < len(r["groups"]) <= 20 or not all(isinstance(k, str) and G.narrow(k) for k in r["groups"]): raise HTTPException(422, "Choose the groups from the list, like plan:plus or list:friends")
    if (t := r.get("tiers")) is not None:
        if not (isinstance(t, list) and 2 <= len(t) <= 6 and all(isinstance(x, (list, tuple)) and len(x) == 2 for x in t)): raise HTTPException(422, "Give 2 to 6 steps, each with an order value and what is taken off")
        for least, off in t: whole(least, "From this order value", 1, MOST); whole(off, "Taken off", 1, least)
        if any(b[0] <= a[0] or b[1] <= a[1] for a, b in zip(t, t[1:])): raise HTTPException(422, "Each step starts higher and gives more than the one before")
    if (b := r.get("buy")) is not None:
        if not own or not isinstance(b, dict) or set(b) - {"n", "get", "products"}: raise HTTPException(422, "Only a store's own offer can give pieces free")
        whole(b.get("n"), "Pieces to buy", 1, 20); whole(b.get("get"), "Pieces free", 1, 20)
        if b.get("products") is not None and not (isinstance(b["products"], list) and 0 < len(b["products"]) <= 50 and all(isinstance(x, str) and 0 < len(x) <= 40 for x in b["products"])): raise HTTPException(422, "Choose 1 to 50 products")
    if (t or b) and ((r.get("for") or "shop") != "shop" or r.get("storeBps") is not None or sum(1 for k in ("amount", "bps", "tiers", "buy") if r.get(k)) > 1): raise HTTPException(422, "Steps, or pieces free, stand alone and are for products")
    if not (r.get("amount") or r.get("bps") or t or b or r.get("freeDelivery") is True): raise HTTPException(422, "Say what the offer gives")
    check_when(r)
    if r.get("tag") is not None and not (isinstance(r["tag"], str) and 2 <= len(r["tag"]) <= 40): raise HTTPException(422, "The partner or campaign has 2 to 40 letters")
    sc = r.get("scope") or {}; may = {"pin", "city", "state", "category", "service", "zone"} | (set() if own else {"store", "person", "brand", "plan"})
    if not isinstance(sc, dict) or set(sc) - may: raise HTTPException(422, "Unknown place or group")
    if any(not (isinstance(v, str) or (isinstance(v, list) and 0 < len(v) <= 500 and all(isinstance(x, str) for x in v))) for v in sc.values()): raise HTTPException(422, "Choose the places from the list")
    if r.get("storeBps") is not None:      # LoopVib's offer that a store pays a part of: only for named stores, and each of them has to say yes first (code_desk.shared)
        whole(r["storeBps"], "The store's part", 1, 10_000); st = sc.get("store")
        if own or (r.get("for") or "shop") != "shop" or r.get("freeDelivery") is True or not (isinstance(st, list) and 0 < len(st) <= 200): raise HTTPException(422, "A shared offer is LoopVib's, takes money off products, and names the stores that are asked")
    return {k: v for k, v in {**r, "freeDelivery": r.get("freeDelivery") is True, "firstOnly": True if r.get("firstOnly") is True else None, "scope": sc}.items() if v is not None}

def _offer(offers: list[dict], goods: int, delivery: int, where: dict, at: int, code: str | None, items=None) -> tuple[dict | None, int, int]:
    """One offer for each store's part: the one that saves most. An offer with a code counts only when the buyer typed it."""
    best: tuple = (None, 0, 0)
    for o in offers:
        if o.get("code") and o["code"] != code: continue
        usable = o.get("on") is True and _live(o, at) and fits(o.get("scope"), where) and now_is(o, where, at) and goods >= (o.get("leastOrder") or 0) and (o.get("left") is None or o["left"] > 0)
        free = delivery if usable and o.get("freeDelivery") else 0; n = offer_off(o, goods, where, at, items)
        if o.get("room") is not None and n + free > o["room"]: continue      # more than its budget still has: never a part of it without saying so
        if n + free > best[1] + best[2]: best = (o, n, free)
    return best

def _pair(offers: list[dict], goods: int, where: dict, at: int, code: str | None) -> tuple[dict, int, dict, int] | None:
    """Two offers on one part (switch shopTwoOffers): one of the store and one of LoopVib, both marked as joinable, money off only. LoopVib's is counted on what is left after the store's."""
    js = [o for o in offers if o.get("joins") and not o.get("freeDelivery")]; mine = [o for o in js if (o.get("by") or "store") != "loopvib"]; ours = [o for o in js if o.get("by") == "loopvib"]; best = None
    for s in mine:
        _, n, _ = _offer([s], goods, 0, where, at, code)
        if not n: continue
        l, m, _ = _offer(ours, goods - n, 0, where, at, code)
        if m and (best is None or n + m > best[1] + best[3]): best = (s, n, l, m)
    return best

def _kept(o: dict) -> dict: return {"id": o["id"], "by": o.get("by") or "store", **({"storeBps": o["storeBps"]} if o.get("storeBps") else {})}
def used_offers(q: dict | None) -> list[dict]:
    """The offers of one part of an order: none, one, or the store's and LoopVib's together."""
    return [x for x in ((q or {}).get("offer"), (q or {}).get("offer2")) if x]

def of_store(part: dict, left: int) -> int:
    """How much of `left` paise of this part's discount the store itself gives: all of its own offer, the agreed part of a shared one, nothing of LoopVib's. Money back lowers two offers alike."""
    given = lambda o, n: n if o["by"] != "loopvib" else half_up(n * (o.get("storeBps") or 0), 10_000)      # noqa: E731
    xs = used_offers(part)
    if len(xs) < 2: return given(xs[0], left) if xs else left
    return half_up(left * sum(given(o, o["off"]) for o in xs), part["off"]) if part["off"] else 0

def who_gives(o: dict, store: str, rupees) -> str:
    """Who pays one of two offers, in words for the cart and the bill."""
    if o["by"] != "loopvib": return f"given by {store}"
    n = half_up(o["off"] * (o.get("storeBps") or 0), 10_000); return "given by LoopVib" if not n else f"{rupees(o['off'] - n)} given by LoopVib, {rupees(n)} by {store}"

# ---- the whole price ----
def quote(parts: list[dict], rules: list[dict], where: dict, at: int, offers: list[dict] = (), code: str | None = None) -> dict:
    """The whole price before paying (_quote). Fees the admin marked "not together" (notWith): the one with the higher priority is taken, of two equal ones the first in KINDS; the other is not charged and `notTaken` says why."""
    rules = list(rules); q = _quote(parts, rules, where, at, offers, code); known = {r.get("id"): r for r in rules if r.get("notWith")}; gone: dict[str, str] = {}
    while known:
        by = {r.get("id"): r for r in rules}; have = {l["kind"]: by.get(l.get("rule")) or {} for l in charged(q)}; order = sorted(have, key=lambda k: (-(have[k].get("rank") or 0), KINDS.index(k))); kept: list[str] = []; new = {}
        for k in order:
            if w := next((x for x in kept if k in (have[x].get("notWith") or ()) or x in (have[k].get("notWith") or ())), None): new[k] = w
            else: kept.append(k)
        if not new: break
        gone |= new; rules = [r for r in rules if r["kind"] not in new]; q = _quote(parts, rules, where, at, offers, code)
    return {**q, "notTaken": [{"kind": k, "because": w} for k, w in gone.items()]} if gone else q

def charged(q: dict) -> list[dict]:
    """Every fee line of a quote that costs something: of the parts, of the order, and what a store pays."""
    b = q["buyerFee"]; return [l for l in [*(l for p in q["parts"] for l in (*p["extra"], *(p.get("storePays") or ()))), *((b.get("lines") or [b]) if b else [])] if l["gross"]]

def _quote(parts: list[dict], rules: list[dict], where: dict, at: int, offers: list[dict] = (), code: str | None = None) -> dict:
    """parts: [{store, plan?, brand?, category?, service, way?, gst?, selfDelivery?, metres, grams, foodBps?, rideBps?, items: [{id, name, qty, price, mrp?, gstBps, step?, hsn?, noReturn?}]}]. Prices are for one piece with GST inside.
    foodBps, rideBps: LoopVib pays the GST of the food (and its packing) or of our delivery, at this rate. step {upTo, bps, aboveBps}: the rate goes by the price of one piece.
    gst False: a store without a GST number, so no GST on what it sells. selfDelivery: the store brings it, so delivery is its own sale.
    The buyer's fee is asked once for the whole order. Every line the buyer pays is here; nothing may be added later."""
    if not parts: raise HTTPException(400, "The cart is empty")
    if len({p["store"] for p in parts}) != len(parts): raise HTTPException(422, "One part for each store")
    out, missing = [], set()
    for p in parts:
        w = {**where, **{k: p[k] for k in ("store", "brand", "plan", "category", "service") if p.get(k) is not None}, "way": p.get("way") or "loopvib", "own": bool(p.get("selfDelivery")), "busy": p.get("busy") or 0}; gst, own = p.get("gst", True) is not False, bool(p.get("selfDelivery"))
        food = whole(p["foodBps"], "GST", 0, 4_000) if p.get("foodBps") is not None and w["way"] == "loopvib" else None; fees = riders(rules, p.get("rideBps")) if w["way"] == "loopvib" and not own else rules
        if w["way"] not in WAYS: raise HTTPException(422, "Choose how to order")
        if p.get("service") not in SERVICES: raise HTTPException(422, "Choose how it comes")
        if not p["items"]: raise HTTPException(400, "The cart is empty")
        items = []
        for i in p["items"]:
            q, price = whole(i["qty"], "How many", 1, 10_000), whole(i["price"], "Price"); mrp = whole(i["mrp"], "MRP") if i.get("mrp") is not None else price
            if price > mrp: raise HTTPException(422, "The price is above the printed price (MRP)")
            items.append({"id": i["id"], "name": i.get("name", ""), "qty": q, "price": price, "full": mrp * q, "gross": price * q, "bps": food if food is not None else whole(i.get("gstBps") or 0, "GST", 0, 4_000) if gst else 0, "hsn": i.get("hsn") or "", "noReturn": bool(i.get("noReturn")), **({"taxBy": US} if food is not None else {})})
        goods = sum(i["gross"] for i in items); whole(goods, "Products"); on = {"base": goods, "metres": whole(p.get("metres") or 0, "Distance"), "grams": whole(p.get("grams") or 0, "Weight"), "pieces": sum(i["qty"] for i in items)}
        carry = None if p["service"] == "collect" else "courier" if p["service"] == "courier" else "delivery"
        extra = {k: l for k in ("packing", carry, "pickup" if p["service"] == "collect" and p.get("pickup") else None) if k and (l := line(fees, k, w, at, gst or not (k in HOME or own), **on))}; missing |= {k for k, l in extra.items() if l.get("notSet")}
        if food is not None: extra |= {k: {**l, "bps": food, "tax": tax_in(l["gross"], food), "taxBy": US} for k, l in extra.items() if k in HOME and not l.get("notSet")}      # the packing goes with the food
        if (st := p.get("street")) and carry == "delivery" and p["service"] == "standard" and carry in extra and whole(st["fee"], "Delivery") < extra[carry]["gross"]:      # homes of one street share one fee (shop_street.py)
            extra[carry] = {**extra[carry], "gross": st["fee"], "tax": tax_in(st["fee"], extra[carry]["bps"])}
        else: st = None
        carried = extra[carry]["gross"] if carry in extra else 0; ours_pays: list[dict] = []
        if carry == "delivery" and not own:
            more, ours_pays = _times(fees, w, at, on); extra |= {l["kind"]: l for l in more}
            if w["service"] == "quick" and (c := line(rules, "quick_cost", w, at, **on)):
                if c.get("notSet"): missing.add("quick_cost")
                elif (n := c["gross"] - carried) > 0: ours_pays = [{**c, "gross": n, "tax": half_up(c["tax"] * n, c["gross"])}, *ours_pays]
        o, off, free = _offer(list(offers), goods, carried, w, at, code, p["items"])
        two = _pair(list(offers), goods, w, at, code)
        if two and two[1] + two[3] > off + free: o, off, free = two[0], two[1] + two[3], 0
        else: two = None
        gave = {"off": off, "offer": _kept(o) if o else None}
        if two: gave = {"off": off, "offer": {**_kept(two[0]), "off": two[1], "name": two[0].get("name") or "Offer"}, "offer2": {**_kept(two[2]), "off": two[3], "name": two[2].get("name") or "Offer"}}
        for i, cut, src in zip(items, share(off, free_pieces(o, p["items"]) if o and not two and o.get("buy") and off else [i["gross"] for i in items]), p["items"]):      # free pieces come off their own line
            i["off"] = cut; i["pay"] = i["gross"] - cut
            if gst and food is None and src.get("step"): i["bps"] = piece_bps(src["step"], i["pay"], i["qty"])
            i["tax"] = tax_in(i["pay"], i["bps"])
        if free: extra[carry] = {**extra[carry], "full": carried, "gross": 0, "tax": 0}
        sale = None if p.get("ours") else line(rules, "sale_fee", w, at, base=goods - of_store(gave, off))
        out.append({"store": p["store"], "service": p["service"], "way": w["way"], "gst": gst, "selfDelivery": own, "items": items, "goods": goods, "freeDelivery": free, **gave,
                    "extra": list(extra.values()), "saleFee": sale, **({"storePays": ours_pays} if ours_pays else {}), **({"street": {"run": st["run"], "homes": st["homes"]}} if st else {}), "total": goods - off + sum(l["gross"] for l in extra.values())})
    ways = [p["way"] for p in out]; paid = [p for p in out if p["way"] == "loopvib"] or out; buyer = line(rules, "buyer_fee", {**where, "way": ways}, at, base=sum(p["goods"] for p in paid))
    if buyer and buyer.get("notSet"): missing.add("buyer_fee")
    if (easy := line(rules, "convenience", {**where, "way": ways}, at, base=sum(p["total"] for p in paid), pieces=sum(i["qty"] for p in paid for i in p["items"]))) and easy["gross"]:      # both are LoopVib's: one sum in the books, two lines for the buyer
        two = [l for l in (buyer, easy) if l and l["gross"]]; buyer = {"kind": "buyer_fee", "gross": sum(l["gross"] for l in two), "tax": sum(l["tax"] for l in two), "bps": two[0]["bps"] if len({l["bps"] for l in two}) == 1 else 0, "rule": two[0]["rule"], "lines": two}
    elif easy and easy.get("notSet"): missing.add("convenience")
    q = {"at": at, "parts": out, "buyerFee": buyer, "full": sum(i["full"] for p in out for i in p["items"]), "goods": sum(p["goods"] for p in out), "off": sum(p["off"] for p in out),
         "extra": sum(l["gross"] for p in out for l in p["extra"]), "total": sum(p["total"] for p in out) + (buyer["gross"] if buyer else 0),
         "tax": sum(i["tax"] for p in out for i in p["items"]) + sum(l["tax"] for p in out for l in p["extra"]) + (buyer["tax"] if buyer else 0), "notSet": sorted(missing)}
    return {**q, "seen": seen(q)}

def seen(q: dict) -> str:
    """A short mark of what the buyer saw: products, sums and no-return marks. The time and the store's own fee are not part of it."""
    keep = {"parts": [{k: p[k] for k in ("store", "service", "way", "items", "off", "total", "extra")} for p in q["parts"]], "buyerFee": q["buyerFee"], "total": q["total"]}
    return hashlib.sha256(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:24]

def agreed(q: dict, mark: str, know_no_return: bool) -> None:
    """Right before the order is made, on a fresh quote: the same price, and the buyer knows what can't be returned."""
    if mark != q["seen"]: raise HTTPException(409, "The price changed. Look at it again before you pay")
    if not know_no_return and any(i["noReturn"] for p in q["parts"] for i in p["items"]): raise HTTPException(400, "Confirm that you know which products have no return")

def by_state(tax: int, seller: str, buyer: str) -> dict:
    """The GST of a line for the bill: the same state, half and half; another state, in one."""
    return {"cgst": tax // 2, "sgst": tax - tax // 2, "igst": 0} if seller == buyer else {"cgst": 0, "sgst": 0, "igst": tax}

# ---- opening a store or driving ----
def to_open(rules: list[dict], where: dict, at: int, want: tuple[str, ...] = ("first", "checking", "opening", "plan")) -> dict:
    """The whole sum before paying. Paying is not the yes: staff decide, and after a no all of it goes back."""
    if set(want) - set(OPENING): raise HTTPException(422, "Unknown fee")
    ls = [l for k in want if (l := line(rules, k, where, at))]
    return {"lines": ls, "total": sum(l["gross"] for l in ls), "tax": sum(l["tax"] for l in ls), "notSet": [l["kind"] for l in ls if l.get("notSet")], "backIfNo": sum(l["gross"] for l in ls)}

# ---- money back, and money to the store ----
def refund(part: dict, back: dict[str, int], done: dict[str, int] | None = None, extras: bool = False, earlier: list[dict] = ()) -> dict:
    """Money back for `back` {item id: pieces}, after `done` went back before. Counted from the start each time, so many small ones add up to exactly the whole.
    extras: packing and delivery too. The caller gives them back once, when the part never came or it was the store's or our fault. earlier: the money back before; a line that was weighed lighter is shared from what is left of it."""
    done = done or {}; lines, known = [], {i["id"]: i for i in part["items"]}
    if not back and not extras: raise HTTPException(400, "Choose what comes back")
    for k, n in back.items():
        if not (i := known.get(k)): raise HTTPException(404, "That product is not in this order")
        had = done.get(k, 0); whole(n, "How many", 1, 10_000)
        if had + n > i["qty"]: raise HTTPException(409, "More than was bought")
        cut = lambda v: v * (had + n) // i["qty"] - v * had // i["qty"]  # noqa: E731
        if any(l.get("grams") for l in _lines(earlier, k)): i = _left(i, earlier); cut = lambda v: v * n // (i["qty"] - had)  # noqa: E731
        lines.append({"id": k, "qty": n, "gross": cut(i["pay"]), "tax": cut(i["tax"]), "bps": i["bps"], "off": cut(i["off"])})
    ex = [{"kind": l["kind"], "gross": l["gross"], "tax": l["tax"], "bps": l["bps"]} for l in part["extra"] if l["gross"]] if extras else []
    return {"lines": lines, "extra": ex, "gross": sum(x["gross"] for x in lines + ex), "tax": sum(x["tax"] for x in lines + ex)}

def _lines(backs: list[dict], k: str) -> list[dict]: return [l for r in backs for l in r["lines"] if l["id"] == k]
def _left(i: dict, backs: list[dict]) -> dict:
    """One product line with its money as it is after `backs`. Its pieces stay as they were ordered."""
    gone = {f: sum(l[f] for l in _lines(backs, i["id"])) for f in ("gross", "tax", "off")}; return {**i, "pay": i["pay"] - gone["gross"], "tax": i["tax"] - gone["tax"], "off": i["off"] - gone["off"]}

def lighter(part: dict, key: str, grams: int, ordered: int, earlier: list[dict] = ()) -> dict:
    """refund()'s answer for a loose product that weighed `grams` and not `ordered`: the same share of its price, its GST and its discount goes back."""
    i = next((x for x in part["items"] if x["id"] == key), None)
    if not i: raise HTTPException(404, "That product is not in this order")
    whole(grams, "Grams", 0); whole(ordered, "Grams", 1); i = _left(i, earlier); less = lambda v: max(0, v - half_up(v * grams, ordered))      # noqa: E731
    l = {"id": key, "qty": 0, "grams": max(0, ordered - grams), "gross": less(i["pay"]), "tax": less(i["tax"]), "bps": i["bps"], "off": less(i["off"])}; return {"lines": [l], "extra": [], "gross": l["gross"], "tax": l["tax"]}

def after(part: dict, backs: list[dict]) -> dict:
    """The part as it is sold after `backs`, for a bill that is written later than the money back."""
    if not any(r["lines"] for r in backs): return part
    items = [{**(x := _left(i, backs)), "qty": i["qty"] - sum(l["qty"] for l in _lines(backs, i["id"])), "full": i["full"] - (i["pay"] - x["pay"]) - (i["off"] - x["off"])} for i in part["items"]]
    off = sum(i["off"] for i in items); out = {**part, "items": [i for i in items if i["qty"] > 0]}
    if part.get("offer2") and part["off"]: a = half_up(part["offer"]["off"] * off, part["off"]); out |= {"offer": {**part["offer"], "off": a}, "offer2": {**part["offer2"], "off": off - a}}
    return out

def settle(part: dict, *, self_delivery: bool | None = None, cash_with: str = "gateway", refunds: list[dict] = (), tcs_bps: int | None = None, tds_bps: int | None = None) -> dict:
    """What one store gets for its part. cash_with: gateway, driver or store (it took the cash itself, then it may owe us: toStore is below zero).
    The sale fee is on what the store really sold, so money back lowers it. tcs and tds: rates from the accountant, None until they are given."""
    if cash_with not in ("gateway", "driver", "store"): raise HTTPException(422, "Who has the money?")
    if self_delivery is None: self_delivery = part["selfDelivery"]
    ours = bool(part["offer"] and part["offer"]["by"] == "loopvib"); lines = [l for r in refunds for l in r["lines"]]; gone = [x for r in refunds for x in r["extra"]]
    goods = sum(i["pay"] for i in part["items"]) - sum(l["gross"] for l in lines); left_off = part["off"] - sum(l["off"] for l in lines); gift = left_off - of_store(part, left_off); sold = goods + gift
    tax = sum(i["tax"] for i in part["items"]) - sum(l["tax"] for l in lines)
    ex = {l["kind"]: l["gross"] - sum(g["gross"] for g in gone if g["kind"] == l["kind"]) for l in part["extra"]}; packing = ex.pop("packing", 0) + ex.pop("pickup", 0); carry = sum(ex.values())
    f, base = part["saleFee"], part["goods"] - of_store(part, part["off"]); fee_, fee_tax = (half_up(f["gross"] * sold, base), half_up(f["tax"] * sold, base)) if f and base else (0, 0)
    pays = sum(l["gross"] for l in part.get("storePays") or [])      # the delivery of a Quick order that the buyer did not pay
    free = part["freeDelivery"]      # the store's own free delivery is its cost when we carry; ours is paid to a store that carries itself
    carried = carry + (free if ours else 0) if self_delivery else (0 if ours else -free)
    mine = {i["id"] for i in part["items"] if by_us(i)}; paid = sum(i["pay"] for i in part["items"] if i["id"] in mine) - sum(l["gross"] for l in lines if l["id"] in mine); owed = sum(i["tax"] for i in part["items"] if i["id"] in mine) - sum(l["tax"] for l in lines if l["id"] in mine)
    net = paid - owed; box = {l["kind"] for l in part["extra"] if by_us(l) and l["kind"] in HOME}; owed += sum(l["tax"] for l in part["extra"] if l["kind"] in box) - sum(x["tax"] for x in gone if x["kind"] in box)      # GST LoopVib pays for this store: not in its money, and no TCS on what it was sold for
    tcs, tds = half_up((goods - tax - net) * (tcs_bps or 0), 10_000), half_up((goods - tax) * (tds_bps or 0), 10_000); took = goods + packing + carry if cash_with == "store" else 0
    return {"sold": sold, "goods": goods, "gift": gift, "packing": packing, "delivery": carried, "fee": fee_, "feeTax": fee_tax, "tcs": tcs, "tds": tds, "tookCash": took,
            "toStore": sold + packing + carried - fee_ - tcs - tds - took - pays - owed, "forCarrying": 0 if self_delivery else carry + free + pays, "storePays": pays, **({"gstByUs": owed} if mine or box else {})}

# ---- wallets of stores and drivers ----
IN, OUT = ("add", "give_back"), ("plan", "fee", "self_delivery", "penalty", "late_renewal", "paper_fee", "leave", "returned")      # returned: a top-up that went back through the payment company
OWED = ("fee", "penalty", "returned")      # may take it below zero: it is owed, and the person can't go online until it is paid
WARNINGS, ANSWER_MS = 2, 7 * 86_400_000

def left(lines: list[dict]) -> int: return sum(x["amount"] for x in lines)

def put(lines: list[dict], kind: str, amount: int, key: str, at: int, *, why: str = "", by: str = "system", ref: str | None = None) -> tuple[dict, bool]:
    """(line, new). The same key again gives the first line and changes nothing; the same key with another sum is refused. Takes nothing but LoopVib's own plans and fees:
    there is no way to send it to anybody. Add the line to the list in the same transaction, under the owner's lock."""
    if kind not in IN + OUT: raise HTTPException(422, "The wallet is only for LoopVib's plans and fees")
    whole(amount, "Amount", 1); n = amount if kind in IN else -amount
    if not key or len(key) > 80: raise HTTPException(422, "A key is needed")
    if old := next((x for x in lines if x["key"] == key), None):
        if (old["kind"], old["amount"], old.get("ref")) != (kind, n, ref): raise HTTPException(409, "This was already used for something else")
        return old, False
    if lines and lines[-1]["kind"] == "leave": raise HTTPException(409, "This wallet is closed")
    if kind == "give_back":      # a wrong fee or an appeal that was right: never more than that line took
        src = next((x for x in lines if x["key"] == ref and x["kind"] in OUT), None); gone = sum(x["amount"] for x in lines if x["kind"] == "give_back" and x.get("ref") == ref)
        if not src: raise HTTPException(404, "That line is not in this wallet")
        if gone + amount > -src["amount"]: raise HTTPException(409, "More than was taken")
    had = left(lines)
    if n < 0 and kind not in OWED and had + n < 0: raise HTTPException(409, "Not enough in the wallet")
    if kind == "penalty" and not (by != "system" and ref): raise HTTPException(403, "A penalty needs a person's decision")
    return {"kind": kind, "amount": n, "key": key, "at": at, "why": why[:300], "by": by, "ref": ref, "before": had, "after": had + n}, True

def may_penalise(case: dict, at: int) -> str | None:
    """Why a penalty can't be taken yet, or None. case: {warnings: [time], proof: [file], toldAt, answer?, decidedBy, decidedAt, amount, most}. `most` is the admin's amount for this mistake."""
    if len(case.get("warnings") or []) < WARNINGS: return "Two warnings come first"
    if not case.get("proof"): return "Proof is needed"
    if not case.get("toldAt") or (not case.get("answer") and at < case["toldAt"] + ANSWER_MS): return "The person has 7 days to answer"
    if not case.get("decidedBy") or case["decidedBy"] == "system" or (case.get("decidedAt") or 0) < case["toldAt"]: return "A person has to decide"
    if case.get("most") is None: return "The amount for this mistake is not set"
    return None if 0 < case.get("amount", 0) <= case["most"] else "More than the amount set for this mistake"

def penalise(lines: list[dict], case: dict, at: int) -> tuple[dict, bool]:
    if why := may_penalise(case, at): raise HTTPException(409, why)
    return put(lines, "penalty", case["amount"], f"penalty:{case['id']}", at, why=case.get("why", ""), by=case["decidedBy"], ref=case["id"])

def may_open(lines: list[dict], needed: bool, smallest: int | None) -> dict:
    """May this store or driver go online? needed OFF: always, the wallet is not asked. An unset smallest amount counts as 0: nothing may be owed."""
    have, want = left(lines), smallest or 0
    return {"ok": not needed or have >= want, "have": have, "smallest": want, "add": max(0, want - have) if needed else 0}

def leave(lines: list[dict], at: int, open_jobs: int, by: str) -> tuple[dict | None, bool]:
    """Closing: all that is left goes back. Nothing left: no line. Something owed: it is said, and nothing is taken from anywhere else."""
    if lines and lines[-1]["kind"] == "leave": return lines[-1], False
    if open_jobs: raise HTTPException(409, "Finish the open jobs first")
    if (n := left(lines)) < 0: raise HTTPException(409, f"₹{-n // 100}.{-n % 100:02d} is still owed")
    return put(lines, "leave", n, "leave", at, why="Closed: the rest goes back", by=by) if n else (None, False)

# ---- a store's cash book ----
CASH = {"cash_in": 1, "cash_out": -1, "we_owe": 0, "owes_us": 0, "we_paid": -1, "paid_us": 1}

def cash_day(lines: list[dict], start: int, end: int) -> dict:
    """lines: [{kind, amount, at, who?, what?}], start <= at < end is the day. Debts count from the first line on."""
    owe: dict[str, int] = {}; due: dict[str, int] = {}; before = came = went = 0
    for x in sorted(lines, key=lambda x: x["at"]):
        if x["at"] >= end: break
        n, k = whole(x["amount"], "Amount", 1), x["kind"]; sign = CASH.get(k)
        if sign is None: raise HTTPException(422, "Unknown line")
        if k != "cash_in" and k != "cash_out" and not x.get("who"): raise HTTPException(422, "Say who")
        if k in ("we_owe", "we_paid"): owe[x["who"]] = owe.get(x["who"], 0) + (n if k == "we_owe" else -n)
        if k in ("owes_us", "paid_us"): due[x["who"]] = due.get(x["who"], 0) + (n if k == "owes_us" else -n)
        if x["at"] < start: before += sign * n
        elif sign > 0: came += n
        elif sign < 0: went += n
    return {"before": before, "in": came, "out": went, "box": before + came - went, "weOwe": {k: v for k, v in owe.items() if v}, "owedToUs": {k: v for k, v in due.items() if v}}
