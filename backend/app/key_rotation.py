"""R97: the owner's re-encrypt job for a master-key rotation. Re-encrypts every stored "enc:" value (in text columns, and inside JSON)
under the current MASTER_KEY. Safe while the app is live (vibeloop2's read):
- rows are found in SQL (cast(column AS text) LIKE '%enc:%') and handled in batches of 500, each its own transaction;
- each row is re-read FOR UPDATE inside its batch and written back from that locked value, so nobody's change is lost;
- booked money (journal, ledger) is never rewritten;
- it runs in the background; the endpoint starts it and reports progress; it is idempotent, so a stopped run is simply started again.
Run it on staging first, after a fresh backup, on the owner's word.
  POST /admin/security/reencrypt   (owner only) start → {started} | {running}   (?wait=true runs it in the request: tests, one-off scripts)
  GET  /admin/security/reencrypt   (owner only) progress {state, rotated, unreadable, rows, tables, error?}"""
import threading
from fastapi import APIRouter, Depends
from sqlalchemy import JSON, String, Text, cast, select, update
from sqlalchemy.orm import Session
from . import models as M
from .crypto_store import PREFIX, rotate
from .db import Base, SessionLocal, get_db
from .routes_roles import owner_only
from .security import audit

router = APIRouter(tags=["security"])
SKIP = {"journal_entries", "journal_lines", "ledger_entries"}    # booked money is never rewritten (R67)
BATCH = 500
_state: dict = {"state": "idle"}
_lock = threading.Lock()


def _walk(v, stats):
    if isinstance(v, str) and v.startswith(PREFIX):
        r = rotate(v)
        if r is None: stats["unreadable"] += 1; return v
        stats["rotated"] += 1; return r
    if isinstance(v, dict): return {k: _walk(x, stats) for k, x in v.items()}
    if isinstance(v, list): return [_walk(x, stats) for x in v]
    return v


def reencrypt_all(stats: dict | None = None) -> dict:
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
        if touched: stats["tables"] += 1
    return stats


def _run(who: str):
    try:
        s = reencrypt_all(_state)
        with SessionLocal() as db: audit(db, who, "security.reencrypt", f"rotated {s['rotated']}, unreadable {s['unreadable']}, rows {s['rows']}"); db.commit()
        _state["state"] = "done"
    except Exception as e:
        _state.update({"state": "failed", "error": type(e).__name__})


@router.post("/admin/security/reencrypt")
def start(wait: bool = False, a: M.User = Depends(owner_only), db: Session = Depends(get_db)):
    with _lock:
        if _state.get("state") == "running": return {"running": True, **_state}
        _state.clear(); _state["state"] = "running"
    audit(db, a.handle, "security.reencrypt.start", "re-encrypt under the current key"); db.commit()
    if wait: _run(a.handle); return dict(_state)
    threading.Thread(target=_run, args=(a.handle,), daemon=True).start()
    return {"started": True}


@router.get("/admin/security/reencrypt")
def progress(a: M.User = Depends(owner_only)): return dict(_state)
