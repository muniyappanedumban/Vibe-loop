"""Planned rides that are looked after (vibeloop15, 27 Dec, booking list sections 25 and 36). Nobody is promised a driver before one said yes.

  rideNewTime  POST /lift/orders/{id}/time {at}, then the other side POST /lift/orders/{id}/time/answer {yes, at}. The agreed price stays; the driver's time is asked again behind the lock.
  rideRounds   a planned request also starts when nobody is free yet. It asks again in rounds, each time drivers who weren't asked; after the most rounds staff see it on the desk "rides-alone" and can ask again or offer it to one driver, who still says yes or no.
  rideHours    a driver's weekly hours (GET/PUT /lift/driver/hours, KV driver_hours/<uid>): planned rides ask people by their hours, also when they are off duty now. GET /lift/free-hours says some, few or none for each hour.
  rideCaps     the most rides for a person on a day and for a district in an hour. Two at the same moment wait for each other."""
from datetime import date, datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session
from . import lift as F, lift_desks as LD, lift_times as LT, models as M, models_lift as L, ring, shop_admin as SA, shop_base as B
from .city_base import DAYS, busy, day_of, field, ist, kv, on, part
from .db import get_db
from .kvutil import kv_lock
from .models_shop_drivers import ShopDriver
from .security import audit, current_user
from .shop_times import TIMES, rule

router = APIRouter(tags=["lift-planned"]); O, A, V = L.LiftOrder, L.LiftAnswer, L.LiftVehicle; NS = "driver_hours"; SOON = 30 * F.MIN
for k in ("rideNewTime", "rideRounds", "rideHours", "rideCaps"): part(k, [F.MASTER, "liftPlanned"] if k != "rideCaps" else [F.MASTER])
TIMES.update({"liftRoundMin": (15, 2, 240, "min", "A planned lift asks again after", "Lifts"), "liftRounds": (4, 1, 20, "count", "Rounds of asking before staff look", "Lifts"),
              "liftOpenMost": (3, 1, 20, "count", "Open requests of one person at once", "Lifts"), "liftDayMost": (0, 0, 100, "count", "Lifts of one person on a day (0: no limit)", "Lifts"), "liftHourMost": (0, 0, 10_000, "count", "Planned lifts of a district in an hour (0: no limit)", "Lifts")})
def _p(o: O) -> dict: return {"state": o.state_code, "district": o.district}


# ---------------------------------------------------------------- a driver's weekly hours
def covers(h: dict, a: int, b: int) -> bool:
    """Is the whole time from a to b inside these weekly hours? An end before the start runs over midnight."""
    def one(t: int) -> bool:
        d = ist(t); n = d.hour * 60 + d.minute; w = d.weekday()
        for day, base in ((DAYS[w], 0), (DAYS[(w - 1) % 7], 1440)):
            for x, y in h.get(day) or []:
                s, e = B._minute(x), B._minute(y); e += 1440 if e <= s else 0
                if s <= n + base < e: return True
        return False
    return all(one(t) for t in (*range(a, b, 30 * F.MIN), max(a, b - 1)))
def hours_of(db: Session, ids: list[str]) -> dict[str, dict]: return {r.key: (r.value or {}).get("hours") or {} for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ids or [""])))}
def later(begin: int) -> bool: return begin > M.now_ms() + SOON
def duty(db: Session, begin: int):
    """lift.DUTY: who may be asked for a planned ride. Without this part: people on duty now, as before."""
    return or_(ShopDriver.on_since.isnot(None), ShopDriver.user_id.in_(select(M.KV.key).where(M.KV.ns == NS))) if later(begin) and on(db, "rideHours") else None
def by_hours(db: Session, rows: list, a, service: str, begin: int, end: int) -> list:
    if not later(begin) or not on(db, "rideHours"): return rows
    h = hours_of(db, [d.user_id for _, d, _ in rows]); return [r for r in rows if (covers(x, begin, end) if (x := h.get(r[1].user_id)) else r[1].on_since is not None)]
F.DUTY.append(duty); F.FREE.append(by_hours)

class HoursIn(BaseModel): hours: dict = Field(max_length=7)
def _driver(db: Session, u: M.User) -> None:
    if not F.on(db, u) or not on(db, "rideHours", u) or not db.get(ShopDriver, u.id): raise HTTPException(404, "Not available")
@router.get("/lift/driver/hours")
def my_hours(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _driver(db, u); return {"hours": kv(db, NS, u.id).get("hours") or {}}
@router.put("/lift/driver/hours")
def set_hours(b: HoursIn, u: M.User = Depends(F.WRITE), db: Session = Depends(get_db)):
    _driver(db, u); h = {d: s for d, s in B.check_hours(b.hours).items() if s}; r = kv_lock(db, NS, u.id, {}); r.value = {"hours": h, "at": M.now_ms()}
    if not h: db.delete(r)
    db.commit(); return {"hours": h}

@router.get("/lift/free-hours")
def free_hours(day: date, service: Literal["bike", "auto", "car", "parcel"], lat: float = Query(ge=6, le=38), lng: float = Query(ge=68, le=98), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """For the planning page. It counts drivers near by their own work place and hours; nobody is named or held, and a driver still has to say yes. The place is used for the answer and not kept."""
    from .shop_drivers import cfg, metres
    F.need(db, u); place = F.where(db, lat, lng)
    if not on(db, "rideHours", u) or not F.on(db, u, "liftPlanned") or not F.open_at(db, "liftPlanned", *place) or F.allow(db, u, service, *place): raise HTTPException(404, "Not available")
    t0 = int(datetime(day.year, day.month, day.day, tzinfo=B.IST).timestamp() * 1000); now = M.now_ms()
    if not now - F.DAY < t0 <= now + rule(db, "liftPlanDays", place={"state": place[0], "district": place[1]}) * F.DAY: raise HTTPException(422, "Choose a day that can be planned")
    box = cfg(db)["maxKm"] / 90; ks = L.VEHICLES if service == "parcel" else (service,); seen: dict = {}
    for d, v in db.execute(select(ShopDriver, V).join(V, V.user_id == ShopDriver.user_id).where(ShopDriver.state == "open", ShopDriver.store_id.is_(None), V.state == "open", V.kind.in_(ks), ShopDriver.lat.between(lat - box, lat + box), ShopDriver.lng.between(lng - box, lng + box)).order_by(V.id).limit(300)):
        if d.user_id not in seen and (metres(d.lat, d.lng, lat, lng) or 0) <= d.km * 1000 and not F._hidden(db, u, x := db.get(M.User, d.user_id)) and not F.cannot(db, x, v, service): seen[d.user_id] = d
    h = hours_of(db, list(seen)); held: dict = {}
    for uid, a, b in db.execute(select(O.driver_id, O.begin_at, O.end_at).where(O.driver_id.in_(list(seen) or [""]), O.state.in_(L.HOLDS), O.begin_at < t0 + F.DAY, O.end_at > t0)): held.setdefault(uid, []).append((a, b))
    out = []
    for i in range(24):
        a, b = t0 + i * F.HOUR, t0 + (i + 1) * F.HOUR; n = 0 if b <= now else sum(1 for uid in seen if h.get(uid) and covers(h[uid], a, b) and not any(x < b and y > a for x, y in held.get(uid, [])))
        out.append({"at": a, "free": "none" if not n else "few" if n < 3 else "some", "past": b <= now})
    return {"hours": out, "note": "This only helps to choose. A lift is sure when a driver said yes and you chose them"}


# ---------------------------------------------------------------- how many
def caps(db: Session, u: M.User, place: tuple, begin: int, planned: bool, but: str = "") -> None:
    """lift.BEFORE_ASK, just before the order is written: whoever comes second waits here and is counted with the first."""
    if not on(db, "rideCaps"): return
    p = {"state": place[0], "district": place[1]}; w = [O.state.in_(("asking", *L.HOLDS, "done")), O.id != but]; d0 = int(datetime.fromisoformat(day_of(begin)).replace(tzinfo=B.IST).timestamp() * 1000); h0 = begin - (begin - d0) % F.HOUR
    if n := rule(db, "liftDayMost", place=p):
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"liftday:{u.id}"})
        if db.scalar(select(func.count()).select_from(O).where(O.person_id == u.id, O.begin_at >= d0, O.begin_at < d0 + F.DAY, *w)) >= n: raise HTTPException(409, f"At most {n} lifts on one day")
    if planned and (n := rule(db, "liftHourMost", place=p)):
        k = place[1] or place[0] or "IN"; db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"lifthour:{k}:{h0}"})
        if db.scalar(select(func.count()).select_from(O).where(O.later_at.isnot(None), O.district == place[1] if place[1] else O.state_code == place[0], O.begin_at >= h0, O.begin_at < h0 + F.HOUR, *w)) >= n: raise HTTPException(409, "This hour is full. Choose another time")
F.BEFORE_ASK.append(caps)


# ---------------------------------------------------------------- another time
class TimeIn(BaseModel): at: int | None = Field(ge=0)
class SayIn(BaseModel): yes: bool; at: int = Field(ge=0)
def _when(ms: int) -> str: d = ist(ms); return f"{d.day} {d:%B}, {d:%H:%M}"
def _new(db: Session, u: M.User, o: O, at: int) -> None:
    now = M.now_ms()
    if not now + 10 * F.MIN <= at <= now + rule(db, "liftPlanDays", place=_p(o)) * F.DAY: raise HTTPException(422, "Choose a time from 10 minutes from now, within the days that can be planned")
    if o.state != "booked" or not o.later_at or o.trip_id: raise HTTPException(409, "The time of this one can't be changed now")
@router.post("/lift/orders/{oid}/time")
def ask_time(oid: str, b: TimeIn, u: M.User = Depends(F.WRITE), db: Session = Depends(get_db)):
    """One side asks for another time; at null takes the question back. Nothing changes until the other side says yes."""
    if not on(db, "rideNewTime", u): raise HTTPException(404, "Not available")
    o = F._of(db, u, oid)
    if b.at is None: LT._write(o, newTime=None) if (LT.kept(o).get("newTime") or {}).get("by") == u.id else None; out = F.order_json(db, o, u); db.commit(); return out
    _new(db, u, o, b.at); had = LT.kept(o).get("newTime") or {}
    if had.get("by") == u.id and had.get("at") == b.at: return F.order_json(db, o, u)
    if b.at == o.later_at: raise HTTPException(422, "This is the time already")
    LT._write(o, newTime={"at": b.at, "by": u.id, "said": M.now_ms()}); other = o.driver_id if o.person_id == u.id else o.person_id
    F.tell(db, other, "Another time?", f"{o.number}: {_when(b.at)} and not {_when(o.later_at)}. Say yes or no", o.id, "LiftWork" if other == o.driver_id else "LiftOrder"); out = F.order_json(db, o, u); db.commit(); return out
@router.post("/lift/orders/{oid}/time/answer")
def say_time(oid: str, b: SayIn, u: M.User = Depends(F.WRITE), db: Session = Depends(get_db)):
    """at: the time that was read, so a yes never lands on another one. A running question can be answered also when the switch went off."""
    o = F._of(db, u, oid); q = LT.kept(o).get("newTime")
    if not q or q["by"] == u.id or q["at"] != b.at: raise HTTPException(409, "This was changed. Look again")
    if b.yes:
        _new(db, u, o, q["at"]); long = o.end_at - o.begin_at; db.scalar(select(ShopDriver.user_id).where(ShopDriver.user_id == o.driver_id).with_for_update())
        if F.busy(db, o.driver_id, q["at"], q["at"] + long, but=o.id): raise HTTPException(409, "You have something else at that time" if u.id == o.driver_id else "The driver has something else at that time")
        caps(db, db.get(M.User, o.person_id), (o.state_code, o.district), q["at"], True, but=o.id); LT._write(o, newTime=None, times=[*(LT.kept(o).get("times") or []), {"from": o.later_at, "to": q["at"], "by": q["by"], "yes": u.id, "at": M.now_ms()}][-10:]); o.later_at = o.begin_at = q["at"]; o.end_at = q["at"] + long
    else: LT._write(o, newTime=None)
    F.tell(db, q["by"], "The new time is agreed" if b.yes else "The time stays", f"{o.number}: {_when(o.later_at)}", o.id, "LiftWork" if q["by"] == o.driver_id else "LiftOrder"); out = F.order_json(db, o, u); db.commit(); return out


# ---------------------------------------------------------------- asking in rounds
def keep_on(db: Session, begin: int, planned: bool) -> bool:
    """lift.KEEP_ON: a planned request may start with nobody to ask yet."""
    return planned and later(begin) and on(db, "rideRounds")
F.KEEP_ON.append(keep_on)
def first(db: Session, o: O, old: str) -> None:
    if old == "" and o.later_at and not o.trip_id and on(db, "rideRounds"): LT._write(o, round={"n": 1, "at": M.now_ms()})
F.ON_STEP.append(first)
def yeses(db: Session, o: O) -> int: return db.scalar(select(func.count()).select_from(A).where(A.order_id == o.id, A.state == "yes")) or 0
def ask_more(db: Session, o: O) -> int:
    """One round, the order is locked: drivers who are free then and weren't asked, and those who didn't answer ring once more."""
    u = db.get(M.User, o.person_id); a = F.Pt(lat=o.from_lat, lng=o.from_lng); most = rule(db, "liftRingMost", place=_p(o)); had = {x.driver_id: x.state for x in db.scalars(select(A).where(A.order_id == o.id))}
    got = [(x, v) for x, v in F.free_now(db, u, a, o.service, o.begin_at, o.end_at, o.women, (o.state_code, o.district), most + len(had), F._kg(o), LT.kept(o).get("kind")) if x.id not in had][:most]; area = " to ".join(F.area_names(db, [o])[o.id])
    for x, v in got: db.add(A(order_id=o.id, driver_id=x.id, vehicle_id=v.id)); F.tell(db, x.id, "New lift request", f"{area}, {o.km} km, {_when(o.begin_at)}", o.id, "LiftWork")
    db.flush(); ring.stop(db, o.id); db.flush(); ring.start(db, o.id, [x.id for x, _ in got] + [i for i, s in had.items() if s == "rang"], "lift", "LiftWork", {"id": o.id}, rule(db, "liftAnswerSec", place=_p(o))); return len(got)
def rounds(db: Session) -> int:
    """lift.SWEEP. A round that is due is asked once; the last one gives it to staff."""
    if not on(db, "rideRounds"): return 0
    now, n = M.now_ms(), 0
    for i in list(db.scalars(select(O.id).where(O.state == "asking", O.later_at.isnot(None), O.until_at > now, O.trip_id.is_(None)).order_by(O.begin_at).limit(500))):
        o = F.locked(db, i); r = LT.kept(o).get("round") if o and o.state == "asking" else None
        if not r or r.get("staff") or now < r["at"] + rule(db, "liftRoundMin", place=_p(o)) * F.MIN or yeses(db, o): db.commit(); continue
        if r["n"] >= rule(db, "liftRounds", place=_p(o)): LT._write(o, round={**r, "staff": now}); F.tell(db, o.person_id, "Still nobody", f"{o.number}: our team looks for a driver now. It isn't booked until one says yes", o.id)
        else: ask_more(db, o); LT._write(o, round={"n": r["n"] + 1, "at": now})
        n += 1; db.commit()
    return n
F.SWEEP.append(rounds)
def extra(db: Session, o: O, me: M.User) -> dict:
    k = LT.kept(o); out = {}
    if (q := k.get("newTime")) and o.state == "booked": out["newTime"] = {"at": q["at"], "mine": q["by"] == me.id}
    if o.state == "booked" and o.later_at and not o.trip_id and on(db, "rideNewTime", me): out["canTime"] = True
    if o.person_id == me.id and o.state == "asking" and (r := k.get("round")): out["round"] = {"n": r["n"], "staff": bool(r.get("staff"))}
    return out
F.EXTRA.append(extra)


# ---------------------------------------------------------------- staff
def _alone(o: O) -> bool: return o.state == "asking" and bool(o.later_at) and not o.trip_id
@SA.desk("rides-alone", "Planned rides without a driver", area="shop_help", group="Lift", busy=busy("rideRounds"), quiet=True)
def alone(db: Session, a: M.User, q: SA.Ask) -> dict:
    off = LD._off(q); w = [x for x in (q.where.sql(O.state_code, O.district),) if x is not None] + ([O.state_code == q.state] if q.state else []) + ([O.district == q.district] if q.district else []) + ([O.number.icontains(q.q, autoescape=True)] if q.q else [])
    rows = list(db.scalars(select(O).where(O.state == "asking", O.later_at.isnot(None), O.trip_id.is_(None), O.until_at > M.now_ms(), ~select(A.id).where(A.order_id == O.id, A.state == "yes").exists(), *w).order_by(O.begin_at, O.id).offset(off).limit(q.limit + 1))); names = F.area_names(db, rows)
    return {"head": ["Number", "Kind", "Way", "Begins", "Rounds", "Asked", "Ends by itself"], "next": LD._page(rows, q, off), "note": "Nobody said yes yet, and the person knows it. You can ask again or offer it to one driver: the driver still says yes or no.",
            "rows": [{"id": o.id, "cells": [o.number, LD.KIND.get(o.service, o.service), " to ".join(names[o.id]), {"at": o.begin_at}, f"{r.get('n', 1)}" + (", now ours" if r.get("staff") else ""), db.scalar(select(func.count()).select_from(A).where(A.order_id == o.id)), {"at": o.until_at}]} for o in rows[:q.limit] for r in [LT.kept(o).get("round") or {}]]}
@SA.one("rides-alone")
def alone_one(db: Session, a: M.User, rid: str) -> dict | None:
    o = db.get(O, rid)
    if not o or not _alone(o) or not o.person_id: return None
    rows = db.execute(select(A, M.User).join(M.User, M.User.id == A.driver_id).where(A.order_id == o.id).order_by(A.at)).all(); had = {x.driver_id for x, _ in rows}; near = F.free_now(db, db.get(M.User, o.person_id), F.Pt(lat=o.from_lat, lng=o.from_lng), o.service, o.begin_at, o.end_at, o.women, (o.state_code, o.district), 30 + len(had), F._kg(o), LT.kept(o).get("kind"))
    return {"title": f"{o.number}, {LD.KIND.get(o.service, o.service)}", "tags": ["Asking"], "place": _p(o), "facts": [["Way", f"{o.km} km", " to ".join(F.area_names(db, [o])[o.id])], ["Begins", "", {"at": o.begin_at}], ["Free then and near", "By their work place and hours", len(near)]],
            "table": {"head": ["Driver", "Answer", "Asked"], "rows": [[SA.person(u), {"rang": "No answer", "yes": "Yes", "no": "No", "gone": "Over"}[x.state], {"at": x.at}] for x, u in rows]},
            "actions": [{"key": "again", "name": "Ask again now"}, {"key": "offer", "name": "Offer it to a driver", "fields": [field("near", "Free then", "choice", choices=[[x.id, f"{x.name} {x.handle}"] for x, _ in near if x.id not in had]), field("handle", "Or another driver, by the @name")]}]}
@SA.act("rides-alone")
def alone_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    o = F.locked(db, rid)
    if not o or not _alone(o) or o.until_at <= M.now_ms(): raise HTTPException(409, "This one is over or has a driver")
    if action == "again": n = ask_more(db, o); LT._write(o, round={"n": (LT.kept(o).get("round") or {}).get("n", 1) + 1, "at": M.now_ms()}); return {"said": f"{n} new drivers were asked" if n else "Nobody new is free then"}
    h = str(v.get("handle") or "").strip(); d = db.get(M.User, str(v.get("near"))) if v.get("near") else db.scalar(select(M.User).where(func.lower(M.User.handle).in_({h.lower(), "@" + h.lower().lstrip("@")}))) if h else None
    if not d or d.id == a.id: raise HTTPException(422, "Choose a driver, not yourself")
    if x := db.scalar(select(A).where(A.order_id == o.id, A.driver_id == d.id)): raise HTTPException(409, {"rang": "This driver was asked and hasn't answered", "yes": "This driver said yes"}.get(x.state, "This driver said no"))
    vs = list(db.scalars(select(V).where(V.user_id == d.id, V.state == "open").order_by(V.id))); k = LT.kept(o).get("kind"); why = "This driver has no checked vehicle for it"
    for w in vs:
        if k and w.seats < k["seats"]: continue
        if not (why := F.cannot(db, d, w, o.service, F._kg(o))): break
    else: raise HTTPException(409, why)
    if F._hidden(db, db.get(M.User, o.person_id), d) or o.women and not F.woman_drives(db, d) or F.allow(db, d, o.service, o.state_code, o.district): raise HTTPException(409, "This driver can't take this one")
    if F.busy(db, d.id, o.begin_at, o.end_at, but=o.id): raise HTTPException(409, "This driver has something else at that time")
    db.add(A(order_id=o.id, driver_id=d.id, vehicle_id=w.id)); db.flush(); F.tell(db, d.id, "Our team asks you", f"{' to '.join(F.area_names(db, [o])[o.id])}, {o.km} km, {_when(o.begin_at)}. Say yes with your price, or no", o.id, "LiftWork"); audit(db, a.handle, "lift.offered", f"{o.id}: {d.id}"); return {"said": "Asked. The driver says yes or no"}
@SA.tile
def _tile(db: Session, a: M.User, w: SA.Where) -> dict | None:
    if not on(db, "rideRounds"): return None
    f = w.sql(O.state_code, O.district); n = sum(1 for o in db.scalars(select(O).where(O.state == "asking", O.later_at.isnot(None), O.until_at > M.now_ms(), *([] if f is None else [f])).limit(500)) if (LT.kept(o).get("round") or {}).get("staff"))
    return {"name": "Planned rides without a driver", "value": n, "note": "", "desk": "rides-alone"} if n else None
