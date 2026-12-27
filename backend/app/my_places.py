"""My places: Home, Work and others (owner's VibeMap list, 27 Dec 2026). features.myPlaces, OFF. A name and a point that ONE person keeps to choose from later; nobody else sees the list, staff neither.
The Shop's saved addresses with a point are offered in the same list and stay where they are (shop_addresses): nothing is kept twice. These here are never a delivery address: no phone, no door.

  GET    /me/places            my list, the Shop's addresses beside it, and the map background for the movable pin (features.pinMove, OFF)
  PUT    /me/places            {kind, name, lat, lng}: Home and Work are one each, a new one takes the place of the old
  DELETE /me/places/{pid}

KV ns "myplaces", key = the person; the list is encrypted, goes with the account, and is in the person's own copy of their data. Known adults only, and the one gate for places."""
import json, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .crypto_store import decrypt, encrypt
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

NS, NAME, PIN, WAY, MOST = "myplaces", "myPlaces", "pinMove", "placeWay", 12
for _k, _need in ((NAME, []), (PIN, []), (WAY, [])): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("hush", "vibeloop2", "normal", _need))
router = APIRouter(tags=["my-places"])


def opened(v: dict | None) -> list[dict]:
    try: return json.loads(decrypt(v["v"])) if v and v.get("v") else []
    except (ValueError, TypeError, KeyError): return []

def _on(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def _may(db: Session, u: M.User) -> bool:
    from .adult import is_known_adult
    from .location_gate import allowed
    return _on(db, u, NAME) and is_known_adult(u) and allowed(db, u)

def _shop(db: Session, u: M.User, taken: set) -> list[dict]:
    from .models_shop import ShopAddress as A
    from .realtime import feature
    if feature(db, u, "shop") is not True: return []
    rows = db.scalars(select(A).where(A.user_id == u.id, A.lat.isnot(None), A.lng.isnot(None)).order_by(A.at.desc()).limit(20))
    out = []
    for a in rows:
        low = a.label.strip().lower()
        if low in taken: continue
        taken.add(low); out.append({"id": a.id, "kind": low if low in ("home", "work") else "other", "name": a.label, "lat": a.lat, "lng": a.lng, "from": "shop"})
    return out

@router.get("/me/places")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .map_shapes import map_tiles
    may = _may(db, u); r = db.get(M.KV, (NS, u.id)); own = opened(r.value if r else None) if may else []
    return {"open": may, "max": MOST, "items": [{**p, "from": "mine"} for p in own] + (_shop(db, u, {p["name"].lower() for p in own} | {p["kind"] for p in own if p["kind"] != "other"}) if may else []),
            "map": map_tiles(db) if _on(db, u, PIN) else None}

class PlaceIn(BaseModel):
    kind: Literal["home", "work", "other"]; name: str = Field(min_length=1, max_length=60)
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False); lng: float = Field(ge=-180, le=180, allow_inf_nan=False)

@router.put("/me/places")
def keep(b: PlaceIn, u: M.User = Depends(write_limit("my_places")), db: Session = Depends(get_db)):
    from .serial import no_coords
    if not _may(db, u): raise HTTPException(404, "Not available")
    name = no_coords(" ".join(b.name.split()))
    if not name: raise HTTPException(422, "Give the place a name")
    r = kv_lock(db, NS, u.id); now = [p for p in opened(r.value) if (p["kind"] != b.kind if b.kind != "other" else p["name"].lower() != name.lower() or p["kind"] != "other")]
    if len(now) >= MOST: raise HTTPException(409, f"You can keep {MOST} places. Take one away first")
    r.value = {"v": encrypt(json.dumps([{"id": secrets.token_hex(6), "kind": b.kind, "name": name, "lat": round(b.lat, 5), "lng": round(b.lng, 5)}, *now], ensure_ascii=False))}
    db.commit(); return mine(u, db)

@router.delete("/me/places/{pid}")
def drop(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always, also with the switch OFF."""
    if not db.get(M.KV, (NS, u.id)): raise HTTPException(404, "Not found")
    r = kv_lock(db, NS, u.id); was = opened(r.value); now = [p for p in was if p["id"] != pid]
    if len(now) == len(was): db.rollback(); raise HTTPException(404, "Not found")
    if now: r.value = {"v": encrypt(json.dumps(now, ensure_ascii=False))}
    else: db.delete(r)
    db.commit(); return mine(u, db)
