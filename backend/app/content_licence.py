"""L1421 / PRD-151 Content licensing terms (vibeloop5, 11 Dec; features.contentLicensing, OFF).
An author picks the terms others may reuse a post under. The list of terms is an admin setting (appcfg/licenceTerms), not hard-coded
in the app: staff can rename a term, rewrite its text or switch it off. A post with no choice is "All rights reserved".
  GET  /posts/{pid}/licence              anyone who can see the post: the terms in force (works with the switch off: the default)
  PUT  /posts/{pid}/licence {term}       the author only; 404 while the switch is off
  GET  /licence-terms                    the terms people may pick now
  GET  /admin/licence-terms              (config.read)
  PUT  /admin/licence-terms {terms, reason} (config.write) audited; "all-rights" can't be removed or switched off
Stored as kv content_licence/<post id> {term, name, text, at}: the wording the author agreed to, kept as it was. Staff rewriting or
switching off a term changes what people can pick from now on, never what a post already chose. Erased with the post's author (erase_extra BY_POST)."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("contentLicensing", False); META["contentLicensing"] = ("glow", "vibeloop5", "normal", [])
router = APIRouter(tags=["content-licence"])
NS, CFG, DEFAULT = "content_licence", "licenceTerms", "all-rights"
STARTING = [
    {"id": "all-rights", "name": "All rights reserved", "text": "Nobody may reuse this without asking me.", "on": True},
    {"id": "credit", "name": "Reuse with credit", "text": "You may reuse this if you name me and link to the post.", "on": True},
    {"id": "credit-no-money", "name": "Reuse with credit, not for money", "text": "You may reuse this with credit, but not to earn money or in ads.", "on": True},
]


def terms(db: Session) -> list[dict]:
    r = db.get(M.KV, ("appcfg", CFG))
    return list((r.value or {}).get("terms") or STARTING) if r else list(STARTING)


def _visible(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if p is None: raise HTTPException(404, "Post not found")
    from .routes_feed import can_see
    if not can_see(db, p, u): raise HTTPException(404, "Post not found")
    return p


def of(db: Session, pid: str) -> dict:
    by_id = {t["id"]: t for t in terms(db)}
    v = (r.value or {}) if (r := db.get(M.KV, (NS, pid))) else {}
    if v.get("name") and v.get("text"): return {"term": v["term"], "name": v["name"], "text": v["text"]}     # as agreed when picked
    t = by_id.get(DEFAULT) or STARTING[0]
    return {"term": t["id"], "name": t["name"], "text": t["text"]}


@router.get("/posts/{pid}/licence")
def get_licence(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _visible(db, pid, u)
    return {"postId": p.id, **of(db, p.id)}


@router.get("/licence-terms")
def pickable(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "contentLicensing"): raise HTTPException(404, "Not available")
    return [{k: t[k] for k in ("id", "name", "text")} for t in terms(db) if t.get("on")]


class PickIn(BaseModel): term: str = Field(min_length=1, max_length=40)


@router.put("/posts/{pid}/licence")
def pick(pid: str, b: PickIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "contentLicensing"): raise HTTPException(404, "Not available")
    p = _visible(db, pid, u)
    if p.author_id != u.id: raise HTTPException(403, "Only the author sets the terms")
    t = next((t for t in terms(db) if t["id"] == b.term and t.get("on")), None)
    if t is None: raise HTTPException(422, "Pick one of the terms on offer")
    from .kvutil import kv_put
    kv_put(db, NS, p.id, {"term": t["id"], "name": t["name"], "text": t["text"], "at": M.now_ms()}); db.commit()
    return {"postId": p.id, **of(db, p.id)}


class TermIn(BaseModel):
    id: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=60)
    text: str = Field(min_length=5, max_length=400)
    on: bool = True


class TermsIn(BaseModel):
    terms: list[TermIn] = Field(min_length=1, max_length=20)
    reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/licence-terms")
def admin_terms(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return {"terms": terms(db)}


@router.put("/admin/licence-terms")
def save_terms(b: TermsIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    ids = [t.id for t in b.terms]
    if any(not re.fullmatch(r"[a-z0-9-]+", i) for i in ids): raise HTTPException(422, "Term ids are lower-case letters, digits and dashes")
    if len(set(ids)) != len(ids): raise HTTPException(422, "Each term id once")
    keep = next((t for t in b.terms if t.id == DEFAULT), None)
    if keep is None or not keep.on: raise HTTPException(422, '"all-rights" is the default for every post: it stays, switched on')
    from .kvutil import kv_put
    kv_put(db, "appcfg", CFG, {"terms": [t.model_dump() for t in b.terms]})
    audit(db, a.handle, "licence_terms.save", f"{','.join(ids)}: {b.reason}"[:300]); db.commit()
    return {"terms": terms(db)}
