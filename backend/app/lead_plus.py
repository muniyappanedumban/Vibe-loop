"""Leads, enterprise add-ons (owner 21 Dec, ENTERPRISE LEAD MANAGEMENT; features.leadPlus OFF, under leadForms; per person and per state).
Only the gaps: forms, inbox, statuses, assignment, notes, masking (maskedContact), CSV/XLSX/PDF export, auto groups (1,000 cap), invites,
tags and tasks and RAJI replies already exist and are not rebuilt. Pricing per lead type, payments, GST and refunds are vibeloop5's.

  team             the form's owner lists up to 20 people who share its new leads in turn (round robin): each new lead gets the next one as
                   assignee, as the owner could set by hand
  welcome          a short Hush message from the owner to a new lead, ONLY when the person ticked marketing consent on the form and is a
                   LoopVib member; through open_dm + send_into (blocks, limits and every chat check). Never SMS, never another app
  quality          0-100 from what the answer really has: a contact given, every question answered, a signed-in person, consent; no guess
  search           find a lead by the last 4-10 digits of a phone number; contacts stay masked as in the inbox
  export limit     the admin's most exports per person per India day (exportsPerDay); every export is logged (who, form, rows, when)

  GET|PUT /lead-forms/{fid}/plus {team, welcome}    GET /lead-forms/{fid}/quality    GET /lead-forms/{fid}/search?phone=
  GET     /lead-forms/downloads                      my export log
  GET|PUT /admin/leads/plus {exportsPerDay, reason}  GET /admin/leads/downloads       marketing.read / config.write, audited"""
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from .realtime import feature
from .security import audit, current_user

router = APIRouter(tags=["lead-plus"])
BASE["features"].setdefault("leadPlus", False); META["leadPlus"] = ("ads", "vibeloop4", "normal", [])
NS, LOG = "leadPlus", "leadDl"
DAY = 86_400_000


def on(db: Session, u: M.User | None) -> bool: return u is not None and feature(db, u, "leadPlus") is True
def _cfg(db: Session, key: str) -> dict: r = db.get(M.KV, (NS, key)); return (r.value if r else None) or {}


def _form(db: Session, fid: str, u: M.User):
    from .routes_leadforms import _on, _own
    _on(db, u)
    if not on(db, u): raise HTTPException(404, "Not available")
    return _own(db, fid, u)


def on_new(db: Session, f, resp, who: M.User | None) -> None:
    """After a new lead is saved (routes_leadforms.submit): the next team member, and the consented welcome. Never raises."""
    owner = db.get(M.User, f.owner_id)
    if not on(db, owner): return
    s = _cfg(db, "form:" + f.id)
    try:
        if team := s.get("team"):
            r = kv_lock(db, NS, "turn:" + f.id, {"n": 0}); n = int((r.value or {}).get("n", 0))
            resp.assignee, resp.status = team[n % len(team)], "assigned"; r.value = {"n": n + 1}
    except HTTPException: pass


def welcome(db: Session, f, resp, who: M.User | None) -> None:
    """After the lead is committed: the owner's short Hush message, only to a member who ticked marketing consent. Never raises."""
    owner = db.get(M.User, f.owner_id); s = _cfg(db, "form:" + f.id)
    if not (on(db, owner) and s.get("welcome") and resp.marketing_opt_in and who is not None): return
    from .routes_chat import MsgIn, open_dm, send_into
    try: send_into(db, open_dm(db, owner, who), MsgIn(text=s["welcome"]), owner)
    except HTTPException: db.rollback()      # a block, a limit or a closed chat: the lead is kept, nothing is sent


class PlusIn(BaseModel): team: list[str] = Field(default_factory=list, max_length=20); welcome: str = Field("", max_length=300)


@router.get("/lead-forms/{fid}/plus")
def get_plus(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    f = _form(db, fid, u); return {"team": [], "welcome": "", **_cfg(db, "form:" + f.id)}


@router.put("/lead-forms/{fid}/plus")
def put_plus(fid: str, b: PlusIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    f = _form(db, fid, u)
    names = {h.lstrip("@").lower(): i for h, i in db.execute(select(M.User.handle, M.User.id).where(M.User.handle.in_([x.lstrip("@") for x in b.team]))).all()} if b.team else {}
    team = list(dict.fromkeys(names.get(x.lstrip("@").lower(), x) for x in b.team))      # a team member by @name or by id
    if team and len(db.scalars(select(M.User.id).where(M.User.id.in_(team))).all()) != len(team): raise HTTPException(400, "Somebody in the team is not a LoopVib member")
    w = b.welcome.strip()
    if w:
        from .routes_meetings import check_words; check_words(w)
    kv_put(db, NS, "form:" + f.id, {"team": team, "welcome": w}); audit(db, u.handle, "leads.plus", f"{f.id} team={len(team)} welcome={bool(w)}"); db.commit()
    return get_plus(fid, u, db)


def _answers(r) -> dict:
    from .crypto_store import decrypt
    return json.loads(decrypt(r.answers) or "{}")


def score(f, r, a: dict) -> int:
    qs = [q for q in f.spec.get("questions", [])]
    got = sum(1 for q in qs if a.get(q["id"]))
    return (30 if a.get("phone") or a.get("email") else 0) + (30 if not qs else round(30 * got / len(qs))) + (25 if r.user_id else 0) + (15 if r.marketing_opt_in else 0)


@router.get("/lead-forms/{fid}/quality")
def quality(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_leadforms import LeadResponse
    f = _form(db, fid, u)
    rows = db.scalars(select(LeadResponse).where(LeadResponse.form_id == f.id, LeadResponse.purge_at > M.now_ms()).order_by(LeadResponse.at.desc()).limit(500)).all()
    items = [{"id": r.id, "score": (s := score(f, r, _answers(r))), "band": "hot" if s >= 70 else "warm" if s >= 40 else "cold"} for r in rows]   # leads group: hot / warm / cold
    return {"items": items, "average": round(sum(x["score"] for x in items) / len(items)) if items else None}


@router.get("/lead-forms/{fid}/search")
def search(fid: str, phone: str = Query(min_length=4, max_length=10, pattern=r"^\d+$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_leadforms import LeadResponse, masked, revealed
    f = _form(db, fid, u)
    rows = [r for r in db.scalars(select(LeadResponse).where(LeadResponse.form_id == f.id, LeadResponse.purge_at > M.now_ms()).limit(2000))]
    hit = [(r, a) for r in rows if (a := _answers(r)).get("phone", "").endswith(phone)][:50]
    seen = revealed(db, u, [r.id for r, _ in hit])
    audit(db, u.handle, "leads.search", f"{f.id} hits={len(hit)}"); db.commit()
    return {"items": [{"id": r.id, "status": r.status, "assignee": r.assignee, "answers": masked(a, seen, r.id), "at": r.at} for r, a in hit]}


def count_export(db: Session, u: M.User, fid: str, rows: int, fmt: str) -> None:
    """Called by every lead export before the file is made: the admin's daily limit (when leadPlus is on), then one log line."""
    if not on(db, u): return
    from .activity import today
    most = int(_cfg(db, "cfg").get("exportsPerDay") or 0); d = today()
    r = kv_lock(db, LOG, u.id, {"items": []}); items = [x for x in (r.value or {}).get("items", []) if x.get("at", 0) > M.now_ms() - 90 * DAY]
    if most and sum(1 for x in items if x.get("day") == d) >= most: raise HTTPException(429, f"Up to {most} lead downloads a day")
    r.value = {"items": [{"form": fid, "rows": rows, "fmt": fmt, "day": d, "at": M.now_ms()}, *items][:500]}


@router.get("/lead-forms/downloads")
def my_downloads(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    r = db.get(M.KV, (LOG, u.id)); return {"items": ((r.value if r else None) or {}).get("items", [])}


class AdminIn(BaseModel): exportsPerDay: int = Field(0, ge=0, le=1000); reason: str = Field(min_length=3, max_length=300)


@router.get("/admin/leads/plus")
def admin_get(a: M.User = Depends(perm("marketing.read")), db: Session = Depends(get_db)): return {"exportsPerDay": 0, **_cfg(db, "cfg")}


@router.put("/admin/leads/plus")
def admin_put(b: AdminIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    kv_put(db, NS, "cfg", {"exportsPerDay": b.exportsPerDay}); audit(db, a.handle, "leads.plus.cfg", f"exportsPerDay={b.exportsPerDay} {b.reason[:150]}"); db.commit()
    return admin_get(a, db)


@router.get("/admin/leads/downloads")
def admin_downloads(a: M.User = Depends(perm("marketing.read")), db: Session = Depends(get_db)):
    """Who downloaded leads, of which form, how many rows: counts and ids only, never the leads themselves."""
    rows = db.scalars(select(M.KV).where(M.KV.ns == LOG).limit(500)).all()
    return {"items": sorted(({"user": r.key, **x} for r in rows for x in (r.value or {}).get("items", [])[:50]), key=lambda x: -x["at"])[:500]}
