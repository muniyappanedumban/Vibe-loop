"""Owner audit 20 Dec, vl5 gaps ("do it all"). Every part OFF, admin on/off and per person; extends shop_money, shop_cart, shop_more, shop_pay.

  shopWeighed     POST /shop/stores/{sid}/parts/{pid}/lines/{lid}/weighed {grams}: a loose product is weighed before packing. Less than ordered:
                  the difference goes back through the refunds page. More: never charged; the buyer pays what they agreed.
  shopBestBefore  PUT  /shop/stores/{sid}/products/{pid}/best-before {date} · GET /shop/stores/{sid}/best-before (soonest first)
                  GET  /shop/products/{pid}/best-before -> {date, short}: short when within the admin's bestBeforeShortDays.
  shopCakeDays    a cake wish carries a day; the store's cakesPerDay and cakeHoursAhead (admin numbers, per store) are checked in the cart.
  shopRuleDesk    GET  /admin/shop/fee-rules/clashes     two live rules of one fee with the same places and groups
                  POST /admin/shop/fee-rules/try          {kind, where, base, metres, grams}: which rule counts and what it comes to
                  GET  /admin/shop/stores/{sid}/reconcile?days=  paid, cut back, refunds asked, by order
                  GET  /admin/shop/driver-earnings?days=  what each delivery person was set to get, by finished jobs
Price levels: fee rules may also name a city (already) and single products (scope "product").
"""
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_money as MO
from .db import get_db
from .kvutil import kv_put
from .models_shop_drivers import ShopJob
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop-gap20"]); WRITE = write_limit("shop"); BB = "shopbestbefore"
B.NUMBERS.update({"bestBeforeShortDays": (2, 0, 60, "Best-before: days left when a product shows \"short date\""),
                  "cakesPerDay": (0, 0, 500, "Cakes a store takes for one day (0: no limit)"),
                  "cakeHoursAhead": (0, 0, 168, "Hours before the day a cake must be ordered (0: any time)")})


def _need(db: Session, u: M.User | None, part: str, st: S.ShopStore | None = None) -> None:
    if not B.on(db, u, part, st): raise HTTPException(404, "Not available")


# ---------- weighed lines ----------
class WeighIn(BaseModel): grams: int = Field(ge=1, le=10_000_000)
@router.post("/shop/stores/{sid}/parts/{pid}/lines/{lid}/weighed")
def weighed(sid: str, pid: str, lid: str, b: WeighIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    st = B.store_of(db, u, sid, "orders"); _need(db, u, "shopWeighed", st)
    p = db.scalar(select(S.ShopOrderPart).where(S.ShopOrderPart.id == pid, S.ShopOrderPart.store_id == st.id).with_for_update())
    if not p: raise HTTPException(404, "Not found")
    if p.state not in ("placed", "accepted"): raise HTTPException(409, "Weigh it before packing")
    ln = db.scalar(select(S.ShopOrderLine).where(S.ShopOrderLine.id == lid, S.ShopOrderLine.part_id == p.id).with_for_update())
    item = db.get(S.ShopItem, ln.product_id) if ln else None
    if not ln or not item or not item.grams: raise HTTPException(422, "This product is not sold by weight")
    q = dict(p.quote or {}); done = q.get("weighed") or {}
    if lid in done: raise HTTPException(409, "Weighed already")
    ordered = item.grams * ln.qty; paid = ln.price * ln.qty
    from . import shop_pay as SP
    o = db.get(S.ShopOrder, p.order_id); x = SP.less(db, o, p, lid, f"{ln.name} weighed {b.grams} g of {ordered} g", f"weighed:{lid}", u.handle, grams=(b.grams, ordered)) if b.grams < ordered else None
    back = x["gross"] if x else max(0, paid - MO.half_up(paid * b.grams, ordered)) if b.grams < ordered else 0; q = dict(p.quote or {})
    q["weighed"] = {**done, lid: {"ordered": ordered, "grams": b.grams, "back": back, "at": M.now_ms()}}; p.quote = q
    refund = (x or {}).get("refundId")
    if back and not x:
        SP.lower(o, p, back)
        if o.pay_state == "paid" and o.pay_order_id: refund = SP.start_refund(db, o.pay_order_id, back, f"{o.number}: {ln.name} weighed {b.grams} g of {ordered} g")
    audit(db, u.handle, "shop.order.weighed", f"{p.id} {lid} {b.grams}/{ordered}"); db.commit()
    return {"ordered": ordered, "grams": b.grams, "back": back, "refund": refund is not None}


# ---------- best-before ----------
def _day(s: str) -> date:
    try: return date.fromisoformat(s)
    except ValueError: raise HTTPException(422, "Give the date as YYYY-MM-DD")
def _today() -> date: return datetime.fromtimestamp(M.now_ms() / 1000, B.IST).date()

class BBIn(BaseModel): date: str = Field("", max_length=10)
@router.put("/shop/stores/{sid}/products/{pid}/best-before")
def put_bb(sid: str, pid: str, b: BBIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    st = B.store_of(db, u, sid, "products"); _need(db, u, "shopBestBefore", st)
    it = db.get(S.ShopItem, pid)
    if not it or it.store_id != st.id: raise HTTPException(404, "Not found")
    if b.date: _day(b.date)
    kv_put(db, BB, f"{st.id}:{pid}", {"date": b.date, "at": M.now_ms()}); db.commit(); return {"date": b.date or None}

def _bb(db: Session, sid: str, pid: str) -> dict | None:
    r = db.get(M.KV, (BB, f"{sid}:{pid}")); d = (r.value or {}).get("date") if r else None
    if not d: return None
    st = db.get(S.ShopStore, sid); left = (_day(d) - _today()).days
    return {"date": d, "daysLeft": left, "short": left <= (B.rule(db, "bestBeforeShortDays", st) or 0)}

@router.get("/shop/products/{pid}/best-before")
def get_bb(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    it = db.get(S.ShopItem, pid)
    if not it: raise HTTPException(404, "Not found")
    if not B.on(db, u, "shopBestBefore", db.get(S.ShopStore, it.store_id)): return {"on": False}
    return {"on": True, **(_bb(db, it.store_id, pid) or {"date": None})}

@router.get("/shop/stores/{sid}/best-before")
def list_bb(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st = B.store_of(db, u, sid, "products"); _need(db, u, "shopBestBefore", st)
    rows = db.scalars(select(M.KV).where(M.KV.ns == BB, M.KV.key.like(f"{st.id}:%"))).all()
    out = [{"productId": r.key.split(":", 1)[1], **x} for r in rows if (x := _bb(db, st.id, r.key.split(":", 1)[1]))]
    return {"items": sorted(out, key=lambda x: x["daysLeft"])}


# ---------- cakes: a day, a daily limit, how far ahead (called from shop_cart.put_line) ----------
def cake_day(db: Session, u: M.User, st: S.ShopStore, cake: dict, qty: int) -> dict:
    """The cake wish with its day checked, or 409/422. With the part off the wish goes on as before, without a day."""
    if not B.on(db, u, "shopCakeDays", st): return {k: v for k, v in cake.items() if k != "day"}
    most, ahead = B.rule(db, "cakesPerDay", st) or 0, B.rule(db, "cakeHoursAhead", st) or 0
    if not cake.get("day"):
        if most or ahead: raise HTTPException(422, "Choose the day for the cake")
        return cake
    d = _day(str(cake["day"])); start = datetime(d.year, d.month, d.day, tzinfo=B.IST).timestamp() * 1000
    if start + 86_400_000 <= M.now_ms(): raise HTTPException(409, "That day has gone")
    if ahead and start - ahead * 3_600_000 < M.now_ms(): raise HTTPException(409, f"Order a cake at least {ahead} hours before the day")
    if most:
        had = sum(ln.qty for ln in db.scalars(select(S.ShopOrderLine).join(S.ShopOrderPart, S.ShopOrderPart.id == S.ShopOrderLine.part_id)
                  .where(S.ShopOrderPart.store_id == st.id, S.ShopOrderPart.state != "cancelled", S.ShopOrderLine.name.like(f"%for {d.isoformat()}%"))))
        if had + qty > most: raise HTTPException(409, "The store is full for that day: choose another day")
    return {**cake, "day": d.isoformat()}


# ---------- admin desk: clashes, try a rule, reconcile, driver earnings ----------
def _desk(db: Session, a: M.User) -> None:
    if not SA.on(db, a, "shopRuleDesk"): raise HTTPException(404, "Not available")

@router.get("/admin/shop/fee-rules/clashes")
def clashes(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    _desk(db, a); return {"clashes": clash_rows(db, M.now_ms())}

def clash_rows(db: Session, now: int) -> list[dict]:
    seen: dict = {}; out = []
    for r in B.fee_rules(db):
        if not MO._live(r, now): continue
        k = (r["kind"], repr(sorted((x, sorted(v) if isinstance(v, (list, tuple)) else v) for x, v in (r.get("scope") or {}).items())), repr(r.get("hours")), repr(r.get("days")))
        if k in seen: out.append({"kind": r["kind"], "scope": r.get("scope") or {}, "rules": [seen[k], r["id"]], "counts": max(seen[k], r["id"])})
        else: seen[k] = r["id"]
    return out

class TryIn(BaseModel):
    kind: str = Field(max_length=16); where: dict = Field(default_factory=dict); base: int = Field(0, ge=0, le=10**10); metres: int = Field(0, ge=0, le=10**7); grams: int = Field(0, ge=0, le=10**8)
@router.post("/admin/shop/fee-rules/try")
def try_rule(b: TryIn, a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    _desk(db, a); rules = B.fee_rules(db); now = M.now_ms()
    r = MO.pick(rules, b.kind, b.where, now)
    return {"rule": r and r["id"], "line": MO.line(rules, b.kind, b.where, now, base=b.base, metres=b.metres, grams=b.grams)}

def _since(days: int) -> int: return M.now_ms() - days * 86_400_000

@router.get("/admin/shop/stores/{sid}/reconcile")
def reconcile(sid: str, days: int = Query(7, ge=1, le=90), a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    _desk(db, a)
    s = db.get(S.ShopStore, sid); w = SA.where_of(db, a)
    if not s or not w.covers(s.state_code, s.district) or not w.takes(s): raise HTTPException(404, "Not found")
    rows = []; old = 0      # old: delivered before 27 Dec with something taken out that its settlement doesn't know. Only counted: a person looks at them
    for p in db.scalars(select(S.ShopOrderPart).where(S.ShopOrderPart.store_id == sid, S.ShopOrderPart.at >= _since(days))):
        o = db.get(S.ShopOrder, p.order_id); q = p.quote or {}
        from .shop_pay import BACK, less_sum
        cut = less_sum(q); k = db.get(M.KV, (BACK, p.id)) if cut and p.state == "delivered" else None; old += bool(cut and p.state == "delivered" and q.get("items") and o.way == "loopvib" and not any(str(x.get("key")).startswith(("cut:", "weighed:")) for x in ((k.value or {}).get("refunds") or [] if k else [])))
        rows.append({"part": p.id, "number": o.number, "state": p.state, "pay": o.pay_state, "total": p.total, "cutBack": cut})
    paid = [r for r in rows if r["pay"] == "paid"]
    return {"rows": rows, "paidTotal": sum(r["total"] or 0 for r in paid), "cutBack": sum(r["cutBack"] for r in paid), "unpaid": sum(1 for r in rows if r["pay"] != "paid"), **({"lookAt": old} if old else {})}

@router.get("/admin/shop/driver-earnings")
def earnings(days: int = Query(7, ge=1, le=90), a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    _desk(db, a); by: dict = {}
    if not SA.where_of(db, a).all: raise HTTPException(403, "This list is about all of India, and your access covers some places only")
    for j in db.scalars(select(ShopJob).where(ShopJob.state == "delivered", ShopJob.driver_id.is_not(None), ShopJob.at >= _since(days))):
        x = by.setdefault(j.driver_id, {"driverId": j.driver_id, "jobs": 0, "paise": 0, "notSet": 0, "cash": 0})
        x["jobs"] += 1; x["cash"] += j.cash_taken or 0
        if j.pay_paise is None: x["notSet"] += 1
        else: x["paise"] += j.pay_paise
    return {"drivers": sorted(by.values(), key=lambda x: -x["paise"])}
