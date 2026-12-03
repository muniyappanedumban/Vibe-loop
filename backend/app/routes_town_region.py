"""EM-13-120 Regional communities: a Hoods community (Town) can be tagged with an Indian state (and optionally a district)
so people can find communities near them. No migration: KV "town_region"/<town id> = {state, district}.
  PUT    /towns/{tid}/region {state, district?}  owner/admin of the town; state from /geo/states
  DELETE /towns/{tid}/region                     owner/admin
  GET    /towns/regional?state=&district=        open, non-suspended towns in that region (+ ones I'm in); default = my profile state
Switch features.regionalCommunities, off by default."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .config_resolver import BASE
from .kvutil import kv_put
from .india_states import codes

router = APIRouter()
BASE["features"].setdefault("regionalCommunities", False)
NS = "town_region"


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "regionalCommunities"): raise HTTPException(403, "Regional communities are turned off")


def _admin_town(db: Session, tid: str, u: M.User) -> M.Town:
    t = db.get(M.Town, tid)
    if not t or t.suspended: raise HTTPException(404, "Hood not found")
    m = db.get(M.TownMember, (tid, u.id))
    if not m or m.role not in ("owner", "admin"): raise HTTPException(403, "Only the Hood's owner or admins can set its region")
    return t


def region_of(db: Session, tid: str) -> dict | None:
    r = db.get(M.KV, (NS, tid)); return r.value if r and r.value else None


class RegionIn(BaseModel):
    state: str = Field(min_length=2, max_length=3)
    district: str | None = Field(default=None, max_length=80)

@router.put("/towns/{tid}/region")
def set_region(tid: str, b: RegionIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _admin_town(db, tid, u)
    from .geo_india import ensure_seed, GeoState
    ensure_seed(db); code = b.state.upper()
    code = next((c for c in sorted(codes(code)) if db.get(GeoState, c)), code)   # store the location list's own code
    if not db.get(GeoState, code): raise HTTPException(400, "Unknown state")
    v = {"state": code, "district": (b.district or "").strip() or None}
    kv_put(db, NS, tid, v); audit(db, u.handle, "town.region", f"{tid} {code}"); db.commit(); return v


@router.delete("/towns/{tid}/region")
def clear_region(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _admin_town(db, tid, u)
    r = db.get(M.KV, (NS, tid))
    if r: db.delete(r)
    db.commit(); return {"ok": True}


@router.get("/towns/regional")
def regional(state: str | None = Query(None, max_length=3), district: str | None = Query(None, max_length=80),
             u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    code = (state or u.state or "").upper()
    if not code: return {"state": None, "towns": []}
    same = codes(code)   # TG/TS and OR/OD are one state
    ids = [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == NS))
           if (r.value or {}).get("state") in same and (not district or ((r.value or {}).get("district") or "").lower() == district.strip().lower())]
    if not ids: return {"state": code, "towns": []}
    mine = set(db.scalars(select(M.TownMember.town_id).where(M.TownMember.user_id == u.id, M.TownMember.town_id.in_(ids))))
    from .routes_chat import town_json
    out = []
    for t in db.scalars(select(M.Town).where(M.Town.id.in_(ids), M.Town.suspended == False,  # noqa: E712
                                              or_(M.Town.open == True, M.Town.id.in_(mine))).order_by(M.Town.at).limit(100)):  # noqa: E712
        out.append({**town_json(db, t, u), "region": region_of(db, t.id)})
    return {"state": code, "towns": out}
