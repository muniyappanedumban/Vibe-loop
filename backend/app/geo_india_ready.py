"""R114 port of b0e7b1e04 (location_gate.py on the tip already asks geo_india_ready.ready()).
Is the list of India's places good enough to ask people for one? Only if two of the staff declared, with a source and a licence, how many districts and PIN codes each of the 36 states has,
and exactly these came in by an import after it. Asked anew each time: a demo row, one too many or one too few, and the answer is no. Every doubt is no."""
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import audit

router = APIRouter()
CFG = perm("config")
KEY = ("geo", "declared")
# Other places that count people by place and don't use small_groups yet. ready() stays False while one stands here.
# R114 port (vibeloop2): on the old branch these moved to small_groups (7739831b9); that port hasn't landed on Krishna35250 yet, so they stand here
# and ready() stays False (honest: the gate can't open while they count small groups of people by place).
ELSEWHERE: tuple = ("campaign_reports", "ad_zones.estimate")      # pulse uses small_groups since the R114 port; the two ads places wait for vibeloop8's ads port

def declared(db: Session) -> dict | None:
    r = db.get(M.KV, KEY, populate_existing=True); v = r.value if r and isinstance(r.value, dict) else {}
    return v if v.get("approvedAt") and v.get("by") and v.get("and") and v["by"] != v["and"] and isinstance(v.get("states"), dict) else None

def ready_why(db: Session) -> list[dict]:
    """What is missing, for the admin. [] = ready."""
    from .geo_india import STATES, GeoDistrict, GeoPin
    out = [{"kind": "counts_elsewhere", "what": x} for x in ELSEWHERE]
    d = declared(db)
    if not d: return out + [{"kind": "not_declared"}]
    demo = sum(db.scalar(select(func.count()).select_from(m).where(m.demo == True)) or 0 for m in (GeoDistrict, GeoPin))  # noqa: E712
    if demo: out.append({"kind": "demo", "have": demo})
    count = lambda m: dict(db.execute(select(m.state_code, func.count()).where(m.demo == False, m.at >= d["approvedAt"]).group_by(m.state_code)).all())  # noqa: E712  only what came after the declaration
    every = lambda m: dict(db.execute(select(m.state_code, func.count()).group_by(m.state_code)).all())
    for what, m in (("districts", GeoDistrict), ("pincodes", GeoPin)):
        have, all_ = count(m), every(m)
        for code, *_ in STATES:
            want = (d["states"].get(code) or {}).get(what)
            if not isinstance(want, int) or want < 1 or have.get(code, 0) != want or all_.get(code, 0) != want: out.append({"kind": what, "state": code, "have": have.get(code, 0), "declared": want, "others": all_.get(code, 0) - have.get(code, 0)})
    if set(d["states"]) != {s[0] for s in STATES}: out.append({"kind": "states"})
    return out

def ready(db: Session) -> bool:
    try: return not ready_why(db)
    except Exception:
        logging.getLogger("vibeloop.places").exception("the list of places could not be checked"); db.rollback(); return False

class Counts(BaseModel): districts: int = Field(ge=1, le=200); pincodes: int = Field(ge=1, le=20_000)
class DeclareIn(BaseModel):
    states: dict[str, Counts]; source: str = Field(min_length=5, max_length=200); licence: str = Field(min_length=5, max_length=200); reason: str = Field(min_length=10, max_length=300)

@router.get("/admin/geo/ready")
def get_ready(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    r = db.get(M.KV, KEY); v = r.value if r and isinstance(r.value, dict) else {}
    return {"ready": ready(db), "missing": ready_why(db)[:200], "declared": {k: v.get(k) for k in ("source", "licence", "reason", "at", "approvedAt")} if v else None, "waitsForSecond": bool(v and not v.get("approvedAt"))}

@router.post("/admin/geo/declared")
def declare(b: DeclareIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    from .geo_india import STATES
    if set(b.states) != {s[0] for s in STATES}: raise HTTPException(400, "All 36 states and union territories in one list, each with its districts and PIN codes")
    db.merge(M.KV(ns=KEY[0], key=KEY[1], value={**b.model_dump(), "by": a.id, "at": M.now_ms()})); audit(db, a.handle, "geo.declare", f"{b.source} / {b.licence}"); db.commit()
    return {"waitsForSecond": True}

@router.post("/admin/geo/declared/approve")
def approve(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    r = db.get(M.KV, KEY, with_for_update=True, populate_existing=True); v = r.value if r and isinstance(r.value, dict) else {}
    if not v or v.get("approvedAt"): raise HTTPException(409, "Nothing waits for a second person")
    b = db.get(M.User, v.get("by"))
    if not b or b.suspended or b.id == a.id or (b.email or "").lower() == (a.email or "").lower(): raise HTTPException(403, "A different member of the staff must confirm it")
    r.value = {**v, "and": a.id, "approvedAt": M.now_ms()}; audit(db, a.handle, "geo.declare_approve", f"{v.get('source')} by {b.handle}"); db.commit(); return {"ok": True}
