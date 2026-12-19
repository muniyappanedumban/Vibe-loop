"""Profile notes (owner OK 19 Dec, gap part 13): a short line over your picture for 24 hours.
features.profileNotes (OFF). Admin: the switch, and features can be narrowed per person through the config layers.
Each person: settings.profileNotes.show = False hides other people's notes for them; audience "close" shows it only to the Inner Circle.
  PUT /me/profile-note {text, audience: everyone|close}  ·  DELETE /me/profile-note  ·  GET /users/{uid}/profile-note"""
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import features_of
from .db import get_db
from .security import current_user
from .v2common import blocked_between

router = APIRouter()
NS, DAY = "pnote", 24 * 3600

class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=60)
    audience: str = Field("everyone", pattern="^(everyone|close)$")

def _on(db, u):
    if features_of(db, u).get("profileNotes") is not True: raise HTTPException(404, "Not available")

def _live(v): return v if isinstance(v, dict) and v.get("at", 0) + DAY > time.time() else None

@router.put("/me/profile-note")
def put_note(b: NoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); v = {"text": b.text.strip(), "audience": b.audience, "at": int(time.time())}
    r = db.get(M.KV, (NS, u.id))
    if r: r.value = v
    else: db.add(M.KV(ns=NS, key=u.id, value=v))
    db.commit(); return {**v, "until": v["at"] + DAY}

@router.delete("/me/profile-note")
def del_note(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = db.get(M.KV, (NS, u.id))
    if r: db.delete(r); db.commit()
    return {"ok": True}

@router.get("/users/{uid}/profile-note")
def get_note(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = db.get(M.KV, (NS, uid)); v = _live(r.value if r else None)
    if not v: return {"note": None}
    if uid != u.id:
        if blocked_between(db, u.id, uid) or ((u.settings or {}).get("profileNotes") or {}).get("show") is False: return {"note": None}
        if v.get("audience") == "close":
            f = db.get(M.Friend, (uid, u.id))
            if not (f and f.close): return {"note": None}
    return {"note": {"text": v["text"], "audience": v["audience"], "until": v["at"] + DAY}}

class PrefIn(BaseModel):
    show: bool

@router.get("/me/profile-note/pref")
def get_pref(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return {"show": ((u.settings or {}).get("profileNotes") or {}).get("show") is not False}

@router.put("/me/profile-note/pref")
def put_pref(b: PrefIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .private_account import fresh_settings; fresh_settings(db, u)      # settings lock: read the row fresh, under the lock, like every /me settings write
    s = dict(u.settings or {}); s["profileNotes"] = {**(s.get("profileNotes") or {}), "show": b.show}; u.settings = s; db.commit(); return {"show": b.show}
