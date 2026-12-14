"""Town Library (gap L1246, the 140-item plan #94, vibeloop2): a Hood's shared resources, a short list of titled https links (guides, forms,
folders) pinned by the Hood's owner, admins or moderators, read by its members. No uploads and no second file store: files stay in chats.
No author is kept at all (the audit log has who added or removed it), so nothing here names a person or needs erasing.
Links: https only, a real host (onetap_connect.safe_url's checks); a query is kept, as video and shop links need one (the server never opens a link). Titles and notes go through the chat word filters.
features.townLibrary, OFF. KV townlib/<town id> = {"items": [{id, title, url, note, at}]}, at most MAX.
  GET    /towns/{tid}/library            members
  POST   /towns/{tid}/library {title, url, note?}   owner/admin/moderator
  DELETE /towns/{tid}/library/{iid}      owner/admin/moderator"""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("townLibrary", False); META["townLibrary"] = ("hush", "vibeloop2", "normal", [])
router = APIRouter(tags=["town-library"])
NS, MAX, KEEPERS = "townlib", 100, ("owner", "admin", "moderator")


def _town(db: Session, tid: str, u: M.User, *roles: str):
    from .feature_center import may
    if not may(db, u, "townLibrary", "hush"): raise HTTPException(404, "Not available")
    from .routes_chat import get_town, need_role
    t, mem = get_town(db, tid, u)
    if not mem: raise HTTPException(403, "Join the Hood to see its library")
    if roles: need_role(mem, *roles)
    return t


def _json(x: dict, u: M.User) -> dict: return {"id": x["id"], "title": x["title"], "url": x["url"], "note": x.get("note") or "", "at": x["at"]}


@router.get("/towns/{tid}/library")
def library(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _town(db, tid, u); r = db.get(M.KV, (NS, t.id))
    return {"items": [_json(x, u) for x in ((r.value or {}) if r else {}).get("items") or []], "max": MAX}


class ItemIn(BaseModel):
    title: str = Field(min_length=1, max_length=80); url: str = Field(min_length=8, max_length=500); note: str | None = Field(default=None, max_length=300)


@router.post("/towns/{tid}/library")
def add(tid: str, b: ItemIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    t = _town(db, tid, u, *KEEPERS)
    from .onetap_connect import safe_url
    raw = b.url.strip(); base, _, rest = raw.partition("?"); base = base.split("#")[0]
    url = safe_url(base) and (raw.split("#")[0] if rest else safe_url(base))      # the host checks of safe_url; a query is kept (the server never opens it)
    if not url: raise HTTPException(400, "Use an https link to a website")
    title, note = " ".join(b.title.split()), " ".join((b.note or "").split())
    from .routes_trust import check_message
    check_message(db, u, M.Conv(id="_", group=True, members=[u.id]), f"{title} {note} {url}")      # the same word and link filters as a message
    from .kvutil import kv_lock
    r = kv_lock(db, NS, t.id); items = list((r.value or {}).get("items") or [])
    if len(items) >= MAX: raise HTTPException(409, f"A library holds up to {MAX} links")
    if any(x["url"] == url for x in items): raise HTTPException(409, "That link is already in the library")
    items.insert(0, {"id": "tl_" + secrets.token_hex(5), "title": title, "url": url, "note": note, "at": M.now_ms()})
    r.value = {"items": items}; audit(db, u.handle, "townlib.add", t.id); db.commit()
    return library(tid, u, db)


@router.delete("/towns/{tid}/library/{iid}")
def remove(tid: str, iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = _town(db, tid, u, *KEEPERS)
    from .kvutil import kv_lock
    r = kv_lock(db, NS, t.id); items = list((r.value or {}).get("items") or []); left = [x for x in items if x["id"] != iid]
    if len(left) == len(items): raise HTTPException(404, "Not in the library")
    r.value = {"items": left}; audit(db, u.handle, "townlib.remove", f"{t.id} {iid}"); db.commit()
    return library(tid, u, db)
