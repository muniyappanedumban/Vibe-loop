"""L1644 / L1649 experiment log (tab vibeloop4): a permanent staff record of what was tried and what was learnt, next to the holdout
experiments (experiments.py). features.experimentLog, OFF. Append-only: an entry is never edited or deleted, only added to with a note (the one exception: a person's data pasted by mistake is blanked, by two staff),
so the learning stays even after the feature, the post or the campaign it was about is removed (it holds no link that a deletion follows).
  GET  /admin/experiments/log?key=&result=       newest first
  POST /admin/experiments/log                    {key?, title, hypothesis, result, learning, evidence?, reason}
  POST /admin/experiments/log/{eid}/note         {text, reason}: a later finding, kept with its time
  POST /admin/experiments/log/{eid}/redact       {field, reason}: ask to blank one text pasted by mistake (a name, a number)
  POST /admin/experiments/log/{eid}/redact/approve  {reason}: a SECOND staff member applies it; the entry stays, the text reads "[removed]"
Staff with the config permission; every write is audited (the audit line names who). No person's data: write findings, never people."""
import hashlib, hmac, secrets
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
from .security import audit

BASE["features"].setdefault("experimentLog", False); META["experimentLog"] = ("core", "vibeloop4", "normal", [])
router = APIRouter(tags=["experiments"])
NS, MAX, NOTES = "expLog", 5000, 50
READ = perm("config.read")
WRITE = perm("config")   # one per line: test_staff_access reads single-name perm() guards


def _on(db: Session) -> None:
    from .realtime import feature
    if feature(db, None, "experimentLog") is not True: raise HTTPException(404, "Not found")


class EntryIn(BaseModel):
    key: str = Field(default="", max_length=80); title: str = Field(min_length=3, max_length=120)
    hypothesis: str = Field(min_length=3, max_length=1000); result: Literal["won", "lost", "neutral", "stopped"]
    learning: str = Field(min_length=3, max_length=2000); evidence: str = Field(default="", max_length=1000)
    reason: str = Field(min_length=3, max_length=300)


class NoteIn(BaseModel): text: str = Field(min_length=3, max_length=1000); reason: str = Field(min_length=3, max_length=300)


@router.get("/admin/experiments/log")
def entries(key: str | None = None, result: str | None = None, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db)
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS).limit(MAX)) if r.value]
    rows = [e for e in rows if (not key or e.get("key") == key) and (not result or e.get("result") == result)]
    rows = [{**e, "redactPending": {"field": e["redactPending"]["field"]}} if e.get("redactPending") else e for e in rows]
    return {"items": sorted(rows, key=lambda e: -(e.get("at") or 0))}


@router.post("/admin/experiments/log")
def add(b: EntryIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _on(db)
    if (db.scalar(select(M.KV.key).where(M.KV.ns == NS).offset(MAX - 1).limit(1))): raise HTTPException(400, f"The log holds at most {MAX} entries")
    e = {"id": "exp_" + secrets.token_hex(6), "key": b.key.strip(), "title": b.title.strip(), "hypothesis": b.hypothesis.strip(), "result": b.result,
         "learning": b.learning.strip(), "evidence": b.evidence.strip(), "notes": [], "at": M.now_ms()}
    db.add(M.KV(ns=NS, key=e["id"], value=e))
    audit(db, a.handle, "experiments.log_add", f"{e['id']} {e['key']} {b.result}: {b.reason}"[:500]); db.commit()
    return e


@router.post("/admin/experiments/log/{eid}/note")
def note(eid: str, b: NoteIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _on(db)
    if not db.get(M.KV, (NS, eid[:40])): raise HTTPException(404, "No such entry")
    r = kv_lock(db, NS, eid[:40]); e = dict(r.value or {})
    if len(e.get("notes") or []) >= NOTES: raise HTTPException(400, f"At most {NOTES} notes; add a new entry instead")
    e["notes"] = [*(e.get("notes") or []), {"text": b.text.strip(), "at": M.now_ms()}]; r.value = e
    audit(db, a.handle, "experiments.log_note", f"{eid}: {b.reason}"[:500]); db.commit()
    return e


def _tag(uid: str) -> str:
    from .config import AI_HASH_KEY
    return hmac.new(f"vl-explog:{AI_HASH_KEY}".encode(), uid.encode(), hashlib.sha256).hexdigest()[:16]


class ReasonIn(BaseModel): reason: str = Field(min_length=3, max_length=300)


class RedactIn(BaseModel): field: str = Field(pattern=r"^(title|hypothesis|learning|evidence|note:\d{1,2})$"); reason: str = Field(min_length=3, max_length=300)


@router.post("/admin/experiments/log/{eid}/redact")
def redact_ask(eid: str, b: RedactIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Only for a person's data pasted by mistake (an erasure request): the finding itself is otherwise never changed."""
    _on(db)
    if not db.get(M.KV, (NS, eid[:40])): raise HTTPException(404, "No such entry")
    r = kv_lock(db, NS, eid[:40]); e = dict(r.value or {})
    if b.field.startswith("note:") and int(b.field[5:]) >= len(e.get("notes") or []): raise HTTPException(404, "No such note")
    e["redactPending"] = {"field": b.field, "by": _tag(a.id), "at": M.now_ms()}; r.value = e
    audit(db, a.handle, "experiments.log_redact_ask", f"{eid} {b.field}: {b.reason}"[:500]); db.commit()
    return {k: v for k, v in e.items() if k != "redactPending"} | {"redactPending": {"field": b.field}}


@router.post("/admin/experiments/log/{eid}/redact/approve")
def redact_approve(eid: str, b: ReasonIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _on(db)
    if not db.get(M.KV, (NS, eid[:40])): raise HTTPException(404, "No such entry")
    r = kv_lock(db, NS, eid[:40]); e = dict(r.value or {}); p = e.get("redactPending")
    if not p: raise HTTPException(409, "Nothing is waiting to be removed")
    if p.get("by") == _tag(a.id): raise HTTPException(403, "Somebody else approves it: you asked for it")
    f = p["field"]
    if f.startswith("note:"):
        notes = list(e.get("notes") or []); i = int(f[5:]); notes[i] = {**notes[i], "text": "[removed]"}; e["notes"] = notes
    else: e[f] = "[removed]"
    e.pop("redactPending", None); e["redacted"] = [*(e.get("redacted") or []), {"field": f, "at": M.now_ms()}]; r.value = e
    audit(db, a.handle, "experiments.log_redact", f"{eid} {f}: {b.reason}"[:500]); db.commit()
    return e
