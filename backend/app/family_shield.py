"""Family Scam Shield (owner's yes 16 Dec; extends rji_shield.py and the RAJI Shield screen). features.familyShield, OFF (needs rji + rjiShield).

Messages are checked ON THE PHONE (mobile/src/lib/scamCheck.ts). No message text is ever sent here: no route of this file takes a free text.
A person may choose ONE trusted person, a friend, who must accept first. Only a press of "Tell" by the person sends anything, and what goes is
"X may need you" and one word from the fixed list KINDS. The trusted person can't read or ask for the message. Either side can end it at any time.
Stored in KV "famshield": key {person} = their choices; key {person}:{trusted} = {state: asked|yes, at}. The second goes when either leaves (erase_extra.BY_PERSON).
  GET/PUT /family-shield                     my choices, my trusted person, who asked me; the help line and the admin's extra words for the phone's check
  PUT /family-shield/trusted {handle}        ask a friend      DELETE /family-shield/trusted
  POST /family-shield/asks/{uid} {yes}       the trusted person's yes, or no (also later)
  POST /family-shield/tell {kind}            the press of the button
  GET/PUT /admin/family-shield               warning words by language, the help line number"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("familyShield", False); META["familyShield"] = ("chat", "vibeloop8", "normal", ["rji", "rjiShield"])
router = APIRouter(tags=["rji-shield"])
NS = "famshield"; DAY = 86_400_000; TELLS_A_DAY = 5
KINDS = {"police": "Pretending to be police", "otp": "Asking for a code", "kyc": "Fake account or KYC check", "payment": "Asking for money", "link": "A suspicious link", "other": "A suspicious message"}
DEFAULTS = {"warn": True, "tell": False, "otp": True, "links": True}
ADMIN = {"helpLine": "1930", "words": {}}


def _need(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not all(feature(db, u, k) is True for k in ("rji", "rjiShield", "familyShield")): raise HTTPException(404, "Not available")

def admin_cfg(db: Session) -> dict:
    r = db.get(M.KV, (NS, "admin")); v = (r.value if r else None) or {}; return {**ADMIN, **{k: v[k] for k in ADMIN if k in v}}

def _choices(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); v = (r.value if r else None) or {}; return {**DEFAULTS, **{k: v[k] for k in DEFAULTS if k in v}}

def _link(db: Session, uid: str) -> M.KV | None:
    return db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{uid}:", autoescape=True)).limit(1)).first()

def _who(p: M.User) -> dict: return {"id": p.id, "name": p.name or p.handle, "handle": p.handle}

def _near(db: Session, a: M.User, b: M.User | None) -> bool:
    """Still friends, neither blocked, suspended nor leaving."""
    from .leaving import gone_for
    from .v2common import are_friends
    return bool(b and not b.suspended and not gone_for(a, b) and are_friends(db, a.id, b.id))


@router.get("/family-shield")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); cfg = admin_cfg(db); l = _link(db, u.id); t = db.get(M.User, l.key.split(":")[1]) if l else None; asks = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.endswith(f":{u.id}", autoescape=True)).limit(20)):
        p = db.get(M.User, r.key.split(":")[0])
        if _near(db, u, p): asks.append({**_who(p), "state": (r.value or {}).get("state")})
    return {**_choices(db, u.id), "trusted": {**_who(t), "state": (l.value or {}).get("state")} if l and _near(db, u, t) else None, "asks": asks, "helpLine": cfg["helpLine"],
            "words": sorted({w for ws in cfg["words"].values() for w in ws}), "kinds": list(KINDS)}

class MineIn(BaseModel): warn: bool | None = None; tell: bool | None = None; otp: bool | None = None; links: bool | None = None

@router.put("/family-shield")
def put_mine(b: MineIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); r = kv_lock(db, NS, u.id); r.value = {**DEFAULTS, **(r.value or {}), **b.model_dump(exclude_none=True)}; db.commit(); return mine(u, db)

class WhoIn(BaseModel): handle: str = Field(min_length=2, max_length=40)

@router.put("/family-shield/trusted")
def ask(b: WhoIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """One answer for "no such person" and "not your friend": nothing is learnt by guessing names."""
    _need(db, u); t = db.scalar(select(M.User).where(M.User.handle == ("@" + b.handle.strip().lstrip("@")).lower()))
    if not t or t.id == u.id or not _near(db, u, t): raise HTTPException(404, "Choose one of your friends")
    kv_lock(db, NS, u.id); old = _link(db, u.id)      # the person's row is the lock: two taps can't leave two trusted people
    if old and old.key == f"{u.id}:{t.id}": db.commit(); return mine(u, db)
    if old: db.delete(old)
    db.add(M.KV(ns=NS, key=f"{u.id}:{t.id}", value={"state": "asked", "at": M.now_ms()}))
    db.add(M.Notice(user_id=t.id, kind="rji", title=f"{u.name or u.handle} asks you to be their trusted person", body="If a message looks like a scam they can tell you with one tap. You never see their messages.", route="RjiShield", params={}, module="chat"))
    audit(db, u.handle, "familyshield.ask", t.id); db.commit(); return mine(u, db)

@router.delete("/family-shield/trusted")
def drop(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always allowed, also with the switch off."""
    l = _link(db, u.id)
    if l: db.delete(l); db.commit()
    return {"trusted": None}

class YesIn(BaseModel): yes: bool

@router.post("/family-shield/asks/{uid}")
def answer(uid: str, b: YesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key == f"{uid[:40]}:{u.id}").with_for_update()).first()
    if not b.yes:      # a no is always possible, also with the switch off
        if r: db.delete(r); db.commit()
        return {"state": None}
    _need(db, u)
    if not r or not _near(db, u, db.get(M.User, uid[:40])): raise HTTPException(404, "Nothing to answer")
    r.value = {"state": "yes", "at": M.now_ms()}; db.commit(); return {"state": "yes"}

class TellIn(BaseModel): kind: Literal["police", "otp", "kyc", "payment", "link", "other"] = "other"

@router.post("/family-shield/tell")
def tell(b: TellIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    _need(db, u); row = kv_lock(db, NS, u.id); v = {**DEFAULTS, **(row.value or {})}; now = M.now_ms()
    if not v["tell"]: raise HTTPException(409, "Switch on \"Let me tell family\" first")
    l = _link(db, u.id); t = db.get(M.User, l.key.split(":")[1]) if l else None
    if not l or (l.value or {}).get("state") != "yes" or not _near(db, u, t): raise HTTPException(409, "Your trusted person hasn't said yes yet")
    told = [x for x in (v.get("told") or []) if x > now - DAY]
    if len(told) >= TELLS_A_DAY: raise HTTPException(429, f"At most {TELLS_A_DAY} times a day. Call them instead.")
    row.value = {**v, "told": [*told, now]}
    db.add(M.Notice(user_id=t.id, kind="safety", title=f"{u.name or u.handle} may need you", body=f"{KINDS[b.kind]}. You can't read the message. Call them.", route="FamilyAlert", params={"id": u.id, "kind": b.kind, "at": str(now)}, module="chat"))
    db.commit(); from .push import queue
    queue(t.id, "addon", f"{(u.name or u.handle)[:60]} may need you", "They got a message that looks like a scam. Call them.", {"route": "FamilyAlert", "params": {"id": u.id}, "must": True}, force=True)      # they said yes to this
    return {"told": t.name or t.handle}


# ---------- admin ----------
class AdminIn(BaseModel):
    helpLine: str | None = Field(default=None, pattern=r"^\d{3,12}$"); words: dict[str, list[str]] | None = None

@router.get("/admin/family-shield")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config"))):
    return {**admin_cfg(db), "note": "These words go to the phone, which does the check itself. No message comes to the server."}

@router.put("/admin/family-shield")
def admin_put(b: AdminIn, db: Session = Depends(get_db), staff=Depends(perm("config"))):
    r = kv_lock(db, NS, "admin"); v = {**ADMIN, **(r.value or {})}
    if b.helpLine is not None: v["helpLine"] = b.helpLine
    if b.words is not None:
        if len(b.words) > 30: raise HTTPException(422, "At most 30 languages")
        v["words"] = {k[:10]: list(dict.fromkeys(" ".join(w.split())[:40] for w in ws if len(w.strip()) >= 3))[:50] for k, ws in b.words.items()}
    r.value = v; audit(db, staff.handle, "familyshield.config", ",".join(k for k in ("helpLine", "words") if getattr(b, k) is not None)); db.commit(); return admin_get(db)
