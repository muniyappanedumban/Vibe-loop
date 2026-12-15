"""Two small parts of Places and travel, both OFF (owner yes 14 Dec 2026).
Road reports: a person says a road is shut, flooded or jammed here. Others see it only when a second person says the same near there, or staff confirm it, and it goes by itself after some hours.
Nobody is named. Kept in the suggestions table with state "road", so the staff desk for places never mixes them up.
Trip sheet: one's own trip as a PDF to keep without internet: days, stops, costs, the local rules staff checked, and the emergency numbers."""
import io
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import models as M
from . import travel as T
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["travel"]); R = T.TravelSuggestion; HOUR = 3_600_000
READ = perm("config"); WRITE = perm("config")
ROAD = {"closed": ("Road closed", 24), "slide": ("Landslide or rocks", 24), "flood": ("Water on the road", 12), "snow": ("Snow or ice", 24), "work": ("Road work", 72), "crash": ("Accident", 3), "jam": ("Heavy traffic", 2), "animal": ("Wild animals", 6)}
RoadKind = Literal["closed", "slide", "flood", "snow", "work", "crash", "jam", "animal"]
SAME_KM, SEE_KM, A_DAY, KEEP = 1.0, 25.0, 10, 7 * 24 * HOUR


class RoadIn(BaseModel): kind: RoadKind; lat: float = Field(ge=6, le=38); lng: float = Field(ge=68, le=98); side: T.Side = "glow"

def _live(db: Session, *cond) -> list:
    now = M.now_ms(); rows = db.scalars(select(R).where(R.what == "road", R.state == "road", R.at > now - 72 * HOUR, *cond).order_by(R.at.desc()).limit(2_000))
    return [r for r in rows if r.kind in ROAD and r.at > now - ROAD[r.kind][1] * HOUR]

def roads(db: Session, lat: float, lng: float, me: str = "") -> list[dict]:
    """Reports near a point, the same kind within 1 km told once. Others' single unconfirmed reports are not here; one's own is, marked as waiting."""
    left = _live(db, R.lat.between(lat - 0.25, lat + 0.25), R.lng.between(lng - 0.3, lng + 0.3)); out = []
    while left:
        a = left[0]; same = [r for r in left if r.kind == a.kind and T.km(a.lat, a.lng, r.lat, r.lng) <= SAME_KM]; left = [r for r in left if r not in same]
        d = T.km(lat, lng, a.lat, a.lng); sure = len({r.user_id for r in same}) >= 2 or any(r.by for r in same)
        if d <= SEE_KM and (sure or any(r.user_id == me for r in same)):
            out.append({"id": a.id, "kind": a.kind, "name": ROAD[a.kind][0], "lat": round(a.lat, 3), "lng": round(a.lng, 3), "km": round(d, 1), "at": a.at, "until": a.at + ROAD[a.kind][1] * HOUR, "sure": sure, "staff": any(r.by for r in same)})
    return sorted(out, key=lambda x: x["km"])[:40]

@router.get("/travel/road")
def road(lat: float = Query(ge=6, le=38), lng: float = Query(ge=68, le=98), side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelMap", side); T._need(db, u, "travelRoadNotes", side)
    return {"items": roads(db, lat, lng, u.id), "kinds": [{"key": k, "name": n} for k, (n, _h) in ROAD.items()]}

@router.post("/travel/road")
def tell(b: RoadIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelMap", b.side); T._need(db, u, "travelRoadNotes", b.side); now = M.now_ms()
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(f"road:{u.id}")))) if db.get_bind().dialect.name == "postgresql" else None
    mine = list(db.scalars(select(R).where(R.what == "road", R.user_id == u.id, R.at > now - 24 * HOUR)))
    if len(mine) >= A_DAY: raise HTTPException(429, "You have sent many road reports today. Thank you. Try again tomorrow.")
    again = next((r for r in mine if r.kind == b.kind and r.state == "road" and T.km(b.lat, b.lng, r.lat, r.lng) <= SAME_KM), None)
    if again: again.at = now      # the same road again: still so
    else: db.add(R(user_id=u.id, what="road", kind=b.kind, name=ROAD[b.kind][0], lat=round(b.lat, 4), lng=round(b.lng, 4), state="road"))
    db.execute(delete(R).where(R.what == "road", R.at < now - KEEP)); db.commit(); return {"items": roads(db, b.lat, b.lng, u.id)}

@router.get("/admin/travel/road")
def road_desk(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """Every report that still holds. The sender is not named."""
    return {"items": [{"id": r.id, "name": ROAD[r.kind][0], "lat": r.lat, "lng": r.lng, "at": r.at, "confirmed": bool(r.by)} for r in _live(db)][:200]}

class RoadDo(BaseModel): do: Literal["confirm", "remove"]

@router.put("/admin/travel/road/{rid}")
def road_decide(rid: str, b: RoadDo, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Remove takes every report of the same kind within 1 km away, so a false one doesn't stay through its second report."""
    r = db.get(R, rid)
    if r is None or r.what != "road" or r.state != "road": raise HTTPException(404, "Not found")
    if b.do == "confirm": r.by = a.handle[:60]
    else:
        for x in _live(db, R.kind == r.kind):
            if T.km(r.lat, r.lng, x.lat, x.lng) <= SAME_KM: x.state = "refused"; x.by = a.handle[:60]; x.decided_at = M.now_ms()
    audit(db, a.handle, f"travel.road.{b.do}", r.name); db.commit(); return road_desk(a, db)


# ---------- the trip sheet ----------
def sheet(trip: dict, rules: list[dict], numbers: list[dict]) -> bytes:
    from datetime import date, timedelta
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from .pdf_fonts import BASE as FONT, markup, ready
    font = FONT if ready() else "Helvetica"; st = lambda n, size, c="#14193A", **k: ParagraphStyle(n, fontName=font, fontSize=size, leading=size * 1.45, textColor=HexColor(c), **k)
    big, head, text, small = st("a", 20, spaceAfter=4), st("b", 13, "#2F6BFF", spaceBefore=12, spaceAfter=4), st("c", 10.5, leftIndent=8, spaceAfter=3), st("d", 9, "#5A628A", leftIndent=8, spaceAfter=3)
    out = [Paragraph(markup(trip["title"]), big)]; add = lambda s, x: out.append(Paragraph(markup(x), s)); total = 0      # noqa: E731
    try: first = date.fromisoformat(trip.get("starts") or "")
    except ValueError: first = None
    for n, d in enumerate(trip.get("days") or []):
        add(head, f"{d['label']}{', ' + (first + timedelta(days=n)).strftime('%a %d %b %Y') if first else ''}")
        if not d["items"]: add(small, "No stops yet")
        for i in d["items"]:
            cost = i.get("cost") or 0; total += cost; add(text, "  ".join(x for x in (i.get("time") or "", i["title"], f"₹{cost:,}" if cost else "") if x))
            if i.get("note"): add(small, i["note"])
    if total: add(head, f"Costs written so far: ₹{total:,}")
    if rules:
        add(head, "Know before you go")
        for f in rules:
            when = f"Shut from {f['closes']} to {f['opens']}. " if f.get("gate") else f"{f['opens']} to {f['closes']}. " if f.get("opens") else ""
            add(text, f["title"]); add(small, f"{when}{f['text']} Source: {f['source']}{', checked ' + M_day(f['checked']) if f.get('checked') else ''}.")
    add(head, "Emergency numbers"); add(text, ", ".join(f"{x['name']}: {x['n']}" for x in numbers)); out.append(Spacer(1, 10)); add(small, "Prices, timings and road rules change. Check on the day.")
    buf = io.BytesIO(); SimpleDocTemplate(buf, pagesize=A4, title="Trip sheet", leftMargin=42, rightMargin=42, topMargin=42, bottomMargin=42).build(out); return buf.getvalue()

def M_day(ms: int) -> str:
    from datetime import datetime, timedelta, timezone
    return datetime.fromtimestamp(ms / 1000, timezone(timedelta(hours=5, minutes=30))).strftime("%d %b %Y")

@router.get("/travel/trips/{tid}/sheet.pdf")
def trip_sheet(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """For whoever may see the trip. The local rules come from the trip's first places, if the Local guide is open to this person."""
    from .addons.routes_addons_b7 import B7Trip, trip_json
    from .trip_local import KEY as LOCAL, facts, nearest
    from .trips import may_see
    t = db.get(B7Trip, tid)
    if not may_see(db, u, t): raise HTTPException(404, "Trip not found")
    side = "hush" if t.conv_id else "glow"; T._need(db, u, "travelTrips", side); T._need(db, u, "travelSheet", side); j = trip_json(db, t, u.id); rules, seen, state = [], set(), ""
    for p in [i["place"] for d in j["days"] for i in d["items"] if i.get("place")][:60]:
        at = nearest(db, p["lat"], p["lng"])
        if at is None or at in seen or len(seen) >= 5: continue
        seen.add(at); state = state or at[0]
        if T.may(db, u, LOCAL, side): rules += [f for f in facts(db, *at) if f["group"] in ("rule", "safe", "book") and f["id"] not in {x["id"] for x in rules}]
    return Response(sheet(j, rules[:40], [*T.EMERGENCY, *(T.state_numbers(db).get(state, []) if T.may(db, u, "travelEmergency", side) else [])]), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="trip-sheet.pdf"', "Cache-Control": "private, no-store"})
