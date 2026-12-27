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


# Route trip story maker (owner 21 Dec "all ok", preview DKUGhKpFVNdGVSPUrGXU3t; features.routeStory OFF). The person picks their trip window,
# the order and which own stops to keep, and a way of travelling; the server rebuilds the stops from THEIR posts (never trusts sent places)
# and posts one Drop whose canvas.tripStory the app draws as the moving loop map. Home and work are left out unless kept on purpose.
CARDS = ["board", "days", "photos", "ticket", "stamps", "totals", "crew", "notes", "rain", "hideHome", "pace", "night"]   # 21 Dec: the travel-mode ideas, as story cards
MODES = ["car", "bike", "train", "bus", "flight", "walk", "boat", "metro", "cycle", "auto"]
# Travel timeline (owner 27 Dec: "this type and other 3 types of travel timeline", with admin control and RAJI): four more kinds of the same story. The loop map is
# one trip of up to 31 days; a timeline may cover up to a year: every leg on the map with the km counting up (run), month by month (months), the stops as photo
# cards (photos), one card of totals (year). Which kinds people get is the admin's list defaults.travel.routeKinds, which ships with the loop map only.
KINDS = ["loop", "run", "months", "photos", "year"]


def spread(ids: list, most: int) -> list:
    """At most `most` of them, evenly over the whole stretch, the first and the last always kept: a year with many posts is not cut off in March."""
    if len(ids) <= most or most < 2: return ids[:max(most, 0)]
    return [ids[round(i * (len(ids) - 1) / (most - 1))] for i in range(most)]


class StoryIn(BaseModel):
    fromAt: int = Field(ge=0); toAt: int = Field(ge=0); mode: str = "car"; kind: str = Field(default="loop", max_length=12)
    order: list[str] = Field(default_factory=list, max_length=30); title: str = Field(default="", max_length=80)
    audience: str = Field(default="public", pattern="^(public|circle|only_me)$")
    cards: list[str] = Field(default_factory=list, max_length=24); steps: int | None = Field(None, ge=1, le=500000); cover: str = Field(default="", max_length=60)   # cover: the person's own ticket line (never a real PNR)


def story_of(db, u, b: StoryIn) -> dict:
    if b.mode not in MODES: raise HTTPException(400, "Unknown way of travelling")
    from .user_app import setting as ua_setting
    allowed = ua_setting(db, "defaults.travel.routeModes", u) or MODES
    if b.mode not in allowed: raise HTTPException(403, "This way of travelling is turned off")
    if b.kind not in KINDS: raise HTTPException(400, "Unknown kind of trip story")
    if b.kind not in (ua_setting(db, "defaults.travel.routeKinds", u) or ["loop"]): raise HTTPException(403, "This kind of trip story is turned off")
    line = b.kind != "loop"
    if b.toAt <= b.fromAt or b.toAt - b.fromAt > (366 if line else 31) * 86400000: raise HTTPException(400, "Pick a stretch of up to a year" if line else "Pick a trip of up to 31 days")
    mine = {p.id: p for p in _mine(db, u, b.fromAt, b.toAt, 500 if line else 200)}
    ids = [i for i in b.order if i in mine] if b.order else list(mine)
    most = int(ua_setting(db, "limits.routeLineStops", u) or 60) if line else int(ua_setting(db, "limits.routeStoryStops", u) or 20)
    ids = spread(ids, most) if line and not b.order else ids[:most]
    if len(ids) < 2: raise HTTPException(400, "A trip story needs at least two of your posts with a place")
    stops = [{"id": i, "lat": round(mine[i].lat, 4), "lng": round(mine[i].lng, 4), "place": mine[i].place, "photo": mine[i].media_url if mine[i].media_kind != "video" else None, "at": mine[i].at} for i in ids]
    dist = sum(km(x["lat"], x["lng"], y["lat"], y["lng"]) for x, y in zip(stops, stops[1:]))
    days = max(1, round((stops[-1]["at"] - stops[0]["at"]) / 86400000) + 1)
    okc = ua_setting(db, "defaults.travel.routeCards", u) or CARDS
    cards = [c for c in dict.fromkeys(b.cards) if c in CARDS and c in okc]
    for x in stops:
        p = mine[x["id"]]; x["note"] = (p.text or "")[:80]
        if "crew" in cards: x["with"] = [t[1:] for t in (p.tags or []) if isinstance(t, str) and t.startswith("@")][:6] + ([p.collab] if p.collab else [])
    if "hideHome" in cards:   # the first and last stop keep the line but lose their name and photo
        for x in (stops[0], stops[-1]): x.update(place=None, photo=None, note="")
    if "rain" in cards:       # real public posts about rain or roads, within 10 km of a stop and 12 h of it
        for x in stops:
            d = 10 / 111.0; near = db.scalars(select(M.Post).where(M.Post.audience == "public", M.Post.hidden.is_(False), M.Post.author_id != u.id,
                M.Post.at.between(x["at"] - 43200000, x["at"] + 43200000), M.Post.lat.between(x["lat"] - d, x["lat"] + d), M.Post.lng.between(x["lng"] - d * 1.5, x["lng"] + d * 1.5)).limit(50)).all()
            x["rain"] = sum(1 for q in near if WORDS.search(q.text or ""))
    from . import trip_facts as TF
    from .realtime import feature
    asked = [c for c in dict.fromkeys(b.cards) if c in TF.FACT_CARDS and c in (ua_setting(db, "defaults.travel.routeCards", u) or CARDS + TF.FACT_CARDS)]
    out = {"mode": b.mode, "stops": stops, "km": round(dist), "days": days, "title": b.title.strip() or None, "cards": cards, "cover": b.cover.strip() or None}
    if asked and feature(db, u, "tripFacts") is True:   # 21 Dec (vibeloop8): staff-typed facts for the story; OFF
        vids = {i: mine[i].media_url for i in ids if mine[i].media_kind == "video" and mine[i].media_url}
        out["facts"] = TF.facts(db, stops, asked, b.steps, vids); out["cards"] = cards + asked
    if line: out["kind"] = b.kind      # the loop map's answer stays as it was
    return out


@router.get("/map/ground")
def map_ground(db: Session = Depends(get_db), u=Depends(current_user)):
    """The map background the admin chose for every map (Admin Panel, Map and location: settings / mapTiles), for the running map of the travel timeline.
    None chosen, or switched off there: null, and the app draws the route on a plain sea. Nothing about the person is read or kept."""
    from .map_shapes import map_name, map_tiles
    return {"tiles": map_tiles(db), "mapName": map_name(db)}


@router.post("/me/route-story/preview")
def route_preview(b: StoryIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "routeStory"); return story_of(db, u, b)


@router.post("/me/route-story")
def route_post(b: StoryIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "routeStory"); ts = story_of(db, u, b)
    words = ts["title"] or f"{ts['km']} km · {len(ts['stops'])} stops"
    p = M.Post(author_id=u.id, kind="thought", text=words, audience=b.audience, canvas={"tripStory": ts}); db.add(p); db.commit()
    return {"id": p.id, "tripStory": ts}

from .config_resolver import BASE as _BASE
from .feature_registry import META as _META
_BASE["features"].setdefault("routeStory", False); _META["routeStory"] = ("glow", "vibeloop3", "privacy", [])
