"""Teacher check (features.teacherCheck, OFF; owner, 16 Dec 2026): a tutor asks, a person on the team looks at the papers on the check desk and
says yes or no, and people see "Checked by us" beside the tutor where they teach.

The asking, the papers (encrypted, staff with a reason only, erased with the account) and the desk are Trust & Seals (trust.py), kind "teacher".
Here: who may ask, and where the words show. It costs nothing and is never a seal beside a name elsewhere."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .security import current_user
from .feature_registry import META
from .trust_models import TrustCheck, TrustDoc, TrustSeal

KEY, KIND, PAPER = "teacherCheck", "teacher", "teaching_paper"
BASE["features"].setdefault(KEY, False); META.setdefault(KEY, ("core", "vibeloop8", "normal", ["trust", "trustVault", "realmark"]))
TEACH = ("learnLive", "skillSwap")      # sessions somebody teaches; of the services only tutoring
router = APIRouter()

def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "trust") and feature(db, u, "teacherCheck")

def may_ask(db: Session, u: M.User, docs: list[TrustDoc]) -> None:
    if not on(db, u): raise HTTPException(404, "The teacher check is turned off")
    if not any(d.kind == PAPER for d in docs): raise HTTPException(400, "Add a paper that shows you teach: a degree, a certificate or a school card")

def _on_for(db: Session, u: M.User) -> bool:
    """The switch as this tutor has it (their person and place rules). Not counted as their use: others are looking."""
    from . import config_resolver as R
    k = ("teacher_on", u.id)
    if k not in db.info: f = R.resolve(db, u)["features"]; db.info[k] = f.get("trust") is True and f.get(KEY) is True
    return db.info[k]

def checked(db: Session, ids, side: str) -> set[str]:
    """Who of these people is checked and shows it on this side. One query, and the switch of each checked tutor."""
    from .trust import cfg
    ids = {i for i in ids if i}
    if not ids: return set()
    c = cfg(db); t = c["seals"].get(KIND) or {}
    if not (t.get("enabled") and t.get(side)): return set()
    rows = db.execute(select(TrustSeal, M.User).join(M.User, M.User.id == TrustSeal.user_id).where(TrustSeal.user_id.in_(ids), TrustSeal.type == KIND, TrustSeal.status == "active")).all()
    now = M.now_ms()
    return {s.user_id for s, u in rows if (s.until is None or s.until > now) and s.scope in (side, "both") and (s.show_glow if side == "glow" else s.show_hush) and _on_for(db, u)}

def mark(db: Session, me: M.User, people: list[dict], side: str) -> None:
    """Puts "teacherChecked" on the checked ones of these people. Nothing is added for the others, and nobody is ever called unchecked."""
    if not people or not on(db, me): return
    ok = checked(db, [p["id"] for p in people], side)
    for p in people:
        if p["id"] in ok: p["teacherChecked"] = True

@router.get("/me/teacher-check")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Where my own check stands: none, in_review, checked or refused (with the reason), for the door on the tutor's pages."""
    if not on(db, u): raise HTTPException(404, "The teacher check is turned off")
    k = db.scalar(select(TrustCheck).where(TrustCheck.user_id == u.id, TrustCheck.kind == KIND).order_by(TrustCheck.at.desc()).limit(1)); s = db.get(TrustSeal, (u.id, KIND))
    if k and k.status == "in_review": return {"state": "in_review", "reason": None}
    if s and s.status == "active" and (s.until is None or s.until > M.now_ms()): return {"state": "checked", "reason": None}
    if s and s.status == "revoked": return {"state": "refused", "reason": s.revoked_reason or None}
    return {"state": "refused", "reason": k.reason or None} if k and k.status in ("refused", "unable") else {"state": "none", "reason": None}
