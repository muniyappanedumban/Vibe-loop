"""EM-13-098 Safe search (Glow search v3). When safe search is on for a person, search leaves out:
  - posts a moderator labelled sensitive (KV post_label/<pid> {sensitive}), and posts whose media isn't scanned clean;
  - people whose profile a moderator labelled sensitive (KV user_label/<uid>);
  - everything, for queries containing an admin "sensitive term" (KV search/sensitive) — answered with {safeFiltered: true}.
Teens always get safe search; adults choose (GET/PUT /me/safe-search, default on). Nothing is hidden from the author.
Moderators (content perm, audited): PUT /admin/labels/{post|user}/{id} {sensitive}, GET/PUT /admin/search/sensitive.
Switch features.safeSearch, off by default (until moderators have labelled content)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Body
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from .config_resolver import BASE
from .kvutil import kv_put

router = APIRouter()
BASE["features"].setdefault("safeSearch", False)
STAFF = perm("content")


def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "safeSearch")


def is_teen(u: M.User) -> bool:
    from .adult import is_minor
    return is_minor(u)


def active(db: Session, u: M.User) -> bool:
    if not _on(db, u): return False
    return True if is_teen(u) else (u.settings or {}).get("safeSearch", True) is not False


def sensitive_terms(db: Session) -> list[str]:
    r = db.get(M.KV, ("search", "sensitive")); return list((r.value or {}).get("terms") or []) if r else []


def _labelled(db: Session, ns: str, ids: list[str]) -> set:
    if not ids: return set()
    return {r.key for r in db.scalars(select(M.KV).where(M.KV.ns == ns, M.KV.key.in_(ids))) if (r.value or {}).get("sensitive")}


def apply(db: Session, u: M.User, out: dict) -> dict:
    """Filter a /search/v3 answer in place for safe search."""
    if out.get("restricted") or not active(db, u): return out
    nq = out.get("normalized") or ""
    if any(t and t in nq for t in sensitive_terms(db)):
        return {**out, "results": [], "related": [], "safeFiltered": True, "safeSearch": True}
    items = (out.get("results") or []) + (out.get("related") or [])
    pids = [x["id"] for x in items if x["type"] == "posts"]; uids = [x["id"] for x in items if x["type"] == "people"]
    bad_p = _labelled(db, "post_label", pids); bad_u = _labelled(db, "user_label", uids)
    if pids:
        for p in db.scalars(select(M.Post).where(M.Post.id.in_(pids))):
            if p.author_id == u.id: bad_p.discard(p.id); continue
            urls = [p.media_url, *[(m or {}).get("url") for m in (p.media or [])]]
            mids = [x.split("/")[-1].split(".")[0] for x in urls if x]
            if mids and any(mf.scan_status not in (None, "clean") for mf in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_(mids)))): bad_p.add(p.id)
    bad_u.discard(u.id)
    keep = lambda x: not ((x["type"] == "posts" and x["id"] in bad_p) or (x["type"] == "people" and x["id"] in bad_u))  # noqa: E731
    r = [x for x in out.get("results") or [] if keep(x)]; rel = [x for x in out.get("related") or [] if keep(x)]
    return {**out, "results": r, "related": rel, "safeSearch": True, **({"safeFiltered": True} if len(r) + len(rel) < len(items) else {})}


@router.get("/me/safe-search")
def get_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"available": _on(db, u), "on": active(db, u), "locked": is_teen(u)}


class MineIn(BaseModel): on: bool

@router.put("/me/safe-search")
def put_mine(b: MineIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(403, "Safe search is turned off")
    if is_teen(u) and not b.on: raise HTTPException(403, "Safe search stays on for teen accounts")
    from .private_account import fresh_settings; fresh_settings(db, u)
    u.settings = {**(u.settings or {}), "safeSearch": b.on}; db.commit(); return get_mine(u, db)


class LabelIn(BaseModel): sensitive: bool

@router.put("/admin/labels/{kind}/{tid}")
def label(kind: Literal["post", "user"], tid: str, b: LabelIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not db.get(M.Post if kind == "post" else M.User, tid): raise HTTPException(404, "Not found")
    kv_put(db, f"{kind}_label", tid, {"sensitive": b.sensitive, "by": a.handle, "at": M.now_ms()})
    audit(db, a.handle, "label.sensitive", f"{kind}:{tid}={b.sensitive}"); db.commit(); return {"kind": kind, "id": tid, "sensitive": b.sensitive}


@router.get("/admin/search/sensitive")
def get_terms(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return {"terms": sensitive_terms(db)}

@router.put("/admin/search/sensitive")
def put_terms(terms: list[str] = Body(..., embed=True), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .search_v3 import n3
    ts = sorted({n3(t) for t in terms if n3(t)})[:2000]
    if any(len(t) > 40 for t in ts): raise HTTPException(400, "Terms are 1–40 characters")
    if set(sensitive_terms(db)) - set(ts):
        from .settings_guard import need; need(db, a, "moderation.write", "Taking terms off the list")
    kv_put(db, "search", "sensitive", {"terms": ts}); audit(db, a.handle, "search.sensitive", str(len(ts))); db.commit(); return {"terms": ts}
