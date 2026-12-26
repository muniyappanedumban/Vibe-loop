"""Area guide, alerts, official links and day plans (R154 steps 3 to 5), all OFF; travel.may decides. Everything comes from the imported place list and from what staff wrote
with a source: no outside service is asked, no price, free room, timetable or rating is made up. A day plan is worked out by distance; no model writes it."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from . import travel as T
from .perms import perm
from .db import get_db
from .kvutil import kv_lock
from .security import audit, current_user

router = APIRouter(tags=["travel"])
P = T.TravelPlace
PAGE, NOTES, DAY = 30, 500, 86_400_000


# ---------- what staff wrote ----------
def _notes(db: Session) -> list[dict]:
    r = db.get(M.KV, ("travel", "notes")); v = (r.value or {}).get("items") if r else None
    return v if isinstance(v, list) else []

def notes_for(db: Session, u: M.User, side: str, area: str) -> list[dict]:
    """Alerts that still hold and official links, for all of India or this area. Where one stands (its part) must be open to the person."""
    now = M.now_ms(); out = []
    for n in _notes(db):
        if n["area"] and n["area"] != area or n["until"] and n["until"] < now: continue
        if T.may(db, u, "travelAlerts" if n["sort"] == "alert" else n["part"] or "travelGuide", side): out.append(n)
    return out


# ---------- the guide ----------
def _middle(db: Session, area: str) -> tuple[float, float] | None:
    a = db.scalar(select(P).where(P.area == area, P.kind == "area").limit(1))
    if a: return a.lat, a.lng
    x = db.execute(select(func.avg(P.lat), func.avg(P.lng)).where(P.area == area)).one(); return (float(x[0]), float(x[1])) if x[0] is not None else None

READ = perm("config")
WRITE = perm("config")      # as travel.py; named here so the static guard check sees them

@router.get("/travel/guide")
def areas(side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelGuide", side)
    return {"areas": T.areas(db), "notes": notes_for(db, u, side, "")}

@router.get("/travel/guide/area")
def area(area: str = Query(min_length=2, max_length=60), part: str = Query("", max_length=20), q: str = Query("", max_length=60), after: int = Query(0, ge=0, le=5_000), side: T.Side = "glow",
         u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The places of an area, nearest to its middle first."""
    T._need(db, u, "travelGuide", side); mid = _middle(db, area)
    if not mid: raise HTTPException(404, "We don't have this area yet")
    open_ = [k for k in T.KINDS if T.may(db, u, k, side)]; by = dict(db.execute(select(P.kind, func.count()).where(P.area == area).group_by(P.kind)).all())
    parts = [{"key": k, "title": T.PARTS[k], "places": n} for k in open_ if (n := sum(by.get(x, 0) for x in T.KINDS[k]))]
    if part and part not in open_: raise HTTPException(403, "This isn't available right now")
    kinds = [x for k in ([part] if part else open_) for x in T.KINDS[k]]; dy, dx = P.lat - mid[0], (P.lng - mid[1]) * 0.94
    cond = [P.area == area, P.kind.in_(kinds)]
    if w := " ".join(q.lower().split()): cond.append(func.lower(P.name).contains(w, autoescape=True))
    rows = list(db.scalars(select(P).where(*cond).order_by(dy * dy + dx * dx, P.id).offset(after).limit(PAGE + 1)))
    a = db.scalar(select(P).where(P.area == area, P.kind == "area").limit(1))
    return {"area": area, "about": {"text": a.about, "url": a.about_url} if a and a.about and T.may(db, u, "travelAbout", side) else None, "parts": parts,
            "items": [T._json(p, T.km(*mid, p.lat, p.lng)) for p in rows[:PAGE]], "next": after + PAGE if len(rows) > PAGE else None, "notes": notes_for(db, u, side, area), "source": __import__("app.map_shapes", fromlist=["x"]).CREDIT}


# ---------- a day plan ----------
class PlanIn(BaseModel): area: str = Field(min_length=2, max_length=60)

def plan(db: Session, area: str, days: int, used: set[str], food: bool) -> list[list[dict]]:
    """For each day up to three sights that lie near each other and, if food is open, a place to eat near the second and the last. Nothing twice."""
    mid = _middle(db, area)
    if not mid: return []
    dy, dx = P.lat - mid[0], (P.lng - mid[1]) * 0.94
    get = lambda kinds: [p for p in db.scalars(select(P).where(P.area == area, P.kind.in_(kinds)).order_by(dy * dy + dx * dx, P.id).limit(1_000)) if p.id not in used]
    sights, eat = get(T.KINDS["travelSights"]), get(T.KINDS["travelFood"]) if food else []
    def take(pool, at):
        if not pool: return None
        p = min(pool, key=lambda x: (T.km(*at, x.lat, x.lng), x.id)); pool.remove(p); return p
    stop = lambda time, p: {"id": M.nid("ti"), "time": time, "title": p.name[:100], "note": "", "by": "", "place": {"id": p.id, "name": p.name, "kind": p.kind, "lat": p.lat, "lng": p.lng}}
    out = []
    for _ in range(days):
        if not sights: break
        day, at = [], mid
        for time, pool in (("10:00", sights), ("13:00", eat), ("15:00", sights), ("17:00", sights), ("20:00", eat)):
            p = take(pool, at)
            if p: day.append(stop(time, p)); at = (p.lat, p.lng)
        out.append(day)
    return out

@router.post("/travel/trips/{tid}/plan")
def plan_trip(tid: str, b: PlanIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Fills only the days that have no stops yet."""
    from .addons.routes_addons_b7 import _trip, trip_json
    from .trips import KEY, view
    t = _trip(db, u, tid); side = "hush" if t.conv_id else "glow"
    for k in (KEY, "travelPlan", "travelSights"): T._need(db, u, k, side)
    days = [{**d, "items": list(d.get("items") or [])} for d in t.days or []]; free = [d for d in days if not d["items"]]
    if not free: raise HTTPException(409, "Every day has stops already")
    used = {(i.get("place") or {}).get("id") for d in days for i in d["items"]}; got = plan(db, b.area, len(free), used, T.may(db, u, "travelFood", side))
    if not got: raise HTTPException(404, "We know no more sights there")
    for d, items in zip(free, got): d["items"] = [{**i, "by": u.id} for i in items]
    t.days = days; db.commit(); return trip_json(db, t, u.id) if t.conv_id else view(db, u, t)


# ---------- staff ----------
class NoteIn(BaseModel):
    sort: Literal["alert", "link"]; title: str = Field(min_length=3, max_length=100); text: str = Field("", max_length=500); area: str = Field("", max_length=60); part: str = Field("", max_length=20)
    url: str = Field(max_length=300, pattern=r"^https://[^\s/]+\.[^\s]+$"); hours: int | None = Field(None, ge=1, le=336)

@router.get("/admin/travel/notes")
def all_notes(a: M.User = Depends(READ), db: Session = Depends(get_db)): return {"items": _notes(db)}

@router.post("/admin/travel/notes")
def add_note(b: NoteIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """An alert needs its official source (url) and an end; a link leads to the official site, where people book and pay."""
    if b.sort == "alert" and not b.hours: raise HTTPException(422, "Say how long the alert holds")
    if b.part and b.part not in T.KINDS: raise HTTPException(422, "Unknown part")
    row = kv_lock(db, "travel", "notes", {"items": []}); now = M.now_ms(); items = [n for n in _notes(db) if not n["until"] or n["until"] > now - 30 * DAY]
    if len(items) >= NOTES: raise HTTPException(409, f"Up to {NOTES} alerts and links. Remove some first.")
    n = {"id": M.nid("tn"), **b.model_dump(exclude={"hours"}), "until": now + b.hours * 3_600_000 if b.hours else None, "at": now}
    row.value = {"items": [n, *items]}; audit(db, a.handle, "travel.note", f"{b.sort}: {b.title}"); db.commit(); return all_notes(a, db)

@router.delete("/admin/travel/notes")
def drop_note(id: str = Query(min_length=2, max_length=40), a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    row = kv_lock(db, "travel", "notes", {"items": []}); items = _notes(db)
    if all(n["id"] != id for n in items): raise HTTPException(404, "Not found")
    row.value = {"items": [n for n in items if n["id"] != id]}; audit(db, a.handle, "travel.note.remove", id); db.commit(); return all_notes(a, db)
