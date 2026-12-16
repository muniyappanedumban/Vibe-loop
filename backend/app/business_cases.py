"""A complaint about a business without an order (features.bizCases, OFF; owner's Growth Suite 11, 16 Dec 2026). An order has its own way already (shop_problems).
It is one Speak Up ticket (category "complaint", target "biz_case" = the business): staff, the timers, download and erasure treat it as every other ticket; there is no second list.

  GET  /companies/{id}/cases                 the person's own complaints about this business
  POST /companies/{id}/cases                 {text, showName}: one open at a time; a second one answers 409
  POST /companies/{id}/cases/{cid}/say       {text}: the person writes more
  POST /companies/{id}/cases/{cid}/solved    only the person says that it is solved, never the business
  GET  /org/cases?state=open|solved          the business's side                              owner/admin
  POST /org/cases/{cid}/answer               {text}                                           owner/admin

Private on both sides, apart from the public reviews: it changes no star and asks for none. The business reads the name only when the person chose so. What the person and staff write to each other never reaches the business.
Not solved? The person asks LoopVib with the ticket's own step (/support/tickets/{cid}/escalate), and opens it again with /reopen."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A, support_desk as D
from .business_more import _mine, _shown, need
from .business_page import _info, _team
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .loopvib_business import MASTER, PARTS
from .ratelimit import write_limit
from .routes_speakup import new_code, register_target
from .security import audit, current_user

KEY, KIND = "bizCases", "biz_case"
BASE["features"].setdefault(KEY, False); META[KEY] = ("business", "vibeloop8", "normal", [MASTER, "businessPage"])
PARTS["cases"] = ("Complaints", "What customers ask you to put right, and your answers", KEY, "BusinessCases")
# visible says no: these tickets begin only here, so nothing written to staff alone can turn up at the business
register_target(KIND, others_only=True, keep=True, insiders=_team, info=_info, visible=lambda db, u, oid: False)
router = APIRouter(tags=["business"]); T = M.Ticket

def _of(oid: str) -> tuple: return (T.target_type == KIND, T.target_id == oid)
def _open(t: M.Ticket) -> bool: return t.status in D.OPEN_STATES
def _talk(t: M.Ticket, business: bool) -> list[dict]:
    """The business sees only what was written to it and by it."""
    return [{"at": h["at"], "from": h.get("from") or "loopvib", "text": h["msg"]} for h in t.history or [] if h.get("msg") and not h.get("internal") and (h.get("case") or not business)]

def _view(t: M.Ticket, m: dict, name: str | None = None, business: bool = False) -> dict:
    out = {"id": t.id, "code": t.code, "text": t.details, "at": t.at, "updatedAt": t.updated_at, "open": _open(t), "asked": t.status == "escalated" or bool(m.get("escalatedAt")), "talk": _talk(t, business)}
    return {**out, "name": name} if business else {**out, "showName": bool(m.get("showName")), "canAsk": _open(t) and not m.get("escalatedAt") and t.status != "escalated" and M.now_ms() - t.at >= D.ESCALATE_AFTER}

@router.get("/companies/{oid}/cases")
def mine(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, KEY); adv = _shown(db, oid, u); rows = db.scalars(select(T).where(*_of(adv.id), T.reporter_id == u.id).order_by(T.at.desc()).limit(20)).all(); ms = D.metas(db, [t.id for t in rows])
    return {"business": adv.business_name, "items": [_view(t, ms.get(t.id, {})) for t in rows]}

class CaseIn(BaseModel): text: str = Field(min_length=10, max_length=2000); showName: bool = False
@router.post("/companies/{oid}/cases")
def begin(oid: str, b: CaseIn, u: M.User = Depends(write_limit("report")), db: Session = Depends(get_db)):
    from .review_account import report_ok
    need(db, u, KEY); adv = _shown(db, oid, u); text = b.text.strip()
    if u.id in _team(db, adv.id): raise HTTPException(400, "This is your own business")
    if len(text) < 10: raise HTTPException(422, "Write a few words about what happened")
    report_ok(db, u, "report", f"{KIND}:{adv.id}"); db.get(M.User, u.id, with_for_update=True, populate_existing=True)      # tapped twice: the second one waits here
    if db.scalar(select(T.id).where(*_of(adv.id), T.reporter_id == u.id, T.status.in_(D.OPEN_STATES)).limit(1)): raise HTTPException(409, "You have an open complaint about this business. Write there")
    now = M.now_ms(); t = T(code=new_code(db), reporter_id=u.id, category="complaint", target_type=KIND, target_id=adv.id, details=text, evidence=[], priority="normal", status="open", at=now, updated_at=now,
                            history=[{"at": now, "status": "open", "public": "We sent it to the business. Our team can see it too."}])
    db.add(t); db.flush(); m = {"module": "glow", "subject": f"About {adv.business_name}"[:120], "department": D.route(db, "complaint", "glow", text), "showName": b.showName}; D._save_meta(db, t.id, m)
    db.add(M.Notice(user_id=adv.owner_id, kind="system", title="A customer asks you to put something right", body=text[:200], route="BusinessCases", params={"id": t.id}))
    audit(db, u.handle, "bizcase.create", f"{t.code} {adv.id}"); db.commit(); return _view(t, m)

def _own(db: Session, u: M.User, oid: str, cid: str) -> M.Ticket:
    need(db, u, KEY); t = db.get(T, cid, with_for_update=True, populate_existing=True)      # not _shown: the business may have taken its page down since
    if not t or t.reporter_id != u.id or t.target_type != KIND or t.target_id != oid: raise HTTPException(404, "Complaint not found")
    if not _open(t): raise HTTPException(409, "This one is finished")
    return t

class SayIn(BaseModel): text: str = Field(min_length=1, max_length=2000)
def _words(b: SayIn) -> str:
    if not (x := b.text.strip()): raise HTTPException(422, "Write a few words")
    return x
@router.post("/companies/{oid}/cases/{cid}/say")
def say(oid: str, cid: str, b: SayIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    t = _own(db, u, oid, cid); D._log(t, {"from": "user", "case": True, "msg": _words(b)}); adv = db.get(A.Advertiser, oid)
    if adv: db.add(M.Notice(user_id=adv.owner_id, kind="system", title="A customer wrote again about a complaint", body=b.text.strip()[:200], route="BusinessCases", params={"id": t.id}))
    out = _view(t, D.meta(db, t.id)); db.commit(); return out

@router.post("/companies/{oid}/cases/{cid}/solved")
def solved(oid: str, cid: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    t = _own(db, u, oid, cid); t.status = "actioned"; D._log(t, {"from": "user", "status": "actioned", "public": "You said it is solved."})
    audit(db, u.handle, "bizcase.solved", t.code); out = _view(t, D.meta(db, t.id)); db.commit(); return out


# ---------------------------------------------------------------- the business
def _names(db: Session, rows: list, ms: dict) -> dict[str, str]:
    ids = {t.reporter_id for t in rows if ms.get(t.id, {}).get("showName")}; us = db.scalars(select(M.User).where(M.User.id.in_(ids), M.User.suspended.is_(False))).all() if ids else []
    return {x.id: x.name for x in us if not (x.settings or {}).get("deletedAt")}
def _for_business(db: Session, rows: list) -> list[dict]:
    ms = D.metas(db, [t.id for t in rows]); names = _names(db, rows, ms)
    return [_view(t, ms.get(t.id, {}), names.get(t.reporter_id) if ms.get(t.id, {}).get("showName") else None, True) for t in rows]

@router.get("/org/cases")
def of_business(state: Literal["open", "solved"] = "open", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, KEY); adv = _mine(db, u); w = T.status.in_(D.OPEN_STATES); rows = list(db.scalars(select(T).where(*_of(adv.id), w if state == "open" else ~w).order_by(T.updated_at.desc()).limit(100)))
    return {"items": _for_business(db, rows)}

@router.post("/org/cases/{cid}/answer")
def answer(cid: str, b: SayIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .system_voice import impersonates
    need(db, u, KEY); adv = _mine(db, u); t = db.get(T, cid, with_for_update=True, populate_existing=True); text = _words(b)
    if not t or t.target_type != KIND or t.target_id != adv.id: raise HTTPException(404, "Complaint not found")
    if not _open(t): raise HTTPException(409, "This one is finished")
    if x := impersonates(text, adv.business_name, ""): raise HTTPException(400, f"Your answer can't speak as {x}")
    D._log(t, {"from": "business", "case": True, "msg": text})      # no "by": it never counts as an answer of our team, so their timers keep running
    db.add(M.Notice(user_id=t.reporter_id, kind="system", title=f"{adv.business_name} answered your complaint"[:120], body=text[:200], route="BusinessComplain", params={"id": adv.id}))
    audit(db, u.handle, "bizcase.answer", f"{t.code} {adv.id}"); db.commit(); return _for_business(db, [t])[0]
