"""Times and codes of a Lift order (owner 16 Dec, REST_23 section P; features.liftTimes, OFF). No address of its own: it adds to what lift.py already answers.

  order.times   null while the part is off, else {here, start, arrive}, each {about, at, late}: about = reckoned (always said as "about"), at = when it really happened, late = minutes.
                What isn't known stays null, and an estimate that has passed is null again: only the minutes late go on. The shop uses the same shape.
  order.needs   for the driver: {start, end}: is a code asked. Never the code itself, and staff never see one.
An own-way drop: the times of that person's own part (from their pick up to their stop), not of the whole trip.
The minutes of the way, the rules for the codes and the smallest delay that is said are written into the first step when the order is made, so a later change touches new orders only."""
import math
from sqlalchemy.orm import Session
from . import lift as F, live_eta as LE, models as M, models_lift as L
from .shop_times import TIMES, rule

PART = "liftTimes"; MIN = F.MIN; FRESH = 5 * MIN; O = L.LiftOrder
_CAP = {s: s.capitalize() for s in L.SERVICES}; _SAID = {"bike": "bike lift", "auto": "auto lift", "car": "car lift", "way": "own-way drop", "parcel": "parcel"}
TIMES.update({"liftLateSayMin": (5, 1, 60, "min", "Late is said from", "Lifts")})
TIMES.update({f"liftStartCode{_CAP[s]}": (1, 0, 1, "yes", f"Code at the start, {_SAID[s]}", "Lifts") for s in L.SERVICES})
TIMES.update({f"liftEndCode{_CAP[s]}": (int(s == "parcel"), 0, 1, "yes", f"Code at the end, {_SAID[s]}", "Lifts") for s in L.SERVICES})


# ---------------------------------------------------------------- what an order keeps from the moment it was made
def shown(db: Session, u: M.User, state: str | None, district: str | None) -> bool: return F.on(db, u, PART) and F.open_at(db, PART, state, district)
def keep(db: Session, u: M.User, service: str, place: tuple, mins: int, after: int = 0) -> dict:
    """after: minutes from the driver's start to this person's pick up (own-way drop)."""
    p = {"state": place[0], "district": place[1]}; c = _CAP[service]
    return {"min": mins, "after": after, "codes": [rule(db, f"liftStartCode{c}", place=p) == 1, rule(db, f"liftEndCode{c}", place=p) == 1], "say": rule(db, "liftLateSayMin", place=p), "P": shown(db, u, *place)}
def kept(o: O) -> dict: return (o.steps or [{}])[0].get("keep") or {}
def _write(o: O, **more) -> None: s = list(o.steps or [{}]); s[0] = {**s[0], "keep": {**kept(o), **more}}; o.steps = s
def codes(o: O) -> tuple[bool, bool]: c = kept(o).get("codes") or [True, o.service == "parcel"]; return bool(c[0]), bool(c[1])
def driver_side(db: Session, o: O, d: M.User) -> None: _write(o, D=shown(db, d, o.state_code, o.district))
def start_of(o: O) -> int: return o.begin_at + int(kept(o).get("after") or 0) * MIN


# ---------------------------------------------------------------- the times
def _from(o: O, lat: float | None, lng: float | None, now: int, to: str = "start") -> int | None:
    """When the driver gets there, from the newest place of the phone: the straight way and three tenths, as everywhere in Lift."""
    v = o.live
    if not v or lat is None or lng is None or now - v["at"] > FRESH: return None
    if m := LE.minutes(v, to, now): return now + m * MIN      # by road, when our road server said it
    return v["at"] + math.ceil(F.metres(v["lat"], v["lng"], lat, lng) * 1.3 / 1000 * 60 / F.SPEED[o.service]) * MIN
def first_point(o: O, now: int) -> None:
    """A lift for now has no planned time: what was first said to the person is what "late" is counted from."""
    if o.state == "booked" and not o.later_at and kept(o) and "start" not in kept(o) and (t := _from(o, o.from_lat, o.from_lng, now)): _write(o, start=t)
def times(o: O, now: int) -> dict:
    k = kept(o); mins = k.get("min"); plan = start_of(o) if o.later_at else k.get("start"); runs = o.state in L.HOLDS[1:]
    at = {s["to"]: s["at"] for s in o.steps or []}; real = {"here": at.get("here"), "start": at.get("riding"), "arrive": at.get("done")}; about: dict = {}; end: dict = {}; gone = False
    if runs:
        most = lambda *x: max((y for y in x if y is not None), default=None)  # noqa: E731
        h = real["here"] or most(_from(o, o.from_lat, o.from_lng, now), plan); gone = not real["here"] and h is not None and h < now - MIN      # they should be here and aren't: nobody knows the rest
        s = real["start"] or most(h and max(h, now), plan) if h else None; a = (_from(o, o.to_lat, o.to_lng, now, "end") if real["start"] else None) or (s + mins * MIN if s and mins else None); about = {"here": h, "start": s, "arrive": a}
        if a is not None: end["arrive"] = max(a, now)
        if s is not None: end["start"] = max(s, now)
        if h is not None: end["here"] = max(h, now)
    want = {"here": plan, "start": plan, "arrive": plan + mins * MIN if plan and mins else None}; out = {}
    for x in ("here", "start", "arrive"):
        a, r = about.get(x), real[x]; e = r or end.get(x); late = (e - want[x]) // MIN if e and want[x] else 0
        out[x] = {"about": a if a and not r and not gone and a >= now - MIN else None, "at": r, "late": late if late >= (k.get("say") or 1) else 0}
    return out
def of(db: Session, o: O, me: M.User) -> dict | None:
    return times(o, M.now_ms()) if kept(o).get("P" if o.person_id == me.id else "D") and PART not in (F.mine(me).get("off") or []) and o.state in (*L.HOLDS[1:], "done") else None
def _extra(db: Session, o: O, me: M.User) -> dict:
    s, e = codes(o); return {"times": of(db, o, me), **({} if o.person_id == me.id else {"needs": {"start": s, "end": e}})}
F.EXTRA.append(_extra)
