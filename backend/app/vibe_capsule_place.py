"""R167-08 place capsules (tab vibeloop7, vibeloop1's follow-up): a Time Capsule to oneself that opens at a place AND after its date.
features.vibeCapsulePlace (admin, strict OFF) on top of VibeCapsule (features.vibeCapsule and the person's own off), adults only
(adult.is_known_adult), and the place gate (location_gate.allowed: stage, the place list, features.location, test accounts).
The server never receives a position: it keeps only the place the person picked from the place list (its id and name), in
KV capsule_place "<owner>:<capsule>" {placeId, name, opened} (erased with the person, in their download; the capsule row goes with them).
Arriving is decided on the phone (it compares its own position with the place it kept); the app then says "I'm here" and the server opens
the capsule on that word plus the date rule. Never on a Drop and never for others: audience is always "me".
Until it is opened, routes_addons.capsule_json shows it sealed even after its date."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .routes_addons import CapsuleIn, capsule_create, capsule_json
from .security import current_user

router = APIRouter(tags=["vibeCapsule"])
KEY, NS = "vibeCapsulePlace", "capsule_place"


def waiting(db: Session, c: M.Capsule) -> bool:
    """A place capsule not opened yet (capsule_json asks this). Only while its owner may still use place capsules: with the switch off, or the
    age or place gate closed for them, it falls back to the date rule and is an ordinary capsule (never sealed for good)."""
    r = db.get(M.KV, (NS, f"{c.owner_id}:{c.id}"))
    if not (r and isinstance(r.value, dict) and not r.value.get("opened")): return False
    try: _gate(db, db.get(M.User, c.owner_id)); return True
    except HTTPException: return False


def _gate(db: Session, u: M.User | None) -> None:
    from .adult import is_known_adult
    from .feature_center import may
    from .location_gate import allowed
    if u is None or not (may(db, u, "vibeCapsule") and may(db, u, KEY)): raise HTTPException(404, "Not available")
    if not is_known_adult(u): raise HTTPException(403, "Place capsules are for people with a confirmed age of 18 or more")
    if not allowed(db, u): raise HTTPException(404, "Not available")


class PlaceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")      # a position sent by mistake is refused, never stored
    placeId: str = Field(min_length=1, max_length=200); name: str = Field(min_length=1, max_length=120)


class PlaceCapsuleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=80); text: str = Field(min_length=1, max_length=5000); unlockAt: int; place: PlaceIn


@router.post("/vibe-capsules/place")
def make(b: PlaceCapsuleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from .serial import no_coords
    no_coords(b.place.name); no_coords(b.place.placeId)      # a position written as a place is refused (400), never stored
    out = capsule_create(CapsuleIn(title=b.title, text=b.text, unlockAt=b.unlockAt, audience="me"), u, db)
    db.add(M.KV(ns=NS, key=f"{u.id}:{out['id']}", value={"placeId": b.place.placeId, "name": b.place.name.strip(), "opened": None})); db.commit()
    c = db.get(M.Capsule, out["id"]); return {**capsule_json(db, c, u), "place": {"placeId": b.place.placeId, "name": b.place.name.strip()}}


@router.post("/vibe-capsules/{cid}/arrived")
def arrived(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The app's word that the phone is at the place. Opens only on or after the date."""
    _gate(db, u)
    c = db.get(M.Capsule, cid); r = db.get(M.KV, (NS, f"{u.id}:{cid}"), with_for_update=True)
    if c is None or c.owner_id != u.id or r is None: raise HTTPException(404, "Capsule not found")
    if c.unlock_at > M.now_ms(): raise HTTPException(409, "Not yet: it opens on its date")
    if not (r.value or {}).get("opened"): r.value = {**(r.value or {}), "opened": M.now_ms()}
    db.commit(); return capsule_json(db, c, u)
