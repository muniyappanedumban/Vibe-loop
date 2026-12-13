"""Simple LoopVib (owner, 13 Dec), part G: where each tool is offered in the simple app: on Home, under Profile > Tools, or not listed.

  GET /admin/simple/places → {items: [{id, name, route, needs, place, on}]}
  PUT /admin/simple/places {places: {id: "home"|"tools"|"hidden"}, was, reason}     `was` = the places the page showed: 409 when somebody changed them since
The app reads its own list from GET /app-config → simple: {home: id|null, tools: [id]}, made here for that person: an item whose own switch is off
for them is left out, whatever its place says. At most one item is on Home. "hidden" takes the item off the simple pages only: to stop the feature
itself, use its own switch. Nothing here turns a feature on."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["simple"])
NS, KEY, CACHE_KEY = "simple", "places", "simple:places"
Place = Literal["home", "tools", "hidden"]
# id: (name, the app's screen, the switch it needs or None). Every one starts under Tools.
ITEMS: dict[str, tuple[str, str, str | None]] = {
    "ads": ("Ads Manager", "Business", "adsManager"),
    "rji": ("RJI AI", "RjiAi", "rji"),
    "shop": ("Shop", "VibeMarket", "vibeMarket"),
    "creator": ("Creator tools", "CreatorHub", None),
    "business": ("Business", "GlowBusiness", "glowBusiness"),
    "earnings": ("Earnings", "CashFlow", "money"),
    "insights": ("Insights", "Growth", None),
    "travel": ("Area guide", "TravelGuide", "travelGuide"),
    "map": ("City view", "CityMap", "travelMap"),
    "trips": ("Trips", "Trips", "travelTrips"),
    "camera": ("Live camera", "LiveCamera", "liveCamera"),
    "lessons": ("Lessons", "Learn", None),
}
DEFAULT: dict[str, str] = dict.fromkeys(ITEMS, "tools")

def places(db: Session) -> dict[str, str]:
    r = db.query(M.KV).filter(M.KV.ns == NS, M.KV.key == KEY).first()
    saved = (r.value if r else None) or {}
    return {i: saved[i] if saved.get(i) in ("home", "tools", "hidden") else "tools" for i in ITEMS}

def public(db: Session, features: dict) -> dict:
    """For one person: the item on Home (or None) and the items under Tools, in the fixed order. `features` = their resolved switches."""
    p = cache.get_or_set(CACHE_KEY, 30, lambda: places(db))
    ok = [i for i, (_, _, need) in ITEMS.items() if need is None or features.get(need) is True]
    return {"home": next((i for i in ok if p[i] == "home"), None), "tools": [i for i in ok if p[i] == "tools"]}

class PlacesIn(BaseModel):
    places: dict[str, Place]; was: dict[str, Place]; reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/simple/places")
def get_places(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    from . import config_resolver as R
    feats = R.resolve(db, None)["features"]; p = places(db)
    return {"items": [{"id": i, "name": n, "route": r, "needs": need, "place": p[i], "on": need is None or feats.get(need) is True} for i, (n, r, need) in ITEMS.items()]}

@router.put("/admin/simple/places")
def put_places(b: PlacesIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    if set(b.places) != set(ITEMS) or set(b.was) != set(ITEMS): raise HTTPException(422, "Send a place for every item, and no other item")
    if sum(v == "home" for v in b.places.values()) > 1: raise HTTPException(422, "Only one item can be on Home")
    r = kv_lock(db, NS, KEY, {})
    now = {i: (r.value or {}).get(i) if (r.value or {}).get(i) in ("home", "tools", "hidden") else "tools" for i in ITEMS}
    if now != b.was: db.rollback(); raise HTTPException(409, "Somebody changed these places since. Load the page again")
    changed = [i for i in ITEMS if b.places[i] != now[i]]
    if not changed: db.rollback(); return {"places": now}
    r.value = dict(b.places)
    audit(db, a.handle, "simple.places", f"({b.reason}): " + "; ".join(f"{ITEMS[i][0]}: {now[i]} → {b.places[i]}" for i in changed)); db.commit(); cache.delete(CACHE_KEY)
    return {"places": dict(b.places)}
