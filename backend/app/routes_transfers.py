"""Folder / multi-file transfers (HGV2-16 "Transfer Passport", vlq #167). A transfer is a manifest of files with safe relative
paths; each file is an ordinary resumable upload (PUT /uploads/{id}/chunk … POST /uploads/{id}/complete), so pause/resume,
checksums, type checks, archive checks, EXIF strip, scanning and S3 storage all apply unchanged. The whole folder's size is
checked against the account's per-file cap and storage quota up front, then reserved by the upload sessions.

  POST   /transfers                {name, files: [{path, size, sha256?}]}  → {id, files: [{path, uploadId, chunkSize}]}
  GET    /transfers/{id}           progress per file, done files carry their /media url; checksum receipt when complete
  DELETE /transfers/{id}           cancel: unfinished uploads are dropped (finished files stay yours)
  GET    /transfers                the person's own transfers, newest first (for the Hush screen)
  GET    /me/transfer-limits       {tier, fileCap, quota, used, reserved, available}
State: kv ns "transfer" (key = id). No migration.
Switch features.fileTransfers (OFF, register row N12): while off the /transfers routes answer 404. A done file's "view" link opens for
viewSec seconds and for anyone who holds it; a new one is made on every read. /me/transfer-limits stays as it was (it only reads limits).
"""
import posixpath, secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit

from .config_resolver import BASE
from .feature_registry import META
router = APIRouter()
NS = "transfer"
BASE["features"].setdefault("fileTransfers", False); META["fileTransfers"] = ("hush", "vibeloop10", "normal", [])

def _on(db: Session, u: M.User):
    from .realtime import feature
    if feature(db, u, "fileTransfers") is not True: raise HTTPException(404, "Not available")
MAX_FILES = 5000   # ceiling of the admin key limits.transferMaxFiles (default 500, R96)


class FileIn(BaseModel):
    path: str = Field(min_length=1, max_length=400); size: int = Field(gt=0); sha256: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$")

class TransferIn(BaseModel):
    name: str = Field(min_length=1, max_length=120); files: list[FileIn] = Field(min_length=1, max_length=MAX_FILES)


def safe_path(p: str) -> str | None:
    """Normalised relative path, or None if it escapes the folder / is absolute / has control characters."""
    p = p.replace("\\", "/").strip()
    if not p or p.startswith("/") or (len(p) > 1 and p[1] == ":") or any(ord(c) < 32 for c in p): return None
    n = posixpath.normpath(p)
    if n in (".", "") or n.startswith("../") or n == ".." or "/../" in f"/{n}/": return None
    return n


@router.get("/me/transfer-limits")
def limits(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import transfer_limits as TL
    return TL.caps(db, u)

@router.post("/transfers")
def create(b: TransferIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from . import transfer_limits as TL
    from .routes_uploads import ALLOWED, ext_of, new_part, PART_DIR, CHUNK
    from .user_app import setting
    most = max(1, min(int(setting(db, "limits.transferMaxFiles", u) or 500), MAX_FILES))
    if len(b.files) > most: raise HTTPException(400, f"A transfer can hold up to {most} files")
    paths, seen = [], set()
    for f in b.files:
        sp = safe_path(f.path)
        if not sp: raise HTTPException(400, f"Unsafe path: {f.path[:80]}")
        if sp.lower() in seen: raise HTTPException(400, f"Listed twice: {sp}")
        if ext_of(sp) not in ALLOWED: raise HTTPException(415, f"This file type isn't allowed: {sp}")
        seen.add(sp.lower()); paths.append(sp)
    db.execute(select(M.User.id).where(M.User.id == u.id).with_for_update())   # serialise reservations for this account
    c = TL.caps(db, u)
    for f, sp in zip(b.files, paths):
        if f.size > c["fileCap"]: raise HTTPException(413, f"{sp} is larger than your {c['fileCap'] // TL.MB:,} MB per-file limit")
    TL.check(db, u, sum(f.size for f in b.files), PART_DIR)                    # whole folder vs quota + disk, before anything starts
    tid = "tr_" + secrets.token_hex(8); files = []
    for f, sp in zip(b.files, paths):
        ext = ext_of(sp); kind, mime, _ = ALLOWED[ext]
        s = M.UploadSession(owner_id=u.id, filename=posixpath.basename(sp)[:200], ext=ext, mime=mime, kind=kind, size=f.size, sha256=(f.sha256 or "").lower() or None)
        db.add(s); db.flush(); new_part(s.id)
        files.append({"path": sp, "size": f.size, "sha256": (f.sha256 or "").lower() or None, "uploadId": s.id})
    db.add(M.KV(ns=NS, key=tid, value={"owner": u.id, "name": b.name.strip(), "files": files, "at": M.now_ms(), "cancelled": False}))
    audit(db, u.handle, "transfer.create", f"{tid} files={len(files)} bytes={sum(f.size for f in b.files)}"); db.commit()
    return {"id": tid, "name": b.name.strip(), "chunkSize": CHUNK, "files": [{"path": x["path"], "uploadId": x["uploadId"], "size": x["size"]} for x in files]}

def _mine(db: Session, u: M.User, tid: str) -> M.KV:
    r = db.get(M.KV, (NS, tid))
    if not r or (r.value or {}).get("owner") != u.id: raise HTTPException(404, "Transfer not found")
    return r

@router.get("/transfers")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["owner"].as_string() == u.id)).all()
    rows = sorted(rows, key=lambda r: -int((r.value or {}).get("at") or 0))[:30]
    return {"items": [{k: s[k] for k in ("id", "at", "name", "cancelled", "doneFiles", "totalFiles", "receivedBytes", "totalBytes", "complete")} for s in (_status(db, u, r.key) for r in rows)]}

@router.get("/transfers/{tid}")
def status(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return _status(db, u, tid)

def _status(db: Session, u: M.User, tid: str) -> dict:
    t = dict(_mine(db, u, tid).value); out, done_n = [], 0
    for f in t["files"]:
        s = db.get(M.UploadSession, f["uploadId"])
        st = {"path": f["path"], "size": f["size"], "uploadId": f["uploadId"], "received": s.received if s else 0, "done": bool(s and s.done)}
        if s and s.done and s.media_id:
            mf = db.get(M.MediaFile, s.media_id)
            st.update(url=f"/media/{s.media_id}.{s.ext}", view=__import__("app.media_links", fromlist=["link"]).link(db, f"/media/{s.media_id}.{s.ext}", u.id), sha256=(mf.sha256 if mf else None)); done_n += 1
        elif not s: st["dropped"] = True
        out.append(st)
    complete = done_n == len(t["files"])
    from .media_links import PRIVATE_TTL_SEC
    res = {"id": tid, "at": t.get("at"), "viewSec": PRIVATE_TTL_SEC, "name": t["name"], "cancelled": t.get("cancelled", False), "files": out, "doneFiles": done_n, "totalFiles": len(out),
           "receivedBytes": sum(x["received"] for x in out), "totalBytes": sum(x["size"] for x in out), "complete": complete}
    if complete:   # checksum receipt: what arrived, byte for byte (sha256 of the original bytes as received, before any metadata strip)
        res["receipt"] = {"name": t["name"], "files": [{"path": x["path"], "size": x["size"], "sha256": x.get("sha256")} for x in out], "at": M.now_ms()}
    return res

@router.delete("/transfers/{tid}")
def cancel(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_uploads import drop
    r = _mine(db, u, tid); t = dict(r.value); dropped = 0
    for f in t["files"]:
        s = db.get(M.UploadSession, f["uploadId"])
        if s and not s.done: drop(db, s); dropped += 1
    r = db.get(M.KV, (NS, tid)); r.value = {**t, "cancelled": True}
    audit(db, u.handle, "transfer.cancel", f"{tid} dropped={dropped}"); db.commit()
    return {"id": tid, "cancelled": True, "dropped": dropped}
