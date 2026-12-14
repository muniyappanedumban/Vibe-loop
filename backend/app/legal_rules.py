"""Owner decision 39 (12 Dec): the six legal items as admin settings, plus the legal approval register (L1467).
Behind the server switch legalRules, OFF by default: while it is off the read shows the rules and writes are refused with
{"feature": "legalRules"}.

Rules (KV ("legal", "rules")); each is on by default, because each one protects people:
  noTraitPricing     L1446 no price may depend on a sensitive trait (religion, caste, health, sexuality, gender identity)
  noRawCardData      L1447 card numbers never reach our servers; the hosted payment page takes them
  travelKeepsAccess  L1448 a person abroad keeps account recovery, refunds and grievance access
  keepPurchased      L1456 switching a paid feature off keeps what people already bought until it expires
  noAdultContent     L1511 adult sexual content is not allowed; lawful content only
  legalSignOff       L1467 a module that needs legal sign-off stays off until the register shows it approved
Turning a rule off needs a reason and security.write; every change is audited.

  GET  /admin/legal/rules          privacy.read   {on, rules, notes}
  PUT  /admin/legal/rules          security.write {rules: {key: bool}, reason}
  GET  /admin/legal/approvals      privacy.read   the register, newest first
  POST /admin/legal/approvals      security.write {item, decision, counsel, ref, note}; entries are append-only

check_price_keys(keys) is the guard for pricing rules: it refuses a key naming a sensitive trait while noTraitPricing is on."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("legalRules", False)
META["legalRules"] = ("core", "vibeloop5", "protected", [])

router = APIRouter(tags=["legal"])
RULES = {
    "noTraitPricing": "No price may depend on a sensitive trait (religion, caste, health, sexuality, gender identity).",
    "noRawCardData": "Card numbers never reach our servers; the hosted payment page takes them.",
    "travelKeepsAccess": "A person abroad keeps account recovery, refunds and grievance access.",
    "keepPurchased": "Switching a paid feature off keeps what people already bought until it expires.",
    "noAdultContent": "Adult sexual content is not allowed; lawful content only.",
    "legalSignOff": "A module that needs legal sign-off stays off until the register shows it approved.",
}
TRAITS = re.compile(r"relig|caste|health|disab|sexual|orientation|gender|pregnan|ethnic|tribe|political", re.I)
MAX_REGISTER = 2000


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "legalRules") is True


def rules(db: Session) -> dict:
    r = db.get(M.KV, ("legal", "rules")); saved = (r.value if r else None) or {}
    return {k: saved.get(k, True) is not False for k in RULES}


def rule(db: Session, key: str) -> bool:
    return rules(db)[key]


def check_price_keys(db: Session, keys) -> None:
    bad = [k for k in keys if TRAITS.search(str(k))]
    if bad and on(db) and rule(db, "noTraitPricing"):
        raise HTTPException(422, {"rule": "noTraitPricing", "keys": bad})


def _need_on(db: Session):
    if not on(db): raise HTTPException(403, {"feature": "legalRules"})


@router.get("/admin/legal/rules")
def get_rules(a: M.User = Depends(perm("privacy.read")), db: Session = Depends(get_db)):
    return {"on": on(db), "rules": rules(db), "notes": RULES}


class RulesIn(BaseModel):
    rules: dict[str, bool]
    reason: str = Field("", max_length=500)


@router.put("/admin/legal/rules")
def put_rules(b: RulesIn, a: M.User = Depends(perm("security.write")), db: Session = Depends(get_db)):
    _need_on(db)
    unknown = set(b.rules) - set(RULES)
    if unknown: raise HTTPException(422, f"unknown rules: {sorted(unknown)}")
    cur = rules(db); turned_off = [k for k, v in b.rules.items() if not v and cur[k]]
    if turned_off and len(b.reason.strip()) < 10: raise HTTPException(422, "Turning a rule off needs a reason (10+ characters).")
    new = {**cur, **b.rules}
    row = db.get(M.KV, ("legal", "rules"))
    if row: row.value = new
    else: db.add(M.KV(ns="legal", key="rules", value=new))
    audit(db, a.id, "legal.rules", f"{ {k: v for k, v in b.rules.items() if cur[k] != v} } reason={b.reason.strip()[:200]}")
    db.commit(); return {"rules": new}


@router.get("/admin/legal/approvals")
def list_approvals(a: M.User = Depends(perm("privacy.read")), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("legal", "approvals")); return list(reversed((r.value if r else None) or []))


class ApprovalIn(BaseModel):
    item: str = Field(min_length=2, max_length=120)
    decision: Literal["approved", "rejected", "pending"]
    counsel: str = Field(min_length=2, max_length=120)
    ref: str = Field("", max_length=200)
    note: str = Field("", max_length=1000)


@router.post("/admin/legal/approvals")
def add_approval(b: ApprovalIn, a: M.User = Depends(perm("security.write")), db: Session = Depends(get_db)):
    _need_on(db)
    row = db.get(M.KV, ("legal", "approvals")); cur = list((row.value if row else None) or [])
    if len(cur) >= MAX_REGISTER: raise HTTPException(409, "Register is full; archive it first.")
    e = {**b.model_dump(), "by": a.id, "at": M.now_ms()}
    if row: row.value = [*cur, e]
    else: db.add(M.KV(ns="legal", key="approvals", value=[e]))
    audit(db, a.id, "legal.approval", f"{b.item}: {b.decision}")
    db.commit(); return e


def approved(db: Session, item: str) -> bool:
    """Latest register decision for item is 'approved' (used by modules under legalSignOff)."""
    r = db.get(M.KV, ("legal", "approvals"))
    last = [e for e in ((r.value if r else None) or []) if e.get("item") == item]
    return bool(last) and last[-1]["decision"] == "approved"
