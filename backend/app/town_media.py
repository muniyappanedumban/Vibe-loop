"""L120 Town detail: a cover picture and a media tab (features.townMedia, OFF). The Hood rules (hood_plus "hoodrules") are left as they are.
  GET    /towns/{tid}/cover                  anyone who can see the Hood: {url (signed, expiring), at} or {url: null}
  PUT    /towns/{tid}/cover {url}            owner and admins: their OWN uploaded image (never someone else's, never held or blocked by the safety check)
  DELETE /towns/{tid}/cover                  owner and admins
  GET    /towns/{tid}/media?before=&limit=   members: photos and videos shared into the Hood, newest first, paged (before = the last item's at).
                                             Left out: files deleted or not cleared by moderation, and (for everyone but moderators) people in a block with me.
  POST   /towns/{tid}/media {url, caption?}  members: their OWN uploaded photo or video
  DELETE /towns/{tid}/media/{mid}            my own, or the owner, admins and moderators
Town messages carry text only, so the tab lists what members share into it. Storage is KV (no migration): towncover "<tid>" {url, by, at},
townmedia "<tid>:<mid>" {town, by, url, kind, caption, at}: both go with the person (erase_extra.BY_OWNER by; their files go with them anyway) and are in their download."""
import secrets
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit
from . import town_common as C

router = APIRouter(tags=["towns"])
COVER, NS = "towncover", "townmedia"
URL = r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$"


def _on(db: Session, u: M.User) -> None: C.on(db, u, "townMedia", "Hood photos")


@router.get("/towns/{tid}/cover")
def cover(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_chat import get_town
    t, _ = get_town(db, tid, u)
    if db.get(M.TownBan, (t.id, u.id)): raise HTTPException(403, "You can't see this Hood")
    r = db.get(M.KV, (COVER, t.id)); v = r.value if r and isinstance(r.value, dict) else {}
    if not v.get("url") or not C.visible_file(db, v["url"]): return {"url": None}
    return {"url": C.signed(v["url"])["url"], "at": v.get("at")}


class CoverIn(BaseModel): url: str = Field(pattern=URL)

@router.put("/towns/{tid}/cover")
def set_cover(tid: str, b: CoverIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, _ = C.staff(db, tid, u); mf = C.own_file(db, u, b.url)
    if mf.kind != "image" or not (mf.mime or "").startswith("image/"): raise HTTPException(400, "A cover is a picture")
    db.merge(M.KV(ns=COVER, key=t.id, value={"url": b.url, "by": u.id, "at": M.now_ms()})); audit(db, u.handle, "town.cover", t.id); db.commit()
    return cover(tid, u, db)

@router.delete("/towns/{tid}/cover")
def drop_cover(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, _ = C.staff(db, tid, u)
    if (r := db.get(M.KV, (COVER, t.id))): db.delete(r)
    audit(db, u.handle, "town.cover_remove", t.id); db.commit(); return {"url": None}


@router.get("/towns/{tid}/media")
def media(tid: str, before: int | None = None, limit: int = Query(30, ge=1, le=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u)
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{t.id}:", autoescape=True))) if isinstance(r.value, dict)]
    away = C.hidden_from(db, u, mem, {r.value.get("by") for r in rows})
    rows = sorted([r for r in rows if r.value.get("by") not in away and (before is None or (r.value.get("at") or 0) < before)], key=lambda r: (-(r.value.get("at") or 0), r.key))
    out = []
    for r in rows:
        if len(out) >= limit: break
        v = r.value
        if not C.visible_file(db, v.get("url", "")): continue          # deleted, or held / blocked by moderation
        out.append({"id": r.key.split(":", 1)[1], "kind": v.get("kind"), "url": C.signed(v["url"])["url"], "caption": v.get("caption") or "", "at": v.get("at"), "mine": v.get("by") == u.id})
    return {"items": out, "next": out[-1]["at"] if len(out) == limit else None, "canRemoveAny": mem.role in C.MODS}


class MediaIn(BaseModel): url: str = Field(pattern=URL); caption: str = Field(default="", max_length=200)

@router.post("/towns/{tid}/media")
def share(tid: str, b: MediaIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u); from .group_perms import need_post; need_post(db, t, mem, u); mf = C.own_file(db, u, b.url)
    if mf.kind not in ("image", "video") or not (mf.mime or "").startswith(("image/", "video/")): raise HTTPException(400, "Only photos and videos go in the media tab")
    mid = "md" + secrets.token_hex(6); now = M.now_ms()
    db.add(M.KV(ns=NS, key=f"{t.id}:{mid}", value={"town": t.id, "by": u.id, "url": b.url, "kind": mf.kind, "caption": b.caption.strip(), "at": now}))
    if t.open and not t.approval:      # a public Hood: its text is looked at as a channel message is (routes_chat.channel_send)
        from . import safety_words; safety_words.look(db, u, "hush", b.caption.strip(), f"hood:{t.id}:{mid}")
    audit(db, u.handle, "town.media", f"{t.id} {mid}"); db.commit()
    return {"id": mid, "kind": mf.kind, "at": now}


@router.delete("/towns/{tid}/media/{mid}")
def remove(tid: str, mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u)
    r = db.get(M.KV, (NS, f"{t.id}:{mid[:20]}"))
    if not r: raise HTTPException(404, "Not found")
    if (r.value or {}).get("by") != u.id and mem.role not in C.MODS: raise HTTPException(403, "You can remove only what you shared")
    db.delete(r); audit(db, u.handle, "town.media_delete", f"{t.id} {mid}"); db.commit(); return {"ok": True}


def forget_town(db: Session, tid: str) -> None:
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{tid}:", autoescape=True))): db.delete(r)
    if (r := db.get(M.KV, (COVER, tid))): db.delete(r)
