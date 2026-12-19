"""What a registration / verification amount is for, per kind of account (owner 19 Dec). Words only: the amounts stay where they are
(join_fee for people, shop_pay opening amounts for stores, drivers and the rest). No fee logic here. The admin writes the words per kind.
  GET /verify-text?kind=      {kind, name, for, included: []}      anyone signed in; empty words when the admin wrote none
  GET /admin/verify-text      every kind with its words           (joining.read)
  PUT /admin/verify-text      {kind, name?, for?, included?}       (joining.write), logged"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["verify-text"])
NS, KEY = "verify_text", "all"
KINDS = {"join": "Verification amount", "second": "Verification for another account", "store": "Store opening amount", "driver": "Delivery partner opening amount",
         "lift": "Driver opening amount", "service": "Service provider opening amount", "employer": "Employer opening amount", "advertiser": "Advertiser opening amount"}

def words(db: Session, kind: str) -> dict:
    r = db.get(M.KV, (NS, KEY)); w = ((r.value if r else None) or {}).get(kind) or {}
    return {"kind": kind, "name": w.get("name") or KINDS[kind], "for": w.get("for") or "", "included": list(w.get("included") or [])}

@router.get("/verify-text")
def get_words(kind: str = Query(..., max_length=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if kind not in KINDS: raise HTTPException(404, "Not found")
    return words(db, kind)

@router.get("/admin/verify-text")
def all_words(a: M.User = Depends(perm("joining.read")), db: Session = Depends(get_db)):
    return {"items": [words(db, k) for k in KINDS]}

class WordsIn(BaseModel):
    kind: str = Field(max_length=20); name: str | None = Field(None, max_length=60); for_: str | None = Field(None, alias="for", max_length=400)
    included: list[str] | None = Field(None, max_length=10)

@router.put("/admin/verify-text")
def put_words(b: WordsIn, a: M.User = Depends(perm("joining.write")), db: Session = Depends(get_db)):
    if b.kind not in KINDS: raise HTTPException(404, "Not found")
    if b.included and any(len(x) > 120 for x in b.included): raise HTTPException(422, "Each line: at most 120 letters")
    r = kv_lock(db, NS, KEY); v = dict(r.value or {}); w = dict(v.get(b.kind) or {})
    for k, x in (("name", b.name), ("for", b.for_), ("included", [s.strip() for s in b.included if s.strip()] if b.included is not None else None)):
        if x is not None: w[k] = x.strip() if isinstance(x, str) else x
    v[b.kind] = w; r.value = v
    audit(db, a.handle, "verify_text.put", b.kind); db.commit(); return words(db, b.kind)
