"""Legal policies: a second person approves each publish, and people accept the published version (asked again when it changes).
State lives in the KV store: legalreq (a pending publish request per policy), legalpub (the published version per policy),
legalacc (one row per policy and person). The text itself is the CMS page (routes_pages), so drafts and history stay there."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["legal-versions"])
STAFF = perm("content")
REQ, PUB, ACC = "legalreq", "legalpub", "legalacc"

def policy_slugs() -> set[str]:
    from .legal_drafts import DRAFTS
    return set(DRAFTS)

def _slug(slug: str) -> None:
    if slug not in policy_slugs(): raise HTTPException(404, "Not a legal policy")

def _page(db: Session, slug: str) -> M.Page:
    _slug(slug)
    p = db.get(M.Page, slug)
    if not p: raise HTTPException(404, "Page not found")
    return p

def published_version(db: Session, slug: str) -> int | None:
    row = db.get(M.KV, (PUB, slug))
    return int(row.value["version"]) if row else None

def _written(p: M.Page) -> None:
    if "[DRAFT:" in p.body: raise HTTPException(409, "The words are not written yet. Replace the part that begins with [DRAFT: first")

class RequestIn(BaseModel): version: int = Field(ge=1)

@router.post("/admin/legal/policies/{slug}/publish-request")
def request_publish(slug: str, b: RequestIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    p = _page(db, slug)
    _written(p)
    if b.version != p.version: raise HTTPException(409, f"The draft is at version {p.version}; request that version")
    db.merge(M.KV(ns=REQ, key=slug, value={"version": p.version, "by": a.handle, "at": M.now_ms()}))
    audit(db, a.handle, "legal.publish_request", f"{slug} v{p.version}"); db.commit()
    return {"slug": slug, "version": p.version, "requestedBy": a.handle}

@router.post("/admin/legal/policies/{slug}/approve")
def approve_publish(slug: str, b: RequestIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .routes_pages import apply_patch
    p = _page(db, slug)
    req = db.get(M.KV, (REQ, slug))
    if not req or req.value["version"] != b.version: raise HTTPException(409, "No publish request for this version")
    _written(p)
    if req.value["by"] == a.handle: raise HTTPException(403, "The second person approves; the requester cannot")
    apply_patch(db, p, {"published": True}, a.handle, f"approved v{p.version} (requested by {req.value['by']})", "legal.approve")
    db.merge(M.KV(ns=PUB, key=slug, value={"version": p.version, "by": a.handle, "at": M.now_ms()}))
    db.delete(req); db.commit()
    return {"slug": slug, "version": p.version, "published": True}

@router.get("/legal/policies/{slug}/status")
def my_status(slug: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _slug(slug)
    cur = published_version(db, slug)
    acc = db.get(M.KV, (ACC, f"{slug}:{u.id}"))
    return {"slug": slug, "version": cur, "accepted": cur is not None and bool(acc) and acc.value["version"] == cur}

class AcceptIn(BaseModel): version: int = Field(ge=1)

@router.post("/legal/policies/{slug}/accept")
def accept(slug: str, b: AcceptIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _slug(slug)
    cur = published_version(db, slug)
    if cur is None or b.version != cur: raise HTTPException(409, "Accept the version that is published now")
    db.merge(M.KV(ns=ACC, key=f"{slug}:{u.id}", value={"version": cur, "at": M.now_ms()})); db.commit()
    return {"slug": slug, "version": cur, "accepted": True}
