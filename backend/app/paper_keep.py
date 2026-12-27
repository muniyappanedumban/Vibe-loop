"""Private papers of the shop (a supplier's bill, the file of an agreement): a photo or a PDF, encrypted in the same folder and with the same checks as the trust vault.
Never in the media library and never at an address of its own: each part opens its own files after its own question who may see them.
KV paper_keep {name} = {mime, at, by} while nothing uses it (a day), then {mime, at, ref}. A row that keeps a file stores its name in file_id."""
import os, secrets
from fastapi import HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import crypto_store as C, models as M, trust as T

NS, DAY = "paper_keep", 86_400_000
EXT = {"image/jpeg": "jpg", "image/png": "png", "application/pdf": "pdf"}


def put(db: Session, u: M.User, file: UploadFile) -> str:
    data = file.file.read(T.MAX_FILE + 1)
    if len(data) > T.MAX_FILE: raise HTTPException(413, "At most 10 MB")
    mime = T._sniff(data[:8])
    if mime not in EXT: raise HTTPException(400, "Only a JPEG or PNG photo, or a PDF")
    if mime == "application/pdf" and T.ACTIVE.search(data): raise HTTPException(400, "This PDF has a program or another file inside. Save it again as a plain PDF, or send a photo")
    sealed = C.fernet().encrypt(T.strip_meta(data, mime)); del data
    os.makedirs(T.BLOB_DIR, mode=0o700, exist_ok=True); name = secrets.token_hex(16)
    with os.fdopen(os.open(T._blob_path(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f: f.write(sealed)
    db.add(M.KV(ns=NS, key=name, value={"mime": mime, "at": M.now_ms(), "by": u.id})); db.flush(); return name


def attach(db: Session, u: M.User, name: str | None, ref: str) -> str | None:
    """A file this person just sent now belongs to `ref`. Nobody can name a file that is not theirs or is used already."""
    if not name: return None
    r = db.get(M.KV, (NS, name), with_for_update=True, populate_existing=True)
    if not r or r.value.get("by") != u.id: raise HTTPException(400, "Add the file again")
    r.value = {"mime": r.value["mime"], "at": r.value["at"], "ref": ref}; return name


def sealed_bytes(name: str) -> bytes:
    try:
        with open(T._blob_path(name), "rb") as f: return C.fernet().decrypt(f.read())
    except FileNotFoundError: raise HTTPException(410, "This file is not there any more")


def answer(db: Session, name: str, called: str) -> Response:
    """The file itself, for somebody the caller has just checked."""
    r = db.get(M.KV, (NS, name)); mime = (r.value if r else {}).get("mime") or "application/octet-stream"
    return Response(sealed_bytes(name), media_type=mime, headers={"X-Content-Type-Options": "nosniff", "Content-Disposition": f'attachment; filename="{called}.{EXT.get(mime, "bin")}"', "Cache-Control": "no-store"})


def ending(db: Session, name: str | None) -> str | None:
    """jpg, png or pdf, so that a phone names the file rightly."""
    r = db.get(M.KV, (NS, name)) if name else None; return EXT.get(r.value.get("mime"), "bin") if r else None


def drop(db: Session, name: str | None) -> None:
    if not name: return
    T._rm(name)
    if r := db.get(M.KV, (NS, name)): db.delete(r)


def sweep(db: Session) -> int:
    """Files somebody sent and then didn't use: gone after a day. The caller commits."""
    n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["by"].as_string().is_not(None), M.KV.value["at"].as_float() < M.now_ms() - DAY).limit(200)): drop(db, r.key); n += 1
    return n
