"""Lift: the one chat of an order, the alerts until it is over, and the call in it (LIFT_PLAN.md, vibeloop3). No switch of its own: it lives with lift (OFF).

Both said yes (booked): a Hush chat of exactly these two opens, with the order's number as its name and a line for each step. Nobody owns it: nobody can be added,
and no setting of it can be changed. It is not their ordinary chat, so nobody stays in anybody's contacts. Admin's hours after the end it closes for words and calls; what was said
stays readable and either one may leave it. A LoopVib call never shows a phone number; "Call" in the app is the call button of this chat.
Alerts: each step tells the other side (lift.move). This file adds: soon, late, and "are you all right" when a ride takes far longer than its way. A few times, then staff
see it in the desk's list of late orders. Nothing here cancels, pays or calls 112.
The chat's id is made from the order's, so there is no second list to keep. The count of alerts stands in the chat's own settings."""
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import lift as F, models as M, models_lift as L
from .routes_chat import add_message
from .routes_groups import G, closed, save
from .session_end import after_commit
from .shop_times import TIMES, rule

O, MIN, HOUR = L.LiftOrder, 60_000, 3_600_000
TIMES.update({"liftChatH": (2, 0, 168, "hours", "The chat stays open after a lift", "Lifts"), "liftSoonMin": (30, 5, 240, "min", "Reminder before a lift begins", "Lifts"), "liftLateMin": (10, 3, 120, "min", "Late: both are told, again after the same time", "Lifts"),
              "liftLateMost": (3, 1, 10, "count", "Alerts for one late lift", "Lifts"), "liftLongPct": (200, 120, 500, "count", "A ride this many percent of its time: ask if all is well", "Lifts")})
NOBODY = "loopvib"      # the owner of the chat: no account has this name as its id, so nobody is an admin of it
STEP = {"booked": "Both said yes. Talk here about the pick up. LoopVib never shows your phone number.", "here": "The driver is at the pick up.", "riding": "On the way.", "done": "Arrived.", "cancelled": "Cancelled.", "not_there": "Nobody came."}
PARCEL = {"riding": "The parcel is on the way.", "done": "The parcel is handed over."}


def chat_id(oid: str) -> str: return f"cvl_{oid}"[:40]
def chat(db: Session, oid: str, lock: bool = False) -> M.Conv | None: return db.get(M.Conv, chat_id(oid), with_for_update=lock, populate_existing=lock)

def _place(o: O) -> dict: return {"state": o.state_code, "district": o.district}

def _say(db: Session, c: M.Conv, o: O, text: str) -> None:
    by = db.get(M.User, o.person_id or o.driver_id or "")
    if by: add_message(db, c, by, "system", text); after_commit(db, _fresh, list(c.members), c.id)

def _fresh(ids: list[str], cid: str) -> None:
    from .realtime import publish
    publish(ids, {"type": "conv.updated", "convId": cid})


def on_step(db: Session, o: O, old: str) -> None:
    """With every change of an order, in the same transaction."""
    if o.state == "booked" and o.person_id and o.driver_id and not chat(db, o.id):
        ids = [o.person_id, o.driver_id]
        c = M.Conv(id=chat_id(o.id), title=f"{o.number}: {o.from_name} to {o.to_name}"[:80], group=True, members=ids, created_by=NOBODY, module="hush", visibility="private", state={**{i: {} for i in ids}, G: {"owner": NOBODY, "admins": [], "approval": True, "lift": {"order": o.id, "told": {}}}})
        db.add(c); db.flush()
    c = chat(db, o.id, True)
    if not c: return
    if text := (PARCEL if o.service == "parcel" else {}).get(o.state) or STEP.get(o.state): _say(db, c, o, text + (f" {o.why}" if o.state == "cancelled" and o.why else ""))
    if o.state in L.OVER: g = dict((c.state or {}).get(G) or {}); save(c, {**g, "endsAt": M.now_ms() + rule(db, "liftChatH", place=_place(o)) * HOUR})


def extra(db: Session, o: O, me: M.User) -> dict:
    c = chat(db, o.id)
    return {"chat": c.id, "chatOpen": not closed(c)} if c and me.id in (c.members or []) else {}


def _due(o: O, now: int, t: dict) -> tuple[str, int, int] | None:
    """(which alert, how many of it at most, minutes between two)."""
    if o.state == "booked": return ("late", t["liftLateMost"], t["liftLateMin"]) if now >= o.begin_at + t["liftLateMin"] * MIN else ("soon", 1, 0) if o.later_at and now >= o.begin_at - t["liftSoonMin"] * MIN else None
    if o.state == "riding" and now >= o.state_at + max(20 * MIN, (o.end_at - o.begin_at) * t["liftLongPct"] // 100): return ("long", t["liftLateMost"], max(15, t["liftLateMin"]))
    return None

SAY = {"soon": ("Your lift begins soon", "Open it to see where and when."), "late": ("Your lift is late", "Open it: talk to each other, or cancel it."), "long": ("Is everything all right?", "This ride takes much longer than planned. Open it for Stay safe and for help.")}

def alerts(db: Session, most: int = 200) -> int:
    """Every half minute with the shop's clock: one order at a time, each alert counted on the chat, so two servers never tell twice."""
    now, n, last, ids, rules = M.now_ms(), 0, "", [], {}
    def due_in(o: O) -> tuple[str, int, int] | None:
        at = (o.state_code, o.district)
        if at not in rules: rules[at] = {k: rule(db, k, place=_place(o)) for k in ("liftSoonMin", "liftLateMin", "liftLateMost", "liftLongPct")}
        return _due(o, now, rules[at])
    while rows := db.scalars(select(O).where(O.id > last, or_((O.state == "booked") & (O.begin_at <= now + 4 * HOUR), (O.state == "riding") & (O.state_at <= now - 20 * MIN))).order_by(O.id).limit(most)).all():      # all of them are looked at, so a busy evening never hides a ride that takes too long
        last = rows[-1].id; due = {chat_id(o.id): (o.id, d) for o in rows if (d := due_in(o))}
        for c in db.scalars(select(M.Conv).where(M.Conv.id.in_(due))):
            i, (what, top, gap) = due[c.id]; had = (((c.state or {}).get(G) or {}).get("lift") or {}).get("told", {}).get(what) or [0, 0]
            if had[0] < top and now >= had[1] + gap * MIN: ids.append(i)
        db.expunge_all()
    for i in ids:
        o = F.locked(db, i); t = {k: rule(db, k, place=_place(o)) for k in ("liftSoonMin", "liftLateMin", "liftLateMost", "liftLongPct")} if o else {}
        due = _due(o, now, t) if o else None; c = chat(db, i, True) if due else None
        if c:
            what, top, gap = due; g = dict((c.state or {}).get(G) or {}); box = dict(g.get("lift") or {}); told = dict(box.get("told") or {}); had = told.get(what) or [0, 0]
            if had[0] < top and now >= had[1] + gap * MIN:
                told[what] = [had[0] + 1, now]; save(c, {**g, "lift": {**box, "told": told}}); title, body = SAY[what]
                for uid, route in ((o.person_id, "LiftOrder"), (o.driver_id, "LiftWork")): F.tell(db, uid, title, f"{o.number}: {body}", o.id, route)
                n += 1
        db.commit()
    return n


F.ON_STEP.append(on_step); F.EXTRA.append(extra)
