"""The admin's money desks of the shop (shop_admin draws them, checks the staff right, the place and the reason, and writes the history).
Nothing here has an amount of its own: every price, percent and limit starts as not set. A rule is ended and a new one made, never changed, so an old order keeps its own."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session
from . import makerchecker as MC, money_sending as MS, models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_money as MO, shop_papers as PA, shop_pay as SP
from . import fee_more as FM
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit

SE, ST, U, PL, W, R = S.ShopSettlement, S.ShopStore, S.ShopPlanUse, S.ShopPlan, S.ShopWalletLine, S.ShopFeeRule
money = lambda n: {"unset": True} if n is None else {"paise": n}  # noqa: E731
DRIVER = ("self_delivery",)
EVERY = {"amount": ("Amount", "paise"), "bps": ("Hundredths of a percent (250 = 2.5%)", "number"), "least": ("Never less than", "paise"), "most": ("Never more than", "paise"), "freeFrom": ("Free from this order value", "paise"), "perKm": ("For each km", "paise"), "freeMetres": ("Metres included", "number"),
         "perKg": ("For each kg", "paise"), "freeGrams": ("Grams included", "number"), "gstBps": ("GST, hundredths of a percent", "number"), "gstOnTop": ("GST comes on top", "switch"), "ownFree": ("No charge when the store brings it itself", "switch"), "busyFrom": ("Only when so many orders wait for each free delivery person", "number"),
         "leastOrder": ("Order limits: smallest order", "paise"), "mostOrder": ("Order limits: biggest order", "paise"), "mostMetres": ("Order limits: farthest, in metres", "number"), "perHour": ("Order limits: orders an hour for one store", "number")}
TEXTS = (("steps", "Price steps", "Order value from, up to km, price; the next step after a semicolon. Like 0, 3, 25; 199, 3, 15; 400, any, 0. Price 0 is free"), ("hours", "Only at these hours", "Like 22:00-06:00, also over midnight"), ("days", "Only on these days", "Like sat, sun, 2027-01-14"))
PAYER = [["store", "The store"], ["buyer", "The buyer"]]
def _paise(x: str, name: str) -> int:
    if not re.fullmatch(r"\d{1,9}(\.\d{1,2})?", x): raise HTTPException(422, f"{name}: an amount like 25 or 25.50")
    a, _, b = x.partition("."); return int(a) * 100 + int((b + "00")[:2])
def read_steps(t: str) -> list[dict]:
    out = []
    for s in (y.strip() for y in t.replace("\n", ";").split(";")):
        if not s: continue
        x = [y.strip().lower().lstrip("₹").strip() for y in s.split(",")]
        if len(x) != 3 or not (x[1] in ("any", "") or re.fullmatch(r"\d{1,3}(\.\d{1,3})?", x[1])): raise HTTPException(422, f"Step “{s[:40]}”: order value, km or any, price")
        out.append({"from": _paise(x[0], "Order value"), "upTo": None if x[1] in ("any", "") else round(float(x[1]) * 1000), "amount": _paise(x[2], "Price of the step")})
    return out
def say_steps(ss: list[dict]) -> str: return "; ".join(f"from ₹{PA.rupees(x['from'])}, {'any distance' if x.get('upTo') is None else 'up to ' + format(x['upTo'] / 1000, 'g') + ' km'}: {'free' if not x['amount'] else '₹' + PA.rupees(x['amount'])}" for x in ss)
def say_hours(h) -> str: return "-".join(f"{m // 60:02d}:{m % 60:02d}" for m in h)
def _read_more(v: dict) -> dict:
    out: dict = {}
    if t := str(v.get("steps") or "").strip(): out["steps"] = read_steps(t)
    if t := str(v.get("hours") or "").strip():
        if not (m := re.fullmatch(r"(\d\d?):(\d\d)\s*-\s*(\d\d?):(\d\d)", t)) or any(int(m[i]) > 59 for i in (2, 4)): raise HTTPException(422, "Hours: like 22:00-06:00")
        out["hours"] = [int(m[1]) * 60 + int(m[2]), int(m[3]) * 60 + int(m[4])]
    if t := str(v.get("days") or "").strip(): out["days"] = [x.strip().lower()[:3] if x.strip()[:1].isalpha() else x.strip() for x in t.split(",") if x.strip()]
    if v.get("payer"): out["payer"] = v["payer"]
    return out
def _int(v, name: str):
    if v in (None, ""): return None
    try: return int(str(v).strip())
    except ValueError: raise HTTPException(422, f"{name}: a whole number") from None
def _words(r: dict) -> str:
    out = [f"₹{PA.rupees(r['amount'])}" if r.get("amount") is not None else "", f"{r['bps'] / 100:g}%" if r.get("bps") is not None else "", f"₹{PA.rupees(r['perKm'])} a km" if r.get("perKm") is not None else "", f"₹{PA.rupees(r['perKg'])} a kg" if r.get("perKg") is not None else "",
           f"{len(r['steps'])} steps" if r.get("steps") else "", *(f"₹{PA.rupees(r[k])} a {n}" for k, n in (("perMinute", "minute"), ("perGuest", "guest"), ("perItem", "piece")) if r.get(k) is not None), "limits" if any(r.get(k) is not None for k in MO.LIMITS) else ""]
    if t := r.get("tiers"): out.append(", ".join(f"₹{PA.rupees(off)} from ₹{PA.rupees(least)}" for least, off in t))
    if b := r.get("buy"): out.append(f"buy {b['n']}, get {b['get']} free" + (f" ({len(b['products'])} products)" if b.get("products") else ""))
    return " + ".join(x for x in out if x)
def _scope(sc: dict) -> str: return " · ".join(f"{k}: {', '.join(v) if isinstance(v, list) else v}" for k, v in (sc or {}).items()) or "Everyone, all India"


# ---------------------------------------------------------------- fees. Two desks, one table
def _side_of(x: R) -> str: return "lift" if x.kind in MO.LIFT else "driver" if (x.rule.get("scope") or {}).get("side") == "driver" else "store"
def _fees(db: Session, side: str, q: SA.Ask) -> dict:
    now = M.now_ms(); rs = [x for x in db.scalars(select(R).order_by(R.at.desc()).limit(1000)) if x.kind != "banner" and _side_of(x) == side]
    if q.tab != "ended": rs = [x for x in rs if not x.until_at or x.until_at > now]
    if q.q: rs = [x for x in rs if q.q.lower() in (PA.FEES.get(x.kind, "") + _scope(x.rule.get("scope"))).lower()]
    rows = [{"id": "new", "cells": ["Add a fee", "", "", "", ""], "on": True}, *({"id": x.id, "cells": [PA.FEES.get(x.kind, x.kind), _words(x.rule) or {"unset": True}, _scope(x.rule.get("scope")), {"at": x.from_at}, {"at": x.until_at} if x.until_at else ""], "on": x.rule.get("on") is True} for x in rs)]
    return {"head": ["Fee", "How much", "For whom", "From", "Until"], "rows": rows[:q.limit], "next": None}

def _fee_one(db: Session, side: str, rid: str) -> dict | None:
    kinds = [[k, PA.FEES[k]] for k in MO.KINDS if k != "banner" and (k in MO.LIFT) == (side == "lift") and (k != "driver_pay" or side == "driver") and (k not in FM.NEW or side == "store" and FM.on(db))]
    fields = [{"key": "kind", "name": "Which fee", "kind": "choice", "choices": kinds, "value": None}, {"key": "on", "name": "This fee is taken", "note": "Off: the fee is not taken for these people, also when a wider rule takes it", "kind": "switch", "value": True},
              *({"key": k, "name": n, "kind": t, "value": None} for k, (n, t) in EVERY.items()), *({"key": k, "name": n, "note": t, "kind": "text", "value": None} for k, n, t in TEXTS if side == "store"), *([{"key": "payer", "name": "Who pays it", "note": "Only night, festival, weather and demand. Empty: the store in Quick, the buyer elsewhere", "kind": "choice", "choices": PAYER, "value": None}] if side == "store" else []), *({"key": f"for_{k}", "name": n, "note": "Empty: everyone. Several with commas", "kind": "text", "value": None} for k, n in FOR), *FM.fields(db, side, TEXTS), {"key": "from", "name": "From which day", "note": "Like 2026-12-20. Empty: now", "kind": "text", "value": None}]
    if rid == "new": return {"title": "A new fee", "tags": [], "place": {}, "facts": [], "actions": [{"key": "add", "name": "Add this fee", "fields": fields}]}
    x = db.get(R, rid)
    if not x or x.kind == "banner" or _side_of(x) != side: return None
    facts = [["How much", "", _words(x.rule) or {"unset": True}], ["For whom", "", _scope(x.rule.get("scope"))], *([n, "", money(x.rule[k]) if t == "paise" else x.rule[k]] for k, (n, t) in EVERY.items() if x.rule.get(k) is not None and k != "bps"), *FM.facts(x.rule, money), *([["Steps", "", say_steps(x.rule["steps"])]] if x.rule.get("steps") else []), *([["Hours", "", say_hours(x.rule["hours"])]] if x.rule.get("hours") else []), *([["Days", "", ", ".join(x.rule["days"])]] if x.rule.get("days") else []), *([["Who pays", "", dict(PAYER)[x.rule["payer"]]]] if x.rule.get("payer") else []), ["From", "", {"at": x.from_at}], ["Until", "", {"at": x.until_at} if x.until_at else "Goes on"]]
    return {"title": PA.FEES.get(x.kind, x.kind), "tags": ["On" if x.rule.get("on") else "Off"], "place": {}, "facts": facts, "actions": [] if x.until_at else [{"key": "end", "name": "End this fee now"}]}
FOR = (("state", "States (TN, KL)"), ("city", "Districts (TN:dharmapuri)"), ("zone", "Zones"), ("pin", "PIN codes"), ("store", "Stores"), ("person", "People"), ("brand", "Brands"), ("plan", "Plans"), ("category", "Kinds"), ("service", "Ways it comes (quick, standard, courier, collect), or kinds of lift (bike, auto, car, way, parcel)"), ("way", "Ways to order (loopvib, outside, store)"))

def _fee_act(db: Session, a: M.User, side: str, rid: str, action: str, reason: str, v: dict):
    if (g := MC.gate(db, a, "commission", "shop.fee", {"side": side, "rid": rid, "action": action, "reason": reason, "values": v}, 0, f"shop fee: {action} {PA.FEES.get(v.get('kind'), rid)}. {reason}")): return g
    now = M.now_ms()
    if action == "end":
        x = db.get(R, rid, with_for_update=True)
        if not x or x.until_at: raise HTTPException(409, "It has ended already")
        x.until_at, x.ended_by = now, a.id; return {"said": "Ended. Orders made before keep it"}
    kind, rule, at = read_fee(db, side, v); x = R(kind=kind, rule=rule, from_at=at, by_id=a.id); db.add(x); db.flush(); return {"said": "Added", "id": x.id}

def read_fee(db: Session, side: str, v: dict) -> tuple[str, dict, int]:
    """The form of a new fee as a checked rule: (kind, rule, from). Also read by the try-out of a whole order (order_try.py), which keeps nothing."""
    now = M.now_ms()
    sc = {k: [y.strip() for y in str(v[f"for_{k}"]).split(",") if y.strip()] for k, _ in FOR if v.get(f"for_{k}")} | ({"side": "driver"} if side == "driver" else {})
    more, for_ = FM.read(db, side, v, _int); sc |= for_
    rule = {k: (v.get(k) is True if EVERY[k][1] == "switch" else _int(v.get(k), EVERY[k][0])) for k in EVERY}; rule = {k: x for k, x in rule.items() if x is not None and x is not False} | (_read_more(v) if side == "store" or FM.on(db) else {}) | more | {"on": v.get("on") is not False, "scope": sc}
    at = PA.period("day", str(v["from"]).strip())[0] if v.get("from") else now
    if v.get("from") and at < now and at + SP.DAY > now: at = now      # today
    if at < now - 60_000: raise HTTPException(422, "A fee can't begin in the past")
    if (v.get("kind") in MO.LIFT) != (side == "lift"): raise HTTPException(422, "Unknown fee")
    if v.get("kind") == "driver_pay":
        if side != "driver": raise HTTPException(422, "Set this under Delivery people's fees")
        if set(sc) & {"person", "plan", "brand", "way"}: raise HTTPException(422, "This pay is set before somebody takes the job, so it can't be for one person, plan, brand or way to order")
    if v.get("kind") in FM.NEW and not FM.on(db): raise HTTPException(422, "Unknown fee")
    MO.check_rule({**rule, "kind": v.get("kind"), "from": at}); return v["kind"], rule, at

@MC.register("shop.fee")
def _fee_yes(db: Session, p: dict, approver: M.User):
    out = _fee_act(db, approver, p["side"], p["rid"], p["action"], p["reason"], p["values"]); audit(db, approver.handle, f"shop.fees.{p['action']}", f"{p['rid']}: {p['reason']}"); db.commit(); return out

for _key, _name, _s, _area in (("fees", "Fees", "store", "shop_money"), ("driver-fees", "Delivery people's fees", "driver", "shop_money"), ("lift-fees", "Lift fees", "lift", "shop_money")):
    SA.desk(_key, _name, area=_area, group="Plans and fees", by_place=False)(lambda db, a, q, s=_s: _fees(db, s, q))
    SA.one(_key)(lambda db, a, rid, s=_s: _fee_one(db, s, rid))
    SA.act(_key)(lambda db, a, rid, action, reason, v, s=_s: _fee_act(db, a, s, rid, action, reason, v))


# ---------------------------------------------------------------- plans, and the rules of plans and wallets
KIND = {"lostChargeback": "choice", "needPlanStore": "switch", "needPlanDriver": "switch", "needWalletStore": "switch", "needWalletDriver": "switch", "liftKeepFee": "switch", "smallestStore": "paise", "smallestDriver": "paise", "settleFor": "text"}
PLAN_F = [("name", "Name", "text"), ("days", "Days", "number"), ("price", "Price with GST", "paise"), ("trialDays", "Free days to try, once", "number"), ("text", "What it gives, one thing in each line", "text"), ("level", "Store level (Silver, Gold). Empty: none", "text"), ("bannerDays", "Banner days each 30 days, no extra price", "number"), ("ordersMax", "Stores: orders each 30 days. Empty: no limit", "number"), ("bookingsMax", "Stores: bookings each 30 days. Empty: no limit", "number"), ("staffMax", "Stores: people who work in the store. Empty: no limit", "number"), ("bannerVideo", "Video banners too", "switch"), ("bannerSlots", "Only these banner places (empty: all)", "text"), ("vehicles", "Drivers: only for these vehicles (bike, auto, car). Empty: all", "text"), ("pos", "Place in the list", "number")]

LIMITS = ("ordersMax", "bookingsMax", "staffMax")      # shop_plan_limits, counted while its switch is on

@SA.desk("plans", "Plans", area="shop_money", group="Plans and fees", by_place=False)
def _plans(db, a, q):
    v = SP.settings(db); used = dict(db.execute(select(U.plan_id, func.count()).where(U.state.in_(SP.NOW)).group_by(U.plan_id)).all())
    rows = [{"id": x.id, "cells": [x.name, "Stores" if x.side == "store" else "Delivery people", x.days, money(x.price), x.trial_days, used.get(x.id, 0)], "on": x.active} for x in db.scalars(select(PL).order_by(PL.side.desc(), PL.pos, PL.id).limit(200))]
    return {"head": ["Plan", "For", "Days", "Price", "Free days", "In use"], "rows": [{"id": "new", "cells": ["Add a plan", "", "", "", "", ""], "on": True}, *rows], "next": None,
            "settings": [{"key": k, "name": n, "note": "", "kind": KIND.get(k, "number"), "value": v[k], **({"choices": [["hand", "Finance decides by hand"], ["store", "The store"], ["loopvib", "LoopVib"]]} if k == "lostChargeback" else {})} for k, (_d, n) in SP.SET.items()]}

@SA.save("plans")
def _plan_rules(db, a, values):
    r = kv_lock(db, "shop", "money"); v = dict(r.value or {})
    for k, x in values.items():
        if k == "lostChargeback":
            if x not in ("hand", "store", "loopvib"): raise HTTPException(422, "Choose who bears a lost chargeback")
            v[k] = x
        elif KIND.get(k) == "switch": v[k] = x is True
        elif KIND.get(k) == "text": v[k] = str(x or "").strip()[:2000]; SP.read_days(v[k])
        else:
            n = _int(x, SP.SET[k][1]); v[k] = None if n is None else MO.whole(n, SP.SET[k][1], 0, 10_000 if k.endswith("Bps") else 365 if k.endswith("Days") else 8760 if k.endswith("Hours") else MO.MOST)
    r.value = v

@SA.one("plans")
def _plan_one(db, a, rid):
    x = db.get(PL, rid) if rid != "new" else None
    if not x and rid != "new": return None
    now = {"name": x.name, "days": x.days, "price": x.price, "trialDays": x.trial_days, "text": "\n".join((x.what or {}).get("lines") or []), "pos": x.pos, **{k: (x.what or {}).get(k) for k in ("level", "bannerDays", "bannerVideo", *LIMITS)}, "bannerSlots": ", ".join((x.what or {}).get("bannerSlots") or []), "vehicles": ", ".join((x.what or {}).get("vehicles") or [])} if x else {}
    f = [{"key": k, "name": n, "kind": t, "value": now.get(k)} for k, n, t in PLAN_F]
    if not x: return {"title": "A new plan", "tags": [], "place": {}, "facts": [], "actions": [{"key": "add", "name": "Add this plan", "fields": [{"key": "side", "name": "For", "kind": "choice", "choices": [["store", "Stores"], ["driver", "Delivery people"]], "value": None}, *f]}]}
    return {"title": x.name, "tags": ["Open" if x.active else "Closed"], "place": {}, "facts": [[n, "", money(x.price) if k == "price" else now[k] if now[k] is not None else ""] for k, n, _ in PLAN_F], "actions": [{"key": "change", "name": "Change it", "note": "Plans that run now keep their price and days", "fields": f}, {"key": "close", "name": "Close it"} if x.active else {"key": "open", "name": "Open it"}]}

@SA.act("plans")
def _plan_act(db, a, rid, action, reason, v):
    if action in ("open", "close"):
        x = db.get(PL, rid, with_for_update=True)
        if action == "open" and x.price is None: raise HTTPException(409, "Set a price first (0 for a free plan)")
        x.active = action == "open"; return {"said": "Open" if x.active else "Closed. Plans that run go on to their end"}
    x = PL(side=v.get("side"), name="", days=0, active=False) if action == "add" else db.get(PL, rid, with_for_update=True)
    if x.side not in SP.SIDES: raise HTTPException(422, "For stores or for delivery people?")
    if "name" in v: x.name = str(v["name"] or "").strip()[:60]
    if "days" in v: x.days = MO.whole(_int(v["days"], "Days"), "Days", 1, 1100)
    if "price" in v: n = _int(v["price"], "Price"); x.price = None if n is None else MO.whole(n, "Price")
    if "trialDays" in v: x.trial_days = MO.whole(_int(v["trialDays"], "Free days") or 0, "Free days", 0, 365)
    if "pos" in v: x.pos = _int(v["pos"], "Place") or 0
    w = dict(x.what or {})
    if "text" in v: w["lines"] = [y.strip()[:120] for y in str(v["text"] or "").splitlines() if y.strip()][:12]
    if "level" in v: w["level"] = str(v["level"] or "").strip()[:30] or None
    if "bannerDays" in v: w["bannerDays"] = MO.whole(_int(v["bannerDays"], "Banner days") or 0, "Banner days", 0, 1000)
    for k in LIMITS:
        if k in v: n = _int(v[k], "The limit"); w[k] = None if n is None else MO.whole(n, "The limit", 0, 10_000_000)
    if "bannerVideo" in v: w["bannerVideo"] = v["bannerVideo"] is True
    if "bannerSlots" in v: w["bannerSlots"] = [y.strip()[:40] for y in str(v["bannerSlots"] or "").split(",") if y.strip()][:50]
    if "vehicles" in v:
        w["vehicles"] = [y.strip().lower() for y in str(v["vehicles"] or "").split(",") if y.strip()]
        if set(w["vehicles"]) - {"bike", "auto", "car"}: raise HTTPException(422, "Vehicles: bike, auto or car, with commas")
    x.what = w
    if len(x.name) < 2 or not x.days: raise HTTPException(422, "A plan needs a name and its days")
    if x.active and x.price is None: raise HTTPException(409, "An open plan needs a price")
    db.add(x); db.flush(); return {"said": "Saved", "id": x.id}


# ---------------------------------------------------------------- wallets
def _wallet_busy(db) -> bool: return db.scalar(select(W.id).limit(1)) is not None
def _names(db, ids) -> dict: return {u.id: f"{u.name} ({u.handle})" for u in db.scalars(select(M.User).where(M.User.id.in_(set(ids))))} if ids else {}
def _unsent():
    from .journal import JournalEntry as E
    return select(W).where(W.kind == "leave", ~select(E.id).where(E.idem == "shopleave:" + W.id).exists())

@SA.desk("wallets", "Wallets", area="shop_money", group="Money", part="shopWallet", by_place=False, busy=_wallet_busy)
def _wallets(db, a, q):
    s = select(W.owner_id, W.side, func.sum(W.amount), func.max(W.at)).group_by(W.owner_id, W.side).order_by(W.owner_id, W.side)
    if q.q: s = s.where(W.owner_id.in_(select(M.User.id).where(M.User.handle.icontains(q.q, autoescape=True) | M.User.name.icontains(q.q, autoescape=True))))
    if q.tab == "owed": s = s.having(func.sum(W.amount) < 0)
    if q.tab == "back": s = s.where(tuple_(W.owner_id, W.side).in_([(x.owner_id, x.side) for x in db.scalars(_unsent().order_by(W.at).limit(2000)) if SP.to_send_back(db, x.owner_id, x.side)]))
    if ":" in q.after: s = s.where(W.owner_id > q.after.split(":")[1])
    rows = list(db.execute(s.limit(q.limit))); back = {(x.owner_id, x.side): n for x in db.scalars(_unsent().where(W.owner_id.in_([r[0] for r in rows]))) if (n := SP.to_send_back(db, x.owner_id, x.side))}; who = _names(db, [r[0] for r in rows])
    return {"head": ["Who", "Wallet", "Left", "To send back", "Last change"], "rows": [{"id": f"{sd}:{o}", "cells": [who.get(o, "Left LoopVib"), "Store" if sd == "store" else "Delivery", money(int(n)), money(back[(o, sd)]) if (o, sd) in back else "", {"at": t}]} for o, sd, n, t in rows],
            "next": f"{rows[-1][1]}:{rows[-1][0]}" if len(rows) == q.limit else None, "tabs": [["", "All"], ["owed", "Owes LoopVib"], ["back", "To send back"]]}

@SA.one("wallets")
def _wallet_one(db, a, rid):
    side, _, uid = rid.partition(":"); ls = SP.wallet(db, uid, side) if side in SP.SIDES else []
    if not ls: return None
    out = SP.to_send_back(db, uid, side); took = [[f"{x['key']}~{sum(y['ref'] == x['key'] for y in ls)}", f"{SP.WORDS.get(x['kind'], x['kind'])}, ₹{PA.rupees(-x['amount'])}"] for x in reversed(ls) if x["kind"] in ("fee", "penalty", "plan", "late_renewal", "paper_fee", "self_delivery")][:50]
    acts = ([{"key": "back", "name": "Give a fee back", "fields": [{"key": "line", "name": "Which line", "kind": "choice", "choices": took, "value": None}, {"key": "amount", "name": "How much", "kind": "paise", "value": None}]}] if took and ls[-1]["kind"] != "leave" else []) + ([{"key": "sent", "name": f"I sent ₹{PA.rupees(out)}", "note": "LoopVib sends nothing by itself. Write the bank's reference", "fields": SENT(out)}] if out else [])
    return {"title": _names(db, [uid]).get(uid, "Left LoopVib"), "tags": ["Store" if side == "store" else "Delivery"], "place": {}, "facts": [["Left", "", money(MO.left(ls))], *([["To send back", "", money(out)]] if out else [])], "actions": acts,
            "table": {"head": ["When", "What", "Why", "Amount"], "rows": [[{"at": x["at"]}, SP.WORDS.get(x["kind"], x["kind"]), x["why"], money(x["amount"])] for x in reversed(ls[-300:])]}}

@SA.act("wallets")
def _wallet_act(db, a, rid, action, reason, v):
    side, _, uid = rid.partition(":")
    if action == "back":
        n = MO.whole(_int(v.get("amount"), "How much"), "How much", 1); key = str(v.get("line") or "")
        if (g := MC.gate(db, a, "adjustment", "shop.walletback", {"rid": rid, "line": key, "amount": n, "reason": reason}, n, f"give ₹{PA.rupees(n)} back to a shop wallet. {reason}")): return g
        return _give(db, a, uid, side, key, n, reason)
    ref = str(v.get("ref") or "").strip()[:80]
    if len(ref) < 4: raise HTTPException(422, "Write the bank's reference")
    n = SP.to_send_back(db, uid, side) if side in SP.SIDES else 0
    if not n: raise HTTPException(409, "It was sent already")
    _same(v, n)
    if (g := MC.gate(db, a, "payout_paid", "shop.walletsent", {"rid": rid, "ref": ref, "amount": n, "reason": reason}, n, f"₹{PA.rupees(n)} of a closed shop wallet sent back, reference {ref}. {reason}")): return g
    return _sent_back(db, a, uid, side, n, ref)

def _sent_back(db, a, uid, side, n, ref):
    SP.lock(db, f"{side}:{uid}"); now = SP.to_send_back(db, uid, side)      # read again: somebody else may have been first
    if not now: raise HTTPException(409, "It was sent already")
    if now != n: raise HTTPException(409, f"It is ₹{PA.rupees(now)} now. Look again")
    SP.post(db, "shop_wallet_out", [("shop_wallet", uid, n), ("bank", None, -n)], f"shopleave:{SP.wallet(db, uid, side)[-1]['id']}", uid, ref, SP.wallet_test(db, uid, side), a.handle); return {"said": "Written down"}
@MC.register("shop.walletsent")
def _sent_back_yes(db, p, approver):
    side, _, uid = p["rid"].partition(":"); out = _sent_back(db, approver, uid, side, p["amount"], p["ref"]); audit(db, approver.handle, "shop.wallets.sent", f"{p['rid']}: {p['reason']}"); db.commit(); return out

def _give(db, a, uid, side, key, n, reason):
    """The page's line carries how often it was given back before ("line~0"), so the same press twice counts once."""
    key, _, had = key.partition("~"); had = int(had) if had.isdigit() else sum(x["ref"] == key for x in SP.wallet(db, uid, side))
    return {"said": "Given back" if SP.give_back(db, uid, side, key, n, f"again:{key}:{had}"[:80], reason, a.id) else "It was given back already"}
@MC.register("shop.walletback")
def _give_yes(db, p, approver):
    side, _, uid = p["rid"].partition(":"); out = _give(db, approver, uid, side, p["line"], p["amount"], p["reason"]); audit(db, approver.handle, "shop.wallets.back", f"{p['rid']}: {p['reason']}"); db.commit(); return out


# ---------------------------------------------------------------- money to stores
SENT = lambda n: [{"key": "amount", "name": "How much went out", "note": "Must be the same as your bank shows", "kind": "paise", "value": n}, {"key": "ref", "name": "Reference", "kind": "text", "value": None}]  # noqa: E731
def _same(v: dict, n: int) -> None:
    """The page may be old: what staff saw and sent has to be what is written down now."""
    if v.get("amount") not in (None, "") and _int(v["amount"], "How much went out") != n: raise HTTPException(409, f"It is ₹{PA.rupees(n)} now, not ₹{PA.rupees(_int(v['amount'], 'How much went out'))}. Look again before you write it down")
def _wrote(n: int, asked: int) -> dict:
    if n != asked: raise HTTPException(409, "The amount changed while you pressed. Look again")
    return {"said": f"₹{PA.rupees(n)} written down"}
def _se_busy(db) -> bool: return db.scalar(select(SE.id).where(SE.state != "paid").limit(1)) is not None

def _bank(ok: bool) -> list: return ["Bank account or UPI ID", "", "Checked"] if ok else ["Bank account or UPI ID", "Money can't be written down as sent before", "Not checked yet"]

@SA.desk("to-stores", "Money to stores", area="shop_money", group="Money", busy=_se_busy)
def _to_stores(db, a, q):
    sm = lambda st: func.coalesce(func.sum(SE.amount).filter(SE.state.in_(st)), 0)  # noqa: E731
    ok = SE.part_id.not_in(SP.complaint()); rd = func.coalesce(func.sum(SE.amount).filter(SE.state == "ready", ok), 0); cp = func.coalesce(func.sum(SE.amount).filter(SE.state == "ready", ~ok), 0)      # the same rule as shop_pay.ready_rows
    s = select(ST.id, ST.name, ST.town, sm(("waiting",)), rd, cp, sm(("held",))).join(SE, SE.store_id == ST.id).group_by(ST.id).order_by(ST.id)
    if (w := q.where.sql(ST.state_code, ST.district)) is not None: s = s.where(w)
    if q.state: s = s.where(ST.state_code == q.state)
    if q.district: s = s.where(ST.district == q.district)
    if q.q: s = s.where(ST.name.icontains(q.q, autoescape=True))
    if q.tab == "ready": s = s.having(rd > 0)
    if q.tab == "owes": s = s.having(rd < 0)
    if q.after: s = s.where(ST.id > q.after)
    rows = list(db.execute(s.limit(q.limit)))
    return {"head": ["Store", "City", "Coming", "Ready", "Complaint", "Held"], "rows": [{"id": i, "cells": [n, t, money(int(x)), money(int(y)), money(int(c)), money(int(z))]} for i, n, t, x, y, c, z in rows], "next": rows[-1][0] if len(rows) == q.limit else None, "tabs": [["", "All"], ["ready", "Ready to send"], ["owes", "Owes LoopVib"]]}

@SA.one("to-stores")
def _to_store(db, a, rid):
    s = db.get(ST, rid)
    if not s: return None
    rows = list(db.execute(select(SE, S.ShopOrder.number).join(S.ShopOrderPart, S.ShopOrderPart.id == SE.part_id).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(SE.store_id == rid).order_by(SE.at.desc()).limit(200))); rs = SP.ready_rows(db, rid); n = sum(x.amount for x in rs); ok = {x.id for x in rs}; fs = MS.fixes(db, "store", rid); n += sum(f.value["n"] for f in fs); waits = int(db.scalar(select(func.coalesce(func.sum(SE.amount), 0)).where(SE.store_id == rid, SE.state == "ready")) or 0) - sum(x.amount for x in rs); small = SP.too_small(db, n) if s.state == "open" else None; bank = SP.bank_ok(db, s.owner_id)
    open_ = [[x.id, f"{o}, ₹{PA.rupees(x.amount)}"] for x, o in rows if x.state in ("waiting", "ready")]; held = [[x.id, o] for x, o in rows if x.state == "held"]
    acts = ([{"key": "sent", "name": f"₹{PA.rupees(n)} went out", "note": "The payment company releases it, or you send it. Write down the reference", "fields": SENT(n)}] if n > 0 and not small and bank and not MS.held(db, "store", rid) else []) \
        + ([{"key": "hold", "name": "Hold one order's money", "fields": [{"key": "id", "name": "Order", "kind": "choice", "choices": open_, "value": None}]}] if open_ else []) + ([{"key": "free", "name": "Stop holding", "fields": [{"key": "id", "name": "Order", "kind": "choice", "choices": held, "value": None}]}] if held else []) + MS.acts(db, "store", rid)
    return {"title": s.name, "tags": [s.town] if s.town else [], "place": {"state": s.state_code, "district": s.district}, "facts": [["Ready to send", "", money(n)], *([["Waits for a complaint", "", money(waits)]] if waits else []), *([["Not yet", "", small]] if small else []), _bank(bank), *MS.facts(db, "store", rid)], "actions": acts,
            "table": {"head": ["Order", "Sold", "Our fee", "To the store", "Left", "State", "Reference"], "rows": [[o, money(x.sums.get("sold")), money(x.sums.get("fee")), money(x.sums.get("toStore")), money(x.amount), {"waiting": "Coming", "ready": "Ready", "paid": "Sent", "held": "Held"}[x.state] if x.state != "ready" or x.id in ok else "Waits for a complaint", x.ref] for x, o in rows]}}

@SA.act("to-stores")
def _to_store_act(db, a, rid, action, reason, v):
    if action in ("hold", "free"):
        x = db.get(SE, str(v.get("id") or ""), with_for_update=True)
        if not x or x.store_id != rid or (x.state == "held") != (action == "free") or x.state == "paid": raise HTTPException(409, "This can't be done now")
        x.state = "held" if action == "hold" else "waiting"; return {"said": "Held" if action == "hold" else "Not held any more"}
    if (r := MS.act(db, a, "store", rid, action, reason, v)) is not None: return r
    ref = str(v.get("ref") or "").strip()[:80]
    if len(ref) < 4: raise HTTPException(422, "Write the bank's reference")
    n = sum(x.amount for x in SP.ready_rows(db, rid)) + sum(f.value["n"] for f in MS.fixes(db, "store", rid)); _same(v, n)
    if (g := MC.gate(db, a, "payout_paid", "shop.sent", {"rid": rid, "ref": ref, "amount": n, "reason": reason}, n, f"₹{PA.rupees(n)} sent to a store, reference {ref}. {reason}")): return g
    return _wrote(SP.send(db, rid, ref, a.handle), n)

@MC.register("shop.sent")
def _sent_yes(db, p, approver):
    n = SP.send(db, p["rid"], p["ref"], approver.handle)
    if n != p["amount"]: raise HTTPException(409, "The amount changed since this was asked. Ask again")
    audit(db, approver.handle, "shop.to-stores.sent", f"{p['rid']}: {p['reason']}"); db.commit(); return {"sent": n}


@SA.desk("to-drivers", "Money to delivery people", area="shop_money", group="Money", by_place=False, busy=lambda db: any(x["state"] != "Sent" and x["earned"] for x in SP.driver_rows(db, None, M.now_ms() - 120 * SP.DAY, M.now_ms())))
def _to_drivers(db, a, q):
    out: dict = {}
    for x in SP.driver_rows(db, None, M.now_ms() - 120 * SP.DAY, M.now_ms() + 1):
        r = out.setdefault(x["driver"], {"Ready": 0, "Coming": 0, "Waits for a complaint": 0, "Not set": 0, "Sent": 0}); r[x["state"]] += x["earned"] or 0
    cash = SP.cash_with(db)
    for i in cash: out.setdefault(i, {"Ready": 0, "Coming": 0, "Waits for a complaint": 0, "Not set": 0, "Sent": 0})
    who = _names(db, list(out)); rows = [{"id": i, "cells": [who.get(i, "Left LoopVib"), money(r["Coming"]), money(r["Ready"]), money(r["Waits for a complaint"]), money(r["Sent"]), money(cash.get(i, 0))]} for i, r in out.items() if (not q.q or q.q.lower() in who.get(i, "").lower()) and (q.tab != "ready" or r["Ready"]) and (q.tab != "cash" or cash.get(i))]
    return {"head": ["Who", "Coming", "Ready", "Complaint", "Sent", "Cash with them"], "rows": rows[:q.limit], "next": None, "tabs": [["", "All"], ["ready", "Ready to send"], ["cash", "Have our cash"]], "note": "The last 120 days. Cash with them: all of it"}

@SA.one("to-drivers")
def _to_driver(db, a, rid):
    rs = SP.driver_rows(db, rid, 0, M.now_ms() + 1); n = sum(x["earned"] or 0 for x in rs if x["state"] == "Ready") + sum(f.value["n"] for f in MS.fixes(db, "driver", rid)); cash = SP.cash_with(db, rid).get(rid, 0); bank = SP.bank_ok(db, rid)
    if not rs and not cash: return None
    return {"title": _names(db, [rid]).get(rid, "Left LoopVib"), "tags": [], "place": {}, "facts": [["Ready to send", "", money(n)], ["Cash with them", "", money(cash)], _bank(bank), *MS.facts(db, "driver", rid)],
            "actions": ([{"key": "sent", "name": f"₹{PA.rupees(n)} went out", "note": "Write down the reference", "fields": SENT(n)}] if n > 0 and bank and not MS.held(db, "driver", rid) else [])
            + ([{"key": "cash", "name": "Cash came in", "note": "What they handed over from cash orders. It is not taken off what they earned", "fields": [{"key": "amount", "name": "How much came in", "kind": "paise", "value": cash}, {"key": "ref", "name": "Bank slip or receipt number", "kind": "text", "value": None}]}] if cash > 0 else []) + MS.acts(db, "driver", rid),
            "table": {"head": ["When", "Job", "Earned", "Comes on", "State", "Reference"], "rows": [[{"at": x["at"]}, x["job"], money(x["earned"]), {"at": x["comes"]}, x["state"], x["reference"]] for x in reversed(rs[-200:])]}}

@SA.act("to-drivers")
def _to_driver_act(db, a, rid, action, reason, v):
    if (r := MS.act(db, a, "driver", rid, action, reason, v)) is not None: return r
    ref = str(v.get("ref") or "").strip()[:80]; n = sum(x["earned"] or 0 for x in SP.driver_rows(db, rid, 0, M.now_ms() + 1) if x["state"] == "Ready") + sum(f.value["n"] for f in MS.fixes(db, "driver", rid))
    if len(ref) < 4: raise HTTPException(422, "Write the reference")
    if action == "cash":
        c = _int(v.get("amount"), "How much came in") or 0; SP.may_come_in(db, rid, c, ref)
        if (g := MC.gate(db, a, "payout_paid", "shop.drivercash", {"rid": rid, "ref": ref, "amount": c, "reason": reason}, c, f"₹{PA.rupees(c)} cash came in from a delivery person, reference {ref}. {reason}")): return g
        return _wrote(SP.cash_in(db, rid, c, ref, a.handle), c)
    _same(v, n)
    if (g := MC.gate(db, a, "payout_paid", "shop.sentdriver", {"rid": rid, "ref": ref, "amount": n, "reason": reason}, n, f"₹{PA.rupees(n)} sent to a delivery person, reference {ref}. {reason}")): return g
    return _wrote(SP.send_driver(db, rid, ref, a.handle), n)

@MC.register("shop.sentdriver")
def _sentd_yes(db, p, approver):
    if SP.send_driver(db, p["rid"], p["ref"], approver.handle) != p["amount"]: raise HTTPException(409, "The amount changed since this was asked. Ask again")
    audit(db, approver.handle, "shop.to-drivers.sent", f"{p['rid']}: {p['reason']}"); db.commit(); return {"sent": p["amount"]}


@MC.register("shop.drivercash")
def _cash_yes(db, p, approver):
    SP.cash_in(db, p["rid"], p["amount"], p["ref"], approver.handle); audit(db, approver.handle, "shop.to-drivers.cash", f"{p['rid']}: {p['reason']}"); db.commit(); return {"came": p["amount"]}


# ---------------------------------------------------------------- money back of cash orders: paid by hand, written down here
def _back_parts(w=None):
    q = select(S.ShopOrderPart, S.ShopOrder, ST, M.KV).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).join(ST, ST.id == S.ShopOrderPart.store_id).join(M.KV, (M.KV.ns == SP.BACK) & (M.KV.key == S.ShopOrderPart.id)).where(S.ShopOrder.pay_way == "cash", S.ShopOrderPart.state == "delivered")
    return q if w is None else q.where(w)
def _unpaid_back(db) -> bool: return any(SP.owed_back(db, p) for p, *_ in db.execute(_back_parts().order_by(S.ShopOrderPart.state_at.desc()).limit(500)))

@SA.desk("cash-back", "Cash to pay back", area="shop_money", group="Money", busy=_unpaid_back)
def _cash_back(db, a, q):
    s = _back_parts(q.where.sql(ST.state_code, ST.district))
    if q.state: s = s.where(ST.state_code == q.state)
    if q.district: s = s.where(ST.district == q.district)
    if q.q: s = s.where(S.ShopOrder.number.icontains(q.q, autoescape=True) | ST.name.icontains(q.q, autoescape=True))
    rows = []
    for p, o, st, kv in db.execute(s.order_by(S.ShopOrderPart.state_at.desc()).limit(2000)):
        due = sum(x["gross"] for x in SP.owed_back(db, p)); done = sum(x["gross"] for x in kv.value.get("refunds", []) if x.get("paid"))
        if (done if q.tab == "paid" else due): rows.append({"id": p.id, "cells": [o.number, st.name, money(due), money(done)]})
    return {"head": ["Order", "Store", "To pay back", "Paid back"], "rows": rows[:q.limit], "next": None, "tabs": [["", "To pay back"], ["paid", "Paid back"]], "note": "Cash orders: the money goes back by hand, and is written down here"}

@SA.one("cash-back")
def _cash_back_one(db, a, rid):
    r = db.execute(_back_parts(S.ShopOrderPart.id == rid)).first()
    if not r: return None
    p, o, st, kv = r; due = SP.owed_back(db, p); refunds = kv.value.get("refunds", [])
    f = [{"key": "which", "name": "Which one", "kind": "choice", "choices": [[x["key"], f"₹{PA.rupees(x['gross'])}, {x['why'][:60]}"] for x in due], "value": due[0]["key"] if len(due) == 1 else None, "must": True},
         {"key": "amount", "name": "How much was paid back", "kind": "paise", "value": due[0]["gross"] if len(due) == 1 else None, "must": True}, {"key": "by", "name": "Who paid it back", "kind": "choice", "choices": [list(x) for x in SP.PAID_BY.items()], "value": None, "must": True},
         {"key": "how", "name": "How", "kind": "choice", "choices": [list(x) for x in SP.HOW.items()], "value": None, "must": True}, {"key": "day", "name": "Which day", "note": "Like 2026-12-20", "kind": "text", "value": None, "must": True}, {"key": "ref", "name": "Reference", "note": "Not needed for cash", "kind": "text", "value": None}]
    return {"title": o.number, "tags": [st.name], "place": {"state": st.state_code, "district": st.district}, "facts": [["To pay back", "", money(sum(x["gross"] for x in due))]], "actions": [{"key": "paid", "name": "It was paid back", "fields": f}] if due else [],
            "table": {"head": ["When", "Why", "Amount", "Who paid", "How", "Day", "Reference", "Written down by"], "rows": [[{"at": x["at"]}, x["why"], money(x["gross"]), *((SP.PAID_BY[d["by"]], SP.HOW[d["how"]], d["day"], d["ref"], d["staff"]) if (d := x.get("paid")) else ("Not yet", "", "", "", ""))] for x in refunds]}}

@SA.act("cash-back")
def _cash_back_act(db, a, rid, action, reason, v):
    p = {"pid": rid, "key": str(v.get("which") or ""), "n": _int(v.get("amount"), "How much was paid back") or 0, "by": str(v.get("by") or ""), "how": str(v.get("how") or ""), "day": str(v.get("day") or "").strip()[:10], "ref": str(v.get("ref") or "").strip()[:80]}
    o, *_ = SP.may_pay_back(db, **p)
    if (g := MC.gate(db, a, "refund", "shop.cashback", {**p, "reason": reason}, p["n"], f"₹{PA.rupees(p['n'])} of {o.number} paid back to the buyer, {SP.PAID_BY[p['by']]}, {SP.HOW[p['how']]}, {p['day']}. {reason}")): return g
    return _wrote(SP.pay_back(db, **p, staff=a.handle), p["n"])

@MC.register("shop.cashback")
def _cash_back_yes(db, p, approver):
    why = p["reason"]; SP.pay_back(db, **{k: v for k, v in p.items() if k != "reason"}, staff=approver.handle); audit(db, approver.handle, "shop.cash-back.paid", f"{p['pid']}: {why}"); db.commit(); return {"paidBack": p["n"]}


# ---------------------------------------------------------------- what was collected, and the reports
@SA.desk("collected", "Payments collected", area="shop_money", group="Money", busy=_se_busy)
def _collected(db, a, q):
    from .shop_reports import rows
    now = M.now_ms(); near = [x for x in (q.where.sql(ST.state_code, ST.district), ST.state_code == q.state if q.state else None, ST.district == q.district if q.district else None) if x is not None]
    from sqlalchemy import and_
    rs = [r for r in reversed(rows(db, "collected", now - 31 * SP.DAY, now + 1, near=and_(*near) if near else None)) if not q.q or q.q.lower() in (r["order"] + r["store"]).lower()]
    return {"head": ["When", "Order", "Store", "Products", "Delivery", "LoopVib fee", "Paid", "Paid by", "State"], "rows": [{"id": r["order"], "cells": [{"at": r["at"]}, r["order"], r["store"], money(r["goods"]), money(r["delivery"]), money(r["buyerFee"]), money(r["total"]), r["paidBy"], r["state"]]} for r in rs[:q.limit]], "next": None, "note": "The last 31 days. Use Reports for another time"}

@SA.desk("reports", "Reports", area="shop_money", group="Money", busy=_se_busy)
def _reports(db, a, q):
    from . import shop_reports_more as RM
    more = RM.on(db); all_ = {**PA.REPORTS, **(RM.MORE if more else {})}; hide = {"cash_book", "lift_driver"} | (set() if q.where.all else {*INDIA, *RM.ALL_INDIA})
    return {"head": ["Report", ""], "rows": [{"id": k, "cells": [t, ", ".join(c[1] for c in cols)]} for k, (t, cols) in all_.items() if k not in hide and (not q.q or q.q.lower() in t.lower())], "next": None, "files": "/admin/shop/reports/{id}?kind={day|week|month|year|gstyear|dates}&day=2026-12-16&to=&format={json|pdf|xlsx|csv}",
            "reports": {"takeOut": _takes_out(db, a), "place": [k for k in all_ if k not in RM.NO_PLACE] if more else [], "services": {k: [[x, RM.SERVICES[x]] for x in v] for k, v in RM.SERVICE_OF.items()} if more else {}}}

INDIA = ("plans", "opening", "services", "driver_earnings", "driver_deductions", "to_drivers", "lifts", "lift_driver")      # reports without a place: staff of all India

def _takes_out(db, a) -> bool:
    """May this person take a report out as a file: the right to export money pages, and no staff limit against it."""
    from .perms import user_perms
    from .staff_security import scope, scopes_on
    if a.role == "owner": return True
    if a.role != "auditor" and "shop_money.export" not in user_perms(db, a): return False
    return not (scopes_on(db) and scope(db, a.id)["export"] is False)

router = APIRouter(tags=["shop-money"])

@router.get("/admin/shop/reports/{name}")
def report(name: str, day: str = Query(..., max_length=10), kind: str = Query("month", max_length=10), to: str | None = Query(None, max_length=10), format: Literal["json", "csv", "xlsx", "pdf"] = "json", state: str = Query("", max_length=4), district: str = Query("", max_length=90), service: str = Query("", max_length=10), a: M.User = Depends(perm("shop_money.read")), db: Session = Depends(get_db)):
    """The same numbers for the screen, PDF, Excel and CSV. Staff of some places see the stores there; reports without a place are for staff of all India. A file asks for the right to export."""
    from . import shop_reports_more as RM
    from .shop_reports import rows
    w = SA.where_of(db, a); pick = RM.Pick(w, state, district, service); new = name in RM.MORE
    if (name not in PA.REPORTS and not new) or name == "cash_book" or ((new or pick.any) and not RM.on(db)): raise HTTPException(404, "No such report")
    if format != "json" and not _takes_out(db, a): raise HTTPException(403, "Your role doesn't include taking reports out as a file")
    if not w.all and name in INDIA: raise HTTPException(403, "This report is about all of India, and your access covers some places only")
    RM.check(db, name, pick); x, y = PA.period(kind, day, to); rs = RM.rows(db, name, x, y, pick) if new else rows(db, name, x, y, near=RM.near_of(name, pick))
    if name == "lifts" and pick.any: rs = RM.lifts_near(rs, pick)
    t = {**PA.table(name, rs), **({"above": above} if (above := RM.said(db, pick)) else {})}
    if format != "json": audit(db, a.handle, "shop.reports.download", f"{name} {kind} {day} {format} {state} {district} {service}".strip()); db.commit()
    return SP.file_of(t, format, "-".join(z for z in ("shop", name, day, (district or state).replace(":", "-"), service) if z))


# ---------------------------------------------------------------- offers
STATE = {"waiting": "Asks for a yes", "live": "Runs", "paused": "Paused", "ended": "Ended", "refused": "No"}
OFFER_F = [("name", "Name", "text"), ("text", "Words for the buyer", "text"), ("code", "Code (empty: no code needed)", "text"), ("amount", "Amount off", "paise"), ("bps", "Hundredths of a percent off", "number"), ("most", "Never more than", "paise"), ("leastOrder", "From this order value", "paise"), ("freeDelivery", "Free delivery", "switch"),
           ("state", "States (TN, KL)", "text"), ("city", "Districts (TN:dharmapuri)", "text"), ("pin", "PIN codes", "text"), ("category", "Kinds", "text"), ("days", "Days it runs", "number"), ("mostUses", "How many times in all", "number"), ("perPerson", "How many times for one person (empty: a code works once)", "number"),
           ("budget", "Budget: it stops when so much was given away", "paise"), ("groups", "Only for these groups (like plan:plus, list:friends, employee:nxa)", "text"), ("firstOnly", "Only for a first order", "switch"), ("lift", "For LoopVib's fee of a lift, not for the shop", "switch"),
           ("from", "From which day (2027-01-14). Empty: now", "text"), ("zone", "Zones", "text"), ("service", "Ways it comes (quick, standard, courier, collect), or kinds of lift (bike, auto, car)", "text"), ("store", "Only these stores (store IDs)", "text"), ("person", "Only these people (person IDs)", "text"), ("brand", "Brands", "text"), ("plan", "Plans of the store", "text"),
           ("hours", "Only at these hours (18:00-22:00)", "text"), ("onDays", "Only on these days (sat, sun, 2027-01-14)", "text"), ("storePart", "Percent of the discount the named stores give. They are asked first. Empty: LoopVib gives all", "number"), ("tag", "Partner or campaign it belongs to", "text"), ("tiers", "In steps, rupees: from=off (500=50, 1000=120). Needs its switch", "text")]

@SA.desk("offers", "Offers", area="shop_money", part="shopOffers")
def _offers(db, a, q):
    s = select(S.ShopOffer, ST.name).outerjoin(ST, ST.id == S.ShopOffer.store_id).order_by(S.ShopOffer.at.desc())
    if (w := q.where.sql(ST.state_code, ST.district)) is not None: s = s.where(w)
    if q.state: s = s.where(ST.state_code == q.state)
    if q.district: s = s.where(ST.district == q.district)
    if q.tab: s = s.where(S.ShopOffer.state == q.tab)
    if q.q: s = s.where(S.ShopOffer.name.icontains(q.q, autoescape=True) | S.ShopOffer.code.icontains(q.q, autoescape=True))
    if q.after.isdigit(): s = s.where(S.ShopOffer.at < int(q.after))
    rows = list(db.execute(s.limit(q.limit)))
    return {"head": ["Offer", "Code", "From", "Gives", "Where", "Used", "State"], "rows": [*([{"id": "new", "cells": ["Add an offer of LoopVib", "", "", "", "", "", ""]}] if q.where.all and not q.after else []), *({"id": x.id, "cells": [x.name, x.code or "", n or "LoopVib", (_words(x.rule) or "") + (" free delivery" if x.rule.get("freeDelivery") else ""), _scope(x.rule.get("scope")), x.used, STATE.get(x.state, x.state)], "on": x.state == "live"} for x, n in rows)],
            "next": str(rows[-1][0].at) if len(rows) == q.limit else None, "tabs": [["", "All"], ["waiting", "Asks for a yes"], ["live", "Runs"], ["ended", "Ended"]]}

@SA.one("offers")
def _offer_one(db, a, rid):
    if rid == "new": return {"title": "An offer of LoopVib", "tags": [], "place": {}, "facts": [["Who pays", "", "LoopVib: the store gets its whole price"]], "actions": [{"key": "add", "name": "Start this offer", "fields": [{"key": k, "name": n, "kind": t, "value": None} for k, n, t in OFFER_F]}]}
    x = db.get(S.ShopOffer, rid); s = db.get(ST, x.store_id) if x and x.store_id else None
    if not x: return None
    return {"title": x.name, "tags": [STATE.get(x.state, x.state)], "place": {"state": s.state_code, "district": s.district} if s else {}, "facts": [["Store", "", s.name if s else "LoopVib"], ["Code", "", x.code or "No code needed"], ["Gives", "", (_words(x.rule) or "") + (" free delivery" if x.rule.get("freeDelivery") else "")], ["Where", "", _scope(x.rule.get("scope"))], ["From an order of", "", money(x.rule.get("leastOrder"))], ["Until", "", {"at": x.until_at} if x.until_at else "Goes on"], ["Begins", "", {"at": x.from_at}], *([["Hours", "", say_hours(x.rule["hours"])]] if x.rule.get("hours") else []), *([["Days", "", ", ".join(x.rule["days"])]] if x.rule.get("days") else []), *([["Who pays", "", f"The stores {x.rule['storeBps'] / 100:g}%, LoopVib the rest"], ["Stores that said yes", "", sum(1 for y in (x.rule.get("said") or {}).values() if y[0])]] if x.rule.get("storeBps") else []), *([["Partner or campaign", "", x.rule["tag"]]] if x.rule.get("tag") else []), *([["Together with one offer of the other side", "", "Yes" if x.rule.get("joins") else "No"]] if SA.live(db, "shopTwoOffers") else []), ["Used", "", x.used], ["For one person", "", n if (n := B.per_person(x.rule, x.code)) else "No limit"]],
            "actions": [{"key": "yes", "name": "Yes, start it"}, {"key": "no", "name": "No"}] if x.state == "waiting" else [*([{"key": "alone", "name": "Only alone"} if x.rule.get("joins") else {"key": "join", "name": "Allow it together with one offer of the other side"}] if SA.live(db, "shopTwoOffers") and _joinable(x.rule) else []), {"key": "stop", "name": "Stop it"}] if x.state in ("live", "paused") else []}

def _tiers(t) -> list:
    try: return [[int(a) * 100, int(b) * 100] for a, b in (x.split("=") for x in str(t).split(",") if x.strip())]
    except ValueError: raise HTTPException(422, "Steps: like 500=50, 1000=120") from None

def _joinable(r: dict) -> bool: return not r.get("buy") and (r.get("for") or "shop") == "shop" and not r.get("freeDelivery") and not r.get("arrive") and not r.get("onlyFor")

@SA.act("offers")
def _offer_act(db, a, rid, action, reason, v):
    if action == "add":
        sc = {k: [y.strip() for y in str(v[k]).split(",") if y.strip()] for k in ("state", "city", "pin", "category", "zone", "service", "store", "person", "brand", "plan") if v.get(k)}; part = _int(v.get("storePart"), "The store's part"); rule = {k: n for k in ("amount", "bps", "most", "leastOrder", "perPerson", "budget") if (n := _int(v.get(k), k)) is not None} | {"freeDelivery": v.get("freeDelivery") is True, "scope": sc} | ({"groups": [y.strip() for y in str(v["groups"]).split(",") if y.strip()]} if v.get("groups") else {}) | ({"firstOnly": True} if v.get("firstOnly") is True else {}) | ({"for": "lift"} if v.get("lift") is True else {}) | {k: x for k, x in _read_more({"hours": v.get("hours"), "days": v.get("onDays")}).items()} | ({"storeBps": part * 100} if part is not None else {}) | ({"tag": str(v["tag"]).strip()} if v.get("tag") else {}) | ({"tiers": _tiers(v["tiers"])} if v.get("tiers") else {}); days = _int(v.get("days"), "Days"); start = PA.period("day", str(v["from"]).strip())[0] if v.get("from") else None; start = None if start and start <= M.now_ms() < start + SP.DAY else start
        if start and start < M.now_ms(): raise HTTPException(422, "An offer can't begin in the past")
        if miss := set(sc.get("store") or []) - set(db.scalars(select(ST.id).where(ST.id.in_(sc.get("store") or [])))): raise HTTPException(422, f"There is no store {sorted(miss)[0][:40]}")
        try: b = SP.OfferIn(name=str(v.get("name") or ""), text=str(v.get("text") or ""), code=v.get("code") or None, rule=rule, fromAt=start, untilAt=(start or M.now_ms()) + MO.whole(days, "Days", 1, 1100) * SP.DAY if days else None, mostUses=_int(v.get("mostUses"), "How many times"))
        except ValueError: raise HTTPException(422, "An offer needs a name, and a code has 3 to 24 letters and digits") from None
        x = SP.new_offer(db, b, None, "live"); from .code_desk import tell_shared; tell_shared(db, x); return {"said": "The stores are asked. It runs where they say yes" if part is not None else "It runs", "id": x.id}
    x = db.get(S.ShopOffer, rid, with_for_update=True)
    if action in ("join", "alone"):      # a store's offer and one of LoopVib on one bill: only when both are marked here
        if not SA.live(db, "shopTwoOffers") or x.state not in ("live", "paused") or not _joinable(x.rule): raise HTTPException(409, "Only a running offer that takes money off products can be used together")
        x.rule = {**{k: y for k, y in x.rule.items() if k != "joins"}, **({"joins": True} if action == "join" else {})}; return {"said": "It can be used together with one offer of the other side that is marked too" if action == "join" else "Only alone"}
    x.state = {"yes": "live", "no": "refused", "stop": "ended"}[action]; s = db.get(ST, x.store_id) if x.store_id else None
    if s: db.add(M.Notice(user_id=s.owner_id, kind="business", title={"yes": "Your offer runs", "no": "Your offer was not accepted", "stop": "Your offer was stopped"}[action], body=f"{x.name}" + ("" if action == "yes" else f". {reason}"), route="ShopStoreOffers", params={"id": s.id}))
    return {"said": "Saved"}

SP.router.include_router(router)

MC.LOOK |= {"shop.fee": "Shop, Fees: is this fee in the list, or ended, as asked?", "shop.walletback": "Shop, Wallets: is the money back in this person's wallet? It is given back once.", "shop.walletsent": "Shop, Wallets: is it still under To send back? If not, it is done. Never send it again before you looked.",
            "shop.sent": "Shop, Money to stores: is this reference written at the store's orders? Then it is done. Never send it again before you looked.", "shop.sentdriver": "Shop, Money to delivery people: is this reference written at their jobs? Then it is done. Never send it again before you looked.",
            "shop.drivercash": "Shop, Money to delivery people: is their cash less by this amount? Then it is written down. Never write it twice.", "shop.cashback": "Shop, Cash to pay back: does the order say who paid it back, and when? Then it is written down. Never pay the buyer again before you looked."}
