"""UX 52 (admin): big files are made in the background. A staff member starts one, keeps working, and sees "Ready to download" or "Try again".
The file is the answer of the same admin address the page downloads from, asked again as the same staff member from the same place, so every
right, limit and audit line of that address applies as it always does. Only GET addresses under /admin/ that give a file.
Kept short: a file goes after an hour (the "exports" cleanup in the jobs runner, and on every read). Only the one who made it can download it.
KV ns "admin_export" holds the job, "admin_export_file" the file. The sign-in used to ask again stays in this process's memory only and is
never stored. The maker says "still working" every BEAT_S seconds, so any server process can tell a long job from one whose server stopped
(that one says "Try again"). Staff tool only, people never see it: no switch.
  POST /admin/exports {path, name} · GET /admin/exports · GET /admin/exports/{id}/file · DELETE /admin/exports/{id}"""
import base64, logging, re, secrets, threading
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M
from .db import SessionLocal, get_db
from .kvutil import kv_put
from .perms import perm
from .security import audit

router = APIRouter(tags=["admin"])
log = logging.getLogger("vibeloop.exports")
NS, FILES = "admin_export", "admin_export_file"
KEEP_MS = 3_600_000          # an hour
MOST_BYTES = 20 * 1024 * 1024
AT_ONCE = 3                  # files one staff member may have in the making
BEAT_S, LOST_MS = 20, 90_000      # how often the maker says it still works, and after how long without a word its server has stopped
_threads: list[threading.Thread] = []


class ExportIn(BaseModel):
    path: str = Field(min_length=8, max_length=1000)
    name: str = Field(min_length=1, max_length=120)


def _safe_name(n: str) -> str: return (re.sub(r"[^A-Za-z0-9._-]+", "-", n).strip("-.") or "file")[:120]


def _ok_path(p: str) -> bool:
    return p.startswith("/admin/") and not p.startswith("/admin/exports") and ".." not in p and "\\" not in p and "#" not in p and not re.search(r"[\r\n\s]", p)


def _mine(db: Session, uid: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["by"].as_string() == uid)))


def sweep(db: Session) -> int:
    """Files older than an hour go, with their job. Also jobs left 'working' by a server that stopped (they say Try again)."""
    now = M.now_ms(); gone = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS)).all():
        v = r.value or {}
        if now - int(v.get("at", 0)) > KEEP_MS:
            db.execute(delete(M.KV).where(M.KV.ns == FILES, M.KV.key == r.key)); db.delete(r); gone += 1
        elif v.get("status") == "working" and now - int(v.get("beat") or v.get("at", 0)) > LOST_MS:
            r.value = {**v, "status": "failed", "error": "The server restarted while it was being made."}
    db.commit(); return gone


def sweep_loop(stop):
    while not stop.wait(600):
        try:
            with SessionLocal() as db: sweep(db)
        except Exception: log.exception("exports sweep failed")


def _finish(jid: str, file: dict | None = None, **v) -> None:
    """The job and its file together. Removed while it was being made: nothing is kept."""
    with SessionLocal() as db:
        r = db.get(M.KV, (NS, jid), with_for_update=True)
        if r:
            if file: kv_put(db, FILES, jid, file)
            r.value = {**(r.value or {}), "error": None, **v, "doneAt": M.now_ms()}
        db.commit()


def _beat(jid: str) -> None:
    try:
        with SessionLocal() as db:
            r = db.get(M.KV, (NS, jid), with_for_update=True)
            if r and (r.value or {}).get("status") == "working": r.value = {**r.value, "beat": M.now_ms()}
            db.commit()
    except Exception as e: log.warning("export %s could not say it still works (%s)", jid, type(e).__name__)


def run(jid: str, path: str, headers: dict, client: tuple[str, int]) -> None:
    """Asks the address again as the same staff member and keeps the answer. Never raises."""
    import asyncio, httpx
    from .main import app
    async def beats():
        while True: await asyncio.sleep(BEAT_S); await asyncio.to_thread(_beat, jid)
    async def ask():
        still = asyncio.create_task(beats())
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=client, raise_app_exceptions=False), base_url="http://admin-export") as c:
                return await c.get(path, headers=headers, timeout=900)
        finally: still.cancel()
    try:
        r = asyncio.run(ask())
        if r.status_code != 200:
            d = None
            try: d = r.json().get("detail")
            except Exception: pass
            need = isinstance(d, dict) and d.get("code") == "step_up_required"
            msg = "This file asks you to confirm it's you: use Download now." if need else (d if isinstance(d, str) else (d or {}).get("message") if isinstance(d, dict) else None) or f"The file could not be made ({r.status_code})."
            return _finish(jid, status="failed", error=str(msg)[:300], direct=need)
        body = r.content
        if len(body) > MOST_BYTES: return _finish(jid, status="failed", error="Too big to keep for later: use Download now.", direct=True)
        _finish(jid, {"b64": base64.b64encode(body).decode(), "type": r.headers.get("content-type", "application/octet-stream")[:100]}, status="ready", size=len(body))
    except Exception as e:
        log.warning("export %s failed (%s)", jid, type(e).__name__); _finish(jid, status="failed", error="The file could not be made. Try again.")


@router.post("/admin/exports")
def start(b: ExportIn, request: Request, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    if not _ok_path(b.path): raise HTTPException(400, "Only admin files can be made here")
    sweep(db)
    if sum(1 for r in _mine(db, a.id) if (r.value or {}).get("status") == "working") >= AT_ONCE: raise HTTPException(429, "Three files are already being made: wait for one to finish")
    jid = secrets.token_hex(10); name = _safe_name(b.name)
    db.add(M.KV(ns=NS, key=jid, value={"by": a.id, "path": b.path, "name": name, "status": "working", "at": M.now_ms()}))
    audit(db, a.handle, "export.start", f"{name} {b.path.split('?')[0]}"[:300]); db.commit()      # not what was searched for: it can hold a phone number
    headers = {k: v for k, v in request.headers.items() if k in ("authorization", "x-step-up", "x-forwarded-for", "user-agent")}
    client = (request.client.host, 0) if request.client else ("127.0.0.1", 0)
    t = threading.Thread(target=run, args=(jid, b.path, headers, client), daemon=True, name=f"export-{jid}")
    _threads[:] = [x for x in _threads if x.is_alive()] + [t]; t.start()
    return {"id": jid, "status": "working", "name": name}


def _row(r: M.KV) -> dict:
    v = r.value or {}
    return {"id": r.key, "name": v.get("name"), "status": v.get("status"), "at": v.get("at"), "doneAt": v.get("doneAt"), "size": v.get("size"), "error": v.get("error"),
            "direct": bool(v.get("direct")), "path": v.get("path"), "until": int(v.get("at", 0)) + KEEP_MS}


@router.get("/admin/exports")
def mine(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    sweep(db)
    return sorted((_row(r) for r in _mine(db, a.id)), key=lambda x: -(x["at"] or 0))[:20]


def _own(db: Session, a: M.User, jid: str) -> M.KV:
    r = db.get(M.KV, (NS, jid))
    if not r or (r.value or {}).get("by") != a.id or M.now_ms() - int((r.value or {}).get("at", 0)) > KEEP_MS: raise HTTPException(404, "Not found")      # someone else's file is never named
    return r


@router.get("/admin/exports/{jid}/file")
def file(jid: str, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    r = _own(db, a, jid); f = db.get(M.KV, (FILES, jid))
    if (r.value or {}).get("status") != "ready" or not f: raise HTTPException(409, "Not ready yet")
    audit(db, a.handle, "export.download", f"{r.value.get('name')}"[:300]); db.commit()
    return Response(base64.b64decode(f.value["b64"]), media_type=f.value.get("type") or "application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{r.value.get("name")}"', "Cache-Control": "no-store"})


@router.delete("/admin/exports/{jid}")
def remove(jid: str, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    r = _own(db, a, jid); name = (r.value or {}).get("name")
    db.execute(delete(M.KV).where(M.KV.ns == FILES, M.KV.key == jid)); db.delete(r); audit(db, a.handle, "export.remove", f"{name}"[:300]); db.commit(); return {"ok": True}
