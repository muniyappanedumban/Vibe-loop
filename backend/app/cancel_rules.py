"""Rules for cancelling and money back, one page for every kind of order (owner's list, 27 Dec, section 41; switch cancelRules, OFF).

A rule is for one kind (KINDS) and one place: a district, a state or all India; the closest counts. It says
  freeMin        minutes after ordering (a lift: after it is booked) in which cancelling is free
  freeBeforeMin  for something with a time: free until so many minutes before it
  backBps        how much comes back after that, in hundredths of a percent. Must be typed: without it there is no rule
  missBps        lifts: how much of LoopVib's fee comes back when the person wasn't at the pick up. Empty: nothing, as before
  to             who gets what stays: the store or LoopVib
  text           the admin's own words, shown with the numbers
A late fee is an amount and stands with the other amounts: Shop, Fees, "Cancellation fee" (fee_more.py).

The person reads the rule before the yes; it is a part of the price mark, so a changed rule asks again. The order keeps the rule it was made with, also when the switch goes OFF.
Always free: before the store said yes, and every end that isn't the person's own. A cash order has nothing to keep: nothing was paid. What stays is never more than what was paid."""
import hashlib, json
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import makerchecker as MC, models as M, models_shop as S, shop_admin as SA, shop_money as MO
from .config_resolver import BASE
from .feature_registry import META
from .kvutil import insert_once, kv_lock
from .security import audit

KEY, NS, LIFT_NS = "cancelRules", "cancelrules", "cancelkept"; MIN = 60_000
SA.PARTS.setdefault(KEY, ("Rules for cancelling", "Free time, percent back and a late fee for each kind of order. The person reads it before the yes, and the order keeps it.", "Extras"))
BASE["features"].setdefault(KEY, False); META.setdefault(KEY, ("core", "vibeloop15", "high", []))      # also for lifts, which work without the shop
KINDS = {"shop": "Products", "food": "Food", "pickup": "Collecting at the store", "scheduled": "Ordered for later", "bike": "Lift: bike", "auto": "Lift: auto", "car": "Lift: car", "way": "Lift: on the way", "parcel": "Lift: parcel"}
LIFTS = ("bike", "auto", "car", "way", "parcel"); FIELDS = ("freeMin", "freeBeforeMin", "backBps", "missBps", "to", "text")

def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "cancelRules") is True

def _may(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "cancelRules") is True

def _near(db: Session, kinds: tuple, state: str | None, district: str | None) -> dict | None:
    keys = [f"{k}:{p}" for k in kinds for p in (district, state, "IN") if p]; have = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(keys)))}
    k = next((k for k in keys if (have.get(k) or {}).get("backBps") is not None), None); return {**{f: have[k].get(f) for f in FIELDS}, "kind": k.split(":")[0]} if k else None

def rule_of(db: Session, u: M.User | None, kinds: tuple, state: str | None, district: str | None, where: dict | None = None, base: int = 0) -> dict | None:
    """The rule for a new order, with the late fee of today. None: as before."""
    r = _near(db, kinds, state, district) if _may(db, u) else None
    if not r: return None
    from .shop_base import fee_rules
    l = MO.line(fee_rules(db), "cancel_fee", {**(where or {}), "state": state, "city": district}, M.now_ms(), base=base)
    return {k: v for k, v in {**r, "fee": l["gross"] if l and l["gross"] else None}.items() if v not in (None, "")}

def for_part(db: Session, u: M.User, s: S.ShopStore, way: str | None, where: dict, base: int, later: bool) -> dict | None:
    """The place is the store's: there the work was done."""
    kinds = (("scheduled",) if later else ()) + (("pickup",) if way == "collect" else ()) + (("food",) if s.kind == "food" else ()) + ("shop",)
    return rule_of(db, u, kinds, s.state_code, s.district, {**where, "store": s.id, "category": s.kind, "service": way}, base)

def in_cart(db: Session, u: M.User, js: dict, q: dict, parts: dict, where: dict) -> None:
    """What the cart says of each store's part, now and for later, and a price mark that changes with it."""
    if not _may(db, u): return
    by = {p["store"]: p for p in q["parts"]}; got = {}
    for sid, pt in parts.items():
        two = [for_part(db, u, pt["store"], pt["way"], where, by[sid]["total"], later) for later in (False, True)]
        if any(two): pt["json"]["cancel"], pt["json"]["cancelLater"] = two; got[sid] = two
    if got: q["seen"] = js["mark"] = hashlib.sha256((q["seen"] + json.dumps(got, sort_keys=True)).encode()).hexdigest()[:24]

def free_until(r: dict, made: int, starts: int | None) -> int | None:
    """Cancelling is free until then. None: no free time was typed."""
    ends = [x for x in (made + r["freeMin"] * MIN if r.get("freeMin") is not None else None, starts - r["freeBeforeMin"] * MIN if starts and r.get("freeBeforeMin") is not None else None) if x is not None]
    return max(ends) if ends else None

def stays(r: dict | None, paid: int, made: int, starts: int | None, at: int, marked: int = 0) -> int:
    """What doesn't come back when the person cancels now. marked: fees the admin marked as staying."""
    if r is None: return min(paid, marked)
    if (f := free_until(r, made, starts)) is not None and at <= f: return min(paid, marked)
    return min(paid, max(marked, paid - paid * r["backBps"] // 10_000) + (r.get("fee") or 0))


# ---------------------------------------------------------------- an order of the shop
def part_may(p: S.ShopOrderPart) -> bool:
    """The rule of this order lets the person cancel after the store's yes, until it is packed."""
    return p.state == "accepted" and bool((p.quote or {}).get("cancel"))

def _marked(o: S.ShopOrder, p: S.ShopOrderPart, last: bool) -> int:
    return sum(l["gross"] for l in (p.quote or {}).get("extra", []) if l.get("stays")) + (sum(c["amount"] for c in o.costs or [] if c["key"] == "fee" and c.get("stays")) if last else 0)

def part_stays(o: S.ShopOrder, p: S.ShopOrderPart, paid: int, last: bool, at: int) -> int:
    return stays((p.quote or {}).get("cancel"), paid, o.at, o.later_at, at, _marked(o, p, last))

def preview(db: Session, o: S.ShopOrder, p: S.ShopOrderPart) -> dict | None:
    """Before the person presses Cancel: {back, stays, freeUntil, paid}. The same sums as the money back itself."""
    r = (p.quote or {}).get("cancel")
    if not r and not _marked(o, p, True) or o.way != "loopvib": return None
    from .shop_pay import left_of
    paid, last = left_of(db, o, p); online = o.pay_state in ("paid", "back_part"); n = part_stays(o, p, paid, last, M.now_ms()) if online and p.state != "placed" else 0
    return {**{k: v for k, v in (r or {}).items() if k != "kind"}, "paid": online, "back": paid - n if online else 0, "stays": n, "freeUntil": free_until(r, o.at, o.later_at) if r else None}

def book(db: Session, o: S.ShopOrder, p: S.ShopOrderPart, n: int) -> None:
    """What stayed is earned now: by LoopVib with its GST and a bill, or by the store, sent to it with its other money."""
    from . import gst_series, shop_papers as PA, shop_pay as SP
    now = M.now_ms(); test = SP.test_mode(db, o); s = db.get(S.ShopStore, p.store_id)
    if ((p.quote or {}).get("cancel") or {}).get("to") == "store" and s.id not in SP.own(db):
        SP.post(db, "shop_settle", [(SP.HELD, None, n), (SP.OWED_TO, p.store_id, -n)], f"shopkeep:{p.id}", p.id, o.number, test)
        zero = dict.fromkeys(("sold", "goods", "gift", "packing", "delivery", "fee", "feeTax", "tcs", "tds", "tookCash", "forCarrying", "storePays", "paidBack", "sent"), 0)
        insert_once(db, S.ShopSettlement, part_id=p.id, store_id=p.store_id, amount=n, state="waiting", sums={**zero, "toStore": n, "cancelled": n, "times": 1, "booked": {SP.HELD: n, SP.OWED_TO: -n}, "comes": now + SP.settle_days(db, SP.settings(db), s) * SP.DAY, "cashWith": "gateway", "till": SP._till(db, o), "test": test}); return
    bps = SP.our_gst(db); tax = MO.tax_in(n, bps); SP.post(db, "shop_fee", [(SP.HELD, None, n), ("revenue_commission", None, tax - n), ("tax_payable", None, -tax)], f"shopkeep:{p.id}", p.id, o.number, test)
    us = SP._ours(db); no = gst_series.assign(db, f"shopkeep:{p.id}", "inv", now, test) if tax else None; r = kv_lock(db, SP.BILL, p.id); had = (r.value or {}).get("papers", [])
    d = PA._paper("bill", us, {"gstin": None, "state": SP._state2((o.place or {}).get("state"))}, no, now, [PA._row({"kind": "cancel_fee", "gross": n, "tax": tax, "bps": bps})], test, who="loopvib", order=o.number, part=None); d["title"] = PA._title(us, no, tax); d["noReturn"] = []; d["storeNo"] = None
    r.value = {**(r.value or {}), "papers": [*had, d]}; db.flush()


# ---------------------------------------------------------------- LoopVib's fee of a lift. The fare is between the two people
def keep_lift(db: Session, o) -> None:
    """When the person says yes: the rule of that moment stays with this lift, if the app they asked with showed it (cancelOk; apps from before 27 Dec don't)."""
    from .lift_times import kept
    if not kept(o).get("cancelOk"): return
    u = db.get(M.User, o.person_id) if o.person_id else None
    if o.fee and (r := rule_of(db, u, (o.service,), o.state_code, o.district, {"person": o.person_id, "service": o.service}, o.fee)): insert_once(db, M.KV, ns=LIFT_NS, key=o.id, value=r)

def lift_rule(db: Session, oid: str) -> dict | None: r = db.get(M.KV, (LIFT_NS, oid)); return r.value if r else None

def lift_back(db: Session, o, fee: int, who: str | None, state: str, at: int | None = None) -> int | None:
    """How much of the fee goes back when the person cancels or wasn't there. None: this lift has no rule of its own."""
    r = lift_rule(db, o.id)
    if not r: return None
    if state == "not_there" and who == "D": return fee * (r.get("missBps") or 0) // 10_000
    if who != "P" or state == "not_there": return None
    made = next((s["at"] for s in o.steps or [] if s["to"] in ("paying", "booked")), o.at); return fee - stays(r, fee, made, o.begin_at if o.later_at or o.trip_id else None, at or M.now_ms())

def lift_say(db: Session, u: M.User, rows: list[dict], place) -> None:
    """The rule beside the price of each kind, before anything is asked."""
    if not _may(db, u): return
    for x in rows:
        if (n := (x.get("fee") or {}).get("amount")) and (r := rule_of(db, u, (x["service"],), *place, {"person": u.id, "service": x["service"]}, n)): x["cancel"] = r

def lift_json(db: Session, o, me) -> dict:
    """lift.EXTRA: said before the person presses Cancel."""
    if o.person_id != me.id or o.state not in ("paying", "booked", "here") or not o.fee or not (r := lift_rule(db, o.id)): return {}
    n = lift_back(db, o, o.fee, "P", "cancelled") if o.state != "paying" else o.fee; return {"feeBack": n == o.fee, "feeBackAmount": n, "cancel": {k: v for k, v in r.items() if k != "kind"}}


from . import lift as _LF  # noqa: E402
_LF.EXTRA.append(lift_json)

# ---------------------------------------------------------------- the desk
F = (("freeMin", "Free for so many minutes after ordering", "number", "A lift: after it is booked. Empty: only until the store says yes"), ("freeBeforeMin", "Free until so many minutes before its time", "number", "Only for something with a time"), ("backBps", "How much comes back after that, hundredths of a percent", "number", "10000 = all, 0 = nothing. Without it there is no rule"),
     ("missBps", "Lift: how much comes back when the person wasn't there", "number", "Hundredths of a percent. Empty: nothing"), ("to", "Who gets what stays", "choice", "LoopVib's own fee of a lift always stays with LoopVib"), ("text", "Your words for the person", "text", "Up to 200 letters. The numbers are said by themselves"))
TO = [["store", "The store"], ["loopvib", "LoopVib"]]

@SA.desk("cancel-rules", "Rules for cancelling", area="shop_money", group="Plans and fees", part=KEY, by_place=False)
def _desk(db, a, q):
    rs = sorted(db.scalars(select(M.KV).where(M.KV.ns == NS)), key=lambda r: r.key); pc = lambda v: "" if v is None else f"{v / 100:g}%"      # noqa: E731
    return {"head": ["For", "Where", "Free minutes", "Free before its time", "Comes back after", "What stays goes to"], "rows": [{"id": "new", "cells": ["Add a rule", "", "", "", "", ""], "on": True}, *({"id": r.key.replace(":", "~"), "cells": [KINDS.get(r.key.split(":")[0], r.key), r.key.split(":", 1)[1], r.value.get("freeMin"), r.value.get("freeBeforeMin"), pc(r.value.get("backBps")), dict(TO).get(r.value.get("to"), "LoopVib")], "on": True} for r in rs)], "next": None}

@SA.one("cancel-rules")
def _one(db, a, rid):
    r = db.get(M.KV, (NS, rid.replace("~", ":"))) if rid != "new" else None
    if rid != "new" and not r: return None
    v = r.value if r else {}; f = [{"key": k, "name": n, "note": t, "kind": x, "value": v.get(k), **({"choices": TO} if k == "to" else {})} for k, n, x, t in F]
    if not r: return {"title": "A new rule", "tags": [], "place": {}, "facts": [], "actions": [{"key": "add", "name": "Add this rule", "fields": [{"key": "kind", "name": "For", "kind": "choice", "choices": [list(x) for x in KINDS.items()], "value": None, "must": True}, {"key": "place", "name": "Where", "note": "IN for all India, a state (TN) or a district (TN:dharmapuri)", "kind": "text", "value": "IN"}, *f]}]}
    return {"title": KINDS.get(rid.split("~")[0], rid), "tags": [rid.split("~", 1)[1].replace("~", ":")], "place": {}, "facts": [[n, "", dict(TO)[v[k]] if k == "to" else v[k]] for k, n, _x, _t in F if v.get(k) not in (None, "")], "actions": [{"key": "change", "name": "Change it", "note": "Orders made before keep their rule", "fields": f}, {"key": "end", "name": "Take it away", "note": "New orders go back to: free until the store says yes"}]}

def _read(v: dict, kind: str) -> dict:
    out = {}
    for k, name, most in (("freeMin", "Free minutes", 43_200), ("freeBeforeMin", "Minutes before its time", 43_200), ("backBps", "How much comes back", 10_000), ("missBps", "When the person wasn't there", 10_000)):
        x = v.get(k)
        if x in (None, ""): continue
        try: out[k] = MO.whole(int(str(x).strip()), name, 0, most)
        except ValueError: raise HTTPException(422, f"{name}: a whole number") from None
    if "backBps" not in out: raise HTTPException(422, "Type how much comes back (10000 = all, 0 = nothing)")
    if kind not in LIFTS: out.pop("missBps", None)
    if v.get("to") not in (None, "", "store", "loopvib"): raise HTTPException(422, "Who gets what stays?")
    out["to"] = "loopvib" if kind in LIFTS or not v.get("to") else v["to"]
    if t := str(v.get("text") or "").strip():
        if len(t) > 200: raise HTTPException(422, "Your words: at most 200 letters")
        out["text"] = t
    return out

@SA.act("cancel-rules")
def _act(db, a, rid, action, reason, v):
    if action == "add":
        kind, place = str(v.get("kind") or ""), str(v.get("place") or "IN").strip()
        from .geo_india import STATES, GeoDistrict
        if kind not in KINDS: raise HTTPException(422, "Choose what the rule is for")
        if place != "IN" and place not in {s[0] for s in STATES} and not db.get(GeoDistrict, place): raise HTTPException(422, "Where: IN, a state like TN or a district like TN:dharmapuri")
        key = f"{kind}:{place}"
        if db.get(M.KV, (NS, key)): raise HTTPException(409, "This rule is there already. Open it to change it")
    else: key = rid.replace("~", ":"); kind = key.split(":")[0]
    val = None if action == "end" else _read(v, kind)
    if (g := MC.gate(db, a, "policy", "shop.cancelrule", {"key": key, "value": val, "reason": reason}, 0, f"rule for cancelling, {KINDS.get(kind, kind)}, {key.split(':', 1)[1]}: {'taken away' if val is None else json.dumps(val)[:200]}. {reason}")): return g
    _put(db, a.handle, key, val, reason); return {"said": "Taken away" if val is None else "Saved. Orders made before keep their rule", "id": key.replace(":", "~")}

def _put(db: Session, by: str, key: str, val: dict | None, reason: str) -> None:
    r = kv_lock(db, NS, key, {}); audit(db, by, "shop.cancelrule", f"{key}: {json.dumps(r.value)[:110]} -> {json.dumps(val)[:110]}. {reason}"[:300])
    if val is None: db.delete(r)
    else: r.value = val
    db.flush()

@MC.register("shop.cancelrule")
def _yes(db, p, approver): _put(db, approver.handle, p["key"], p["value"], p["reason"]); db.commit(); return {"saved": p["key"]}
MC.LOOK["shop.cancelrule"] = "Shop, Rules for cancelling: does the rule say what was asked?"
