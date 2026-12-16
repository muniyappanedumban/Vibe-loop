"""Backups in a second place (ENT-10): the admin's side. The copying itself is scripts/ops/second-copy.sh, run by the backup job on the server.
  GET /admin/vitals/second-copy   ops.read: on, days, the place, the last copy and the last test of bringing one back
  PUT /admin/vitals/second-copy   the owner only {on, days, reason}: it may cost money at the place. OFF at the start; switching off keeps the copies that are there
The place and its key are set on the server, never here; a copy is locked with that key. Copies go after at most 45 days: after_restore knows who was erased for 60."""
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, shop_opening
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["vitals"])
NS, KEY, DAYS = "ops", "secondCopy", 35


def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def _seen(v: dict, unit: int) -> dict | None:
    return {"ok": v.get("ok") is True, "at": v["at"], "age": round((time.time() - v["at"]) / unit, 1), **{k: v.get(k) for k in ("name", "bytes", "users", "error", "place", "kind")}} if v.get("at") else None

def state(db: Session) -> dict:
    """problem: what is wrong, in words; None while it is off or fine."""
    s = _kv(db, KEY); on = s.get("on") is True; c, d = _seen(_kv(db, "secondState"), 3600), _seen(_kv(db, "secondDrill"), 86400); p = None
    if on:
        if not c: p = "no copy has arrived in the second place yet" if time.time() - (s.get("at") or 0) / 1000 > 26 * 3600 else None
        elif not c["ok"]: p = f"the second copy failed: {c['error'] or 'no reason given'}"
        elif c["age"] >= 26: p = "the newest second copy is older than 26 hours"
        elif d and not d["ok"]: p = f"bringing back the second copy failed: {d['error'] or 'no reason given'}"
        elif d and d["age"] > 35: p = "bringing back the second copy wasn't tried for over 35 days"
    return {"on": on, "days": s.get("days") or DAYS, "last": c, "drill": d, "problem": p, "by": s.get("by"), "at": s.get("at")}


def ready(db: Session) -> tuple[bool, str]:
    """The line "backups" of Before we go live."""
    s = state(db); c = s["last"]
    if not s["on"] or not c or s["problem"]: return False, s["problem"] or ("Waiting for the first copy" if s["on"] else "The second copy is off")
    return True, f"Last good copy {round(c["age"])} hours ago"
if "backups" in shop_opening.LINES: shop_opening.done("backups", ready)

@router.get("/admin/vitals/second-copy")
def read(a: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)): return state(db)

class In(BaseModel): on: bool; days: int = Field(default=DAYS, ge=7, le=45); reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/vitals/second-copy")
def write(b: In, a: M.User = Depends(perm("ops.write")), db: Session = Depends(get_db)):
    if a.role != "owner": raise HTTPException(403, "Only the owner can change this")
    from .kvutil import kv_lock
    r = kv_lock(db, NS, KEY, {}); old = dict(r.value or {}); now = M.now_ms()
    r.value = {"on": b.on, "days": b.days, "by": a.handle, "at": old.get("at") if b.on and old.get("on") is True else now}
    audit(db, a.handle, "ops.second_copy", f"{'on' if b.on else 'off'}, {b.days} days · {b.reason.strip()}"); db.commit(); return state(db)
