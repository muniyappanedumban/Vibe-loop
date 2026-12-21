"""People's map marks (owner 21 Dec "all ok", preview DKUGhKpFVNdGVSPUrGXU3t, VibeMap ideas: ramps, lit streets, shade walks, clean toilets,
drinking water; features.peopleMarks OFF; which kinds: defaults.map.markKinds). Open map data already shows toilets and water (travelPublic);
this adds what people on the spot know: is the ramp there, is the street lit, is the toilet clean. Others confirm or deny; a mark that more
people deny than confirm is hidden. Stored in KV "map_marks" keyed by a 0.1° cell, so a lookup reads 9 cells, never the whole table.
  POST /map/marks {lat,lng,kind,note}      GET /map/marks?lat&lng&km      POST /map/marks/{key}/vote {yes}      DELETE /map/marks/{key} (own)"""
import time, uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user
from .map_notes import km
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META

router = APIRouter(tags=["map-marks"])
NS = "map_marks"; KINDS = ["ramp", "litStreet", "shade", "toiletClean", "water", "crowd", "hours"]
# vl9 22 Dec (VibeMap rows from vl3): "crowd" = festival crowd now, gone after 6 hours (mapCrowds OFF); "hours" = temple or market
# hours in the note (mapHours OFF). Each kind has its own switch on top of peopleMarks.
OWN = {"crowd": "mapCrowds", "hours": "mapHours"}; CROWD_MS = 6 * 3600 * 1000
_BASE["features"].setdefault("peopleMarks", False); _META["peopleMarks"] = ("map", "vibeloop3", "normal", [])


def _on(db, u):
    from .realtime import feature
    if feature(db, u, "peopleMarks") is not True: raise HTTPException(404, "Not available")


def cell(lat, lng): return f"{int((lat + 90) * 10)}:{int((lng + 180) * 10)}"


class MarkIn(BaseModel):
    lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180); kind: str; note: str = Field(default="", max_length=120)


@router.post("/map/marks")
def add(b: MarkIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u)
    from .user_app import setting
    from .realtime import feature
    if b.kind not in KINDS or (b.kind not in OWN and b.kind not in (setting(db, "defaults.map.markKinds", u) or KINDS)) or (b.kind in OWN and feature(db, u, OWN[b.kind]) is not True): raise HTTPException(400, "This kind of mark is turned off")
    if b.kind == "hours" and not b.note.strip(): raise HTTPException(400, "Write the hours, for example 6am-12pm, 4pm-9pm")
    day = int(time.time() * 1000) - 86400000; c = cell(b.lat, b.lng)
    mine = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{c}:%"))).all() if r.value.get("by") == u.id and r.value.get("at", 0) > day]
    if len(mine) >= 20: raise HTTPException(429, "That's enough marks here for today")
    key = f"{c}:{uuid.uuid4().hex[:12]}"
    db.add(M.KV(ns=NS, key=key, value={"lat": round(b.lat, 5), "lng": round(b.lng, 5), "kind": b.kind, "note": b.note.strip(), "by": u.id, "at": int(time.time() * 1000), "yes": [u.id], "no": []}))
    db.commit(); return {"key": key}


@router.get("/map/marks")
def near(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), radius: float = Query(2, alias="km", ge=0.2, le=10),
         db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u)
    a, o = int((lat + 90) * 10), int((lng + 180) * 10); out = []
    for da in (-1, 0, 1):
        for do in (-1, 0, 1):
            for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{a + da}:{o + do}:%")).limit(500)).all():
                v = r.value; d = km(lat, lng, v["lat"], v["lng"])
                if v["kind"] == "crowd" and v.get("at", 0) < int(time.time() * 1000) - CROWD_MS: continue
                if d <= radius and len(v["no"]) <= len(v["yes"]):
                    out.append({"key": r.key, "lat": v["lat"], "lng": v["lng"], "kind": v["kind"], "note": v["note"], "yes": len(v["yes"]), "no": len(v["no"]), "mine": v["by"] == u.id, "km": round(d, 2)})
    return {"marks": sorted(out, key=lambda x: x["km"])[:200]}


class VoteIn(BaseModel):
    yes: bool


@router.post("/map/marks/{key}/vote")
def vote(key: str, b: VoteIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u); r = db.get(M.KV, (NS, key))
    if not r: raise HTTPException(404, "Mark not found")
    v = dict(r.value); v["yes"] = [x for x in v["yes"] if x != u.id]; v["no"] = [x for x in v["no"] if x != u.id]
    v["yes" if b.yes else "no"].append(u.id); r.value = v; db.commit(); return {"yes": len(v["yes"]), "no": len(v["no"])}


@router.delete("/map/marks/{key}")
def remove(key: str, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u); r = db.get(M.KV, (NS, key))
    if not r or r.value.get("by") != u.id: raise HTTPException(404, "Mark not found")
    db.delete(r); db.commit(); return {"ok": True}
