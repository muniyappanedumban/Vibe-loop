"""Trips (R154 step 2), OFF (travelTrips; travel.may decides: admin, age, the person). One table with the chat's Trip Planner (b7_trips) and the same days and stops:
a trip of a Hush chat has its conv_id and belongs to everybody in that chat; a trip of one's own has conv_id "" and is seen by its maker and the friends who said yes.
The two never mix: nothing of a chat is listed here. Dates, places and costs are what people write; a position is only ever of a public place from the list."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, ForeignKey, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M, travel as T
from .addons.routes_addons_b7 import B7Trip, trip_json
from .db import Base, get_db
from .leaving import Blocked, gone_for
from .security import current_user
from .v2common import are_friends

router = APIRouter(tags=["travel"])
HERE = ("asked", "in")
KEY, TRIPS, PEOPLE = "travelTrips", 50, 20


class TripPerson(Base):
    """A friend asked to a trip of one's own. asked | in | out (left or taken out: can be asked again, without another notice) | no (said no: not asked again)."""
    __tablename__ = "travel_trip_people"
    trip_id: Mapped[str] = mapped_column(ForeignKey("b7_trips.id", ondelete="CASCADE"), primary_key=True); user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    state: Mapped[str] = mapped_column(String(6), default="asked"); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def may_see(db: Session, u: M.User, t: B7Trip | None) -> bool:
    """The one question for a trip id, also for other modules."""
    if t is None: return False
    if t.conv_id: c = db.get(M.Conv, t.conv_id); return c is not None and u.id in (c.members or [])
    if t.created_by == u.id: return True
    p = db.get(TripPerson, (t.id, u.id)); return p is not None and p.state == "in" and are_friends(db, u.id, t.created_by) and not gone_for(u, db.get(M.User, t.created_by))

def own_trip(db: Session, u: M.User, t: B7Trip, change: bool):
    """For a trip without a chat, from the Trip Planner's own routes. Reading and taking away work with the switch off."""
    if not may_see(db, u, t): raise HTTPException(404, "Trip not found")
    if change: T._need(db, u, KEY, "glow")

def view(db: Session, u: M.User, t: B7Trip) -> dict:
    rows = db.execute(select(TripPerson, M.User).join(M.User, M.User.id == TripPerson.user_id).where(TripPerson.trip_id == t.id, TripPerson.state.in_(HERE)).order_by(TripPerson.at)).all(); blocked = Blocked(db, u.id).among({x.id for _, x in rows})
    o = db.get(M.User, t.created_by)
    return trip_json(db, t, u.id) | {"createdBy": None if gone_for(u, o) else {"id": o.id, "name": o.name, "handle": o.handle}, "plus": T.may(db, u, KEY, "glow"),
        "people": [{"id": x.id, "name": x.name, "state": p.state} for p, x in rows if x.id not in blocked and not gone_for(u, x) and (p.state == "in" or t.created_by == u.id)]}


class NewIn(BaseModel):
    title: str = Field(min_length=1, max_length=80); days: int = Field(default=1, ge=1, le=60); starts: str | None = Field(None, max_length=10)

def day_of(s: str | None) -> str | None:
    import datetime as dt
    if not s: return None
    try: d = dt.date.fromisoformat(s)
    except ValueError: raise HTTPException(422, "That date doesn't exist")
    if len(s) != 10 or not 2020 <= d.year <= 2099: raise HTTPException(422, "That date doesn't exist")
    return s

def empty_days(n: int) -> list: return [{"id": M.nid("td"), "label": f"Day {i + 1}", "items": []} for i in range(n)]

def most_days(db: Session, u: M.User) -> int:
    from .routes_addons import on
    return on(db, u, "addons.hush.tripMaxDays")

@router.get("/travel/trips")
def trips(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One's own and those one said yes to, and what one is asked. With the switch off only what is there already."""
    mine = list(db.scalars(select(B7Trip).where(B7Trip.created_by == u.id, B7Trip.conv_id == "").order_by(B7Trip.at.desc()).limit(TRIPS)))
    rows = db.execute(select(TripPerson.state, B7Trip).join(B7Trip, B7Trip.id == TripPerson.trip_id).where(TripPerson.user_id == u.id, TripPerson.state.in_(HERE)).order_by(TripPerson.at.desc()).limit(100)).all()
    if not mine and not rows: T._need(db, u, KEY, "glow")
    ppl = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({t.created_by for _, t in rows} or {""})))}
    rows = [(s, t) for s, t in rows if (o := ppl.get(t.created_by)) and not gone_for(u, o) and are_friends(db, u.id, o.id)]      # no longer friends: closed, and open again if they are
    line = lambda t: {"id": t.id, "title": t.title, "starts": t.starts, "days": len(t.days or []), "stops": sum(len(d.get("items") or []) for d in t.days or []), "mine": t.created_by == u.id, "by": None if t.created_by == u.id else ppl[t.created_by].name}
    return {"items": [line(t) for t in mine] + [line(t) for s, t in rows if s == "in"], "asked": [line(t) for s, t in rows if s == "asked"], "open": T.may(db, u, KEY, "glow"), "maxDays": most_days(db, u)}

@router.post("/travel/trips")
def new_trip(b: NewIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, KEY, "glow"); title, starts = b.title.strip(), day_of(b.starts)
    if not title: raise HTTPException(422, "Give the trip a name")
    if b.days > (mx := most_days(db, u)): raise HTTPException(400, f"Trips can be up to {mx} days")
    db.scalar(select(M.User.id).where(M.User.id == u.id).with_for_update(key_share=True))      # two taps at once don't pass the limit
    if (db.scalar(select(func.count()).select_from(B7Trip).where(B7Trip.created_by == u.id, B7Trip.conv_id == "")) or 0) >= TRIPS: raise HTTPException(409, f"You have {TRIPS} trips. Remove one first.")
    t = B7Trip(conv_id="", created_by=u.id, title=title, starts=starts, days=empty_days(b.days)); db.add(t); db.commit(); return view(db, u, t)

@router.get("/travel/trips/places")
def places(q: str = Query(min_length=2, max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Places from the list whose name begins like this, for a stop. Both sides ask here: it tells only public places."""
    if not any(T.may(db, u, KEY, s) for s in ("glow", "hush")): raise HTTPException(403, "This isn't available right now")
    P = T.TravelPlace; rows = db.scalars(select(P).where(func.lower(P.name).startswith(" ".join(q.lower().split()), autoescape=True), P.kind.not_in({"area", *T.hidden_kinds(db, u, ("glow", "hush"))})).order_by(P.name).limit(8))
    return [{"id": p.id, "name": p.name, "area": p.area, "kind": p.kind} for p in rows]

@router.get("/travel/trips/areas")
def plan_areas(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> list[str]:
    """Where a day plan can be made."""
    if not any(T.may(db, u, "travelPlan", s) for s in ("glow", "hush")): raise HTTPException(403, "This isn't available right now")
    return list(db.scalars(select(T.TravelPlace.area).where(T.TravelPlace.kind.in_(T.KINDS["travelSights"])).distinct().order_by(T.TravelPlace.area).limit(60)))

@router.get("/travel/trips/{tid}")
def one(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = db.get(B7Trip, tid)
    if not t or t.conv_id: raise HTTPException(404, "Trip not found")      # a chat's trips are read in the chat
    own_trip(db, u, t, False); return view(db, u, t)


class AskIn(BaseModel): userId: str = Field(min_length=2, max_length=40)

def _held(db: Session, tid: str, *people: str) -> B7Trip:
    """The people first, then the trip: an erasure takes them in that order, and the Notices point at them."""
    db.scalars(select(M.User.id).where(M.User.id.in_(set(people))).order_by(M.User.id).with_for_update(read=True, key_share=True)).all()
    t = db.scalar(select(B7Trip).where(B7Trip.id == tid, B7Trip.conv_id == "").with_for_update().execution_options(populate_existing=True))
    if not t: raise HTTPException(404, "Trip not found")
    return t

@router.post("/travel/trips/{tid}/people")
def ask(tid: str, b: AskIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, KEY, "glow"); t = _held(db, tid, u.id, b.userId)
    if t.created_by != u.id: raise HTTPException(404, "Trip not found")
    f = db.get(M.User, b.userId); p = db.get(TripPerson, (tid, b.userId))
    if p and p.state in HERE: return view(db, u, t)
    if (p and p.state == "no") or b.userId == u.id or gone_for(u, f) or not are_friends(db, u.id, b.userId) or not T.may(db, f, KEY, "glow"): raise HTTPException(409, "This friend can't be asked")      # says nothing about their age or settings
    if (db.scalar(select(func.count()).select_from(TripPerson).where(TripPerson.trip_id == tid, TripPerson.state.in_(HERE))) or 0) >= PEOPLE: raise HTTPException(409, f"A trip holds {PEOPLE} friends")
    if p: p.state = "asked"      # one notice per friend and trip
    else: db.add(TripPerson(trip_id=tid, user_id=f.id)); db.add(M.Notice(user_id=f.id, kind="system", title=f"{u.name or u.handle} asks you to join a trip", body=t.title, route="Trips", params={}))
    db.commit(); return view(db, u, t)

class AnswerIn(BaseModel): yes: bool

@router.post("/travel/trips/{tid}/answer")
def answer(tid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A no is always possible."""
    if b.yes: T._need(db, u, KEY, "glow")
    owner = db.scalar(select(B7Trip.created_by).where(B7Trip.id == tid)) or u.id; t = _held(db, tid, u.id, owner); p = db.get(TripPerson, (tid, u.id), populate_existing=True)
    if not p or p.state != "asked" or (b.yes and (not are_friends(db, u.id, owner) or gone_for(u, db.get(M.User, owner)))): raise HTTPException(404, "Trip not found")
    p.state = "in" if b.yes else "no"
    if b.yes and not gone_for(db.get(M.User, owner), u): db.add(M.Notice(user_id=owner, kind="system", title=f"{u.name or u.handle} joins your trip", body=t.title, route="Trip", params={"id": t.id}))
    db.commit(); return {"ok": True}

@router.delete("/travel/trips/{tid}/people/{uid}")
def leave(tid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The maker takes somebody out, or a friend leaves: always possible. Who left or was taken out can be asked again; who said no can't."""
    t = _held(db, tid, u.id); p = db.get(TripPerson, (tid, uid), populate_existing=True)
    if u.id not in (t.created_by, uid) or not p or p.state not in HERE: raise HTTPException(404, "Not on this trip")
    p.state = "out"; db.commit(); return {"ok": True}
