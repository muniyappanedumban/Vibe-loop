"""How much a store's plan carries: orders and bookings in each 30 days, and people who work in the store.

The numbers stand in the plan (ShopPlan.what) and are typed by the admin on Shop, Plans. Empty: no limit. No running plan, or a
store of our own: no limit here (whether a plan is needed at all is the older rule of shop_pay). Nothing that was taken is ever
stopped: an order, a booking or a person that is there already stays. Switch shopPlanLimits, OFF: nothing is counted."""
from __future__ import annotations
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA
ROUND = 30 * 86_400_000; U, PL = S.ShopPlanUse, S.ShopPlan
WHAT = {"orders": ("ordersMax", "Orders each 30 days", "orders"), "bookings": ("bookingsMax", "Bookings each 30 days", "bookings"), "staff": ("staffMax", "People who work in the store", "people in the store")}
OUT = {"orders": ("cancelled", "refused"), "bookings": ("cancelled", "no", "search")}


def is_on(db: Session) -> bool: return SA.live(db, "shopPlanLimits")

def running(db: Session, s: S.ShopStore) -> tuple[U, dict] | None:
    """The plan that runs now. One that was renewed early waits for its turn."""
    from .shop_pay import NOW, own
    if s.id in own(db): return None
    r = db.execute(select(U, PL).join(PL, PL.id == U.plan_id).where(U.owner_id == s.owner_id, U.store_id == s.id, PL.side == "store", U.state.in_(NOW), U.from_at <= M.now_ms()).order_by(U.from_at.desc()).limit(1)).first()
    return (r[0], r[1].what or {}) if r else None

def _used(db: Session, s: S.ShopStore, kind: str, since: int) -> int:
    if kind == "staff": return db.scalar(select(func.count()).select_from(S.ShopStaff).where(S.ShopStaff.store_id == s.id)) or 0
    if kind == "bookings": return db.scalar(select(func.count()).select_from(S.ShopBooking).where(S.ShopBooking.store_id == s.id, S.ShopBooking.at >= since, S.ShopBooking.state.notin_(OUT[kind]))) or 0
    P, O = S.ShopOrderPart, S.ShopOrder
    return db.scalar(select(func.count()).select_from(P).join(O, O.id == P.order_id).where(P.store_id == s.id, P.at >= since, O.way == "loopvib", P.state.notin_(OUT[kind]))) or 0

def of(db: Session, s: S.ShopStore, kind: str) -> dict | None:
    """None: no limit. Otherwise the limit, what is used, and when a new round begins."""
    if not is_on(db) or not (r := running(db, s)) or not isinstance(most := r[1].get(WHAT[kind][0]), int): return None
    n = max(0, M.now_ms() - r[0].from_at) // ROUND; since = r[0].from_at + n * ROUND
    return {"what": kind, "name": WHAT[kind][1], "most": most, "used": _used(db, s, kind, since), "newAt": None if kind == "staff" else since + ROUND, "_key": f"{r[0].id}:{kind}:{n}"}

def full(db: Session, s: S.ShopStore, kind: str, more: int = 1) -> bool: return bool((x := of(db, s, kind)) and x["used"] + more > x["most"])

def take(db: Session, s: S.ShopStore, kind: str, more: int = 1) -> bool:
    """Asked in the same transaction that adds it, under one lock for this store and kind (bookings hold the store's row, orders do not: never one lock for both), so two people at once never pass the limit. True: there is room. The owner is told once when the last one is used."""
    from .kvutil import insert_once
    if not is_on(db): return True
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"shopplan:{kind}:{s.id}"}); x = of(db, s, kind)
    if not x: return True
    if x["used"] + more > x["most"]: return False
    if kind != "staff" and x["used"] + more == x["most"] and insert_once(db, M.KV, ns="shop_plan_full", key=x["_key"], value={"at": M.now_ms()}):
        db.add(M.Notice(user_id=s.owner_id, kind="account", title=f"All {WHAT[kind][2]} of your plan are used", body=f"{s.name}: {x['most']} of {x['most']}. New ones come again when the next 30 days begin, or with a bigger plan", route="ShopPlans", params={"side": "store", "storeId": s.id}))
    return True

def shown(db: Session, s: S.ShopStore) -> list[dict]: return [{k: v for k, v in x.items() if k != "_key"} for kind in WHAT if (x := of(db, s, kind))]
def told(db: Session, what: dict) -> list[dict]: return [{"what": k, "most": what[f]} for k, (f, _n, _w) in WHAT.items() if isinstance(what.get(f), int)] if is_on(db) else []
