"""Slots that are really free (owner 27 Dec, sections 8 and 47; shopSlotPlan, OFF). Adds to shop_orders.slots/slot_ok, which stay as they are while this is OFF.
A slot is offered only inside the opening times of that date and way (shop_days.hours_on), not too late (cut-off), not too far ahead, and while it has a place left.
How many orders one slot takes is set for each way under All times (for everyone, a kind, a place or one store) or for one date under Special days; empty = no limit, as before.
The last place is counted under a lock of store, way and slot, so two buyers at once never both get it."""
from datetime import datetime, timedelta
from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_days as SD, shop_times as T
from .config_resolver import BASE
from .feature_registry import META

PART = "shopSlotPlan"; O, P = S.ShopOrder, S.ShopOrderPart
SA.PARTS.setdefault(PART, ("Slots that are really free", "Slots leave out closed times and full ones. When one is full, the next free one is offered.", "Ways to buy"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop15", "normal", [SA.MASTER]))
MOST = {"collect": "slotMostCollect", "quick": "slotMostQuick", "standard": "slotMostStandard", "courier": "slotMostCourier"}
T.TIMES.update({"slotCutMin": (60, 0, 10_080, "min", "Order at the latest, before a slot begins", "Grocery"), "laterDays": (30, 1, 180, "days", "Order for later, at most ahead", "Orders"),
                **{k: (None, 0, 10_000, "count", f"Most orders in one slot: {B.NAMES[w]}", "Grocery") for w, k in MOST.items()}})

def on(db: Session, s) -> bool: return db is not None and isinstance(s, S.ShopStore) and SD.here(db, PART, s)
def _day(at: int): return datetime.fromtimestamp(at / 1000, B.IST)
def _zero(d) -> int: return int(datetime(d.year, d.month, d.day, tzinfo=B.IST).timestamp() * 1000)
def grid(db: Session, s: S.ShopStore) -> tuple | None: g = tuple(B.rule(db, k, s) for k in ("slotMin", "slotFirst", "slotLast")); return None if None in g else g
def window(db: Session, s: S.ShopStore, at: int) -> tuple[int, int]:
    """The slot this moment lies in: from, until."""
    n, f, _ = grid(db, s) or (60, 0, 1439); z = _zero(_day(at)); m = (at - z) // B.MIN; a = z + (f + (m - f) // n * n) * B.MIN; return a, a + n * B.MIN
def inside(db: Session, s: S.ShopStore, way: str, a: int, b: int) -> bool:
    """The whole time lies in the opening times of this way, also over midnight."""
    d = _day(a).date()
    for back in (0, 1):
        x = d - timedelta(days=back); z = _zero(x)
        if any(z + p * B.MIN <= a and b <= z + q * B.MIN for p, q in SD._spans(SD.hours_on(db, s, x, way))): return True
    return False
def cut_min(db: Session, s: S.ShopStore, way: str, at: int, rule: dict | None = None) -> int:
    r = rule if rule is not None else SD.day_rule(db, s, way, _day(at).date()) or {}; return r["cutoffMin"] if r.get("cutoffMin") is not None else B.rule(db, "slotCutMin", s) or 0
def most(db: Session, s: S.ShopStore, way: str, at: int, rule: dict | None = None) -> int | None:
    r = rule if rule is not None else SD.day_rule(db, s, way, _day(at).date()) or {}; return min((n for n in (r.get("most"), B.rule(db, MOST[way], s)) if n is not None), default=None)
def _live(sid: str, way: str): return (P.store_id == sid, P.service == way, P.state.not_in(("cancelled", "refused")), O.pay_state.not_in(("failed", "back_all")))
def taken(db: Session, sid: str, way: str, a: int, b: int) -> int:
    return db.scalar(select(func.count()).select_from(P).join(O, O.id == P.order_id).where(*_live(sid, way), O.later_at >= a, O.later_at < b)) or 0

def free(db: Session, s: S.ShopStore, way: str = "", days: int | None = None, lead: int = 0, first: bool = False, after: int = 0) -> list[dict]:
    """[{from, to, left}] of one way ("" = the store's own times). lead: minutes this cart needs more. first: only the next one."""
    if not (g := grid(db, s)): return []
    n, f, l = g; now = M.now_ms(); wait = max(now, s.paused_until or 0); far = min(B.rule(db, "slotDays", s) or 0 if days is None else days, B.rule(db, "laterDays", s) or 30); t0 = _day(now).date(); out = []
    if s.state != "open" or (s.settings or {}).get("paperEnded"): return []
    end = _zero(t0 + timedelta(days=far + 1)); used: dict = {}
    if way:
        for at, c in db.execute(select(O.later_at, func.count()).select_from(P).join(O, O.id == P.order_id).where(*_live(s.id, way), O.later_at >= now, O.later_at < end).group_by(O.later_at)): a = window(db, s, at)[0]; used[a] = used.get(a, 0) + c
    for k in range(far + 1):
        d = t0 + timedelta(days=k); z = _zero(d); r = SD.day_rule(db, s, way, d) or {}; spans = [(z + p * B.MIN, z + q * B.MIN) for x in (0, 1) for z in [_zero(d - timedelta(days=x))] for p, q in SD._spans(SD.hours_on(db, s, d - timedelta(days=x), way))]
        if not spans: continue
        late = now + max(cut_min(db, s, way, z, r), lead) * B.MIN; cap = most(db, s, way, z, r) if way else None
        for m in range(f, l + 1, n):
            a = z + m * B.MIN; b = a + n * B.MIN
            if a < late or a < wait or a <= after or not any(p <= a and b <= q for p, q in spans): continue
            left = None if cap is None else cap - used.get(a, 0)
            if left is None or left > 0:
                out.append({"from": a, "to": b, "left": left})
                if first: return out
    return out
def say(at: int) -> str:
    t, now = _day(at), datetime.now(B.IST); k = (t.date() - now.date()).days
    return f"{'today' if k == 0 else 'tomorrow' if k == 1 else f'on {t.day} {t:%B}'} at {t.hour % 12 or 12}:{t.minute:02d} {'am' if t.hour < 12 else 'pm'}"
def next_free(db: Session, s: S.ShopStore, way: str, lead: int = 0, after: int = 0) -> dict | None:
    """The next one after the time that was asked for; when there is none, the first of all."""
    n = max(7, B.rule(db, "slotDays", s) or 0); return next(iter((free(db, s, way, n, lead, True, after) if after else []) or free(db, s, way, n, lead, True)), None)
def full(db: Session, s: S.ShopStore, way: str, words: str, js: dict, lead: int = 0, code: str = "full", after: int = 0) -> HTTPException:
    from .shop_orders import _reply
    n = next_free(db, s, way, lead, after); return _reply(code, words + (f". The next free time is {say(n['from'])}" if n else ""), {**js, "nextSlot": {"store": s.id, "way": way, **n} if n else None})

def take(db: Session, s: S.ShopStore, way: str, at: int, js: dict, lead: int = 0) -> None:
    """Called while the order is made: the time counts, and there is a place. Held until the caller commits."""
    now = M.now_ms(); a, b = window(db, s, at); far = B.rule(db, "laterDays", s) or 30
    if at > now + far * B.DAY: raise HTTPException(422, f"Choose a time in the next {far} days")
    if at < now + max(cut_min(db, s, way, at), lead) * B.MIN: raise full(db, s, way, "It is too late to order for this time", js, lead, "late", at)
    if not inside(db, s, way, at, at + B.MIN): raise full(db, s, way, f"{s.name} is closed at that time", js, lead, "closed", at)
    cap = most(db, s, way, at)
    if cap is None: return
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"shopslot:{s.id}:{way}:{a}"})
    if taken(db, s.id, way, a, b) >= cap: raise full(db, s, way, f"{s.name} has all the orders it can take for this time", js, lead, after=at)

def _quick(db: Session, s: S.ShopStore, d) -> list | None:
    """The store's own hours for Quick, for its slots too (shop_zones keeps them)."""
    h = (s.settings or {}).get("quickHours") or []; return [h] if len(h) == 2 and on(db, s) else None
SD.WAY_HOURS["quick"] = _quick
