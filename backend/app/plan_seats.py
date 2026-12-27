"""More people on a plan than it brings along, at a price by number (owner, 27 Dec; switch planSeatSteps, OFF). It adds to the team seats there are (plan_extras: who has a seat, giving one, taking it back)
and counts with the step prices there are (slabs.py). No price is in here: staff type every step, for each plan and each length of a plan on its own. No steps typed = no extra seats are sold.

graduated   each step's price holds for the people inside that step
volume      the price of the step the number falls in holds for all of them
Whoever has bought seats keeps the steps they bought at: a renewal costs those or today's, whichever is less, also when the switch is off again. From a day named under plan_terms "plan-moves" today's count.
By place: the rules there are (place_prices), for `seats:<plan>` or the group: a percentage changes each step, a price is one price for every person, or the place has steps of its own.
The number changes with the next payment, never inside a period that is paid. A code counts for a plan without extra seats.

  GET  /money/plans/{pid}/seats?extra=     what this many more people cost, before anything is paid
  POST /money/subscribe {planId, seats, amount}      (existing) amount: what the person was shown
  PUT  /me/subscription/seats/next {extra}           from the next payment on
  GET/PUT /admin/money/plan-seats  {items: [{planId, kind, steps: [{to, price}]}]}      many at once; a second person, as for every plan price
KV plans: seatsteps:<plan> {slab} · seatorder:<order> {extra, slab} · seatsub:<subscription> {extra, slab, plan, next}"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .realtime import feature
from .security import audit, current_user
from .slabs import compute

router = APIRouter(tags=["money"]); FIN, READ = perm("finance"), perm("finance.read"); MOST = 500
BASE["features"].setdefault("planSeatSteps", False); META.setdefault("planSeatSteps", ("money", "vibeloop3", "money", ["money", "subscriptions"]))
CLOSED = "This plan has no more places to buy"

def on(db: Session, u: M.User | None = None) -> bool: return feature(db, u, "planSeatSteps") is True
def _kv(db: Session, key: str) -> dict: r = db.get(M.KV, ("plans", key)); return dict(r.value) if r and isinstance(r.value, dict) else {}
def _slab(db: Session, pid: str) -> dict | None: return _kv(db, f"seatsteps:{pid}").get("slab")
def here(db: Session, u: M.User, pid: str) -> dict | None:
    """The steps of today for this person: the plan's, or those of the nearest rule for where they live."""
    sl = _slab(db, pid)
    if not sl: return None
    from . import price_book as PB
    code = f"seats:{pid}"; k = ("price_rules", code); has = db.info.get(k)
    if has is None: has = db.info[k] = PB.any_rules(db, code)
    r = PB.rule_for(db, code, PB._where(db, u), sl["tiers"][0]["unit"]) if has else None
    if not r: return sl
    if r.get("slab"):      # a last step without an end goes as far as the plan's own steps
        *ts, z = r["slab"]["tiers"]; return {**r["slab"], "tiers": [*ts, {**z, "to": z.get("to") or max(z["from"], _most(sl))}]}
    if r.get("pct") is not None: return {**sl, "tiers": [{**t, "unit": max(100, PB.by_pct(t["unit"], r["pct"]))} for t in sl["tiers"]]}
    return {**sl, "tiers": [{**t, "unit": max(100, r["price"])} for t in sl["tiers"]]}
def check_rule(slab: dict) -> str | None:
    """Steps for one place, beside slabs.validate: what is wrong with them, in words."""
    if slab.get("type") not in ("graduated", "volume"): return "Prices for more people are steps"
    if max(t.get("to") or t["from"] for t in slab["tiers"]) > MOST: return f"At most {MOST} people can be on one plan"
    return "The price is at least ₹1" if any(t["unit"] < 100 for t in slab["tiers"]) else None
def of_sub(db: Session, sid: str) -> dict: return _kv(db, f"seatsub:{sid}")
def _most(slab: dict | None) -> int: return slab["tiers"][-1]["to"] if slab else 0
def _cost(slab: dict, n: int) -> int: return compute(slab, n)["total"] if n else 0

def room(db: Session, s: M.Subscription, m: dict | None = None) -> int:
    """How many people the owner of this subscription may add now: what the plan brings along and what was bought."""
    from .plan_extras import meta
    return int((m or meta(db, s.plan_id)).get("seats") or 0) + int(of_sub(db, s.id).get("extra") or 0)

def sells(db: Session, u: M.User, pid: str, m: dict) -> dict | None:
    """For the list of plans: up to how many, and each step as staff typed it."""
    from .routes_money import inr
    sl = here(db, u, pid) if on(db, u) else None
    return {"included": int(m.get("seats") or 0), "most": _most(sl), "kind": sl["type"], "steps": [{"from": t["from"], "to": t["to"], "price": inr(t["unit"])} for t in sl["tiers"]]} if sl else None

def first(db: Session, u: M.User, pid: str, n: int) -> dict | None:
    """What goes with a first purchase: None without extra seats."""
    if not n: return None
    sl = here(db, u, pid) if on(db, u) else None
    if not sl: raise HTTPException(409, CLOSED)
    if n > _most(sl): raise HTTPException(409, f"Up to {_most(sl)} more people can be added to this plan")
    return {"extra": n, "slab": sl, "cost": _cost(sl, n)}

def again(db: Session, s: M.Subscription, p: M.Plan, u: M.User) -> dict | None:
    """What goes with the next payment. The same plan: the steps bought at or today's, whichever is less. Another plan: its own steps of today; when it sells none, no extra seats."""
    r = of_sub(db, s.id); n = r["next"] if r.get("next") is not None else r.get("extra") or 0
    if not n: return None
    today = here(db, u, p.id) if on(db, u) else None; can = [today] if n <= _most(today) else []; had = r.get("slab") if p.id == s.plan_id == r.get("plan") else None
    if had and n <= _most(had):
        from .plan_terms import _move
        mv = _move(db, p.id)
        if not can or not (mv and s.renews_at >= mv["from"]): can.append(had)
    if not can: return None
    sl = min(can, key=lambda x: _cost(x, n)); return {"extra": n, "slab": sl, "cost": _cost(sl, n)}

def plus(pr: dict, x: dict | None) -> dict:
    """The plan's price with the seats in it."""
    if not x: return pr
    from .routes_money import inr
    n = pr["amount"] + x["cost"]; return {**{k: v for k, v in pr.items() if k != "was"}, "amount": n, "display": inr(n, pr["currency"])["display"]}

def note_order(db: Session, o: M.Order, x: dict | None) -> None:
    if x: db.merge(M.KV(ns="plans", key=f"seatorder:{o.id}", value={"extra": x["extra"], "slab": x["slab"]}))

def paid(db: Session, s: M.Subscription, o: M.Order) -> None:
    """A payment began, renewed or changed this subscription: from now on it has the seats of that payment. People for whom there is no place any more are told."""
    x = _kv(db, f"seatorder:{o.id}"); r = db.get(M.KV, ("plans", f"seatsub:{s.id}"), populate_existing=True)
    if not x and not r: return
    if x: db.merge(M.KV(ns="plans", key=f"seatsub:{s.id}", value={**x, "plan": s.plan_id, "next": None}))
    elif r: db.delete(r)
    db.flush()
    from .plan_extras import seats_of
    ids = seats_of(db, s.id); n = room(db, s)
    if len(ids) <= n: return
    db.merge(M.KV(ns="plans", key=f"seats:{s.id}", value=ids[:n]))
    for uid in ids[n:]:
        if db.get(M.User, uid): db.add(M.Notice(user_id=uid, kind="system", title="Your place in a plan has ended", body="The plan has fewer places now.", route="Payments"))

def ahead(db: Session, w) -> list[tuple[M.Subscription, int]]:
    """For the forecast (sales_split.outlook): (subscription, what the places cost at its next payment), of the subscriptions w asks for."""
    S, K = M.Subscription, M.KV; out = []
    from .routes_subs import life_read
    for s, u in db.execute(w.add_columns(M.User).join(M.User, M.User.id == S.user_id).join(K, (K.ns == "plans") & (K.key == func.concat("seatsub:", S.id)))):
        p = db.get(M.Plan, life_read(db, s).pending_plan_id or s.plan_id)
        if p and (x := again(db, s, p, u)): out.append((s, x["cost"]))
    return out

def handed_over(db: Session, sid: str) -> None:
    """plan_give: what was paid stays for this period; the next payment is without extra seats until the new owner chooses some, at today's steps."""
    if (r := db.get(M.KV, ("plans", f"seatsub:{sid}"))): r.value = {**r.value, "slab": None, "next": 0}


# ---------------------------------------------------------------- for the person
@router.get("/money/plans/{pid}/seats")
def quote(pid: str, extra: int = Query(ge=0, le=MOST), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .plan_extras import area_price, meta
    from .plan_terms import may_buy
    from .routes_money import country_of, gate, inr, price_for
    gate(db, u, "subscriptions"); p = db.get(M.Plan, pid)
    if not on(db, u) or not p or not p.active or not may_buy(db, pid): raise HTTPException(404, "Plan not found")
    x = first(db, u, pid, extra); pr = area_price(db, u, pid, price_for(db, p.prices or {}, country_of(u)))
    if not pr: raise HTTPException(400, "This plan has no price for your country")
    all_ = plus(pr, x); return {"extra": extra, "people": int(meta(db, pid)["seats"] or 0) + extra, "plan": inr(pr["amount"]), "seats": inr(x["cost"] if x else 0), "amount": all_["amount"], "display": all_["display"]}

def view(db: Session, u: M.User, s: M.Subscription, m: dict) -> dict:
    """Beside the list of people on the plan: what was bought, what is chosen for the next payment, and up to how many can be chosen."""
    r = of_sub(db, s.id); most = max(_most(here(db, u, s.plan_id)) if on(db, u) else 0, _most(r.get("slab")))
    return {"included": int(m["seats"] or 0), "extra": int(r.get("extra") or 0), "next": r.get("next"), "most": most} if most or r else {}

class NextIn(BaseModel): extra: int = Field(ge=0, le=MOST)

@router.put("/me/subscription/seats/next")
def choose(b: NextIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .plan_extras import list_seats, meta, seats_of
    from .routes_subs import _mine, event, is_trial, life
    s = _mine(db, u); r = of_sub(db, s.id); lc = life(db, s); p = db.get(M.Plan, s.plan_id)
    if not on(db, u) and not r: raise HTTPException(404, "Not found")
    if is_trial(s) or not p or p.period == "once" or lc.cancel_at_period_end: raise HTTPException(409, "This plan has no next payment")
    if lc.pending_plan_id: raise HTTPException(409, "You have chosen another plan for your next payment")
    if lc.renewal_order_id and (o := db.get(M.Order, lc.renewal_order_id)) and o.status in ("created", "creating", "unknown"): raise HTTPException(409, "Your next payment is already open. Pay it or cancel it first, then choose the number")
    most = view(db, u, s, m := meta(db, s.plan_id)).get("most", 0); inside = int(m["seats"] or 0)
    if b.extra > most: raise HTTPException(409, f"Up to {most} more people can be added to this plan" if most else CLOSED)
    if (have := len(seats_of(db, s.id))) > inside + b.extra: raise HTTPException(409, f"{have} people are on your plan. Take {have - inside - b.extra} away first")
    db.merge(M.KV(ns="plans", key=f"seatsub:{s.id}", value={"extra": 0, "slab": None, "plan": s.plan_id, **r, "next": None if b.extra == (r.get("extra") or 0) else b.extra}))
    event(db, s, "seats_next", f"{r.get('extra') or 0} to {b.extra} at the next payment", u.handle); audit(db, u.handle, "subscription.seats_next", f"{s.id} {b.extra}"); db.commit(); return list_seats(u, db)


# ---------------------------------------------------------------- staff
class StepIn(BaseModel): to: int = Field(ge=1, le=MOST); price: int = Field(ge=100, le=100_000_000)      # for one person, for the plan's whole length, in paise
class SeatsIn(BaseModel): planId: str = Field(min_length=3, max_length=40); kind: Literal["graduated", "volume"] = "graduated"; steps: list[StepIn] = Field(max_length=12)
class ItemsIn(BaseModel): items: list[SeatsIn] = Field(min_length=1, max_length=200)

def table(db: Session) -> dict:
    from .plan_extras import meta
    ps = db.scalars(select(M.Plan).order_by(M.Plan.sort, M.Plan.at)).all(); have = {r.key.split(":", 1)[1]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "plans", M.KV.key.like("seatsteps:%")))}
    S = M.Subscription; n = dict(db.execute(select(S.plan_id, func.count()).join(M.KV, (M.KV.ns == "plans") & (M.KV.key == func.concat("seatsub:", S.id))).where(S.status.in_(("active", "past_due"))).group_by(S.plan_id)).all()); out = []
    for p in ps:
        if p.period == "once": continue
        sl = (have.get(p.id) or {}).get("slab"); rows, before = [], 0
        for t in sl["tiers"] if sl else []:
            at = _cost(sl, t["from"]); rows.append({"from": t["from"], "to": t["to"], "price": t["unit"], "sum": _cost(sl, t["to"]), "drops": at < before}); before = rows[-1]["sum"]
        out.append({"id": p.id, "name": p.name, "period": p.period, "active": p.active, "price": (p.prices or {}).get("IN"), "included": int(meta(db, p.id)["seats"] or 0), "kind": sl["type"] if sl else "graduated", "steps": rows, "people": n.get(p.id, 0)})
    return {"on": on(db), "most": MOST, "plans": out}

@router.get("/admin/money/plan-seats")
def desk(a: M.User = Depends(READ), db: Session = Depends(get_db)): return table(db)

@router.put("/admin/money/plan-seats")
def put_steps(b: ItemsIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    from .plan_extras import meta
    from .routes_money import lock_plans
    if not on(db): raise HTTPException(404, "Not found")
    if len({i.planId for i in b.items}) != len(b.items): raise HTTPException(400, "The same plan is in the list twice")
    lock_plans(db); new, said = {}, []
    for i in b.items:
        p = db.get(M.Plan, i.planId)
        if not p: raise HTTPException(404, "Plan not found")
        if p.period == "once": raise HTTPException(422, f"{p.name}: only a plan that is renewed sells more places")
        tiers, at = [], 1
        for t in i.steps:
            if t.to < at: raise HTTPException(422, f"{p.name}: each step must end at a higher number than the one before")
            tiers.append({"from": at, "to": t.to, "unit": t.price}); at = t.to + 1
        if at - 1 + int(meta(db, p.id)["seats"] or 0) > MOST: raise HTTPException(422, f"{p.name}: at most {MOST} people can be on one plan")
        new[p.id] = {"type": i.kind, "tiers": tiers} if tiers else None; said.append(f"{p.name} ({p.period}): " + (", ".join(f"{t['from']} to {t['to']} ₹{t['unit'] / 100:g}" for t in tiers) if tiers else "no more places"))
    seen = {k: _slab(db, k) for k in new}
    if (g := MC.gate(db, a, "policy", "plans.seats", {"items": [i.model_dump() for i in b.items], "seen": seen}, 0, "Prices for more people. " + "; ".join(said)[:400], always=a.role != "owner")): return g
    for k, v in new.items():
        if v: db.merge(M.KV(ns="plans", key=f"seatsteps:{k}", value={"slab": v}))
        elif (r := db.get(M.KV, ("plans", f"seatsteps:{k}"))): db.delete(r)
    audit(db, a.handle, "plan.seat_steps", "; ".join(said)[:900]); db.commit(); return table(db)


def _register():
    from . import makerchecker as MC
    def do(db, p, ap):
        from .price_book import may_approve_prices
        from .routes_money import lock_plans
        may_approve_prices(db, ap); lock_plans(db)
        if any(_slab(db, k) != v for k, v in p["seen"].items()): raise HTTPException(409, "The steps changed since the request. Ask again.")
        return put_steps(ItemsIn(items=p["items"]), ap, db)
    MC.register("plans.seats")(do); MC.LOOK.setdefault("plans.seats", "Plans, prices for more people: does each plan show the steps asked for?")
_register()
