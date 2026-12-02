"""R111a (owner via vibeloop1, 2 Dec 2026): the registered business name shown on the legal, contact and grievance pages (and, for the
money lane, on GST invoices) comes from ONE admin setting, legal.businessName, default "VibeLoop". The owner sets the true registered
name here without a code change. Stored in KV ("legal", "settings"); every change is audited.
  GET /public/legal            anyone: {businessName}  (the public website reads it; no personal data)
  GET /admin/legal             config.read
  PUT /admin/legal             config.write  {businessName}"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["legal"])
DEFAULT = {"businessName": "VibeLoop"}


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("legal", "settings")); return {**DEFAULT, **((r.value if r else None) or {})}


def business_name(db: Session) -> str:
    return settings(db)["businessName"]


@router.get("/public/legal")
def public_legal(db: Session = Depends(get_db)):
    return {"businessName": business_name(db)}


@router.get("/admin/legal")
def admin_get(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return settings(db)


class LegalIn(BaseModel):
    businessName: str = Field(min_length=2, max_length=120)


@router.put("/admin/legal")
def admin_put(b: LegalIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    name = " ".join(b.businessName.split())
    if len(name) < 2 or any(c in name for c in "<>{}"): raise HTTPException(400, "Business name: 2–120 characters, plain text")
    before = business_name(db)
    db.merge(M.KV(ns="legal", key="settings", value={**settings(db), "businessName": name}))
    audit(db, a.handle, "legal.businessName", f"{before} -> {name}"); db.commit()
    return settings(db)
