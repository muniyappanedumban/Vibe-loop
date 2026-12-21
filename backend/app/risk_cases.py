"""Fraud case desk (owner 20 Dec audit: fraud scoring existed, no desk to work the flags; features.riskCases, OFF).
Extends routes_risk: the same flags, the same RISK permission and the same resolve route. This only adds who is working a flag
and the staff's running notes, so two people never work one case and the next person sees what was tried.
Kept in KV "riskcase" under the flag id (a staff record, no person's own data). Deciding a flag stays POST /admin/risk/flags/{fid}/resolve."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .routes_risk import RiskFlag
from .security import audit

KEY, NS, MAX_NOTES = "riskCases", "riskcase", 50
router = APIRouter(tags=["risk"])
RISK = perm("finance")      # the same right as routes_risk


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "riskCases") is True


def _need(db: Session):
    if not on(db): raise HTTPException(404, "Not found")


def _case(db: Session, fid: str) -> dict:
    r = db.get(M.KV, (NS, fid)); return dict(r.value) if r and isinstance(r.value, dict) else {"by": None, "at": 0, "notes": []}


def _flag(db: Session, fid: str) -> RiskFlag:
    f = db.get(RiskFlag, fid)
    if not f: raise HTTPException(404, "Flag not found")
    return f


@router.get("/admin/risk/cases")
def cases(mine: bool = False, a: M.User = Depends(RISK), db: Session = Depends(get_db)):
    """Open flags with who is working each one; mine=true: only mine."""
    _need(db)
    flags = db.scalars(select(RiskFlag).where(RiskFlag.status == "open").order_by(RiskFlag.at.desc()).limit(500)).all()
    got = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_([f.id for f in flags] or [""])))}
    out = []
    for f in flags:
        c = got.get(f.id) or {}
        if mine and c.get("by") != a.handle: continue
        out.append({"id": f.id, "kind": f.kind, "severity": f.severity, "at": f.at, "by": c.get("by"), "notes": len(c.get("notes") or [])})
    return out


@router.get("/admin/risk/flags/{fid}/case")
def case(fid: str, a: M.User = Depends(RISK), db: Session = Depends(get_db)):
    _need(db); _flag(db, fid); return _case(db, fid)


@router.post("/admin/risk/flags/{fid}/take")
def take(fid: str, a: M.User = Depends(RISK), db: Session = Depends(get_db)):
    _need(db)
    if _flag(db, fid).status != "open": raise HTTPException(409, "This flag is already decided")
    c = _case(db, fid)
    if c.get("by") and c["by"] != a.handle and a.role != "owner": raise HTTPException(409, f"{c['by']} is working this flag")
    c.update(by=a.handle, at=M.now_ms()); db.merge(M.KV(ns=NS, key=fid, value=c)); audit(db, a.handle, "risk.take", fid); db.commit(); return c


@router.post("/admin/risk/flags/{fid}/release")
def release(fid: str, a: M.User = Depends(RISK), db: Session = Depends(get_db)):
    _need(db); _flag(db, fid); c = _case(db, fid)
    if c.get("by") not in (None, a.handle) and a.role != "owner": raise HTTPException(403, "Only the person working it can let it go")
    c.update(by=None, at=M.now_ms()); db.merge(M.KV(ns=NS, key=fid, value=c)); audit(db, a.handle, "risk.release", fid); db.commit(); return c


class NoteIn(BaseModel): text: str = Field(min_length=2, max_length=500)


@router.post("/admin/risk/flags/{fid}/notes")
def note(fid: str, b: NoteIn, a: M.User = Depends(RISK), db: Session = Depends(get_db)):
    _need(db); _flag(db, fid); c = _case(db, fid)
    if len(c["notes"]) >= MAX_NOTES: raise HTTPException(409, "This case has the most notes it can hold")
    c["notes"] = [*c["notes"], {"by": a.handle, "at": M.now_ms(), "text": b.text.strip()}]
    db.merge(M.KV(ns=NS, key=fid, value=c)); db.commit(); return c
