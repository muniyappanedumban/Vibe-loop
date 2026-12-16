"""Phones we tried (admin only): which real phone, which version, what was tried, what happened, on which day. Typed in by the person who held the phone.
Nothing is made up or filled in for anybody: an empty list is an empty list. A wrong line is taken away with a reason, which stays in the history.

  GET    /admin/phones-tried           newest first, and how many of each result for the newest version
  POST   /admin/phones-tried           {phone, system, version, tried, result, day, note}
  DELETE /admin/phones-tried/{id}      {reason}

KV phonetried, one row per line. No person, account or phone number belongs in it."""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_ms
from .perms import perm
from .security import audit

router = APIRouter(tags=["admin"])
NS = "phonetried"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


class TrialIn(BaseModel):
    phone: str = Field(min_length=3, max_length=80); system: str = Field(min_length=2, max_length=40); version: str = Field(min_length=1, max_length=40)
    tried: str = Field(min_length=5, max_length=500); result: Literal["works", "partly", "fails"]; day: dt.date; note: str = Field(default="", max_length=1000)

class AwayIn(BaseModel): reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/phones-tried")
def trials(_: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    rows = [{"id": r.key, **r.value} for r in db.scalars(select(M.KV).where(M.KV.ns == NS).order_by(kv_ms("at").desc()).limit(500))]
    new = rows[0]["version"] if rows else None; of = [r for r in rows if r["version"] == new]
    return {"items": rows, "newest": {"version": new, "phones": len({r["phone"].casefold() for r in of}), **{k: sum(r["result"] == k for r in of) for k in ("works", "partly", "fails")}} if rows else None}

@router.post("/admin/phones-tried")
def add(b: TrialIn, a: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    v = {k: x.strip() if isinstance(x, str) else x for k, x in b.model_dump(mode="json").items()}
    if len(v["phone"]) < 3 or len(v["tried"]) < 5 or not v["version"] or len(v["system"]) < 2: raise HTTPException(400, "Write the phone, its system, the version and what was tried")
    if b.day > dt.datetime.now(IST).date(): raise HTTPException(400, "The day can't be in the future")
    if v["result"] != "works" and not v["note"]: raise HTTPException(400, "Write what went wrong")
    rid = M.nid("pt"); db.add(M.KV(ns=NS, key=rid, value={**v, "by": a.handle, "at": M.now_ms()}))
    audit(db, a.handle, "phones.tried", f"{rid} {v['phone']} {v['version']} {v['result']}"[:300]); db.commit()
    return {"id": rid, **v, "by": a.handle}

@router.delete("/admin/phones-tried/{rid}")
def away(rid: str, b: AwayIn, a: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, rid), with_for_update=True)
    if not r: raise HTTPException(404, "No such line")
    audit(db, a.handle, "phones.away", f"{rid} {r.value['phone']} {r.value['version']}: {b.reason.strip()}"[:300]); db.delete(r); db.commit(); return {"ok": True}
