"""Places: location search for posts/Blinks, approximate reverse lookup, server-side map previews, and opt-in nearby
discovery. Our own data answers first. Google Maps is an optional second source, OFF, asked only through vibemap.google()
(switches, key, questions a day); the key lives only on the server (Admin → Plugs → Maps, encrypted) and the app never
sees it. Without Google, previews return 404 and the app shows a plain location card instead of a map.

Privacy (v6 §12): coordinates are rounded to ~1.1 km (2 decimals) before they are stored or shown unless the user
explicitly picks an exact public place; nearby discovery is opt-in per request, never shows people (only public posts
with a place), and never returns exact coordinates of other users' posts. Admin switch: features.places.

  GET /places/search?q=&lat=&lng=&names= → {items:[{name, address, lat, lng, placeId, source}], provider}
  GET /places/reverse?lat=&lng=        → {name, lat, lng, approximate:true}
  GET /places/preview?lat=&lng=&zoom=  → PNG map image (Google Static Maps proxied, never kept here) or 404 when Google is not asked
  GET /places/nearby?lat=&lng=&radiusKm=&cursor= → public posts tagged near you (approximate distance only)
"""
import math
import re
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()
from . import geo_india as _GEO  # noqa: E402  ADMIN-2 India states/districts/PIN
router.include_router(_GEO.router)
from .routes_orbit import router as _orbit_router  # Orbit Map (friend location sharing) ships with Places
router.include_router(_orbit_router)
GOOGLE = "https://maps.googleapis.com/maps/api"
TIMEOUT = 6


RADII = (1, 3, 5, 10, 25)   # km, as the app offers them (Nearby.tsx): Nearby answers no other question (a radius of 1.37 would measure a distance)

def coarse(v: float | None) -> float | None:
    return None if v is None else round(v, 2)  # ~1.1 km — never store/show precise user location by default


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "places"): raise HTTPException(403, "This feature is switched off")


def google_key(db: Session) -> str | None:
    """The saved key. Whether Google may be asked: vibemap.google()."""
    from .routes_integrations import get_config
    cfg = get_config(db, "maps")
    return cfg["key"] if cfg and cfg.get("provider", "google") == "google" else None


PEOPLE = 5   # a label is a place when so many different people used it in public; one person's word for where they are is theirs
LABELS = 200   # no more are looked at for one question
COORDS = re.compile(r"-?\d{1,3}\.\d+[\s,;]+-?\d{1,3}\.\d+")

def _known_places(db: Session, u: M.User, q: str, limit: int) -> list[dict]:
    """Labels that at least PEOPLE visible, public accounts used, counted by person without the asker and whoever is blocked either way; and the asker's own, with their own position.
    A crowd's label is a name only. Any number made of their positions, an average or a middle, can be steered by somebody's own accounts until it tells where one person is."""
    from .private_account import private_rows
    from .routes_search2 import SCAN, person_is
    ok = [M.Post.place.isnot(None), M.Post.audience == "public", M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.place.icontains(q, autoescape=True)]  # noqa: E712
    of = [M.Post.at >= func.coalesce(select(M.Post.at).order_by(M.Post.at.desc()).offset(SCAN - 1).limit(1).scalar_subquery(), 0),      # place has no index: other people's labels come from the newest posts, read once by their time
          person_is(M.Post.author_id, M.User.suspended == False, ~func.coalesce(private_rows(), False))]  # noqa: E712  asked of each author found, never a list of every private account
    n = func.count(func.distinct(M.Post.author_id))
    labels = [p for p in db.scalars(select(M.Post.place).where(*ok, *of).group_by(M.Post.place).having(n >= PEOPLE).order_by(n.desc(), M.Post.place).limit(LABELS)) if not COORDS.search(p)]
    used: dict = {}
    for p, a in db.execute(select(M.Post.place, M.Post.author_id).where(*ok, *of, M.Post.place.in_(labels)).distinct()) if labels else (): used.setdefault(p, set()).add(a)
    everyone = {a for x in used.values() for a in x}; hide = __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, u.id).among(everyone) | {u.id}
    gone = {i for i, s in db.execute(select(M.User.id, M.User.settings).where(M.User.id.in_(everyone))) if (s or {}).get("deletedAt") or (s or {}).get("deleteAt")} if everyone else set()
    own = {p: (la, ln) for p, la, ln in db.execute(select(M.Post.place, func.avg(M.Post.lat), func.avg(M.Post.lng)).where(*ok, M.Post.author_id == u.id).group_by(M.Post.place).order_by(M.Post.place).limit(LABELS)) if not COORDS.search(p)}
    out = [(len(x - gone - hide), p, own.pop(p, (None, None))) for p, x in used.items() if len(x - gone - hide) >= PEOPLE]
    out += [(1, p, at) for p, at in own.items()]
    return [{"name": p, "address": "", "lat": coarse(la), "lng": coarse(ln), "placeId": None, "source": "vibeloop"} for _, p, (la, ln) in sorted(out, key=lambda o: (-o[0], o[1]))[:limit]]


def _offices(db: Session, q: str, n: int = 5) -> list[dict]:
    """Areas by their post office or PIN code, from the imported list. A public point, not a person's."""
    from .geo_india import GeoDistrict, GeoPin
    q = " ".join(q.split()); by = GeoPin.pin == q if q.isascii() and q.isdigit() else func.lower(GeoPin.office).startswith(q.lower(), autoescape=True)
    rows = db.execute(select(GeoPin, GeoDistrict.name).join(GeoDistrict, GeoDistrict.id == GeoPin.district_id, isouter=True).where(by, GeoPin.lat.isnot(None), GeoPin.lng.isnot(None), GeoPin.demo.is_(False)).order_by(GeoPin.office, GeoPin.pin).limit(n)) if len(q) > 2 else ()
    return [{"name": p.office, "address": ", ".join(x for x in (d, p.pin) if x), "lat": p.lat, "lng": p.lng, "placeId": None, "source": "post_office"} for p, d in rows if p.office]


def _found(db: Session, u: M.User, q: str) -> list[dict]:
    """Without a maps company: the imported places (R154, when on for this person), then labels people use."""
    from .travel import search as imported
    out = imported(db, u, q); names = {x["name"].lower() for x in out}
    if len(out) < 5: out += [x for x in _offices(db, q) if x["name"].lower() not in names]; names |= {x["name"].lower() for x in out}      # so a lift or a parcel has its "to" also where no map is loaded or Travel is off
    return (out + [x for x in _known_places(db, u, q, 10) if x["name"].lower() not in names])[:10]


@router.get("/places/search")
def search(q: str = Query(..., min_length=2, max_length=80), lat: float | None = Query(None, ge=-90, le=90),
           lng: float | None = Query(None, ge=-180, le=180), names: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """names=1: the page can use a name without a position, so Google may be asked too."""
    _on(db, u)
    from . import vibemap as V
    own = _found(db, u, q); key = V.google(db, u, "search") if names and not own else None      # Google only for what our own map doesn't know
    if not key: return {"items": own, "provider": "vibeloop"}
    params = {"query": q, "key": key, "language": "en", "region": "in"}
    if lat is not None and lng is not None: params |= {"location": f"{coarse(lat)},{coarse(lng)}", "radius": 20000}
    try: d = V.ask(db, httpx.get, f"{GOOGLE}/place/textsearch/json", params, TIMEOUT).json()
    except (httpx.HTTPError, ValueError): d = {}
    if d.get("status") not in ("OK", "ZERO_RESULTS"): return {"items": [], "provider": "vibeloop", "degraded": True}
    # no position: Google's terms don't let it be drawn on our map or kept with a post. The name and the credit are shown.
    items = [{"name": x.get("name", "")[:120], "address": x.get("formatted_address", "")[:200], "lat": None, "lng": None,
              "placeId": x.get("place_id"), "source": "google"} for x in (d.get("results") or [])[:10]]
    return {"items": items, "provider": "google", "credit": V.CREDIT}


@router.get("/places/reverse")
def reverse(lat: float = Query(..., ge=-90, le=90), lng: float = Query(..., ge=-180, le=180),
            u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Name of the area around the user's position — locality level only, coordinates rounded. "" when there is none: numbers aren't a name (serial.no_coords refuses them)."""
    _on(db, u)
    la, ln = coarse(lat), coarse(lng)
    from . import vibemap as V
    from .geo_india import nearest_office      # L665: the nearest imported post office within 15 km, as a name
    try: office = nearest_office(db, la, ln)
    except Exception: db.rollback(); office = None      # a database error here must not leave the session in a failed transaction (vibeloop2 read)
    if not office and (key := V.google(db, u, "address")):
        try:
            res = V.ask(db, httpx.get, f"{GOOGLE}/geocode/json", {"latlng": f"{la},{ln}", "key": key, "result_type": "sublocality|locality"}, TIMEOUT).json().get("results") or []
            if res: return {"name": res[0].get("formatted_address", "")[:120], "lat": la, "lng": ln, "approximate": True, "source": "google", "credit": V.CREDIT}
        except (httpx.HTTPError, ValueError): pass
    return {"name": office or "", "lat": la, "lng": ln, "approximate": True, **({"source": "post_office"} if office else {})}


@router.get("/places/preview")
def preview(lat: float = Query(..., ge=-90, le=90), lng: float = Query(..., ge=-180, le=180), zoom: int = Query(14, ge=3, le=16),
            u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from . import vibemap as V
    key = V.google(db, u, "picture")
    if not key: raise HTTPException(404, "Map previews aren't available right now")
    la, ln = coarse(lat), coarse(lng)
    try: r = V.ask(db, httpx.get, f"{GOOGLE}/staticmap", {"center": f"{la},{ln}", "zoom": zoom, "size": "600x300", "scale": 2, "markers": f"color:0x1B2A7A|{la},{ln}", "key": key}, TIMEOUT)
    except httpx.HTTPError: raise HTTPException(502, "Map service unreachable")
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"): raise HTTPException(502, "Map service error")
    return Response(r.content, media_type="image/png", headers={"Cache-Control": "no-store"})      # Google's name is in the picture; it is not kept


def _km(a_lat, a_lng, b_lat, b_lng) -> float:
    p = math.pi / 180
    h = 0.5 - math.cos((b_lat - a_lat) * p) / 2 + math.cos(a_lat * p) * math.cos(b_lat * p) * (1 - math.cos((b_lng - a_lng) * p)) / 2
    return 12742 * math.asin(math.sqrt(h))


@router.get("/places/nearby")
def nearby(lat: float = Query(..., ge=-90, le=90), lng: float = Query(..., ge=-180, le=180), radiusKm: float = Query(5, ge=1, le=25),
           cursor: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Opt-in: public posts tagged with a place within radiusKm (Resonance Radius). Distances rounded to whole km."""
    _on(db, u)
    from .routes_feed import can_see
    from .serial import area, posts_json
    from .config_resolver import resolve
    try: cap = float((resolve(db, u).get("limits") or {}).get("nearbyMaxKm", 25) or 25)
    except (TypeError, ValueError): cap = 25.0
    radiusKm = float(max([r for r in RADII if r <= min(radiusKm, cap)] or [1]))          # admin can lower the maximum (limits.nearbyMaxKm)
    la, ln = coarse(lat), coarse(lng); cells = lambda mid, d: ((round(mid * 100) - math.ceil(d * 100)) / 100 - 0.005, (round(mid * 100) + math.ceil(d * 100)) / 100 + 0.005)      # whole areas: the stored number decides nothing at the edge
    (la0, la1), (ln0, ln1) = cells(la, radiusKm / 111.0), cells(ln, radiusKm / 111.0 * 1.5)
    box = and_(M.Post.lat.between(la0, la1), M.Post.lng.between(ln0, ln1))
    rows = db.scalars(select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", box, func.trim(func.coalesce(M.Post.place, "")) != "",  # noqa: E712  (no place: its stored position is nobody's to find)
                                           __import__("app.leaving", fromlist=["blocked_sql"]).blocked_sql(M.Post.author_id, u.id)).order_by(M.Post.at.desc()).offset(cursor).limit(60)).all()
    _hid = __import__("app.routes_v6", fromlist=["hidden_private"]).hidden_private(db, u).load(p.author_id for p in rows)   # scale: authors and pending once per page
    out = [(p, _km(la, ln, *at)) for p in rows if (at := area(p)) and can_see(db, p, u, None, _hid)]
    out = [(p, k) for p, k in out if k <= radiusKm][:30]
    items = posts_json(db, [p for p, _ in out], u)
    for it, (_, k) in zip(items, out):
        it["distanceKm"] = max(1, round(k)); it.pop("lat", None); it.pop("lng", None)
    return {"items": items, "radiusKm": radiusKm, "nextCursor": cursor + 60 if len(rows) == 60 else None}
