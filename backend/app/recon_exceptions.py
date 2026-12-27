"""Reconciliation exceptions inbox (payments spec §4): every issue the latest ledger/scheduled run and the
latest settlement run found, with an owner, a status and notes. Fixing money still goes through the ledger
and maker-checker; this inbox only tracks the work. No new tables (KV ns "reconex").

  GET /admin/money/exceptions?status=open|investigating|resolved|all
  PUT /admin/money/exceptions/{key}   {status?, assignee?, note?}
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_recon as R
from .perms import perm
from .security import audit

router = APIRouter(tags=["money"])
FIN = perm("finance")
NS = "reconex"


def key_of(i: dict) -> str: return f"{i.get('kind')}:{i.get('orderId') or i.get('ref') or '-'}"[:80]      # ref: the store, person or bank line, where there is no order


def _latest(db: Session, kinds: tuple[str, ...]):
    return db.scalar(select(R.ReconRun).where(R.ReconRun.kind.in_(kinds)).order_by(R.ReconRun.at.desc()).limit(1))


def current(db: Session) -> list[dict]:
    out, seen = [], set()
    from . import money_match
    first = _latest(db, ("ledger", "scheduled")); runs = [(first, first.issues or [])] if first else []
    runs += money_match.runs_that_count(db) if money_match.on(db) else [(r, r.issues or []) for r in (_latest(db, ("settlement",)),) if r]
    for run, issues in runs:
        for i in issues:
            k = key_of(i)
            if k in seen: continue
            seen.add(k); st = db.get(M.KV, (NS, k))
            out.append({"key": k, **i, "runId": run.id, "seenAt": run.at,
                        **({"status": "open", "assignee": None, "notes": [], "history": []} | (st.value if st else {}))})
    return out


@router.get("/admin/money/exceptions")
def inbox(status: Literal["open", "investigating", "resolved", "all"] = "open", a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    every = current(db); rows = [r for r in every if status == "all" or r["status"] == status]
    order = {"error": 0, "warn": 1, "info": 2}
    rows.sort(key=lambda r: (order.get(r.get("severity"), 3), -r["seenAt"]))
    return {"items": rows, "counts": {s: sum(r["status"] == s for r in every) for s in ("open", "investigating", "resolved")}}


class ExIn(BaseModel):
    status: Literal["open", "investigating", "resolved"] | None = None
    assignee: str | None = Field(default=None, max_length=120)
    note: str = Field(default="", max_length=500)


@router.put("/admin/money/exceptions/{key}")
def update(key: str, b: ExIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if key not in {r["key"] for r in current(db)}: raise HTTPException(404, "Not in the latest reconciliation")
    if b.status == "resolved" and not b.note.strip(): raise HTTPException(400, "Say how it was resolved")
    r = db.get(M.KV, (NS, key)); v = dict(r.value) if r else {"status": "open", "assignee": None, "notes": []}
    if b.status and b.status != v["status"]: v["history"] = [*(v.get("history") or []), {"by": a.handle, "at": M.now_ms(), "from": v["status"], "to": b.status}][-50:]
    if b.status: v["status"] = b.status
    if b.assignee is not None: v["assignee"] = b.assignee or None
    if b.note.strip(): v["notes"] = [*v.get("notes", []), {"by": a.handle, "at": M.now_ms(), "text": b.note.strip()}][-50:]
    if r: r.value = v
    else: db.add(M.KV(ns=NS, key=key, value=v))
    audit(db, a.handle, "recon.exception", f"{key} {v['status']}"[:300]); db.commit()
    return {"key": key, **v}
