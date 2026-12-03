"""R111a (owner via vibeloop1, 2 Dec 2026): the registered business name shown on the legal, contact and grievance pages (and, for the
money lane, on GST invoices) comes from ONE admin setting, legal.businessName, default "VibeLoop". The owner sets the true registered
name here without a code change. Stored in KV ("legal", "settings"); every change is audited.
  GET /public/legal            anyone: {businessName}  (the public website reads it; no personal data)
  GET /admin/legal             config.read
  PUT /admin/legal             finance.write {businessName}; a SECOND person approves it (maker-checker, always, like the money
                               switches; vibeloop1 decision): the change is a 202 request until another finance staff member approves.
Past invoices keep the name they were issued with (they store their own seller block; money lane)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit
from .ratelimit import ip_limit
from .cache import cache

router = APIRouter(tags=["legal"])
DEFAULT = {"businessName": "VibeLoop"}


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("legal", "settings")); return {**DEFAULT, **((r.value if r else None) or {})}


def business_name(db: Session) -> str:
    return settings(db)["businessName"]


CACHE_KEY, CACHE_SEC = "legal:public", 60


@router.get("/public/legal", dependencies=[Depends(ip_limit("public_legal"))])
def public_legal(db: Session = Depends(get_db)):
    return {"businessName": cache.get_or_set(CACHE_KEY, CACHE_SEC, lambda: business_name(db))}   # per-IP limit + 60 s cache (vibeloop2 LOW)


@router.get("/admin/legal")
def admin_get(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return settings(db)


class LegalIn(BaseModel):
    businessName: str = Field(min_length=2, max_length=120)


@router.put("/admin/legal")
def admin_put(b: LegalIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    name = " ".join(b.businessName.split())
    if len(name) < 2 or any(c in name for c in "<>{}"): raise HTTPException(400, "Business name: 2–120 characters, plain text")
    from . import makerchecker as MC
    if (g := MC.gate(db, a, "tax", "legal.settings", {"businessName": name}, 0, f"registered business name -> {name}", always=True)): return g
    return _apply(db, a, name)


def _apply(db: Session, a: M.User, name: str) -> dict:
    before = business_name(db)
    db.merge(M.KV(ns="legal", key="settings", value={**settings(db), "businessName": name}))
    audit(db, a.handle, "legal.businessName", f"{before} -> {name}"); db.commit(); cache.delete(CACHE_KEY)   # the site sees a change at once
    return settings(db)


def _register():
    from . import makerchecker as MC
    MC.register("legal.settings")(lambda db, p, ap: _apply(db, ap, p["businessName"]))
    MC.LOOK["legal.settings"] = "Legal settings: is the registered business name the one asked for?"
_register()
