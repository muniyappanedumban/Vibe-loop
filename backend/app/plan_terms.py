"""Longer plans, the price a person agreed to, and days to pay late (owner, 27 Dec; booking27 A8). It adds to the plans there are; no second engine and no price in here.

planLengths (OFF)  One plan sold by the month, for three months and for a year, chosen on one card. Each length is an ordinary plan (id "<plan>--quarter") with a price of its own, bought,
                   renewed, priced by place and given back like every plan. Name, perks, features, areas, offers and seats are always those of the plan it belongs to; the free trial is only on
                   the plan itself. No price typed = not sold. RAJI's plans and the My Day plan have three months beside month and year under the same switch.
planAgreed (OFF)   A renewal costs what was agreed when the plan began, also when the plan's price rose since. A lower price of today always counts. When staff want the new price for everybody,
                   they name a day that is far enough away and a second person says yes; whoever has the plan is told at least NOTICE days before.
planGrace (OFF)    Days to pay late for each plan, in the plan's details (plan_extras graceDays). Empty = the days that hold for all plans.

  GET  /admin/money/plan-lengths                       every plan with its lengths, prices and people
  PUT  /admin/money/plan-lengths  {items: [{planId, length, price, active}]}      many at once; the same second person as any plan price
  GET  /admin/money/plan-moves · PUT /admin/money/plan-moves/{pid} {day, reason} · DELETE the same"""
import datetime as dt
from typing import Literal
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, literal, or_, select
from sqlalchemy.orm import Session, aliased
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

router = APIRouter(tags=["money"]); FIN, READ = perm("finance"), perm("finance.read")
SWITCHES = ("planLengths", "planAgreed", "planGrace")
for _k in SWITCHES: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("money", "vibeloop5", "money", []))
MARK = "--"; LENGTHS = {"month": "One month", "quarter": "Three months", "year": "One year"}; DAYS = {"month": 30, "quarter": 91, "year": 365}; DAY = 86_400_000; NOTICE = 30; IST = ZoneInfo("Asia/Kolkata")

def on(db: Session, key: str = "planLengths") -> bool:
    from .realtime import feature
    return feature(db, None, key) is True

def base_of(pid: str) -> str: return (pid or "").split(MARK)[0]

def periods(db: Session) -> tuple[str, ...]:
    """How long RAJI's plans and the My Day plan may be bought for now."""
    return ("month", "quarter", "year") if on(db) else ("month", "year")


# ---------------------------------------------------------------- one plan, several lengths
def shape(items: list, live: dict) -> list:
    """routes_money.put_plans: a length says only its price and whether it is sold; all the rest is its plan's. A plan that is closed closes its lengths."""
    by = {i.id: i for i in items if i.id}; out = []
    for i in items:
        if MARK not in (i.id or ""): out.append(i); continue
        b, length = i.id.split(MARK, 1); p = by.get(b)
        if length not in LENGTHS or b not in live and p is None: raise HTTPException(400, f"{i.name}: this length belongs to no plan")
        if p is None: out.append(i.model_copy(update={"active": False, "trialDays": 0, "period": length})); continue
        out.append(i.model_copy(update={"name": p.name, "perks": p.perks, "features": p.features, "sort": p.sort, "period": length, "trialDays": 0, "active": i.active and p.active and bool(i.prices)}))
    return out

def for_people(db: Session, rows: list[dict]) -> list[dict]:
    """The list people choose from: a length only while the switch is on, with the plan it belongs to and what it comes to for a month. Only counted from the prices, nothing is promised."""
    if not on(db): return [r for r in rows if MARK not in r["id"]]
    have = {r["id"]: r for r in rows}; n = {r["id"]: sum(1 for x in rows if base_of(x["id"]) == base_of(r["id"])) for r in rows}
    for r in rows:
        if n[r["id"]] < 2 or r["period"] not in DAYS or not r.get("price"): continue
        from .routes_money import inr
        k = {"month": 1, "quarter": 3, "year": 12}; a = -(-r["price"]["amount"] // k[r["period"]]); m = next((x for x in rows if base_of(x["id"]) == base_of(r["id"]) and x["period"] == "month" and x.get("price")), None)
        r["of"] = base_of(r["id"]); r["perMonth"] = inr(a)["display"]; r["less"] = max(0, 100 - -(-100 * a // m["price"]["amount"])) if m else 0
        if r["of"] not in have: r["of"] = next(x["id"] for x in rows if base_of(x["id"]) == r["of"])
    return rows

def may_buy(db: Session, pid: str) -> bool: return MARK not in pid or on(db)

def table(db: Session) -> dict:
    from .plan_extras import meta
    from .routes_money import admin_plan_json
    ps = [admin_plan_json(p, db) for p in db.scalars(select(M.Plan).order_by(M.Plan.sort, M.Plan.at))]; by = {p["id"]: p for p in ps}
    n = dict(db.execute(select(M.Subscription.plan_id, func.count()).where(M.Subscription.status.in_(("active", "past_due"))).group_by(M.Subscription.plan_id)).all()); out = []
    for p in ps:
        if MARK in p["id"] or p["period"] not in LENGTHS: continue
        row = lambda k: p if k == p["period"] else by.get(p["id"] + MARK + k) or {}      # noqa: E731
        out.append({"id": p["id"], "name": p["name"], "active": p["active"], "own": p["period"], "graceDays": meta(db, p["id"]).get("graceDays"), "lengths": [{"length": k, "name": w, "id": row(k).get("id"), "price": (row(k).get("prices") or {}).get("IN"), "active": bool(row(k).get("active")), "people": n.get(row(k).get("id"), 0)} for k, w in LENGTHS.items()]})
    return {"on": on(db), "graceOn": on(db, "planGrace"), "plans": out}

@router.get("/admin/money/plan-lengths")
def lengths(a: M.User = Depends(READ), db: Session = Depends(get_db)): return table(db)

class LengthIn(BaseModel):
    planId: str = Field(min_length=3, max_length=30); length: Literal["month", "quarter", "year"]; price: int | None = Field(default=None, ge=100, le=100_000_000); active: bool = False
class LengthsIn(BaseModel): items: list[LengthIn] = Field(min_length=1, max_length=200)

@router.put("/admin/money/plan-lengths")
def put_lengths(b: LengthsIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .routes_money import PlanIn, admin_plan_json, lock_plans, put_plans
    if not on(db): raise HTTPException(404, "Not found")
    lock_plans(db); rows = {p.id: PlanIn(**{k: v for k, v in admin_plan_json(p, db).items() if k in PlanIn.model_fields}) for p in db.scalars(select(M.Plan).order_by(M.Plan.sort, M.Plan.at))}
    if len({(i.planId, i.length) for i in b.items}) != len(b.items): raise HTTPException(400, "The same plan and length is in the list twice")
    for i in b.items:
        p = rows.get(i.planId)
        if not p or MARK in i.planId: raise HTTPException(404, "Plan not found")
        if p.period not in LENGTHS: raise HTTPException(422, f"{p.name}: only a plan for a month, three months or a year has other lengths")
        if i.active and i.price is None: raise HTTPException(422, f"{p.name}, {LENGTHS[i.length].lower()}: type a price first, then put it on sale")
        if i.active and not (p.active or i.length == p.period): raise HTTPException(409, f"{p.name} isn't on sale. Put the plan on sale first")
        pid = i.planId if i.length == p.period else i.planId + MARK + i.length; old = rows.get(pid); was = {**(old.prices if old else {})}; was.pop("IN", None)
        rows[pid] = (old or p).model_copy(update={"id": pid, "period": i.length, "prices": {**was, **({"IN": i.price} if i.price is not None else {})}, "active": i.active})
    got = put_plans(list(rows.values()), a, db)
    return got if hasattr(got, "status_code") else table(db)      # 202: waits for a second person


# ---------------------------------------------------------------- the agreed price
def _move(db: Session, pid: str) -> dict | None:
    r = db.get(M.KV, ("plans", f"move:{pid}")); return r.value if r and isinstance(r.value, dict) and r.value.get("from") else None

def _today(db: Session, u: M.User, p: M.Plan) -> int | None:
    """The plan's price where the person lives, without an offer: an offer is for beginning, what was agreed is the price itself."""
    from .place_prices import price_at
    from .routes_money import country_of, price_for
    pr = price_for(db, p.prices or {}, country_of(u)); return price_at(db, u, f"plan:{p.id}", pr["amount"]) if pr else None

def keep(db: Session, s: M.Subscription) -> None:
    """A plan began, changed or was renewed with a payment: what it costs from now on is written down. The same plan again keeps the older, lower sum."""
    if not on(db, "planAgreed"): return
    u, p = db.get(M.User, s.user_id), db.get(M.Plan, s.plan_id); n = _today(db, u, p) if u and p else None
    if n is None: return
    mv = _move(db, s.plan_id); same = s.price is not None and _of(db, s) == s.plan_id and not (mv and s.renews_at - _length(p) >= mv["from"])
    s.price = min(s.price, n) if same else n; db.merge(M.KV(ns="plans", key=f"agreed:{s.id}", value={"plan": s.plan_id, "price": s.price, "at": M.now_ms()}))

def _length(p: M.Plan) -> int:
    from .routes_subs import period_to_ms
    return period_to_ms(p.period)
def _of(db: Session, s: M.Subscription) -> str | None: r = db.get(M.KV, ("plans", f"agreed:{s.id}")); return (r.value or {}).get("plan") if r else None

def renewal_price(db: Session, s: M.Subscription, p: M.Plan, pr: dict | None) -> dict | None:
    """What the renewal costs: today's price, or the agreed one when that is lower. From the day staff named, today's price for everybody."""
    if not pr or s.price is None or p.id != s.plan_id or not on(db, "planAgreed") or _of(db, s) != p.id or s.price >= pr["amount"]: return pr
    if (m := _move(db, p.id)) and s.renews_at >= m["from"]: return pr
    from .routes_money import inr
    return {**{k: v for k, v in pr.items() if k not in ("was", "offerEndsAt")}, "amount": s.price, "display": inr(s.price)["display"]}

class MoveIn(BaseModel): day: dt.date; reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/money/plan-moves")
def moves(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    now = M.now_ms(); S = M.Subscription; low = {}
    agreed = db.execute(select(S.plan_id, func.count(), func.min(S.price), func.max(S.price)).where(S.status.in_(("active", "past_due")), S.price.is_not(None)).group_by(S.plan_id)).all()
    for pid, n, lo, hi in agreed: low[pid] = {"people": n, "lowest": lo, "highest": hi}
    return {"on": on(db, "planAgreed"), "notice": NOTICE, "plans": [{"id": p.id, "name": p.name, "period": p.period, "price": (p.prices or {}).get("IN"), **low.get(p.id, {"people": 0, "lowest": None, "highest": None}), "from": (m := _move(db, p.id)) and m["from"], "told": bool(m and m.get("told"))}
                                                                      for p in db.scalars(select(M.Plan).where(or_(M.Plan.active.is_(True), M.Plan.id.in_(list(low) or [""]))).order_by(M.Plan.sort, M.Plan.at))], "now": now}

@router.put("/admin/money/plan-moves/{pid}")
def put_move(pid: str, b: MoveIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Always a second person, the owner included: it raises what people pay who have the plan already."""
    from . import makerchecker as MC
    p = db.get(M.Plan, pid)
    if not on(db, "planAgreed"): raise HTTPException(404, "Not found")
    if not p: raise HTTPException(404, "Plan not found")
    start = int(dt.datetime.combine(b.day, dt.time(), IST).timestamp() * 1000)
    if start < M.now_ms() + (NOTICE + 1) * DAY: raise HTTPException(422, f"Choose a day at least {NOTICE + 1} days from now: whoever has the plan is told {NOTICE} days before")
    if (g := MC.gate(db, a, "policy", "plans.move", {"pid": pid, "day": b.day.isoformat(), "reason": b.reason}, 0, f"{p.name}: today's price for everybody who has it, from {b.day.isoformat()}: {b.reason}", always=True)): return g
    db.merge(M.KV(ns="plans", key=f"move:{pid}", value={"from": start, "by": a.handle, "at": M.now_ms(), "told": False})); audit(db, a.handle, "plan.move", f"{pid} from {b.day.isoformat()}: {b.reason}"); db.commit(); return moves(a, db)

@router.delete("/admin/money/plan-moves/{pid}")
def end_move(pid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("plans", f"move:{pid}"))
    if r: db.delete(r); audit(db, a.handle, "plan.move.end", pid); db.commit()
    return moves(a, db)

def tell(db: Session, now: int | None = None, most: int = 500) -> int:
    """From the money clock of plans (routes_subs.subs_loop): whoever pays an older, lower price is told once, before the day. The day moves back while somebody wasn't told in time."""
    if not on(db, "planAgreed"): return 0
    from .routes_money import inr
    from .routes_subs import event, fmt, notify
    now = now or M.now_ms(); S = M.Subscription; n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == "plans", M.KV.key.like("move:%"))).all():
        v = dict(r.value or {}); pid = r.key.split(":", 1)[1]; p = db.get(M.Plan, pid)
        if v.get("told") or not p: continue
        T = aliased(M.KV); had = select(T.key).where(T.ns == "plans", T.key == literal("movetold:").concat(S.id), T.value["move"].as_string() == str(v["at"])).exists(); room = max(0, most - n)
        todo = db.scalars(select(S).where(S.plan_id == pid, S.status.in_(("active", "past_due")), S.price.is_not(None), ~had).order_by(S.id).limit(room + 1)).all(); left = len(todo) > room
        for s in todo[:room]:
            u = db.get(M.User, s.user_id); new = _today(db, u, p) if u else None
            if new and new > s.price: notify(db, s, "plan.price", plan=p.name, price=inr(new)["display"], date=fmt(max(s.renews_at, v["from"]))); event(db, s, "price_moves", f"{s.price} to {new} from {fmt(v['from'])}")
            db.merge(M.KV(ns="plans", key=f"movetold:{s.id}", value={"move": v["at"]})); n += 1
        if not left: v["told"] = True
        if v["from"] < now + NOTICE * DAY: v["from"] = now + NOTICE * DAY      # told later than planned: everybody still has the full time
        r.value = v; db.commit()
    return n


# ---------------------------------------------------------------- days to pay late
def grace(db: Session, s: M.Subscription, usual: int) -> int:
    from .plan_extras import meta
    n = meta(db, s.plan_id).get("graceDays") if on(db, "planGrace") else None; return n if type(n) is int and 0 <= n <= 30 else usual


def _register():
    from . import makerchecker as MC
    def do(db, p, ap):
        from .price_book import may_approve_prices
        may_approve_prices(db, ap); return {"moves": put_move(p["pid"], MoveIn(day=p["day"], reason=p["reason"]), ap, db)["plans"]}
    MC.register("plans.move")(do); MC.LOOK.setdefault("plans.move", "Plans, agreed prices: does the plan show the day asked for?")
_register()
