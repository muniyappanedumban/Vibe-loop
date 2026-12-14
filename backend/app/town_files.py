"""L1246 Town file library (features.townFiles, OFF; limits.townFileMaxMb 25, 1-200): members share files (documents, PDFs and the like) into a Hood.
  GET    /towns/{tid}/files?before=&limit=   members: newest first, paged; files deleted or not cleared by moderation are left out, and (for everyone
                                             but moderators) files from people in a block with me
  POST   /towns/{tid}/files {url, name?}      members: their OWN upload, checked as a chat attachment (owner, never encrypted or view-once, the Hush
                                             section's cap, limits.fileMaxMB) plus limits.townFileMaxMb and a type check (no programs, scripts or web pages)
  GET    /towns/{tid}/files/{fid}             members: {url (signed, expiring), name, mime, size} to open it
  DELETE /towns/{tid}/files/{fid}             my own; the owner and admins remove any
Storage is KV (no migration): townfile "<tid>:<fid>" {town, by, url, name, size, mime, at}: goes with the person (erase_extra.BY_OWNER by; their files
go with them anyway) and is in their download (export_kv)."""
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
NS = "townfile"
URL = r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$"
REFUSED = ("application/x-msdownload", "application/x-msdos-program", "application/x-executable", "application/x-sh", "application/x-bat", "application/x-msi",
           "application/vnd.microsoft.portable-executable", "application/java-archive", "application/javascript", "text/javascript", "text/html", "application/xhtml+xml",
           "image/svg+xml", "application/x-apple-diskimage", "application/vnd.android.package-archive")
REFUSED_EXT = (".exe", ".bat", ".cmd", ".com", ".msi", ".sh", ".js", ".jar", ".apk", ".dmg", ".html", ".htm", ".svg", ".scr", ".ps1", ".vbs",
               ".hta", ".lnk", ".reg", ".wsf", ".pif", ".cpl", ".msix", ".appx", ".ipa", ".deb", ".pkg", ".xhtml", ".svgz")


def _on(db: Session, u: M.User) -> None: C.on(db, u, "townFiles", "The Hood file library")

def max_mb(db: Session, u: M.User) -> int: return C.limit(db, u, "limits.townFileMaxMb", 25, 1, 200)

def type_ok(mime: str, name: str) -> bool:
    m = (mime or "").lower().split(";")[0].strip(); n = (name or "").lower()
    return bool(m) and m not in REFUSED and not n.endswith(REFUSED_EXT)

def _json(r: M.KV, u: M.User, people: dict) -> dict:
    v = r.value; p = people.get(v.get("by"))
    return {"id": r.key.split(":", 1)[1], "name": v.get("name"), "size": v.get("size"), "mime": v.get("mime"), "at": v.get("at"), "mine": v.get("by") == u.id,
            "by": {"id": p.id, "name": p.name} if p else None}

def _row(db: Session, t: M.Town, fid: str) -> M.KV:
    r = db.get(M.KV, (NS, f"{t.id}:{fid[:20]}"))
    if not r or not isinstance(r.value, dict): raise HTTPException(404, "File not found")
    return r


@router.get("/towns/{tid}/files")
def files(tid: str, before: int | None = None, limit: int = Query(30, ge=1, le=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u)
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{t.id}:", autoescape=True))) if isinstance(r.value, dict)]
    away = C.hidden_from(db, u, mem, {r.value.get("by") for r in rows})
    rows = sorted([r for r in rows if r.value.get("by") not in away and (before is None or (r.value.get("at") or 0) < before)], key=lambda r: (-(r.value.get("at") or 0), r.key))
    out = []
    for r in rows:
        if len(out) >= limit: break
        if C.visible_file(db, r.value.get("url", "")): out.append(r)
    people = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_({r.value.get("by") for r in out})))} if out else {}
    items = [_json(r, u, people) for r in out]
    return {"items": items, "next": items[-1]["at"] if len(items) == limit else None, "maxMb": max_mb(db, u), "canRemoveAny": mem.role in C.STAFF}


class FileIn(BaseModel): url: str = Field(pattern=URL); name: str | None = Field(default=None, max_length=200)

@router.post("/towns/{tid}/files")
def share(tid: str, b: FileIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u); from .group_perms import need_post; need_post(db, t, mem, u); mf = C.own_file(db, u, b.url)
    name = (b.name or mf.name or b.url.split("/")[-1]).strip()[:200]
    if not type_ok(mf.mime, name) or not type_ok(mf.mime, mf.name or ""): raise HTTPException(400, "This type of file can't be shared here")
    from .transfer_limits import fits_section; fits_section(db, u, mf, "hush")          # as a chat attachment
    from .user_app import setting
    chat_mb = int(setting(db, "limits.fileMaxMB", u) or 25); mx = min(max_mb(db, u), chat_mb)
    if mf.size and mf.size > mx * 1024 * 1024: raise HTTPException(413, f"Files in a Hood must be {mx} MB or smaller")
    fid = "fl" + secrets.token_hex(6); now = M.now_ms()
    db.add(M.KV(ns=NS, key=f"{t.id}:{fid}", value={"town": t.id, "by": u.id, "url": b.url, "name": name, "size": mf.size, "mime": mf.mime, "at": now}))
    if t.open and not t.approval:      # a public Hood: its text is looked at as a channel message is (routes_chat.channel_send)
        from . import safety_words; safety_words.look(db, u, "hush", name, f"hood:{t.id}:{fid}")
    audit(db, u.handle, "town.file", f"{t.id} {fid}"); db.commit()
    return {"id": fid, "name": name, "size": mf.size, "mime": mf.mime, "at": now}


@router.get("/towns/{tid}/files/{fid}")
def open_file(tid: str, fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u); r = _row(db, t, fid); v = r.value
    if v.get("by") in C.hidden_from(db, u, mem, {v.get("by")}) or not C.visible_file(db, v.get("url", "")): raise HTTPException(404, "File not found")
    return {"url": C.signed(v["url"])["url"], "name": v.get("name"), "mime": v.get("mime"), "size": v.get("size")}


@router.delete("/towns/{tid}/files/{fid}")
def remove(tid: str, fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u); r = _row(db, t, fid)
    if r.value.get("by") != u.id and mem.role not in C.STAFF: raise HTTPException(403, "You can remove only your own files")
    db.delete(r); audit(db, u.handle, "town.file_delete", f"{t.id} {fid}"); db.commit(); return {"ok": True}


def forget_town(db: Session, tid: str) -> None:
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{tid}:", autoescape=True))): db.delete(r)
