"""Ways to go: from one place to another by car, two-wheeler, bus, train or flight (owner 16 Dec 2026: "no API key is mandatory, show it, booking is optional").
features.travelGo, OFF. No key and no outside company is asked, so nothing here is live and the answer says so:

* distance and time are worked out from the two points, always as a range and always "about"; the road server's own figures are in /travel/route
* the nearest railway station, bus stand and airport at each end come from the imported open map; none near = none named
* a fare is only what the staff typed for a kilometre, with the day they typed it; nothing typed = no fare shown
* trains, buses and flights are for looking only (owner 16 Dec, evening): their official sites stay hidden until features.travelBookLinks is on. LoopVib sells no ticket and sends nothing about the person or the trip.
The two points are used for this answer only: not stored, not logged."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session
from . import models as M, travel as T
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["travel"]); KEY = "travelGo"
READ = perm("config"); WRITE = perm("config")
Mode = Literal["car", "two", "bus", "train", "flight"]
# id: (name, how much longer than a straight line, slow and fast km an hour door to door, hours before and after, from km, up to km)
MODES: dict[str, tuple] = {"car": ("Car", 1.3, 35, 60, 0, 0, 4500), "two": ("Two-wheeler", 1.3, 28, 45, 0, 0, 1500), "bus": ("Bus", 1.3, 25, 50, 0, 3, 2500),
                           "train": ("Train", 1.25, 35, 70, 0.5, 20, 4500), "flight": ("Flight", 1.0, 500, 750, 2.5, 250, 4500)}
STOP = {"bus": (("bus_station",), 20), "train": (("station",), 30), "flight": (("aerodrome",), 60)}
SITES = {"train": [{"name": "IRCTC", "url": "https://www.irctc.co.in"}, {"name": "Train times (Indian Railways)", "url": "https://enquiry.indianrail.gov.in"}]}      # government sites; staff add the rest


def _kv(db: Session) -> dict:
    r = db.get(M.KV, ("settings", KEY)); return r.value if r is not None and isinstance(r.value, dict) else {}

def sites(db: Session) -> dict:
    return {**SITES, **(_kv(db).get("sites") or {})}

def ways(db: Session, a: tuple[float, float], b: tuple[float, float]) -> list[dict]:
    line = T.km(*a, *b); kept = _kv(db); fares = kept.get("fares") or {}; links = sites(db); out = []
    for m, (name, longer, slow, fast, extra, least, most) in MODES.items():
        if not least <= line <= most: continue
        k = line * longer; f = fares.get(m); ends = {}
        if m in STOP:
            kinds, reach = STOP[m]; s, e = (T.near(db, *p, kinds, reach, n=1) for p in (a, b)); ends = {"start": s[0] if s else None, "end": e[0] if e else None}
        out.append({"by": m, "name": name, "km": max(1, round(k)), "minutes": [round((k / fast + extra) * 60), round((k / slow + extra * 1.6) * 60)], **ends,
                    "fare": {"low": round(f["low"] * k), "high": round(f["high"] * k), "at": f["at"]} if f else None, "sites": links.get(m) or []})
    return out

@router.get("/travel/go")
def go(flat: float = Query(ge=6, le=38), flng: float = Query(ge=68, le=98), tlat: float = Query(ge=6, le=38), tlng: float = Query(ge=68, le=98), side: T.Side = "glow",
       u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, KEY, side)
    if T.km(flat, flng, tlat, tlng) < 0.3: raise HTTPException(422, "These two places are next to each other.")
    ws = ways(db, (flat, flng), (tlat, tlng))
    if not T.may(db, u, "travelBookLinks", side): ws = [{**w, "sites": []} if w["by"] in STOP else w for w in ws]
    return {"ways": ws, "stays": sites(db).get("stay") or [], "live": False, "credit": __import__("app.map_shapes", fromlist=["x"]).CREDIT}


# ---------- admin ----------
class Site(BaseModel): name: str = Field(min_length=2, max_length=40); url: str = Field(max_length=200)
class Fare(BaseModel):
    low: float = Field(gt=0, le=1000); high: float = Field(gt=0, le=1000)
    @model_validator(mode="after")
    def _order(self):
        if self.low > self.high: raise ValueError("The lower fare comes first")
        return self
class GoIn(BaseModel):
    """One way at a time. fare null = no fare is shown; sites = the whole list of that way (empty = no button)."""
    by: Literal["car", "two", "bus", "train", "flight", "stay"]; fare: Fare | None = None; sites: list[Site] = Field(default_factory=list, max_length=8)

def _admin(db: Session) -> dict:
    return {"modes": [{"id": m, "name": v[0]} for m, v in MODES.items()] + [{"id": "stay", "name": "Hotels and stays"}], "fares": _kv(db).get("fares") or {}, "sites": sites(db)}

@router.get("/admin/travel/go")
def admin_go(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _admin(db)

@router.put("/admin/travel/go")
def set_go(b: GoIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .settings_guard import hold_settings
    from .worthit_shops import MARK
    for s in b.sites:
        if not re.fullmatch(r"https://[a-z0-9-]+(\.[a-z0-9-]+)+(/[^\s<>\"'\\]*)?", s.url, re.I) or MARK.search(s.url): raise HTTPException(422, f"{s.name}: give the official site's https address, without a partner mark")
    hold_settings(db); v = _kv(db); fares = dict(v.get("fares") or {}); fares.pop(b.by, None)
    if b.fare and b.by != "stay": fares[b.by] = {**b.fare.model_dump(), "at": M.now_ms()}
    db.merge(M.KV(ns="settings", key=KEY, value={**v, "fares": fares, "sites": {**(v.get("sites") or {}), b.by: [s.model_dump() for s in b.sites]}}))
    audit(db, a.handle, "travel.go", f"{b.by}: {'fare ' + str(b.fare.low) + '-' + str(b.fare.high) if b.fare else 'no fare'}, {len(b.sites)} sites"); db.commit(); return _admin(db)
