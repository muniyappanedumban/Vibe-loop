"""Draftbox: server-synced drafts for Drops, thoughts and Blinks, so a half-written post follows you to another device.

  GET    /me/drafts            newest first (≤ limit)
  PUT    /me/drafts/{id}       create or update. Send `baseVersion` (the version you last saw) to detect edits made on
                               another device: if the server copy is newer you get 409 with the current draft
                               (pass force=true to overwrite). Each save bumps `version`.
  DELETE /me/drafts/{id}
  PATCH  /me/drafts/{id}       {name}: its own name (features.draftsManage, OFF); "" takes it away. The version stays: nothing in it changed.
  POST   /me/drafts/{id}/copy  a second draft with the same content (features.draftsManage); the same limit as any new one

A Studio project (R135 3) is a draft of kind "studio": body {title, clips: [{url, start, end, ...}], ...}. GET /me/drafts?kind=studio lists them; the plain
list leaves them out, so an older app's Draftbox never shows one. They need features.studioJobs (OFF), have their own count, and every clip must be the person's own file.

Only already-uploaded media (/media/...) is synced; local files stay on the device that picked them.
Gate: features.drafts (FeatureGateMiddleware). Limits: limits.maxDrafts (default 50), 64 KB per draft body."""
import json, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, JSON, ForeignKey, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column, Session
from .config_resolver import BASE
from .db import Base, get_db
from .feature_registry import META
from . import models as M
from .security import current_user

router = APIRouter()
BASE["features"].setdefault("draftsManage", False); META.setdefault("draftsManage", ("glow", "vibeloop7", "normal", ["drafts"]))      # R187 §17: name and copy a draft, OFF
MAX_BODY = 64 * 1024
MAX_PROJECT = 256 * 1024      # a project of the joined editor holds every cut, caption and sound
ID_RE = re.compile(r"^[\w-]{3,40}$")


class Draft(Base):
    __tablename__ = "drafts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10), default="post")  # post | thought | story
    title: Mapped[str] = mapped_column(String(120), default="")
    body: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[int] = mapped_column(Integer, default=1)
    device: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    updated_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)


def dj(d: Draft, db: Session | None = None) -> dict:
    from .media_links import view
    return {"id": d.id, "kind": d.kind, "title": d.title, "body": d.body, "view": view(db, d.body, d.user_id) if db is not None else {}, "version": d.version, "device": d.device, "createdAt": d.created_at, "updatedAt": d.updated_at}

def max_drafts(db: Session, u: M.User) -> int:
    from .user_app import setting
    try: return max(1, min(500, int(setting(db, "limits.maxDrafts", u) or 50)))
    except Exception: return 50


class TextChange(BaseModel):
    """Send only the change (Handy answers, OFF): where it starts, how many signs go, what comes in their place, and how long the text was."""
    at: int = Field(ge=0); cut: int = Field(ge=0); put: str = Field(max_length=MAX_BODY); was: int = Field(ge=0)


class DraftIn(BaseModel):
    kind: Literal["post", "thought", "story", "studio"] = "post"
    body: dict = Field(default_factory=dict)
    baseVersion: int | None = Field(default=None, ge=0)
    force: bool = False
    device: str = Field(default="", max_length=80)
    textChange: TextChange | None = None


def _whole(old: dict, body: dict, c: TextChange) -> dict:
    """The saved words with this change in them. 422: the words here are not the ones the phone changed, so it sends all of them."""
    had = old.get("text") if isinstance(old.get("text"), str) else ""
    if len(had) != c.was or c.at + c.cut > c.was: raise HTTPException(422, "The saved text is another one. Send all of it")
    return {**body, "text": had[:c.at] + c.put + had[c.at + c.cut:]}


def _clean(body: dict) -> tuple[dict, str]:
    """Keep the body small and portable: drop device-local file URIs, cap size, derive a title."""
    from .media_links import plain
    b = dict(body)
    if isinstance(b.get("mediaUrl"), str): b["mediaUrl"] = plain(b["mediaUrl"])
    if isinstance(b.get("media"), list): b["media"] = [{**m, "url": plain(m.get("url"))} if isinstance(m, dict) else m for m in b["media"]]
    for k in ("mediaUrl",):
        if isinstance(b.get(k), str) and not b[k].startswith("/media/"): b.pop(k)
    if isinstance(b.get("media"), list): b["media"] = [m for m in b["media"] if isinstance(m, dict) and str(m.get("url", "")).startswith("/media/")][:20]
    if isinstance(b.get("clips"), list): b["clips"] = [{**c, "url": plain(c.get("url"))} for c in b["clips"] if isinstance(c, dict)][:200]
    raw = json.dumps(b, ensure_ascii=False)
    if len(raw.encode()) > (MAX_PROJECT if b.get("v") == 2 else MAX_BODY): raise HTTPException(413, "This project is too big. Make a second one for the rest" if b.get("v") == 2 else "Draft is too large (64 KB max)")
    title = str(b.get("draftName") or b.get("text") or b.get("caption") or b.get("title") or "").strip().replace("\n", " ")[:120]
    return b, title


def _studio(db: Session, u: M.User, body: dict):
    """Refused, never quietly dropped: a project that lost a clip would open broken."""
    from .realtime import feature
    if not feature(db, u, "studioJobs"): raise HTTPException(404, "Not available")
    urls = [c.get("url") for c in body.get("clips") or []]
    if body.get("v") == 2:
        if feature(db, u, "studioProjects") is not True: raise HTTPException(404, "Not available")
        urls += [f.get("url") if isinstance(f, dict) else None for f in body.get("files") or []] + [i["src"] for t in body.get("tracks") or [] if isinstance(t, dict) for i in t.get("items") or [] if isinstance(i, dict) and i.get("src")]
    ids = {x[7:].split(".")[0] for x in urls if isinstance(x, str) and x.startswith("/media/")}
    if any(not isinstance(x, str) or not x.startswith("/media/") for x in urls): raise HTTPException(400, "Upload every clip before saving the project")
    mine = set(db.scalars(select(M.MediaFile.id).where(M.MediaFile.id.in_(ids), M.MediaFile.owner_id == u.id))) if ids else set()
    if ids - mine: raise HTTPException(404, "Only your own videos and audio can be used")


@router.get("/me/drafts")
def list_drafts(limit: int = Query(50, ge=1, le=200), kind: Literal["studio"] | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Draft).where(Draft.user_id == u.id, Draft.kind == "studio" if kind else Draft.kind != "studio").order_by(Draft.updated_at.desc()).limit(limit)).all()
    return {"items": [dj(d, db) for d in rows], "max": max_drafts(db, u)}


@router.put("/me/drafts/{did}")
def save_draft(did: str, b: DraftIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not ID_RE.match(did): raise HTTPException(400, "Invalid draft id")
    body, title = _clean(b.body)
    if b.kind == "studio": _studio(db, u, body)
    d = db.get(Draft, did, with_for_update=True)      # two devices at once: the second sees the first one's version
    if d and d.user_id != u.id: raise HTTPException(404, "Draft not found")
    if d and (d.kind == "studio") != (b.kind == "studio"): raise HTTPException(409, "This ID is already used")
    if b.textChange is not None and not (d and b.baseVersion is not None and b.baseVersion < d.version):      # changed elsewhere meanwhile: said below, as always
        if not d or b.kind == "studio" or b.baseVersion != d.version: raise HTTPException(422, "The saved text is another one. Send all of it")
        body, title = _clean(_whole(d.body or {}, b.body, b.textChange))
    if d and isinstance(named := (d.body or {}).get("draftName"), str) and "draftName" not in body:      # the composer doesn't know the name: it stays
        body, title = _clean({**body, "draftName": named})
    if d:
        if b.baseVersion is not None and b.baseVersion < d.version and not b.force:
            return JSONResponse({"detail": "This draft was changed on another device", "current": dj(d, db)}, status_code=409)
        if b.kind == "studio":
            from .studio_project import keep
            keep(db, d)
        d.kind, d.body, d.title, d.version, d.updated_at, d.device = b.kind, body, title, d.version + 1, M.now_ms(), b.device
    else:
        n = db.scalar(select(func.count()).select_from(Draft).where(Draft.user_id == u.id, (Draft.kind == "studio") == (b.kind == "studio"))) or 0
        if n >= (mx := max_drafts(db, u)): raise HTTPException(409, f"You can keep up to {mx} drafts — publish or delete some first")
        d = Draft(id=did, user_id=u.id, kind=b.kind, body=body, title=title, device=b.device); db.add(d)
        try: db.flush()
        except IntegrityError: db.rollback(); return save_draft(did, b, u, db)      # saved on another device at this moment: now it is there
    db.commit(); return dj(d, db)


def _mine(db: Session, u: M.User, did: str) -> Draft:
    from .realtime import feature
    if feature(db, u, "draftsManage") is not True: raise HTTPException(404, "Not available")
    d = db.get(Draft, did[:40], with_for_update=True)
    if not d or d.user_id != u.id: raise HTTPException(404, "Draft not found")
    return d


class NameIn(BaseModel): name: str = Field(max_length=80)


@router.get("/me/drafts/{did}")
def one_draft(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One draft: opening a film needs no list of all of them."""
    d = db.get(Draft, did[:40])
    if not d or d.user_id != u.id: raise HTTPException(404, "Draft not found")
    return dj(d, db)


@router.patch("/me/drafts/{did}")
def rename_draft(did: str, b: NameIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    d = _mine(db, u, did); name = " ".join(b.name.split()); body = {k: v for k, v in (d.body or {}).items() if k != "draftName"}
    d.body, d.title = _clean({**body, "draftName": name} if name else body); db.commit(); return dj(d, db)


@router.post("/me/drafts/{did}/copy")
def copy_draft(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    import secrets
    d = _mine(db, u, did); body = dict(d.body or {})
    if isinstance(body.get("draftName"), str): body["draftName"] = f"{body['draftName'][:73]} (copy)"
    return save_draft(f"dr_{secrets.token_hex(8)}", DraftIn(kind=d.kind, body=body, device=d.device), u, db)


@router.delete("/me/drafts/{did}")
def delete_draft(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    d = db.get(Draft, did[:40])
    if not d or d.user_id != u.id: raise HTTPException(404, "Draft not found")
    if d.kind == "studio":
        from .studio_project import forget
        forget(db, d.id)
    db.delete(d); db.commit(); return {"ok": True}
