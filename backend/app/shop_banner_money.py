"""Prices, packages and plan benefits of shop banners (owner's yes, 16 Dec; places and bookings: vibeloop3's shop_banners). India, rupees. No price is filled in: unset = "No price yet", and it can't be booked.
A price is a fee rule of the kind "banner" (shop_fee_rules, ended and never changed): an amount for a day, week, month, 1,000 views, a tap, or a package, for a place, size, video, area, kind, store level or one store. The closest rule wins.
Store levels are the store's plans (Silver, Gold: shop_plans.what.level), with banner days each 30 days. A booking that fits in them costs nothing and is never charged again.

  quote(db, store, slot=, size=, video=, kind=, area=, from_at=, until_at=, unit=, count=, package=)   use(db, b)   pay(db, u, b)   back(db, b, why)   stopped(db, b, why)
  GET /shop/stores/{id}/level      the level, what is left in it, the packages"""
from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import makerchecker as MC, models as M, models_shop as S, shop_admin as SA, shop_money as MO, shop_pay as SP
from .db import get_db
from .kvutil import kv_lock
from .security import audit, current_user

R, U, PL = S.ShopFeeRule, S.ShopPlanUse, S.ShopPlan; router = APIRouter(tags=["shop-money"])
UNITS = {"day": "a day", "week": "a week", "month": "a month", "views": "for 1,000 views", "taps": "a tap", "pack": "a package"}
BEN = "shop_benefit"      # KV, key = the plan use and its 30 days: {booking: days}
ROUND = 30 * SP.DAY

def level_of(db: Session, s: S.ShopStore | None) -> tuple[U | None, dict]:
    cur = SP.plan_now(db, s.owner_id, "store", s.id) if s else None; return cur, (db.get(PL, cur.plan_id).what or {}) if cur else {}

def _round(cur: U, at: int) -> tuple[str, int]:
    n = max(0, at - cur.from_at) // ROUND; return f"{cur.id}:{n}", cur.from_at + (n + 1) * ROUND
def days_of(a: int, b: int) -> int: return max(1, -(-(b - a) // SP.DAY))
def left(db: Session, cur: U | None, what: dict, at: int) -> int:
    r = db.get(M.KV, (BEN, _round(cur, at)[0])) if cur and what.get("bannerDays") else None
    return max(0, (what.get("bannerDays") or 0) - sum((r.value or {}).values() if r else ())) if cur else 0

def quote(db: Session, store: S.ShopStore | None, *, slot: str, size: str = "", video: bool = False, kind: str | None = None, area: str = "IN", from_at: int, until_at: int, unit: str, count: int | None = None, package: str | None = None) -> dict:
    """{price, gst, total, inPlan, why, lines, days}. price: before GST. None: not set. count: views or taps that are bought. package: its id."""
    if until_at <= from_at: raise HTTPException(422, "It ends before it starts")
    days = days_of(from_at, until_at); cur, what = level_of(db, store); out = {"price": None, "gst": None, "total": None, "inPlan": False, "why": "No price yet", "lines": [], "days": days}
    if cur and cur.until_at >= until_at and unit not in ("views", "taps", "pack") and days <= left(db, cur, what, from_at) and (not video or what.get("bannerVideo")) and (not what.get("bannerSlots") or slot in what["bannerSlots"]):
        return {**out, "price": 0, "gst": 0, "total": 0, "inPlan": True, "why": f"In your {what.get('level') or 'plan'}", "lines": [{"name": f"{days} banner days in your plan", "amount": 0}]}
    st, _, dist = area.partition(":"); where = {**(SP.where_of(store, store.owner_id, cur.plan_id if cur else None) if store else {}), "level": what.get("level"), "slot": slot, "size": size, "media": "video" if video else "picture", "area": [area, st, "IN"]}
    for k, v in (("category", kind), ("state", st if st != "IN" else None), ("city", area if dist else None)): where.pop(k, None); where |= {k: v} if v else {}      # the banner's own area and kind, not the store's
    rs = [x for x in SP.rules(db) if x["kind"] == "banner"]; now = M.now_ms()
    if unit == "pack":
        r = next((x for x in rs if x["id"] == package and MO.fits({k: v for k, v in (x.get("scope") or {}).items() if k != "unit"}, where)), None)
        if not r or not r.get("on"): raise HTTPException(404, "This package is not there any more")
        if days > (r.get("days") or 0): raise HTTPException(409, f"This package is for {r.get('days') or 0} days")
        n, l, name = 1, MO.line([{**r, "scope": {}}], "banner", {}, now), r.get("name") or "Package"
    else:
        if unit in ("views", "taps") and not count: raise HTTPException(422, "How many?")
        n = {"day": days, "week": -(-days // 7), "month": -(-days // 30), "dates": days, "views": count or 0, "taps": count or 0}.get(unit)
        if n is None: raise HTTPException(422, "Day, week, month, own dates, views, taps or a package")
        u = "day" if unit == "dates" else unit; MO.whole(n, "How many", 1, 100_000_000); r = MO.pick(rs, "banner", {**where, "unit": u}, now); name = f"{n} × {UNITS[u]}" if u != "views" else f"{n:,} views"
        if r and (r.get("scope") or {}).get("unit") not in (u, [u]): r = None      # a rule that doesn't say its unit is no price
        total = MO.half_up((r.get("amount") or 0) * n, 1000 if u == "views" else 1) if r and r.get("amount") is not None else None; l = MO.line([{**r, "scope": {}, "amount": MO.whole(total, "Price")}], "banner", {}, now) if total is not None else None
    if not l or l.get("notSet"): return out
    return {**out, "price": l["gross"] - l["tax"], "gst": l["tax"], "total": l["gross"], "why": "", "rule": l["rule"], "gstBps": l["bps"], "lines": [{"name": name, "amount": l["gross"] - l["tax"]}, *([{"name": f"GST {l['bps'] / 100:g}%", "amount": l["tax"]}] if l["tax"] else [])]}

def use(db: Session, b: S.ShopBanner) -> None:
    """The booking takes its days from the plan, once. 409 when they were used in between."""
    s = db.get(S.ShopStore, b.store_id); cur, what = level_of(db, s); SP.lock(db, f"benefit:{b.store_id}"); n = days_of(b.from_at, b.until_at)
    if not cur: raise HTTPException(409, "Your plan has ended")
    r = kv_lock(db, BEN, _round(cur, b.from_at)[0])
    if b.id in (r.value or {}): return
    if n > left(db, cur, what, b.from_at): raise HTTPException(409, "Your plan has no banner days left for this time")
    r.value = {**(r.value or {}), b.id: n}; b.in_plan, b.price, b.pay_state = True, 0, "plan"; b.quote = {**(b.quote or {}), "benefit": r.key}; db.flush()

def pay(db: Session, u: M.User, b: S.ShopBanner) -> dict:
    """The payment page of a booking, for the price it was booked with."""
    n = (b.quote or {}).get("total")
    if b.person_id != u.id or b.in_plan or not n or b.pay_state == "paid": raise HTTPException(409, "There is nothing to pay here")
    from .routes_money import create_order
    r = create_order(db, u, kind="shop_banner", ref_id=b.id, creator_id=None, amount=n, currency="INR", provider=None, description="LoopVib shop banner", on_created=lambda o: setattr(b, "pay_order_id", o.id))
    return {"payUrl": r["payUrl"], "orderId": r["orderId"], "testMode": r["testMode"]}

def on_paid(db: Session, o: M.Order) -> None:
    """From the verified payment path only (shop_pay.on_paid)."""
    try: from .shop_banners import paid
    except ImportError: paid = None
    if not paid or not db.get(S.ShopBanner, o.ref_id): SP.start_refund(db, o.id, o.amount, "Banners can't be booked now"); return      # no banner: never a failing webhook
    paid(db, o.ref_id, o.id)

def _refund(db: Session, b: S.ShopBanner, n: int, why: str) -> None:
    if SP.start_refund(db, b.pay_order_id, n, f"Banner. {why}"): b.pay_state = "back_all" if n >= (b.quote or {}).get("total", 0) else "back_part"; b.quote = {**b.quote, "back": n}

def back(db: Session, b: S.ShopBanner, why: str) -> None:
    """Full, refused, or cancelled in time: all of it goes back, and used plan days too. Safe to call twice."""
    q = b.quote or {}
    if b.in_plan and q.get("benefit") and not q.get("back"):
        r = kv_lock(db, BEN, q["benefit"]); r.value = {k: v for k, v in (r.value or {}).items() if k != b.id}; b.quote = {**q, "back": 0, "benefitBack": True}; b.pay_state = "none"
    elif b.pay_order_id and b.pay_state not in ("back_all", "back_part"): _refund(db, b, q.get("total") or 0, why)
    db.flush()

def may_cancel(db: Session, b: S.ShopBanner) -> bool:
    """After staff said yes and before it starts: only while the admin's hours are left. Not set: no."""
    h = SP.settings(db)["bannerCancelHours"]; return h is not None and M.now_ms() <= b.from_at - h * 3_600_000

def stopped(db: Session, b: S.ShopBanner, why: str) -> int:
    """The store stops a running banner: the admin's share of the whole days that are left. Not set: nothing."""
    bps = SP.settings(db)["bannerStopBps"]; q = b.quote or {}; total = q.get("total") or 0
    if not bps or b.in_plan or b.pay_state != "paid" or not total: return 0
    n = MO.half_up(total * max(0, (b.until_at - max(M.now_ms(), b.from_at)) // SP.DAY) * bps, days_of(b.from_at, b.until_at) * 10_000); n = min(n, total)
    if n: _refund(db, b, n, why); db.flush()
    return n

def packages(db: Session, s: S.ShopStore | None) -> list[dict]:
    _, what = level_of(db, s); now = M.now_ms(); out = []; who = {**(SP.where_of(s, s.owner_id) if s else {}), "level": what.get("level")}
    for x in SP.rules(db):
        sc = x.get("scope") or {}
        if x["kind"] != "banner" or sc.get("unit") not in ("pack", ["pack"]) or not x.get("on") or not MO.fits({k: v for k, v in sc.items() if k in ("store", "level", "person", "brand")}, who): continue
        l = MO.line([{**x, "scope": {}}], "banner", {}, now)
        if l and not l.get("notSet"): out.append({"id": x["id"], "name": x.get("name") or "Package", "days": x.get("days"), "price": l["gross"] - l["tax"], "gst": l["tax"], "total": l["gross"], "slots": sc.get("slot"), "video": sc.get("media") in (None, "video", ["video"])})
    return out

@router.get("/shop/stores/{sid}/level")
def level(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .shop_base import store_of
    from .shop_plan_limits import shown
    s = store_of(db, u, sid, ("products", "accounts")); cur, what = level_of(db, s); now = M.now_ms()
    return {"level": what.get("level"), "until": cur.until_at if cur else None, "gives": what.get("lines") or [], "bannerDays": what.get("bannerDays") or 0, "bannerDaysLeft": left(db, cur, what, now), "newDaysAt": _round(cur, now)[1] if cur and what.get("bannerDays") else None, "limits": shown(db, s), "bannerVideo": bool(what.get("bannerVideo")), "packages": packages(db, s),
            "others": [{"id": p.id, "level": p.what["level"], "name": p.name, "price": p.price, "days": p.days, "gives": p.what.get("lines") or [], "bannerDays": p.what.get("bannerDays") or 0} for p in db.scalars(select(PL).where(PL.side == "store", PL.active.is_(True)).order_by(PL.pos, PL.id)) if (p.what or {}).get("level") and (not cur or p.id != cur.plan_id)]}


# ---------------------------------------------------------------- the desk
FOR = (("slot", "Places (their ids)"), ("size", "Sizes"), ("area", "Areas (IN, TN, TN:dharmapuri)"), ("category", "Kinds"), ("level", "Store levels"), ("store", "Stores"))

@SA.desk("banner-prices", "Banner prices", area="shop_money", group="Plans and fees", by_place=False)
def _read(db, a, q):
    from .shop_pay_desks import _scope, money
    now = M.now_ms(); rs = [x for x in db.scalars(select(R).where(R.kind == "banner").order_by(R.at.desc()).limit(1000)) if q.tab == "ended" or not x.until_at or x.until_at > now]
    u = lambda x: (x.rule.get("scope") or {}).get("unit"); rest = lambda x: _scope({k: v for k, v in (x.rule.get("scope") or {}).items() if k != "unit"})  # noqa: E731
    return {"head": ["What", "Price", "For", "From", "Until"], "rows": [{"id": "new", "cells": ["Add a price or a package", "", "", "", ""]}, *({"id": x.id, "cells": [f"{x.rule['name']}, {x.rule['days']} days" if x.rule.get("name") else UNITS.get(u(x), ""), money(x.rule.get("amount")), rest(x), {"at": x.from_at}, {"at": x.until_at} if x.until_at else ""]} for x in rs if not q.q or q.q.lower() in (rest(x) + str(x.rule.get("name"))).lower())][:q.limit], "next": None, "tabs": [["", "Now"], ["ended", "Ended too"]]}

@SA.one("banner-prices")
def _one(db, a, rid):
    from .shop_pay_desks import _scope, money
    if rid == "new":
        return {"title": "A new price or package", "tags": [], "place": {}, "facts": [], "actions": [{"key": "add", "name": "Add it", "fields": [{"key": "unit", "name": "The price is for", "kind": "choice", "choices": [[k, n] for k, n in UNITS.items()], "value": None}, {"key": "amount", "name": "Price", "kind": "paise", "value": None}, {"key": "gstBps", "name": "GST, hundredths of a percent", "kind": "number", "value": None}, {"key": "gstOnTop", "name": "GST comes on top", "kind": "switch", "value": False},
                {"key": "media", "name": "Pictures or videos", "kind": "choice", "choices": [["", "Both"], ["picture", "Pictures"], ["video", "Videos"]], "value": ""}, *({"key": f"for_{k}", "name": n, "note": "Empty: all. Several with commas", "kind": "text", "value": None} for k, n in FOR), {"key": "name", "name": "Name of the package", "kind": "text", "value": None}, {"key": "days", "name": "Days in the package", "kind": "number", "value": None}]}]}
    x = db.get(R, rid)
    return {"title": x.rule.get("name") or "Banner price", "tags": [], "place": {}, "facts": [["Price", "", money(x.rule.get("amount"))], ["For", "", _scope(x.rule.get("scope"))], ["From", "", {"at": x.from_at}]], "actions": [] if x.until_at else [{"key": "end", "name": "End it now", "note": "Banners that are booked keep their price"}]} if x and x.kind == "banner" else None

@SA.act("banner-prices")
def _act(db, a, rid, action, reason, v):
    from .shop_pay_desks import _int
    if (g := MC.gate(db, a, "commission", "shop.bannerprice", {"rid": rid, "action": action, "reason": reason, "values": v}, 0, f"banner price: {action}. {reason}")): return g
    now = M.now_ms()
    if action == "end":
        x = db.get(R, rid, with_for_update=True)
        if not x or x.kind != "banner" or x.until_at: raise HTTPException(409, "It has ended already")
        x.until_at, x.ended_by = now, a.id; return {"said": "Ended"}
    if v.get("unit") not in UNITS: raise HTTPException(422, "What is the price for?")
    sc = {k: [y.strip() for y in str(v[f"for_{k}"]).split(",") if y.strip()] for k, _ in FOR if v.get(f"for_{k}")} | {"unit": v["unit"]} | ({"media": v["media"]} if v.get("media") in ("picture", "video") else {})
    r = {"on": True, "scope": sc, "amount": MO.whole(_int(v.get("amount"), "Price"), "Price"), "gstOnTop": v.get("gstOnTop") is True} | ({"gstBps": n} if (n := _int(v.get("gstBps"), "GST")) is not None else {})
    if v["unit"] == "pack":
        r |= {"name": str(v.get("name") or "").strip()[:60], "days": MO.whole(_int(v.get("days"), "Days"), "Days in the package", 1, 1100)}
        if len(r["name"]) < 2: raise HTTPException(422, "A package needs a name")
    MO.check_rule({**r, "kind": "banner"}); x = R(kind="banner", rule=r, from_at=now, by_id=a.id); db.add(x); db.flush(); return {"said": "Added", "id": x.id}

@MC.register("shop.bannerprice")
def _yes(db, p, approver):
    out = _act(db, approver, p["rid"], p["action"], p["reason"], p["values"]); audit(db, approver.handle, f"shop.banner-prices.{p['action']}", f"{p['rid']}: {p['reason']}"); db.commit(); return out

SP.router.include_router(router)

MC.LOOK["shop.bannerprice"] = "Shop, Banner prices: is this price in the list, or ended, as asked?"
