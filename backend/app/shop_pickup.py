"""Collecting at the store (owner 27 Dec, section 7; shopPickupPlan, OFF). The way "collect", its code and its steps stay as they are (shop_orders, routes_shop_store); this adds:
  the store's own pickup hours (settings.pickupHours, inside the opening hours), a fee the admin may set (kind "pickup" of shop_money, empty = nothing is taken; never a delivery fee),
  "Ready, come and collect" with the place, a reminder before the chosen time and one for an order that was not fetched, the store's list, and a report.
OFF: the hours, the fee, the words and the reminders are not used; the list and the report stay readable for orders that were made."""
from datetime import datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_days as SD, shop_orders as OR, shop_times as T
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import audit, current_user

PART, NS = "shopPickupPlan", "shop_collect"; router = APIRouter(tags=["shop"]); WRITE = write_limit("shop"); O, P, ST = S.ShopOrder, S.ShopOrderPart, S.ShopStore
SA.PARTS.setdefault(PART, ("Collecting, planned", "Own pickup hours, a fee you may set, \"Ready, come and collect\", reminders and a pickup list for the store.", "Ways to deliver"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop15", "normal", [SA.MASTER, "shopSelfPickup"]))
T.TIMES.update({"collectRemindMin": (30, 0, 1440, "min", "Reminder before the time to collect (0: none)", "Orders"), "collectLateH": (24, 0, 336, "hours", "Reminder for a ready order nobody collected, after (0: none)", "Orders")})

def hours(db: Session, s: ST, d) -> list | bool | None:
    h = (s.settings or {}).get("pickupHours") or {}
    if not h or not SD.here(db, PART, s): return None
    return True if d is None else h.get(B.DAYS[d.weekday()], [])
SD.WAY_HOURS["collect"] = hours

def words(db: Session, o: O, p: P, s: ST, to: str) -> tuple | None:
    """The code is never in a notice; it is on the order's page."""
    if to != "packed" or p.service != "collect" or not SA.live(db, PART): return None
    return "Ready, come and collect", f"has it ready{f' at {s.address}' if s.address and s.kind != 'home_food' else ''}. Show the code of the order"
OR.WORDS.append(words)

def sweep(db: Session, now: int | None = None) -> int:
    """Each reminder once. The mark holds no name and goes with the part."""
    from .kvutil import kv_lock
    if not SA.live(db, PART): return 0
    now = now or M.now_ms(); n = 0; most = T.TIMES["collectRemindMin"][2] * B.MIN; base = (P.service == "collect", O.pay_state.in_(("none", "paid", "back_part")))
    soon = select(P.id, P.store_id).join(O, O.id == P.order_id).where(*base, P.state.in_(("accepted", "packed")), O.later_at > now, O.later_at <= now + most).order_by(O.later_at).limit(500)
    old = select(P.id, P.store_id).join(O, O.id == P.order_id).where(*base, P.state == "packed", P.state_at <= now - B.HOUR).order_by(P.state_at.desc()).limit(500); done = {k for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS)) if (v or {}).get("late")}
    todo = [(i, sid, "soon") for i, sid in db.execute(soon)] + [(i, sid, "late") for i, sid in db.execute(old) if i not in done]
    for pid, sid, what in todo:
        s = db.get(ST, sid); r = B.rule(db, "collectRemindMin" if what == "soon" else "collectLateH", s)
        if not r or not SD.here(db, PART, s): continue
        k = kv_lock(db, NS, pid, {}); p = db.get(P, pid, populate_existing=True); o = db.get(O, p.order_id); v = dict(k.value or {})
        ok = p.state in ("accepted", "packed") and o.later_at <= now + r * B.MIN if what == "soon" else p.state == "packed" and p.state_at <= now - r * B.HOUR
        if v.get(what) or not ok or not o.buyer_id: db.commit(); continue
        k.value = {**v, what: now}
        if what == "soon": B.tell(db, o.buyer_id, "Soon time to collect", f"{o.number}: {s.name}. {'It is ready' if p.state == 'packed' else 'It is being made'}", "ShopOrder", o.id)
        else:
            B.tell(db, o.buyer_id, "Your order waits for you", f"{o.number}: {s.name} still has it", "ShopOrder", o.id)
            for uid in B.people_of(db, s, "orders"): B.tell(db, uid, "Not collected yet", o.number, "ShopStoreOrders", s.id)
        db.commit(); n += 1
    db.commit(); return n
OR.SWEEPS.append(sweep)
def _over(db: Session, o, p, was: str, to: str) -> None:
    if to in S.OVER and p.service == "collect" and (r := db.get(M.KV, (NS, p.id))): db.delete(r)
OR.ON_MOVE.append(_over)

class HoursIn(BaseModel): hours: dict | None = None
def my_hours(s: ST) -> dict: return {"hours": (s.settings or {}).get("pickupHours") or None}
@router.put("/shop/stores/{sid}/pickup-hours")
def put_hours(sid: str, b: HoursIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """None or nothing filled in: the whole time the store is open."""
    s = B.store_of(db, u, sid[:40], "manager", lock=True); B.need(db, u, PART, s); h = {k: v for k, v in B.check_hours(b.hours or {}).items() if v}; keep = {k: v for k, v in (s.settings or {}).items() if k != "pickupHours"}
    s.settings = {**keep, **({"pickupHours": h} if h else {})}; audit(db, u.handle, "shop.pickup.hours", s.id); db.commit(); return my_hours(s)

@router.get("/shop/stores/{sid}/pickups")
def pickups(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What waits to be collected, by the time it is for. The code is asked at the counter as always; it is never in this list."""
    from .routes_shop_store import part_json
    s = B.store_of(db, u, sid[:40], "orders"); B.need(db, u, PART, s); now = M.now_ms(); late = (B.rule(db, "collectLateH", s) or 0) * B.HOUR
    rows = db.execute(select(P, O).join(O, O.id == P.order_id).where(P.store_id == s.id, P.service == "collect", P.state.in_(("accepted", "packed")), O.way != "outside", O.pay_state.in_(("none", "paid", "back_part"))).order_by(P.at).limit(200)).all()
    items = [{**part_json(db, o, p, s, u), "ready": p.state == "packed", "waiting": p.state == "packed" and bool(late) and now - p.state_at >= late} for p, o in rows]; items.sort(key=lambda x: (x["laterAt"] or x["at"], x["id"]))
    return {"items": items, "ready": sum(x["ready"] for x in items), "late": sum(x["waiting"] for x in items), **my_hours(s)}

def report(db: Session, a: int, b: int, store: ST | None, near) -> list[dict]:
    """One row for each day and store. How long it waited is only counted where both times are known."""
    from .shop_reports import _all
    q = select(P, ST).join(ST, ST.id == P.store_id).join(O, O.id == P.order_id).where(P.service == "collect", O.way != "outside", O.pay_state.not_in(("waiting", "failed")), P.at >= a, P.at < b).order_by(P.at)
    if store: q = q.where(P.store_id == store.id)
    if near is not None: q = q.where(near)
    out: dict = {}
    for p, s in _all(db, q):
        day = datetime.fromtimestamp(p.at / 1000, B.IST).date().isoformat(); r = out.setdefault((day, s.id), {"day": day, "store": s.name, "orders": 0, "collected": 0, "missed": 0, "amount": 0, "_w": []}); st = {x["to"]: x["at"] for x in p.steps or []}; r["orders"] += 1
        if p.state == "delivered":
            r["collected"] += 1; r["amount"] += sum(l["gross"] for l in (p.quote or {}).get("extra") or [] if l["kind"] == "pickup")
            if st.get("packed") and st.get("delivered"): r["_w"].append(max(0, st["delivered"] - st["packed"]) // B.MIN)
        elif p.state == "cancelled" and "packed" in st: r["missed"] += 1
    return [{**{k: v for k, v in r.items() if k != "_w"}, "waited": str(sum(r["_w"]) // len(r["_w"])) if r["_w"] else None} for r in out.values()]
