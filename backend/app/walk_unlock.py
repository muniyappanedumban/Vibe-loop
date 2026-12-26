"""Next phase #24 Walk-and-unlock (owner 21 Dec; features.walkUnlock OFF). A store's own offer can say rule.arrive: it then works
only for a buyer who came to the store. The phone sends its position ONCE, when the person taps "I'm here"; the server checks the
distance to the store (rule.arriveM, 50-500 m, default 150) and keeps only "unlocked" (KV walk_unlock "<user>:<offer>" {at}),
never the position. With the switch OFF an arrive offer is closed to everyone (not_for), so nothing opens by itself.
A phone can lie about where it is; this is a nudge for real visits, not a proof, and the store sets its own limits (perPerson, budget).
  POST /shop/offers/{oid}/here {lat, lng}"""
import math
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["walk-unlock"])
NS = "walk_unlock"


def on(db: Session, u=None) -> bool:
    from .realtime import feature
    return feature(db, u, "walkUnlock") is True


def km(a1, o1, a2, o2) -> float:
    p = math.pi / 180; h = math.sin((a2 - a1) * p / 2) ** 2 + math.cos(a1 * p) * math.cos(a2 * p) * math.sin((o2 - o1) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def locked(db: Session, uid: str, rows: list[dict]) -> set[str]:
    """Arrive offers this person has not opened by coming to the store (all of them while the switch is OFF)."""
    ids = [o["id"] for o in rows if o.get("arrive")]
    if not ids: return set()
    if not on(db): return set(ids)
    have = set(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.in_([f"{uid}:{i}" for i in ids]))))
    return {i for i in ids if f"{uid}:{i}" not in have}


class HereIn(BaseModel): lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180)


@router.post("/shop/offers/{oid}/here")
def here(oid: str, b: HereIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not found")
    from . import models_shop as S
    o = db.get(S.ShopOffer, oid)
    if not o or o.state != "live" or not (o.rule or {}).get("arrive") or not o.store_id: raise HTTPException(404, "No such offer")
    s = db.get(S.ShopStore, o.store_id)
    if not s or s.lat is None or s.lng is None: raise HTTPException(409, "This store has not set its place")
    near = int((o.rule or {}).get("arriveM") or 150)
    if km(b.lat, b.lng, s.lat, s.lng) * 1000 > near: raise HTTPException(409, f"Come within {near} m of the store to open this offer")
    db.merge(M.KV(ns=NS, key=f"{u.id}:{oid}", value={"at": M.now_ms()})); db.commit()
    return {"ok": True, "unlocked": oid}
