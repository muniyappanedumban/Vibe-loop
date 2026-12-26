"""Stock forecast (features.stockForecast, OFF; owner yes 26 Dec 2026, engine 30): what a small store will run out of, on which day, and why the app thinks so.
Extends "runs out today" of shop_help.runs_out (7 days, up to 3 days ahead): eight weeks of the store's own sales, how each weekday differs, the days it is closed, and what earlier
festivals did to its own sales. Nothing is taken from other stores, and nothing is said about a product that sold too little to know.
  GET /shop/stores/{sid}/ahead     {items: [{productId, name, left, date, days, add, why: [{k: usual|best|festival, …}]}], warnDays}
KV stockahead {sid} {day, told: [stock ids]}: what the store was already told."""
import datetime as dt, math
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, near_base as N, shop_admin as SA, shop_base as B
from .db import get_db
from .kvutil import kv_lock
from .security import current_user

KEY, NS, WEEKS, LEAST, EVE = "stockForecast", "stockahead", 8, 8, 3
router = APIRouter(tags=["stock-forecast"])
SA.PARTS.setdefault(KEY, ("Stock forecast", "Tells a store which products will run out, on which day and why, from its own sales, its closed days and the festivals of its state.", "Who sells"))


# ---------------------------------------------------------------- the sums (no database)
def weekdays(sold: dict[dt.date, int], first: dt.date, today: dt.date) -> tuple[float, list[float]]:
    """(pieces on a usual day, how each weekday differs from it). Newer weeks count more; a weekday seen only twice moves the number only a little."""
    days = [first + dt.timedelta(i) for i in range((today - first).days)]; n = len(days)
    if not n: return 0.0, [1.0] * 7
    mean = sum(sold.get(d, 0) for d in days) / n
    if not mean: return 0.0, [1.0] * 7
    f = []
    for w in range(7):
        at = [sold.get(d, 0) for d in days if d.weekday() == w]; f.append((sum(at) + 2 * mean) / ((len(at) + 2) * mean))
    wt = [0.5 ** ((today - d).days / 14) for d in days]
    return sum(k * sold.get(d, 0) / f[d.weekday()] for k, d in zip(wt, days)) / sum(wt), f

def festival_lift(total: dict[dt.date, int], festivals: list[dt.date], today: dt.date) -> float | None:
    """How much more the store sold on the days before earlier festivals than on its other days. None: it has not lived through one with enough sales."""
    near = {f - dt.timedelta(i) for f in festivals if f < today for i in range(EVE + 1)}; past = [d for d in total if d < today]
    if not past: return None
    first = min(past); days = [first + dt.timedelta(i) for i in range((today - first).days)]; a = [total.get(d, 0) for d in days if d in near]; b = [total.get(d, 0) for d in days if d not in near]
    if len(a) < 2 or len(b) < 14 or sum(a) < 20 or not sum(b): return None
    return min(4.0, max(1.0, (sum(a) / len(a)) / (sum(b) / len(b))))

def ends_on(left: int, usual: float, week: list[float], today: dt.date, closed: set[int], festivals: dict[dt.date, str], lift: float | None, most: int = 45) -> tuple[dt.date | None, list[str]]:
    """The day the last piece goes, and the festivals on the way."""
    rest, on_way = float(left), []
    for i in range(most):
        d = today + dt.timedelta(i); f = next((festivals[x] for x in (d + dt.timedelta(k) for k in range(EVE + 1)) if x in festivals), None)
        if f and f not in on_way: on_way.append(f)
        if d.weekday() in closed: continue
        rest -= usual * week[d.weekday()] * ((lift or 1.0) if f else 1.0)
        if rest <= 0.5: return d, on_way
    return None, on_way


# ---------------------------------------------------------------- one store
def _day(ms: int) -> dt.date: return dt.datetime.fromtimestamp(ms / 1000, B.IST).date()

def _festivals(db: Session, state: str) -> list[tuple[dt.date, str]]:
    """The festivals of the store's state with the dates staff keep (state_season). A date typed wrongly is left out."""
    from . import state_season as SS
    st = (state or "").upper(); dates, out = SS._kv(db, SS.NS, "festival_dates").get(st) or {}, []
    for n in SS.FESTIVALS.get(st, []):
        try: out.append((dt.date.fromisoformat(str(dates.get(n))), n))
        except ValueError: continue
    return sorted(out)

def ahead(db: Session, s: S.ShopStore, warn: int, now: int | None = None) -> list[dict]:
    now = now or M.now_ms(); today = _day(now); K, T = S.ShopStockMove, S.ShopStock; since = now - WEEKS * 7 * N.DAY
    rows = db.execute(select(T.id, K.at, func.abs(K.qty)).join(K, K.stock_id == T.id).where(T.store_id == s.id, K.kind == "sold", K.at >= since)).all(); sold: dict[str, dict] = {}; total: dict = {}
    for i, at, q in rows: d = _day(at); x = sold.setdefault(i, {}); x[d] = x.get(d, 0) + int(q); total[d] = total.get(d, 0) + int(q)
    known = [i for i, x in sold.items() if sum(x.values()) >= LEAST and (today - min(x)).days >= 7]
    if not known: return []
    fest = _festivals(db, s.state_code); lift = festival_lift(total, [d for d, _ in fest], today); coming = {d: n for d, n in fest if d >= today}
    closed = {i for i, k in enumerate(B.DAYS) if s.hours and not s.hours.get(k)}; out = []
    for t, name in db.execute(select(T, M.Product.title).join(S.ShopItem, S.ShopItem.product_id == T.product_id).join(M.Product, M.Product.id == T.product_id).where(T.id.in_(known), S.ShopItem.state == "live")):
        x = sold[t.id]; first = min(x); usual, week = weekdays(x, first, today); left = max(0, t.on_hand - t.held); day, fs = ends_on(left, usual, week, today, closed, coming, lift)
        if usual <= 0 or day is None or (day - today).days > warn: continue
        best = max(range(7), key=lambda w: week[w]); why = [{"k": "usual", "n": max(1, round(usual))}]      # the app puts these into the person's own language
        if week[best] >= 1.3: why.append({"k": "best", "day": best})
        if fs: why.append({"k": "festival", "name": fs[0], "times": round(lift, 1) if lift and lift >= 1.15 else None})
        out.append({"id": t.id, "productId": t.product_id, "variantId": t.variant_id, "name": name, "left": left, "date": day.isoformat(), "days": (day - today).days, "add": max(1, math.ceil(round(usual * 14, 6))), "why": why})
    return sorted(out, key=lambda x: (x["days"], x["left"]))[:30]

def _warn(db: Session, u: M.User) -> int: return N.count(db, u, "limits.stockWarnDays", 10, 2, 30)

@router.get("/shop/stores/{sid}/ahead")
def look(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "stock")
    if not B.on(db, u, KEY, s): raise HTTPException(404, "Not available")
    return {"items": [{k: v for k, v in x.items() if k != "id"} for x in ahead(db, s, _warn(db, u))], "warnDays": _warn(db, u)}

def sweep(db: Session) -> int:
    """The clock: once in a morning, a store is told about products that newly came near their end."""
    if not 9 <= dt.datetime.fromtimestamp(M.now_ms() / 1000, B.IST).hour < 12: return 0
    day, n = N.today(), 0
    from .config_resolver import resolve
    if not resolve(db, None, narrow=False)["features"].get(KEY): return 0
    for s in db.scalars(select(S.ShopStore).where(S.ShopStore.state == "open")).all():
        if N.get(db, NS, s.id).get("day") == day: continue
        u = db.get(M.User, s.owner_id)
        if not u or u.suspended or not B.on(db, u, KEY, s): continue
        r = kv_lock(db, NS, s.id, {})
        if r.value.get("day") == day: db.rollback(); continue
        rows = ahead(db, s, _warn(db, u)); was = set(r.value.get("told") or []); new = [x for x in rows if x["id"] not in was]; r.value = {"day": day, "told": [x["id"] for x in rows]}; db.commit()
        if new:
            x = new[0]; more = len(new) - 1; n += 1
            N.tell(u.id, "Stock ends soon", f"{x['name']}: about {x['days']} day{'' if x['days'] == 1 else 's'} left" + (f", and {more} more" if more else ""), "ShopStoreStock", {"id": s.id})
    return n
