"""Every time and limit of the shop, in one list (owner 16 Dec 13:15: "timing also admin control, and completely everything"). No time is fixed in the code: ask rule().

    rule(db, "answerQuickMin", store=s)                       a whole number; None = the admin hasn't set it
    rule(db, "sendWithinH", place={"state": "TN", "district": "TN:salem"})
The closest value wins: the store, its plan, its kind, the city, the state, everyone, and then the starting value here.
A change works from the next order: whoever places an order, a job or a hold keeps the moment or the value it was made with, and does not ask again later.
The value for everyone stays where it was first kept: shop_base.NUMBERS in shop/settings, the days of shop_opening.SENDING in shop/sending, all others in shop/times."""
import re
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_opening as SO
from .kvutil import kv_lock

NS, KEY, ALL = "shop", "times", "IN"
# name: (start, smallest, biggest, unit, words, group). unit: min, hours, days, clock (minutes after midnight), count, yes (1 or 0)
TIMES: dict[str, tuple] = {
    "answerQuickMin": (5, 1, 120, "min", "Store answers a Quick order", "Orders"), "answerStandardH": (24, 1, 168, "hours", "Store answers other orders", "Orders"), "holdMin": (10, 1, 60, "min", "Product is held on the pay page", "Orders"),
    "reportDays": (7, 1, 90, "days", "Buyer reports a problem within", "Orders"), "problemAnswerH": (24, 1, 168, "hours", "Store answers a problem", "Orders"), "backInStockDays": (60, 1, 365, "days", "“Tell me when it is back” ends after", "Orders"),
    "slotMin": (60, 15, 240, "min", "Length of one delivery slot", "Grocery"), "slotFirst": (8 * 60, 0, 1439, "clock", "First delivery slot starts", "Grocery"), "slotLast": (21 * 60, 0, 1439, "clock", "Last delivery slot starts", "Grocery"),
    "slotDays": (2, 0, 14, "days", "Slots shown ahead", "Grocery"), "missSimilar": (1, 0, 1, "yes", "If missing: buyer may ask for a similar product", "Grocery"), "missCall": (1, 0, 1, "yes", "If missing: buyer may ask for a call", "Grocery"), "missRemove": (1, 0, 1, "yes", "If missing: buyer may ask to leave it out", "Grocery"),
    "giftMin": (100, 10, 10_000, "count", "Smallest gift card (₹)", "Gifts"), "giftMax": (5000, 100, 100_000, "count", "Largest gift card (₹)", "Gifts"),
    "giftDays": (365, 30, 3650, "days", "A gift card lasts", "Gifts"), "giftPerDay": (5, 1, 50, "count", "Gift cards one person may send a day", "Gifts"),
    "returnDays": (7, 0, 60, "days", "Return without a fault within (when the product doesn't say)", "Orders"),
    "cartRemindH": (6, 1, 72, "hours", "Cart reminder after", "Orders"),
    "cartMost": (50, 5, 200, "count", "Different products in one cart", "Orders"), "codeTries": (5, 3, 10, "count", "Wrong codes before staff must help", "Orders"), "checkProducts": (1, 0, 1, "yes", "Staff check every new product first", "Orders"),
    "tip1": (20, 1, 2000, "count", "Thank-you choice 1 (₹)", "Delivery"), "tip2": (30, 1, 2000, "count", "Thank-you choice 2 (₹)", "Delivery"), "tip3": (50, 1, 2000, "count", "Thank-you choice 3 (₹)", "Delivery"), "tip4": (100, 1, 2000, "count", "Thank-you choice 4 (₹)", "Delivery"),   # shopDriverTips (19 Dec)
    "doorPhoto": (0, 0, 1, "yes", "Photo at the door is needed (proof of delivery)", "Delivery"),
    "jobAnswerSec": (30, 10, 300, "sec", "Delivery person answers a job", "Delivery"), "doorWaitMin": (5, 1, 60, "min", "Delivery person waits at the door", "Delivery"),
    "sendWithinH": (2, 1, 168, "hours", "Parcel is sent within", "Courier and post"), "sendLast": (18 * 60, 0, 1439, "clock", "Last sending time of the day", "Courier and post"), "sendNext": (11 * 60, 0, 1439, "clock", "After that, next working day by", "Courier and post"),
    "sendRemindMin": (30, 5, 720, "min", "RAJI reminds the store before", "Courier and post"), "courierLookMin": (30, 30, 1440, "min", "Look for new courier steps at most every", "Courier and post"),
    "storeDays": (2, 0, 60, "days", "Store's money after delivery", "Money"), "driverDays": (2, 0, 60, "days", "Delivery person's money after delivery", "Money"), "creatorDays": (2, 0, 60, "days", "Creator's money after delivery", "Money"),
    "warningAnswerDays": (7, 1, 60, "days", "Answer to a warning", "Stores"), "paperRemindDays": (30, 1, 120, "days", "Paper reminder before the end", "Stores"), "freeDays": (7, 0, 365, "days", "Free time for a new store", "Stores"),
    "bookRemindMin": (60, 5, 2880, "min", "Reminder before a booked visit", "Stores"),
    "printKeepH": (0, 0, 168, "hours", "Printed file is deleted after collecting, hours", "Stores"),
}
# the numbers of other files appear here by themselves; their own limits count
def _join() -> None:
    """Looked at again at each use: a file that is loaded after this one brings its numbers later."""
    for k, (d, lo, hi, w) in B.NUMBERS.items():
        if k not in _JOINED: _JOINED.add(k); TIMES[k] = (d, lo, hi, *(TIMES[k][3:] if k in TIMES else ("yes" if (lo, hi) == (0, 1) else "count", w, "Orders")))
_JOINED: set[str] = set(); _join()
more = _join      # the name other files call
UNIT = {"sec": "seconds", "min": "minutes", "hours": "hours", "days": "days", "clock": "", "count": "", "yes": ""}

def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return r.value if r and isinstance(r.value, dict) else {}
def _home(name: str) -> str: return "settings" if name in B.NUMBERS else SO.SEND if name in SO.SENDING else KEY
def _good(name: str, v) -> bool: return isinstance(v, int) and not isinstance(v, bool) and TIMES[name][1] <= v <= TIMES[name][2]
def everyone(db: Session, name: str) -> int | None:
    _join()
    v = _kv(db, _home(name)); v = (v.get(ALL) or {}) if _home(name) == KEY else v; return v[name] if _good(name, v.get(name)) else TIMES[name][0]

def _keys(db: Session, store: S.ShopStore | None, place: dict | None) -> list[str]:
    p = place or {}; state, city = (store.state_code, store.district) if store else (p.get("state"), p.get("district")); out = []
    if store:
        out = [f"store:{store.id}"]; now = M.now_ms()
        plan = db.scalar(select(S.ShopPlanUse.plan_id).where(S.ShopPlanUse.store_id == store.id, S.ShopPlanUse.state.in_(("trial", "live", "grace")), S.ShopPlanUse.from_at <= now).order_by(S.ShopPlanUse.from_at.desc()).limit(1))
        out += ([f"plan:{plan}"] if plan else []) + ([f"kind:{store.kind}"] if store.kind else [])
    return [*out, *(k for k in (city, state) if k)]

def near(db: Session, name: str, store: S.ShopStore | None = None, place: dict | None = None) -> int | None:
    """Only a value set for this store, its plan, its kind or its place; None when there is none."""
    own = _kv(db, KEY); mine = {k: v for k, v in own.items() if k != ALL and isinstance(v, dict) and name in v}
    if mine and (store is not None or place):
        for k in _keys(db, store, place):
            if k in mine and _good(name, mine[k][name]): return mine[k][name]
    return None

def rule(db: Session, name: str, store: S.ShopStore | None = None, place: dict | None = None) -> int | None:
    _join(); n = near(db, name, store, place); return everyone(db, name) if n is None else n

def words(name: str, v: int | None) -> str:
    if v is None: return "Not set"
    u = TIMES[name][3]
    return f"{v // 60 % 12 or 12}{f':{v % 60:02}' if v % 60 else ''} {'am' if v < 720 else 'pm'}" if u == "clock" else ("Yes" if v else "No") if u == "yes" else "Straight away" if name == "printKeepH" and v == 0 else f"{v} {UNIT[u][:-1] if v == 1 and UNIT[u] else UNIT[u]}".strip()

# ---------------------------------------------------------------- the desk
WHO = [["everyone", "Everyone"], ["kind", "One kind of store"], ["place", "A state or city"], ["plan", "A plan"], ["store", "One store"]]
def _who(db: Session, k: str) -> str:
    a, _, b = k.partition(":")
    if a == "store": s = db.get(S.ShopStore, b); return f"Store: {s.name if s else b}"
    if a == "plan": p = db.get(S.ShopPlan, b); return f"Plan: {p.name if p else b}"
    if a == "kind": return f"Kind: {b}"
    return (SA._names(db, k) or {}).get("name", k)

@SA.desk("times", "All times in one place", area="config", group="Switches", by_place=False)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    _join()
    own = _kv(db, KEY); n = {k: sum(1 for w, v in own.items() if w != ALL and isinstance(v, dict) and k in v) for k in TIMES}; groups = list(dict.fromkeys(t[5] for t in TIMES.values()))
    return {"note": "A change works from the next order, never on one already placed.", "tabs": [["", "All"], *([g, g] for g in groups)], "head": ["What", "For everyone", "Starts at", "Own values"],
            "rows": [{"id": k, "cells": [t[4], words(k, everyone(db, k)), words(k, t[0]), n[k] or ""]} for k, t in TIMES.items() if q.q.lower() in t[4].lower() and q.tab in ("", t[5])], "next": None}

@SA.one("times")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    _join()
    if rid not in TIMES: return None
    t = TIMES[rid]; own = _kv(db, KEY); near = [(k, v[rid]) for k, v in own.items() if k != ALL and isinstance(v, dict) and rid in v]; unit = t[3]; now = everyone(db, rid)
    f = {"key": "value", "name": "Time" if unit == "clock" else "Yes or no" if unit == "yes" else UNIT[unit].capitalize() or "How many", "note": f"{words(rid, t[1])} to {words(rid, t[2])}" if unit != "yes" else "", "must": True,
         **({"kind": "time", "value": f"{now // 60:02}:{now % 60:02}"} if unit == "clock" else {"kind": "choice", "value": str(now), "choices": [["1", "Yes"], ["0", "No"]]} if unit == "yes" else {"kind": "number", "value": now})}
    who = {"key": "who", "name": "For", "kind": "choice", "value": "everyone", "choices": WHO, "must": True}; which = {"key": "which", "name": "Which one", "kind": "text", "value": None, "note": "Empty for everyone. TN, TN:salem, a kind's code, or the number of a plan or store"}
    return {"title": t[4], "tags": [t[5]], "place": {}, "facts": [["For everyone", "", words(rid, now)], ["Starts at", "", words(rid, t[0])], *([_who(db, k), "Own value", words(rid, v)] for k, v in near)],
            "actions": [{"key": "set", "name": "Change", "fields": [f, who, which]}, *([{"key": "same", "name": "Take an own value away", "fields": [{**who, "value": "store", "choices": WHO[1:]}, {**which, "must": True}]}] if near else [])]}

def _target(db: Session, v: dict) -> str:
    who, which = v.get("who") or "everyone", str(v.get("which") or "").strip()
    if who == "everyone":
        if which: raise HTTPException(422, "Choose who it is for, or leave the last line empty")
        return ALL
    if who == "place" and SA.KEY.match(which) and which != ALL and not which.startswith("store:") and SA._names(db, which): return which
    if who in ("store", "plan") and db.get({"store": S.ShopStore, "plan": S.ShopPlan}[who], which): return f"{who}:{which}"
    if who == "kind" and re.fullmatch(r"[a-z0-9._-]{2,40}", which) and (which in ("home_help", "home_cook", "home_guide") or db.get(S.ShopKind, which) or db.scalar(select(S.ShopStore.id).where(S.ShopStore.kind == which).limit(1))): return f"kind:{which}"
    raise HTTPException(422, "We can't find that one")

def act_set(db: Session, rid: str, x) -> None:
    """The value for everyone, kept where it was first kept."""
    if not _good(rid, x): raise HTTPException(422, f"{TIMES[rid][4]}: {words(rid, TIMES[rid][1])} to {words(rid, TIMES[rid][2])}")
    r = kv_lock(db, NS, h := _home(rid)); own = r.value or {}
    r.value = {**own, ALL: {**(own.get(ALL) or {}), rid: x}} if h == KEY else {**own, rid: x}; db.flush()      # several in one go: the next one reads the row again

@SA.act("times")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    _join(); k = _target(db, v); t = TIMES[rid]
    if action == "same":
        r = kv_lock(db, NS, KEY); own = {**(r.value or {})}
        if rid not in (own.get(k) or {}) or k == ALL: raise HTTPException(404, "It has no own value")
        left = {n: x for n, x in own[k].items() if n != rid}; own.pop(k)
        r.value = {**own, **({k: left} if left else {})}; return {"said": "It follows the others again"}
    x = v.get("value")
    if t[3] == "clock" and isinstance(x, str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x): x = int(x[:2]) * 60 + int(x[3:])
    if t[3] == "yes" and x in ("0", "1"): x = int(x)
    if not _good(rid, x): raise HTTPException(422, f"{t[4]}: {words(rid, t[1])} to {words(rid, t[2])}")
    if k == ALL: act_set(db, rid, x)
    else: r = kv_lock(db, NS, KEY); r.value = {**(r.value or {}), k: {**((r.value or {}).get(k) or {}), rid: x}}
    return {"said": "Saved. It works from the next order"}
