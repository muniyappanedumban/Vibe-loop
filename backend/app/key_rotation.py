"""R97: the owner's re-encrypt job for a master-key rotation. Re-encrypts every stored "enc:" value (in text columns, and inside JSON)
under the current MASTER_KEY. Safe while the app is live (vibeloop2's read):
- rows are found in SQL (cast(column AS text) LIKE '%enc:%') and handled in batches of 500, each its own transaction;
- each row is re-read FOR UPDATE inside its batch and written back from that locked value, so nobody's change is lost;
- booked money (journal, ledger) is never rewritten;
- it runs in the background; the endpoint starts it and reports progress; it is idempotent, so a stopped run is simply started again.
Run it on staging first, after a fresh backup, on the owner's word.
  POST /admin/security/reencrypt   (owner only) start → {started} | {running}   (?wait=true runs it in the request: tests, one-off scripts)
  GET  /admin/security/reencrypt   (owner only) progress {state, rotated, unreadable, rows, tables, previousKey, error?}
The progress is in the database, because production runs several server processes. A run without a sign of life for STALE_MS counts as stopped."""
import os, threading
from fastapi import APIRouter, Depends
from sqlalchemy import JSON, String, Text, cast, select, update
from sqlalchemy.orm import Session
from . import models as M
from .crypto_store import PREFIX, rotate
from .db import Base, SessionLocal, get_db
from .kvutil import kv_lock
from .routes_roles import owner_only
from .security import audit
from .stepup import require_step_up as _stepup

router = APIRouter(tags=["security"])
SKIP = {"journal_entries", "journal_lines", "ledger_entries"}    # booked money is never rewritten (R67)
BATCH = 500
STATE = ("keyrotation", "state")
STALE_MS = 60 * 60_000     # one search through a very large table gives no sign of life


def _load(db: Session) -> dict:
    row = db.get(M.KV, STATE); v = dict(row.value) if row else {"state": "idle"}
    if v["state"] == "running" and M.now_ms() - v.get("at", 0) > STALE_MS: v["state"] = "stopped"
    return v


def _save(v: dict):
    with SessionLocal() as db: db.merge(M.KV(ns=STATE[0], key=STATE[1], value={**v, "at": M.now_ms()})); db.commit()


def _walk(v, stats):
    if isinstance(v, str) and v.startswith(PREFIX):
        r = rotate(v)
        if r is None: stats["unreadable"] += 1; return v
        stats["rotated"] += 1; return r
    if isinstance(v, dict): return {k: _walk(x, stats) for k, x in v.items()}
    if isinstance(v, list): return [_walk(x, stats) for x in v]
    return v


def reencrypt_all(stats: dict | None = None, beat=lambda: None) -> dict:
    stats = stats if stats is not None else {}
    stats.update({"rotated": 0, "unreadable": 0, "rows": 0, "tables": 0})
    for t in Base.metadata.sorted_tables:
        if t.name in SKIP: continue
        pk = list(t.primary_key.columns); cols = [c for c in t.c if isinstance(c.type, (String, Text, JSON)) and not c.primary_key]
        if not pk or not cols: continue
        touched = False
        for c in cols:
            with SessionLocal() as db:
                keys = [tuple(r) for r in db.execute(select(*pk).where(cast(c, Text).like(f"%{PREFIX}%")))]
            for i in range(0, len(keys), BATCH):
                with SessionLocal() as db:
                    for k in keys[i:i + BATCH]:
                        cond = [col == k[j] for j, col in enumerate(pk)]
                        val = db.execute(select(c).where(*cond).with_for_update()).scalar_one_or_none()   # the value as it is now, locked
                        if val is None: continue
                        new = _walk(val, stats)
                        if new != val: db.execute(update(t).where(*cond).values({c.name: new})); stats["rows"] += 1; touched = True
                    db.commit()
                beat()
        if touched: stats["tables"] += 1
    _files(stats, beat)
    return stats


def _files(stats: dict, beat=lambda: None) -> None:
    """R162: identity papers (trust.py) are files sealed with the same key, outside the database: each is rotated in place
    (a new file next to it, then an atomic replace), so removing MASTER_KEY_PREVIOUS after "0 left" never strands one."""
    from cryptography.fernet import InvalidToken
    from .crypto_store import fernet
    from .trust import BLOB_DIR
    stats.setdefault("files", 0)
    if not BLOB_DIR or not os.path.isdir(BLOB_DIR): return
    for name in os.listdir(BLOB_DIR):      # what an earlier run left half-done
        if name.endswith(".tmp"):
            try: os.remove(os.path.join(BLOB_DIR, name))
            except OSError: pass
    for name in sorted(os.listdir(BLOB_DIR)):
        p = os.path.join(BLOB_DIR, name)
        if not os.path.isfile(p) or name.endswith(".tmp"): continue
        with open(p, "rb") as f: old = f.read()
        try: new = fernet().rotate(old)
        except InvalidToken: stats["unreadable"] += 1; continue
        if new == old: continue
        tmp = p + ".tmp"; fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as f: f.write(new); f.flush(); os.fsync(f.fileno())
        if not os.path.exists(p): os.remove(tmp); continue      # erased (or the paper deleted) meanwhile: never written back (vibeloop5)
        os.replace(tmp, p); stats["files"] += 1; stats["rotated"] += 1; beat()


def _run(who: str) -> dict:
    st: dict = {"state": "running"}
    try:
        reencrypt_all(st, lambda: _save(st))
        with SessionLocal() as db: audit(db, who, "security.reencrypt", f"rotated {st['rotated']}, unreadable {st['unreadable']}, rows {st['rows']}"); db.commit()
        st["state"] = "done"
    except Exception as e:
        st.update({"state": "failed", "error": type(e).__name__})
    _save(st)
    return st


@router.post("/admin/security/reencrypt")
def start(wait: bool = False, a: M.User = Depends(owner_only), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change"))):
    kv_lock(db, *STATE, {"state": "idle"}); v = _load(db)
    if v["state"] == "running": return {"running": True, **v}
    db.merge(M.KV(ns=STATE[0], key=STATE[1], value={"state": "running", "at": M.now_ms()}))
    audit(db, a.handle, "security.reencrypt.start", "re-encrypt under the current key"); db.commit()
    if wait: return _run(a.handle)
    threading.Thread(target=_run, args=(a.handle,), daemon=True).start()
    return {"started": True}


@router.get("/admin/security/reencrypt")
def progress(a: M.User = Depends(owner_only), db: Session = Depends(get_db)):
    return {**_load(db), "previousKey": bool(os.environ.get("MASTER_KEY_PREVIOUS"))}
