"""Giving deliveries (vibeloop15, 27 Dec, booking list sections 39 and 40). It adds to shop_drivers and the dispatch desk; a job, its codes and its proof stay there.

  jobAuto      a job nobody took is given to the nearest free delivery person who left this part on for themselves. They can give it back, and don't get the same one again.
  jobRounds    a job nobody took asks again in rounds; after the most rounds staff and the store hear of it.
  jobPriority  staff put a job first: first in every list, first to be given.
  jobEarly     somebody is called some minutes before the food is ready. The packet can't leave before the store says it is packed.
  jobGotIt     the buyer says "I have it" at the door instead of the code (POST /shop-jobs/of/{ref}/got). Never with cash to take.
  orderSteps   GET /shop-jobs/steps/{ref}: accepted, being made, ready, driver, picked up, on the way, delivered, each with its time when it really happened.
Desk "jobs-stuck": deliveries that need our people. There staff can also allow a hand-over without the code, always with a reason (KV jobasks/<job> keeps the rounds, nothing about a person but who was given it)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_drivers as D, shop_order_times as OT, shop_orders as OR
from .city_base import MIN, field, kv, on, part
from .db import get_db
from .kvutil import kv_lock
from .models_shop_drivers import LIVE, OVER, ShopDriver, ShopJob
from .ratelimit import write_limit
from .security import audit, current_user
from .shop_times import TIMES, rule

router = APIRouter(tags=["shop-giving"]); J, P, O = ShopJob, S.ShopOrderPart, S.ShopOrder; NS = "jobasks"
for k in ("jobAuto", "jobRounds", "jobPriority", "jobEarly", "jobGotIt", "orderSteps", "doorQr"): part(k, ["shopDrivers"])
TIMES.update({"jobAutoSec": (90, 15, 1800, "sec", "A delivery nobody took is given by itself after", "Delivery"), "jobRoundMin": (3, 1, 60, "min", "A delivery nobody took asks again after", "Delivery"), "jobRounds": (4, 1, 30, "count", "Rounds of asking before staff look", "Delivery"),
              "jobEarlyMin": (10, 1, 90, "min", "A delivery person is called before the food is ready", "Delivery")})
def asks(db: Session, jid: str) -> dict: return kv(db, NS, jid)
def note(db: Session, jid: str, **v) -> dict: r = kv_lock(db, NS, jid, {}); r.value = {**(r.value or {}), **v}; return r.value
def since(j: J) -> int: return next((s["at"] for s in reversed(j.steps or []) if s["to"] == "open"), j.at)


# ---------------------------------------------------------------- by itself
def may_get(db: Session, uid: str) -> bool: u = db.get(M.User, uid); return bool(u) and not u.suspended and on(db, "jobAuto", u)
def give(db: Session, jid: str) -> str | None:
    """One job to one person, or nothing. The driver's row first and then the job, the same order as the driver's own tap; whoever is second sees that it is taken."""
    j = db.get(J, jid, populate_existing=True); gave = asks(db, jid).get("gave") or []
    if not j or j.state != "open": return None
    for uid in [x for x in D._free(db, j, 50) if x not in gave and may_get(db, x)][:10]:
        d = db.get(ShopDriver, uid, with_for_update=True, populate_existing=True); j = db.scalar(select(J).where(J.id == jid).with_for_update().execution_options(populate_existing=True))
        if j.state != "open": return None
        if d.on_since is None or uid not in D._free(db, j, 500) or D.cannot(db, d, D.cfg(db)): continue
        j.driver_id = uid; D._step(db, j, "taken", "auto"); note(db, jid, gave=[*gave, uid][-20:]); u = db.get(M.User, uid); D._tell(db, uid, "A delivery for you", f"{j.from_name} to {j.to_area}. You can give it back", j.id, "DriverWork"); D._tell(db, j.buyer_id, f"{u.name.split(' ')[0]} will bring your order", j.from_name, j.order_ref); return uid
    return None
def again(db: Session, j: J) -> int:
    """One more round: everybody who is free now rings, also people who came on duty since."""
    from . import ring
    ids = D._free(db, j, 20); ring.stop(db, j.id); db.flush()
    for uid in ids: D._tell(db, uid, "Still waiting for somebody", f"{j.from_name} to {j.to_area}", j.id, "DriverWork")
    ring.start(db, j.id, ids, "job", "DriverWork", {"id": j.id}, D.cfg(db)["offerSeconds"]); return len(ids)
def early(db: Session) -> int:
    """Orders that are being made and will be ready soon: the job is made now, with the same words and pay as at "packed"."""
    now, n = M.now_ms(), 0
    for i in list(db.scalars(select(P.id).outerjoin(J, J.order_ref == P.id).where(P.state == "accepted", P.service.in_(("quick", "standard")), P.state_at > now - 12 * 60 * MIN, J.id.is_(None)).order_by(P.state_at).limit(300))):
        p = db.scalar(select(P).where(P.id == i).with_for_update().execution_options(populate_existing=True)); s = db.get(S.ShopStore, p.store_id); o = db.get(O, p.order_id)
        if p.state != "accepted" or s.self_delivery or not B.on(db, db.get(M.User, o.buyer_id), "shopDrivers"): db.commit(); continue
        t = OT.of_part(o, p, s, None, None, OT.cooks(db, [p.id]).get(p.id), now)["ready"]["about"]
        if t and t - now <= rule(db, "jobEarlyMin", s) * MIN: OR._driver(db, o, p, s, "accepted", "packed"); n += 1
        db.commit()
    return n
def not_packed(db: Session, j: J, code) -> None:
    p = db.get(P, j.order_ref) if j.work != "parcels" else None
    if p and p.state == "accepted": raise HTTPException(409, "The store is still packing. Wait for it a moment")
D.BEFORE_PICK.insert(0, not_packed)
def sweep(db: Session) -> dict:
    """With the drivers' clock. Priority first, then the one that waits longest."""
    auto, rounds, n = on(db, "jobAuto"), on(db, "jobRounds"), {"early": 0, "given": 0, "rounds": 0, "staff": 0}
    if on(db, "jobEarly"): n["early"] = early(db)
    if not auto and not rounds: return n
    now = M.now_ms(); rows = db.execute(select(J.id, J.at).where(J.state == "open", J.at > now - 2 * D.DAY).order_by(J.at).limit(500)).all(); firsts = first(db, [i for i, _ in rows])
    for i, _ in sorted(rows, key=lambda r: (r[0] not in firsts, r[1])):
        j = db.get(J, i, populate_existing=True); t = since(j); s = db.get(S.ShopStore, j.store_id) if j.store_id else None
        if auto and not j.own_only and now - t >= rule(db, "jobAutoSec", s) * 1000 and give(db, i): n["given"] += 1; db.commit(); continue
        db.commit()
        if not rounds: continue
        j = db.scalar(select(J).where(J.id == i).with_for_update().execution_options(populate_existing=True)); a = asks(db, i); r = a.get("round") if (a.get("round") or {}).get("since") == t else {"since": t, "n": 1, "at": t}      # it came back: the rounds begin again
        if j.state == "open" and not r.get("staff") and now - r["at"] >= rule(db, "jobRoundMin", s) * MIN:
            if r["n"] >= rule(db, "jobRounds", s):
                note(db, i, round={**r, "staff": now}); n["staff"] += 1
                if j.sender_id: D._tell(db, j.sender_id, "Nobody took it yet", f"{j.from_name} to {j.to_area}: our team looks for somebody", j.order_ref)
            else: again(db, j); note(db, i, round={**r, "n": r["n"] + 1, "at": now}); n["rounds"] += 1
        db.commit()
    return n


# ---------------------------------------------------------------- first in the list
def first(db: Session, ids: list[str]) -> set[str]:
    """shop_drivers.FIRST"""
    return {r.key for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ids or [""]))) if (r.value or {}).get("first")} if on(db, "jobPriority") else set()
D.FIRST.append(first)
def clean(db: Session, j: J, old: str) -> None:
    if j.state in OVER and (r := db.get(M.KV, (NS, j.id))): db.delete(r)
D.ON_STEP.append(clean)


# ---------------------------------------------------------------- the buyer
@router.post("/shop-jobs/of/{ref}/got")
def got(ref: str, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    """The buyer has the packet in their hand: the driver can finish without the code. Photos the admin asks for are still asked."""
    if not on(db, "jobGotIt", u): raise HTTPException(404, "Not available")
    j = D._of(db, ref, u, True); h = dict(j.home or {})
    if h.get("buyer") and j.state in ("at_door", "delivered"): return {"got": True}
    if j.state != "at_door" or not j.driver_id: raise HTTPException(409, "The delivery person isn't at the door yet")
    if j.cash_paise: raise HTTPException(409, "There is cash to give, so say the code to the delivery person")
    j.home = {**h, "buyer": M.now_ms()}; D._tell(db, j.driver_id, "The buyer has it", "Press Delivered, no code is needed", j.id, "DriverWork"); db.commit(); return {"got": True}

STEPS = (("accepted", "Accepted"), ("making", "Being made"), ("ready", "Ready"), ("driver", "Delivery person found"), ("picked", "Picked up"), ("way", "On the way"), ("there", "At the door"), ("delivered", "Delivered"))
def steps(db: Session, p: P, j: J | None) -> list[dict]:
    """Only what really happened has a time. "Being made" is known when the store started the cooking clock; a step that is behind a later one is done without a time."""
    st = OT.last(p); js: dict = {}
    for x in (j.steps if j else None) or []:
        if x["to"] == "open": js = {}      # given back: a new person
        js[x["to"]] = x["at"]
    cook = (OT.cooks(db, [p.id]).get(p.id) or {}).get("from"); ready = st.get("packed") if p.state != "accepted" else None; t = {"accepted": st.get("accepted"), "making": cook, "ready": ready, "driver": js.get("taken"), "picked": st.get("picked_up") or js.get("picked"), "there": js.get("at_door"), "delivered": st.get("delivered")}
    t["way"] = t["picked"] if j and j.state == "picked" and j.live and j.live.get("at", 0) > (t["picked"] or 0) or t["there"] or t["delivered"] else None
    keys = [k for k, _ in STEPS if p.service != "collect" or k in ("accepted", "making", "ready", "delivered")]; far = max((i for i, k in enumerate(keys) if t.get(k)), default=-1)
    return [{"key": k, "name": dict(STEPS)[k], "done": i <= far, "at": t.get(k), "now": i == far} for i, k in enumerate(keys)]
@router.get("/shop-jobs/steps/{ref}")
def my_steps(ref: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(P, ref); o = db.get(O, p.order_id) if p else None
    if not on(db, "orderSteps", u) or not o or o.buyer_id != u.id: raise HTTPException(404, "Not found")
    j = OT.job_of(db, p); end = p.state if p.state in ("cancelled", "refused", "came_back") else "going_back" if j and j.state == "going_back" else None
    return {"steps": steps(db, p, j), "ended": end, "gotIt": bool(j) and j.state == "at_door" and not j.cash_paise and not (j.home or {}).get("buyer") and on(db, "jobGotIt", u), "qr": on(db, "doorQr", u)}


# ---------------------------------------------------------------- our people
def _where(q: SA.Ask) -> list:
    st = S.ShopStore; f = q.where.sql(st.state_code, st.district); return ([] if f is None else [J.store_id.in_(select(st.id).where(f))]) + ([J.store_id.in_(select(st.id).where(st.state_code == q.state))] if q.state else [])
IS = {"open": "Nobody took it", "taken": "On the way to the store", "picked": "On the way to the buyer", "at_door": "At the door", "going_back": "Goes back"}
@SA.desk("jobs-stuck", "Deliveries that need us", area="shop_drivers", group="Delivery people", part="shopDrivers", busy=lambda db: bool(db.scalar(select(J.id).where(J.state.in_(LIVE)).limit(1))))
def stuck(db: Session, a: M.User, q: SA.Ask) -> dict:
    now = M.now_ms(); w = [J.state == "open"] if q.tab == "open" else [J.state == "at_door"] if q.tab == "door" else [or_((J.state == "open") & (J.at < now - 10 * MIN), J.tries > 0, (J.state == "at_door") & (J.at < now - 30 * MIN), J.state == "going_back")]
    rows = list(db.scalars(select(J).where(*w, J.state.notin_(OVER), *_where(q), *([or_(J.from_name.icontains(q.q, autoescape=True), J.id == q.q, J.order_ref == q.q)] if q.q else [])).order_by(J.at, J.id).offset(off := int(q.after) if q.after.isdigit() else 0).limit(q.limit + 1))); us = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_([j.driver_id for j in rows if j.driver_id])))}; fs = first(db, [j.id for j in rows])
    return {"tabs": [["", "Need a look"], ["open", "Nobody took it"], ["door", "At the door"]], "head": ["From", "Area", "Is", "Driver", "Rounds", "Wrong codes", "Since"], "next": str(off + q.limit) if len(rows) > q.limit else None, "note": "The area only, never the door or the code.",
            "rows": [{"id": j.id, "cells": [j.from_name, j.to_area, IS[j.state] + (", first" if j.id in fs else ""), SA.person(us.get(j.driver_id), "") if j.driver_id else "", r.get("n", "") if (r := asks(db, j.id).get("round") or {}) else "", j.tries or "", {"at": (j.steps or [{"at": j.at}])[-1]["at"]}]} for j in rows[:q.limit]]}
@SA.one("jobs-stuck")
def stuck_one(db: Session, a: M.User, rid: str) -> dict | None:
    j = db.get(J, rid)
    if not j or j.state in OVER: return None
    s = db.get(S.ShopStore, j.store_id) if j.store_id else None; h = j.home or {}; n = asks(db, rid); f = rid in first(db, [rid])
    return {"title": f"{j.from_name} to {j.to_area}", "tags": [IS[j.state], *(["First"] if f else [])], "place": {"state": s.state_code if s else None, "district": s.district if s else None}, "facts": [["Driver", "", SA.person(db.get(M.User, j.driver_id)) if j.driver_id else "Nobody yet"], ["Wrong codes", "", j.tries], ["Cash to take", "", {"paise": j.cash_paise} if j.cash_paise else "None"], ["Hand-over without the code", "", "Allowed: " + h["allowed"]["reason"] if h.get("allowed") else "Not allowed"], ["Rounds of asking", "", (n.get("round") or {}).get("n", 1)]],
            "table": {"head": ["When", "What", "Who"], "rows": [[{"at": x["at"]}, x["to"].replace("_", " "), x.get("by", "")] for x in j.steps or []]},
            "actions": [*([{"key": "allow", "name": "Allow the hand-over without the code"}] if j.state == "at_door" and not h.get("allowed") else []), *([{"key": "unallow", "name": "Take the permission back", "danger": True}] if j.state == "at_door" and h.get("allowed") else []), *([{"key": "again", "name": "Ask everybody again"}] if j.state == "open" else []),
                        *([{"key": "first" if not f else "notfirst", "name": "Put it first" if not f else "Not first any more"}] if j.state == "open" and on(db, "jobPriority") else [])]}
@SA.act("jobs-stuck")
def stuck_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    j = db.scalar(select(J).where(J.id == rid).with_for_update().execution_options(populate_existing=True))
    if not j: raise HTTPException(404, "Not found")
    if a.id in (j.driver_id, j.buyer_id, j.sender_id): raise HTTPException(403, "Somebody else must decide about your own delivery")
    if action in ("allow", "unallow"):
        if j.state != "at_door": raise HTTPException(409, "Only at the door")
        h = {k: x for k, x in (j.home or {}).items() if k != "allowed"}; j.home = {**h, "allowed": {"by": a.id, "reason": reason[:300], "at": M.now_ms()}} if action == "allow" else h
        if action == "allow": D._tell(db, j.driver_id, "You can finish it", "Our team allowed this hand-over without the code", j.id, "DriverWork"); D._tell(db, j.buyer_id, "Handed over without the code", "Our team allowed it. Something wrong? Open the order and tell us", j.order_ref)
        audit(db, a.handle, "shop.job.allowed" if action == "allow" else "shop.job.unallowed", f"{rid}: {reason}"); return {"said": "Allowed. The driver was told" if action == "allow" else "Taken back"}
    if j.state != "open": raise HTTPException(409, "Somebody has it now")
    if action == "again": return {"said": f"{again(db, j)} people were asked"}
    note(db, rid, first=action == "first"); return {"said": "Saved"}
@SA.tile
def _tile(db: Session, a: M.User, w: SA.Where) -> dict | None:
    if not on(db, "jobRounds"): return None
    n = db.scalar(select(func.count()).select_from(J).where(J.state == "open", J.at < M.now_ms() - 10 * MIN, *_where(SA.Ask(w)))); return {"name": "Deliveries nobody took", "value": n, "note": "", "desk": "jobs-stuck"} if n else None
