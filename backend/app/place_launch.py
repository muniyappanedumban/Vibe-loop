"""City and state launch checklist (owner audit 20 Dec). features.placeLaunch, OFF: an admin list per state or city of what must be
true before that place opens. Each step is ticked by a named staff member (who and when kept), with a note; un-ticking is allowed and kept
in the audit. "ready" only says every step is ticked: it switches nothing on. Opening a place stays on Zones / Switch desk.
GET /admin/place-launch, PUT /admin/place-launch/{place} {step, done, note}, DELETE /admin/place-launch/{place} (config write, audited)."""
import re
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit

BASE["features"].setdefault("placeLaunch", False); META["placeLaunch"] = ("core", "vibeloop10", "low", [])
router = APIRouter(); NS = "placeLaunch"
STEPS = {"zones": "Delivery and ride zones drawn", "prices": "Prices, fees and taxes set for this place", "partners": "First stores, drivers or helpers checked",
         "support": "Support hours and language set", "legal": "Local licences and papers filed", "map": "Map of the place loaded", "trial": "One trial order or ride done by staff",
         "safety": "Local emergency numbers and safety contacts set"}


def _on(db: Session):
    from .realtime import feature
    if not feature(db, None, "placeLaunch"): raise HTTPException(404, "Not available")


def _place(p: str) -> str:
    p = p.strip()
    if not re.fullmatch(r"[\w .'-]{2,60}", p): raise HTTPException(422, "Place: 2 to 60 letters")
    return p


def _view(v: dict) -> dict:
    steps = [{"id": k, "label": l, **(v.get(k) or {"done": False})} for k, l in STEPS.items()]
    return {"steps": steps, "done": sum(1 for s in steps if s.get("done")), "of": len(STEPS), "ready": all(s.get("done") for s in steps)}


@router.get("/admin/place-launch")
def list_places(db: Session = Depends(get_db), _=Depends(perm("config"))):
    _on(db)
    rows = db.query(M.KV).filter(M.KV.ns == NS).all()
    return {"steps": STEPS, "places": sorted(({"place": r.key, **_view(r.value or {})} for r in rows), key=lambda x: x["place"].lower())}


class TickIn(BaseModel):
    step: str = Field(max_length=20); done: bool; note: str = Field("", max_length=200)


@router.put("/admin/place-launch/{place}")
def tick(place: str, b: TickIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    _on(db); place = _place(place)
    if b.step not in STEPS: raise HTTPException(422, "Unknown step")
    row = kv_lock(db, NS, place, {}); v = dict(row.value or {})
    v[b.step] = {"done": b.done, "note": b.note.strip(), "by": staff.email or staff.id, "at": int(time.time())}
    row.value = v; audit(db, staff.id, "placeLaunch.tick", f"{place}: {b.step} -> {'done' if b.done else 'not done'}"); db.commit()
    return {"place": place, **_view(v)}


@router.delete("/admin/place-launch/{place}")
def drop(place: str, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    _on(db); place = _place(place); r = db.get(M.KV, (NS, place))
    if r is None: raise HTTPException(404, "No such place")
    db.delete(r); audit(db, staff.id, "placeLaunch.drop", place); db.commit(); return {"ok": True}
