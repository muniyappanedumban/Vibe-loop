"""L1179 Multi Identity (features.multiIdentity, OFF): one account, two Glow profile presentations, personal and creator.
Nothing new about the account itself: no second account, no second sign-in. Followers, privacy and blocks stay the account's.

  GET /me/identity              both presentations, which one is active, and whether creator is available
  PUT /me/identity/creator      {name?, bio, avatar?, links, category}: the creator presentation (kv ns "identity")
  PUT /me/identity/active       {active: personal|creator}: which one others see
  GET /users/{handle}/identity  others: only the presentation that is active now (404 when blocked or gone); handle or user id
The Glow profile header (GET /users/{uid}/posts "user") goes through overlay(), so others see the active presentation there too.
The creator presentation is available only in a professional or organisation account mode (routes_account_mode). Getting
there goes through PUT /me/account-mode and its fresh-auth check for upgrades; switching presentations, like switching
personal and work context, never asks again. If the account goes back to general, others see the personal one again.
Every endpoint answers 403 while features.multiIdentity is OFF."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit, current_user

router = APIRouter()
NS = "identity"
CATEGORIES = ("creator", "artist", "musician", "educator", "gamer", "fitness", "food", "fashion", "travel", "tech", "comedy", "other")
URL = r"^https://[^\s<>\"']{3,300}$"

def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "multiIdentity"): raise HTTPException(403, "Personal and creator profiles are turned off")

def _links_max(db: Session, u: M.User) -> int:
    from .user_app import setting
    return max(1, min(10, int(setting(db, "limits.creatorLinksMax", u) or 5)))

def _get(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); return dict((r.value if r else None) or {})

def creator_allowed(db: Session, u: M.User) -> bool:
    from .routes_account_mode import account_mode
    return account_mode(db, u) != "general" and not u.suspended

def active(db: Session, u: M.User, v: dict | None = None) -> str:
    """personal | creator: the one others see. Creator only while it exists and the account mode allows it."""
    v = _get(db, u.id) if v is None else v
    return "creator" if v.get("active") == "creator" and v.get("creator") and creator_allowed(db, u) else "personal"

def _personal(u: M.User) -> dict:
    from .v2common import avatar_for
    from .profile_parts import shown_links
    return {"name": u.name, "bio": u.bio or "", "avatar": avatar_for(u, "social"), "links": shown_links(u, u.links or []), "category": None}

def _creator(db: Session, u: M.User, c: dict, own: bool = True) -> dict:
    av = c.get("avatar") or None
    if av and not own:
        from .media_links import link
        av = link(db, av, u.id)
    from .profile_parts import shown_links
    return {"name": c.get("name") or u.name, "bio": c.get("bio", ""), "avatar": av, "links": shown_links(u, c.get("links") or []), "category": c.get("category")}

def view(db: Session, u: M.User) -> dict:
    v = _get(db, u.id); c = v.get("creator")
    return {"active": active(db, u), "creatorAvailable": creator_allowed(db, u), "personal": _personal(u),
            "creator": _creator(db, u, c) if c else None, "linksMax": _links_max(db, u)}

@router.get("/me/identity")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return view(db, u)

class CreatorIn(BaseModel):
    name: str | None = Field(default=None, max_length=60); bio: str = Field(default="", max_length=300)
    avatar: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$")
    links: list[str] = Field(default_factory=list, max_length=10); category: str = Field(pattern="^(" + "|".join(CATEGORIES) + ")$")

@router.put("/me/identity/creator")
def put_creator(b: CreatorIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if not creator_allowed(db, u): raise HTTPException(403, "A creator profile needs a professional account. Switch it in Account mode.")
    import re
    links = [x.strip() for x in b.links if x.strip()]
    if len(links) > _links_max(db, u): raise HTTPException(400, f"Up to {_links_max(db, u)} links")
    if any(not re.match(URL, x) for x in links): raise HTTPException(400, "Links must start with https://")
    if b.avatar:
        from .routes_uploads import media_for
        mf = media_for(db, b.avatar)
        if not mf or mf.owner_id != u.id: raise HTTPException(400, "Use a photo you uploaded")
    v = _get(db, u.id)
    v["creator"] = {"name": (b.name or "").strip() or None, "bio": b.bio.strip(), "avatar": b.avatar, "links": links, "category": b.category}
    from .kvutil import kv_put
    kv_put(db, NS, u.id, v); audit(db, u.handle, "identity.creator", b.category); db.commit()
    return view(db, u)

class ActiveIn(BaseModel): active: str = Field(pattern="^(personal|creator)$")

@router.put("/me/identity/active")
def put_active(b: ActiveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); v = _get(db, u.id)
    if b.active == "creator":
        if not creator_allowed(db, u): raise HTTPException(403, "A creator profile needs a professional account. Switch it in Account mode.")
        if not v.get("creator"): raise HTTPException(400, "Set up your creator profile first")
    v["active"] = b.active; v["changedAt"] = M.now_ms()
    from .kvutil import kv_put
    kv_put(db, NS, u.id, v); audit(db, u.handle, "identity.active", b.active); db.commit()
    return view(db, u)

def overlay(db: Session, viewer: M.User, t: M.User, d: dict) -> dict:
    """A profile header (creator_json shape) as others see it: the creator name, bio, photo, links and category while that view is active.
    Unchanged while features.multiIdentity is off for the viewer. One kv read (the account-mode read only when creator is active).
    For one profile header at a time, not for every row of a list."""
    from .realtime import feature
    if not feature(db, viewer, "multiIdentity"): return d
    v = _get(db, t.id)
    if v.get("active") != "creator" or not v.get("creator") or active(db, t, v) != "creator": return d
    c = _creator(db, t, v["creator"], t.id == viewer.id)
    return {**d, "name": c["name"], "bio": c["bio"], "avatar": c["avatar"] or d.get("avatar"), "links": c["links"], "category": c["category"], "identity": "creator"}

@router.get("/users/{handle}/identity")
def theirs(handle: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only the presentation the person has active now; blocks and gone accounts answer 404 like the profile itself."""
    _on(db, u)
    from .v2common import find_by_handle, blocked_between
    from .leaving import hidden_from
    t = find_by_handle(db, handle) or db.get(M.User, handle[:40])   # a handle, or the id the profile screen has
    if not t or t.suspended or (t.settings or {}).get("deletedAt") or hidden_from(u, t) or (t.id != u.id and blocked_between(db, u.id, t.id)):
        raise HTTPException(404, "Not found")
    a = active(db, t)
    return {"handle": t.handle, "active": a, **(_creator(db, t, _get(db, t.id)["creator"], t.id == u.id) if a == "creator" else _personal(t))}
