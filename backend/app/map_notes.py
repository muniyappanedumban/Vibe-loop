"""Next phase #2, #12, #51 (owner 21 Dec, vibeloop3; every switch OFF). Built only from the person's own posts, or from real public posts;
nothing is invented and no live-location trail is read or kept.
  GET  /me/map-memories                 features.mapMemories: my own posts that carry a place, as pins on MY map (only I see this list)
  POST /me/trip-story {fromAt, toAt}    features.tripStory: my own posts with a place in that window, in time order, as a map story draft
  GET  /map/road-notes?lat&lng&km       features.monsoonAlerts: public posts from the last 24 h near a point that talk about rain/flood/roads"""
import math, re, time
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["map-notes"])
WORDS = re.compile(r"\b(rain|raining|flood|flooded|waterlog\w*|landslide|pothole\w*|road\s*(block|closed|work)|traffic\s*jam|diversion|"
                   r"baarish|barish|mazhai|vellam|paani|jam)\b", re.I)


def _on(db, u, k):
    from .realtime import feature
    if feature(db, u, k) is not True: raise HTTPException(404, "Not available")


def _pin(p: M.Post) -> dict:
    return {"id": p.id, "lat": p.lat, "lng": p.lng, "place": p.place, "at": p.at, "kind": p.kind, "text": (p.text or "")[:140], "media": p.media_url}


def _mine(db, u, a=None, b=None, n=500):
    q = select(M.Post).where(M.Post.author_id == u.id, M.Post.lat.is_not(None), M.Post.lng.is_not(None), M.Post.hidden.is_(False))
    if a is not None: q = q.where(M.Post.at >= a, M.Post.at <= b)
    return db.scalars(q.order_by(M.Post.at.desc() if a is None else M.Post.at).limit(n)).all()


@router.get("/me/map-memories")
def memories(db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "mapMemories")
    return {"pins": [_pin(p) for p in _mine(db, u)]}


class TripIn(BaseModel):
    fromAt: int = Field(ge=0); toAt: int = Field(ge=0)


def km(a1, o1, a2, o2):
    r = math.radians; d = math.sin(r(a2 - a1) / 2) ** 2 + math.cos(r(a1)) * math.cos(r(a2)) * math.sin(r(o2 - o1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(d))


@router.post("/me/trip-story")
def trip(b: TripIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "tripStory")
    if b.toAt <= b.fromAt or b.toAt - b.fromAt > 31 * 86400000: raise HTTPException(400, "Pick a trip of up to 31 days")
    ps = _mine(db, u, b.fromAt, b.toAt, 200); stops = [_pin(p) for p in ps]
    dist = sum(km(x["lat"], x["lng"], y["lat"], y["lng"]) for x, y in zip(stops, stops[1:]))
    return {"stops": stops, "km": round(dist, 1), "draft": True}


@router.get("/map/road-notes")
def road_notes(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), radius: float = Query(10, alias="km", ge=1, le=50),
               db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "monsoonAlerts")
    d = radius / 111.0; since = int(time.time() * 1000) - 86400000
    ps = db.scalars(select(M.Post).where(M.Post.audience == "public", M.Post.hidden.is_(False), M.Post.at >= since,
                                         M.Post.lat.between(lat - d, lat + d), M.Post.lng.between(lng - d * 1.5, lng + d * 1.5)).order_by(M.Post.at.desc()).limit(300)).all()
    out = [dict(_pin(p), km=round(km(lat, lng, p.lat, p.lng), 1)) for p in ps if WORDS.search(p.text or "") and km(lat, lng, p.lat, p.lng) <= radius]
    return {"notes": out[:50], "from": "public posts, last 24 hours"}
