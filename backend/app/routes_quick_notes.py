"""CAT10K M094.A02 Quick note + EM-14-004 Vibe Note (vibeloop4): private notes to yourself, optionally with a reminder.
  GET  /me/notes?q=        newest first (pinned on top)
  POST /me/notes           {text, remindAt?}             remindAt = a future time (ms), up to a year ahead
  PUT  /me/notes/{id}      {text?, pinned?, remindAt?, clearReminder?}
  DELETE /me/notes/{id}
Reminders arrive as a notice when due (background loop "notes", every minute). Only the owner ever sees a note — no
admin endpoint reads them. No migration: kv ns "quick_notes" (key = user id, ≤ 500 notes).
"""
import copy, secrets
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user
from . import catalog10k as K

router = APIRouter()
NS = "quick_notes"
ITEM = K.item_id(94, 2, 1)
YEAR = 366 * 86_400_000


def _load(db: Session, uid: str, lock=False) -> M.KV:
    from .kvutil import kv_lock
    return kv_lock(db, NS, uid, {"notes": []}) if lock else (db.get(M.KV, (NS, uid)) or M.KV(ns=NS, key=uid, value={"notes": []}))

def _check_when(t: int | None):
    if t is not None and not M.now_ms() < t <= M.now_ms() + YEAR: raise HTTPException(400, "Pick a reminder time in the future (within a year)")

class NoteIn(BaseModel): text: str = Field(min_length=1, max_length=2000); remindAt: int | None = None
class NotePatch(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=2000); pinned: bool | None = None
    remindAt: int | None = None; clearReminder: bool = False

@router.get("/me/notes")
def list_notes(q: str = Query("", max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM, "glow")
    ns = (_load(db, u.id).value or {}).get("notes", [])
    if q.strip(): ns = [n for n in ns if q.strip().lower() in n["text"].lower()]
    return {"items": sorted(ns, key=lambda n: (not n.get("pinned"), -n["at"]))}

@router.post("/me/notes")
def add(b: NoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM, "glow"); _check_when(b.remindAt)
    r = _load(db, u.id, lock=True); ns = copy.deepcopy((r.value or {}).get("notes", []))
    if len(ns) >= 500: raise HTTPException(400, "Up to 500 notes")
    n = {"id": "qn_" + secrets.token_hex(5), "text": b.text.strip(), "pinned": False, "remindAt": b.remindAt, "reminded": False, "at": M.now_ms()}
    r.value = {"notes": [n, *ns]}; db.commit(); return n

@router.put("/me/notes/{nid}")
def edit(nid: str, b: NotePatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM, "glow"); _check_when(b.remindAt)
    r = _load(db, u.id, lock=True); ns = copy.deepcopy((r.value or {}).get("notes", []))
    n = next((x for x in ns if x["id"] == nid), None)
    if not n: raise HTTPException(404, "No such note")
    if b.text is not None: n["text"] = b.text.strip()
    if b.pinned is not None: n["pinned"] = b.pinned
    if b.remindAt is not None: n.update(remindAt=b.remindAt, reminded=False)
    if b.clearReminder: n.update(remindAt=None, reminded=False)
    r.value = {"notes": ns}; db.commit(); return n

@router.delete("/me/notes/{nid}")
def delete(nid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _load(db, u.id, lock=True); r.value = {"notes": [x for x in (r.value or {}).get("notes", []) if x["id"] != nid]}; db.commit()
    return {"deleted": True}

def remind(db: Session, now_ms: int | None = None) -> int:
    if not K.enabled(K.state(db), ITEM, "glow"): return 0
    now_ms = now_ms or M.now_ms(); sent = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS)):
        ns = copy.deepcopy((r.value or {}).get("notes", [])); changed = False
        for n in ns:
            if n.get("remindAt") and not n.get("reminded") and n["remindAt"] <= now_ms:
                db.add(M.Notice(user_id=r.key, kind="system", title="Reminder", body=n["text"][:200], route="QuickNotes", params={"id": n["id"]}))
                n["reminded"] = True; changed = True; sent += 1
        if changed: r.value = {"notes": ns}
    db.commit(); return sent

def notes_loop(stop, every_sec: float = 60):
    import logging
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: remind(db)
        except Exception: logging.getLogger("vibeloop").exception("note reminders failed"); db.rollback()
        finally: db.close()
