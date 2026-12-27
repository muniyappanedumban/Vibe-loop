"""Support for orders, bookings, rides and stores (owner's list of 27 Dec, part 45). On top of support_desk.py: the same ticket, the same page, the same timers. Switch supportKinds (OFF).
  the 13 kinds        a person can choose, each with its own times, priority and people (typed in admin; empty = as before)
  what it is about    an order, a visit or table, a ride or a delivery: only one of the person's own, kept with the ticket as a number, never an address
  times               reply and solve in minutes of the support hours (help_center.hours) or of the clock. The law's own limits (routes_speakup) stay the longest that is allowed
  the short text      what staff see first: made by rules from the ticket itself. It never says what to pay back: a person decides that
  GET /support/kinds                              the kinds, and the newest things of this person a ticket can be about
  GET/PUT /admin/support/kinds                    times, priority, who gets it, who gets it next
  POST /admin/support/tickets/{id}/kind {kind}    staff correct the kind        GET /admin/support/kinds/report?days=   per kind: how many, in time, how happy
Stored in KV supportDesk/kinds; what a ticket is about is in ticketMeta. Switched OFF: tickets already made keep their kind and stay open for both sides."""
from datetime import datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, object_session
from . import models as M, models_lift as L, models_shop as S
from .cache import cache
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models_shop_drivers import ShopJob
from .perms import STAFF_ROLES, perm
from .security import audit, current_user

KEY = "supportKinds"; BASE["features"].setdefault(KEY, False); META[KEY] = ("core", "vibeloop15", "normal", [])
router = APIRouter(tags=["support"]); SUP = perm("support")
NEW = {"booking": "Booking a visit", "table": "Table booking", "food": "Food order", "takeaway": "Pickup order", "delivery": "Delivery", "ride": "Ride", "driver": "Driver",
       "restaurant": "My restaurant or store", "vendor": "Selling on LoopVib", "refund_help": "Money back", "subscription": "Plan",
       "catering": "Catering or event booking"}      # 28 Dec: catering_talk.ticket, about a shop_bookings row
KINDS = {**{k: NEW[k] for k in ("booking", "table", "food", "takeaway", "delivery", "ride", "driver", "restaurant", "vendor", "catering")}, "payment": "Payment", "refund_help": NEW["refund_help"], "subscription": NEW["subscription"], "technical": "Something broken"}
MONEY = ("payment", "refund_help", "subscription", "ads_billing")      # a person answers these, RAJI doesn't
THINGS = ("order", "sale", "booking", "ride", "delivery"); CK, SHORTEST, MIN = "supportkinds:set", 15, 60_000
WORDS = (("refund_help", ("refund", "money back", "paisa wapas", "paise wapas")), ("table", ("table",)), ("ride", ("ride", "lift", "auto ")), ("delivery", ("not delivered", "delivery", "parcel")),
         ("takeaway", ("pickup", "takeaway", "collect")), ("food", ("food", "restaurant", "dish", "cold")), ("booking", ("booking", "appointment", "slot")), ("subscription", ("plan", "subscription", "renew")), ("payment", ("payment", "paid", "charged", "upi")))


def on(db: Session, u: M.User | None = None) -> bool:
    from .realtime import feature; return feature(db, u, "supportKinds") is True


# ---------------------------------------------------------------- the admin's settings
class Kind(BaseModel):
    reply: int | None = Field(default=None, ge=SHORTEST, le=1440); solve: int | None = Field(default=None, ge=SHORTEST, le=10_080)      # minutes; the law: 24 hours to answer, 7 days to solve
    clock: Literal["hours", "always"] = "hours"; priority: Literal["normal", "high"] | None = None
    who: str | None = Field(default=None, max_length=40); higher: str | None = Field(default=None, max_length=40)

def rules(db: Session) -> dict:
    def read(): r = db.get(M.KV, ("supportDesk", "kinds")); return (r.value if r else None) or {}
    return cache.get_or_set(CK, 15, read)

@router.get("/admin/support/kinds")
def get_kinds(a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not available")
    r = db.get(M.KV, ("supportDesk", "kinds")); v = (r.value if r else None) or {}
    from .help_center import hours
    h = hours(db); return {"items": [{"id": k, "name": n, **Kind(**(v.get(k) or {})).model_dump()} for k, n in KINDS.items()], "hours": h["default"], "timezone": h["timezone"], "longest": {"reply": 1440, "solve": 10_080}, "shortest": SHORTEST}

@router.put("/admin/support/kinds")
def put_kinds(b: dict[str, Kind], a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    if not on(db): raise HTTPException(404, "Not available")
    if bad := set(b) - set(KINDS): raise HTTPException(422, f"Not a kind of ticket: {', '.join(sorted(bad))[:80]}")
    row, out = kv_lock(db, "supportDesk", "kinds"), {}
    for k, x in b.items():
        if x.reply and x.solve and x.solve < x.reply: raise HTTPException(422, f"{KINDS[k]}: the time to solve can't be shorter than the time to reply")
        for f in ("who", "higher"):
            if h := (getattr(x, f) or "").strip(): setattr(x, f, _staff(db, h))
            else: setattr(x, f, None)
        out[k] = x.model_dump()
    row.value = {**(row.value or {}), **out}; cache.delete(CK)
    audit(db, a.handle, "support.kinds", "; ".join(f"{k} reply={v['reply']} solve={v['solve']} {v['clock']}" for k, v in out.items())[:380]); db.commit(); cache.delete(CK); return get_kinds(a, db)

def _staff(db: Session, h: str) -> str:
    h = h if h.startswith("@") else "@" + h; u = db.scalar(select(M.User).where(M.User.handle == h))
    if not u or u.suspended or (u.role not in STAFF_ROLES and u.role != "owner"): raise HTTPException(422, f"{h} isn't on the staff")
    return h


# ---------------------------------------------------------------- times
def _opens(h: dict, d: datetime) -> tuple[datetime, datetime] | None:
    """The support hours of one day (help_center: the same rules as "are we open now")."""
    from .help_center import DAYS
    ds, c = d.strftime("%Y-%m-%d"), h.get("closure") or {}
    if any(x.get("date") == ds for x in h["holidays"]) or (c and c.get("from", "") <= ds <= c.get("to", "")): return None
    sp = next((x for x in h["special"] if x.get("date") == ds), None); slot = sp or (h["default"] if DAYS[d.weekday()] in h["default"].get("days", []) else None)
    if not slot: return None
    at = lambda t: d.replace(hour=int(t[:2]), minute=int(t[3:]), second=0, microsecond=0)      # noqa: E731
    return at(slot["open"]), at(slot["close"])

def due(h: dict, start: int, minutes: int, clock: str = "hours") -> int:
    """When the minutes are over, counting only the support hours. A year of closed days: the plain clock."""
    if clock == "always": return start + minutes * MIN
    now = datetime.fromtimestamp(start / 1000, timezone.utc).astimezone(ZoneInfo(h["timezone"])); left = timedelta(minutes=minutes)
    for i in range(60):
        day = _opens(h, (now + timedelta(days=i)))
        if not day: continue
        a = max(now, day[0]) if i == 0 else day[0]
        if a >= day[1]: continue
        if day[1] - a >= left: return int((a + left).timestamp() * 1000)
        left -= day[1] - a
    return start + minutes * MIN

def sooner(t: M.Ticket, ack: int, res: int) -> tuple[int, int]:
    """The typed times of this kind, when they are shorter than the law's. Asked by routes_speakup.sla for every ticket."""
    if t.category not in KINDS or not (db := object_session(t)) or not on(db) or not (r := rules(db).get(t.category)): return ack, res
    from .help_center import hours
    h = db.info.get("vl_support_hours") or db.info.setdefault("vl_support_hours", hours(db))
    if r.get("reply"): ack = min(ack, due(h, t.at, r["reply"], r.get("clock") or "hours"))
    if r.get("solve"): res = min(res, due(h, t.at, r["solve"], r.get("clock") or "hours"))
    return ack, res


# ---------------------------------------------------------------- what a ticket is about
class About(BaseModel): type: Literal[THINGS]; id: str = Field(min_length=3, max_length=40)  # type: ignore[valid-type]

def _works(db: Session, uid: str): return select(S.ShopStore.id).where(or_(S.ShopStore.owner_id == uid, S.ShopStore.id.in_(select(S.ShopStaff.store_id).where(S.ShopStaff.user_id == uid))))

def _shop(db: Session, sid: str | None) -> str: s = db.get(S.ShopStore, sid) if sid else None; return s.name if s else ""

def _mine(db: Session, uid: str, kind: str):
    """The person's own rows of one kind, newest first. Nothing else can be put on a ticket."""
    if kind == "order": return select(S.ShopOrder).where(S.ShopOrder.buyer_id == uid).order_by(S.ShopOrder.at.desc())
    if kind == "sale": return select(S.ShopOrderPart).where(S.ShopOrderPart.store_id.in_(_works(db, uid))).order_by(S.ShopOrderPart.at.desc())
    if kind == "booking": return select(S.ShopBooking).where(or_(S.ShopBooking.user_id == uid, S.ShopBooking.store_id.in_(_works(db, uid)))).order_by(S.ShopBooking.from_at.desc())
    if kind == "ride": return select(L.LiftOrder).where(or_(L.LiftOrder.person_id == uid, L.LiftOrder.driver_id == uid)).order_by(L.LiftOrder.at.desc())
    return select(ShopJob).where(or_(ShopJob.driver_id == uid, ShopJob.sender_id == uid)).order_by(ShopJob.at.desc())

MODEL = {"order": S.ShopOrder, "sale": S.ShopOrderPart, "booking": S.ShopBooking, "ride": L.LiftOrder, "delivery": ShopJob}

def _say(db: Session, kind: str, r) -> dict:
    """In words, without a name, a door, a phone or a code."""
    if kind == "order": parts = list(db.scalars(select(S.ShopOrderPart).where(S.ShopOrderPart.order_id == r.id))); t, sub, state, at = f"Order {r.number}", ", ".join(filter(None, (_shop(db, p.store_id) for p in parts)))[:120], parts[0].state if parts else "", r.at
    elif kind == "sale": o = db.get(S.ShopOrder, r.order_id); t, sub, state, at = f"Order {o.number if o else r.id}", _shop(db, r.store_id), r.state, r.at
    elif kind == "booking": t, sub, state, at = r.what or "Booking", _shop(db, r.store_id), r.state, r.from_at
    elif kind == "ride": t, sub, state, at = f"Ride {r.number}", r.service, r.state, r.begin_at or r.at
    else: t, sub, state, at = "Delivery", r.from_name, r.state, r.at
    return {"type": kind, "id": r.id, "title": t, "sub": sub, "state": state, "at": at}

def check(db: Session, u: M.User, a: About | None) -> dict | None:
    if not a: return None
    if not on(db, u): raise HTTPException(422, "This can't be added to a ticket yet")
    r = db.scalar(_mine(db, u.id, a.type).where(MODEL[a.type].id == a.id).limit(1))
    if not r: raise HTTPException(404, "Choose one of your own orders, bookings or rides")
    return {"type": a.type, "id": a.id}

def about(db: Session, m: dict) -> dict | None:
    """Read again every time it is shown, so the state is today's. A thing that is gone leaves its kind only."""
    v = m.get("about") or {}
    if v.get("type") not in MODEL: return None
    r = db.get(MODEL[v["type"]], v["id"]); return _say(db, v["type"], r) if r else {**v, "title": "No longer there", "sub": "", "state": "", "at": None}

def door(db: Session, u: M.User, category: str) -> None:
    if category in NEW and not on(db, u): raise HTTPException(422, "Choose one of the topics")

@router.get("/support/kinds")
def kinds(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    things = [_say(db, k, r) for k in THINGS for r in db.scalars(_mine(db, u.id, k).limit(5))]
    return {"items": [{"id": k, "name": n} for k, n in KINDS.items()], "things": sorted(things, key=lambda x: -(x["at"] or 0))}


# ---------------------------------------------------------------- when it is made, and when it goes higher
def start(db: Session, t: M.Ticket, m: dict) -> None:
    """The typed priority and the first person of this kind; and a kind that fits the words better, only as a hint for staff."""
    if not on(db): return
    r = rules(db).get(t.category) or {}
    if r.get("priority") == "high" and t.priority == "normal": t.priority = "high"
    if r.get("who"): _give(db, t, r["who"])
    if t.category in ("technical", "feedback", "account"):
        w = f" {m.get('subject', '')} {t.details} ".lower()
        if k := next((k for k, ws in WORDS if any(x in w for x in ws)), None): m["maybeKind"] = k

def _give(db: Session, t: M.Ticket, handle: str) -> None:
    u = db.scalar(select(M.User).where(M.User.handle == handle))
    if not u or u.suspended or (u.role not in STAFF_ROLES and u.role != "owner") or u.id == t.reporter_id: return
    t.history = [*(t.history or []), {"at": M.now_ms(), "assignedBy": "rule", "assign": handle}]

def higher(db: Session, t: M.Ticket) -> None:
    if on(db) and (h := (rules(db).get(t.category) or {}).get("higher")): _give(db, t, h)


# ---------------------------------------------------------------- for staff
def short(t: M.Ticket, m: dict, thing: dict | None) -> list[str]:
    """The ticket in a few lines, by rules only. Money is never decided or suggested here."""
    h = [x for x in t.history or [] if x.get("msg") and not x.get("internal")]; mine = [x for x in h if x.get("from") == "user"]; ours = [x for x in h if x.get("from") == "staff"]
    out = [f"{KINDS.get(t.category) or t.category.replace('_', ' ').capitalize()}: {m.get('subject') or t.details[:80]}"]
    if thing: out.append(f"About: {thing['title']}{', ' + thing['sub'] if thing['sub'] else ''}{' (' + thing['state'] + ')' if thing['state'] else ''}")
    last = mine[-1]["msg"] if mine else t.details; out.append(f"Last from the person: {last[:160]}{'…' if len(last) > 160 else ''}")
    out.append("Nobody has answered yet" if not ours else f"{len(ours)} answer{'s' if len(ours) != 1 else ''} from us" + ("; the person wrote last" if mine and mine[-1]["at"] > ours[-1]["at"] else ""))
    if n := sum(1 for x in t.history or [] if x.get("status") == "reopened"): out.append(f"Opened again {n} time{'s' if n != 1 else ''}")
    if t.category in MONEY or any(w in f"{m.get('subject', '')} {t.details}".lower() for w in ("refund", "money back", "charged", "paid twice")): out.append("Money: a person decides. Nothing is paid back from here")
    return out

def extra(db: Session, t: M.Ticket, m: dict, staff: bool) -> dict:
    if not m.get("about") and not (staff and on(db)): return {}
    x = about(db, m); return {**({"about": x} if x else {}), **({"short": short(t, m, x), "maybeKind": m.get("maybeKind") if m.get("maybeKind") != t.category else None, "kindName": KINDS.get(t.category), "kinds": [{"id": k, "name": n} for k, n in KINDS.items()]} if staff and on(db) else {})}

class KindIn(BaseModel): kind: Literal[tuple(KINDS)]  # type: ignore[valid-type]

@router.post("/admin/support/tickets/{tid}/kind")
def set_kind(tid: str, b: KindIn, a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    from . import support_desk as D
    if not on(db): raise HTTPException(404, "Not available")
    t = D._ticket(db, tid, a)
    if t.category not in D.SUPPORT_CATS: raise HTTPException(409, "Only support tickets have a kind")
    if t.category != b.kind:
        was, t.category = t.category, b.kind; D._log(t, {"assignedBy": a.handle, "kind": b.kind, "kindWas": was}); m = D.meta(db, tid); m.pop("maybeKind", None); D._save_meta(db, tid, m)
        audit(db, a.handle, "support.kind", f"{t.code} {was} -> {b.kind}"); db.commit()
    return D.view(db, t, True)

@router.get("/admin/support/kinds/report")
def report(days: int = Query(30, ge=1, le=365), a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    from .routes_speakup import sla
    from .support_desk import OPEN_STATES, REPORT_MAX, rating
    if not on(db): raise HTTPException(404, "Not available")
    out = {k: {"id": k, "name": n, "tickets": 0, "open": 0, "replyInTime": 0, "replyLate": 0, "solveInTime": 0, "solveLate": 0, "reopened": 0, "stars": []} for k, n in KINDS.items()}
    rows = list(db.scalars(select(M.Ticket).where(M.Ticket.category.in_(tuple(KINDS)), M.Ticket.at >= M.now_ms() - days * 86_400_000).order_by(M.Ticket.at.desc()).limit(REPORT_MAX)))
    for t in rows:
        g, x = out[t.category], sla(t); g["tickets"] += 1; g["open"] += t.status in OPEN_STATES
        if x["ackAt"] or x["ackOverdue"]: g["replyLate" if x["ackOverdue"] else "replyInTime"] += 1
        if x["resolvedAt"] or x["resolveOverdue"]: g["solveLate" if x["resolveOverdue"] else "solveInTime"] += 1
        g["reopened"] += any(h.get("status") == "reopened" for h in t.history or [])
        if r := rating(t): g["stars"].append(r["stars"])
    for g in out.values(): s = g.pop("stars"); g["ratings"], g["happy"] = len(s), round(sum(s) / len(s), 2) if s else None      # nobody rated: no number
    return {"days": days, "items": list(out.values()), "onlyNewest": REPORT_MAX if len(rows) == REPORT_MAX else None}
