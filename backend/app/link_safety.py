"""Safe links (curated #016 + proposal P13): staff-maintained list of known-bad domains.

The check itself runs ON THE DEVICE (mobile/src/lib/linkSafety.ts) — links inside private / end-to-end encrypted
chats are never sent to the server. The app only downloads this list. Warnings explain their reason; nothing here
claims a link is "safe".
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter()


def blocklist(db: Session) -> dict:
    r = db.get(M.KV, ("safety", "links")); v = (r.value if r else None) or {}
    return {"blockedDomains": v.get("blockedDomains") or [], "version": v.get("version") or 0}


@router.get("/safety/link-blocklist")
def get_list(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return blocklist(db)


class ListIn(BaseModel):
    blockedDomains: list[str] = Field(default_factory=list, max_length=5000); reason: str = Field(min_length=3, max_length=200)
    was: int | None = None      # the version this list was changed from


@router.get("/admin/safety/link-blocklist")
def admin_get(a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    return blocklist(db)


@router.put("/admin/safety/link-blocklist")
def admin_put(b: ListIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    clean = sorted({d.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0] for d in b.blockedDomains if d.strip()})[:5000]
    clean = [d for d in clean if "." in d and len(d) <= 253]
    from .kvutil import kv_lock
    row = kv_lock(db, "safety", "links"); old = (row.value or {}).get("version") or 0; v = old + 1
    if b.was is not None and b.was != old: raise HTTPException(409, "Somebody else changed the list. Reload it first")
    row.value = {"blockedDomains": clean, "version": v}
    audit(db, a.handle, "safety.link_blocklist", f"{len(clean)} domains v{v} · {b.reason}"); db.commit()
    return blocklist(db)
