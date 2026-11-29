"""EM-21-031 dead-letter queue: work that failed for a temporary reason is kept and retried instead of being lost.

dead_letter(db, source, ref, payload, error) stores one failed item. A handler per source retries it with backoff
(1, 5, 30, 120, 720 minutes); after the last attempt it is marked dropped and stays visible to staff. Staff can list,
retry now or drop (Admin, ops permission, audited). Wired today: push notifications that Expo refused or could not be
reached for (not 'DeviceNotRegistered', which is permanent). Other sources register a handler in HANDLERS.
The retry loop runs in the worker (`run_once` every minute through jobs.start, leader-locked)."""
from typing import Callable, Literal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import String, Text, Integer, BigInteger, JSON, Index, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .models import now_ms
from .security import audit
from .perms import perm

router = APIRouter()
OPS = perm("ops")
BACKOFF_MIN = [1, 5, 30, 120, 720]


class DeadLetter(Base):
    __tablename__ = "dead_letters"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(20)); ref: Mapped[str] = mapped_column(String(80), default="")
    payload: Mapped[dict] = mapped_column(JSON); error: Mapped[str] = mapped_column(Text, default="")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="open")      # open | done | dropped
    next_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_dead_letters_due", "status", "next_at"),)


def dead_letter(db: Session, source: str, ref: str, payload: dict, error: str):
    db.add(DeadLetter(source=source, ref=ref[:80], payload=payload, error=error[:500], next_at=now_ms() + BACKOFF_MIN[0] * 60_000))

def _retry_push(p: dict) -> bool:
    """Re-send through the normal path (all user switches and quiet hours are re-checked, unless it went out forced the first time). True when Expo accepted it."""
    from . import push
    from .db import SessionLocal
    from .safe_arrival import came_through, still_true
    with SessionLocal() as db:
        if not still_true(db, p["uid"], p.get("data") or {}): return True   # nothing to say any more
    ok = push.send_now(p["uid"], p["kind"], p["title"], p["body"], p.get("data") or {}, module=p.get("module"), force=p.get("force") is True)   # rows stored before have no "force": not forced, as they were
    if ok:
        with SessionLocal() as db: came_through(db, p["uid"], p.get("data") or {})
    return ok

HANDLERS: dict[str, Callable[[dict], bool]] = {"push": _retry_push}

def _given_up(d: DeadLetter) -> None:
    """After the last try: a Safe Arrival alarm that reached nobody is never just silence. Its own session: this one holds the letters' rows."""
    if d.source != "push": return
    from .db import SessionLocal
    from .safe_arrival import not_delivered
    try:
        with SessionLocal() as db: not_delivered(db, d.payload.get("uid"), d.payload.get("data") or {})
    except Exception:
        import logging; logging.getLogger("vibeloop.deadletter").exception("given-up push not followed up")

def _attempt(db: Session, d: DeadLetter):
    ok, err = False, ""
    try: ok = HANDLERS[d.source](d.payload)
    except Exception as e: err = type(e).__name__
    d.attempts += 1
    if ok: d.status = "done"
    elif d.attempts >= len(BACKOFF_MIN): d.status = "dropped"; d.error = (err or d.error)[:500]; _given_up(d)
    else: d.next_at = now_ms() + BACKOFF_MIN[d.attempts] * 60_000; d.error = (err or d.error)[:500]

def run_once(db: Session, limit: int = 100) -> int:
    rows = db.scalars(select(DeadLetter).where(DeadLetter.status == "open", DeadLetter.next_at <= now_ms()).order_by(DeadLetter.next_at)
                      .limit(limit).with_for_update(skip_locked=True)).all()
    for d in rows:
        if d.source in HANDLERS: _attempt(db, d)
    db.commit(); return len(rows)

def _json(d: DeadLetter) -> dict:
    return {"id": d.id, "source": d.source, "ref": d.ref, "error": d.error, "attempts": d.attempts, "status": d.status, "nextAt": d.next_at, "at": d.at}

@router.get("/admin/dead-letters")
def list_dead(status: Literal["open", "done", "dropped"] = "open", a: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)):
    return [_json(d) for d in db.scalars(select(DeadLetter).where(DeadLetter.status == status).order_by(DeadLetter.id.desc()).limit(200))]

@router.post("/admin/dead-letters/{did}/{action}")
def act(did: int, action: Literal["retry", "drop"], a: M.User = Depends(OPS), db: Session = Depends(get_db)):
    d = db.get(DeadLetter, did)
    if not d: raise HTTPException(404, "Not found")
    if d.status == "done": raise HTTPException(409, "Already delivered")
    if action == "drop":
        d.status = "dropped"; _given_up(d)   # dropped by hand: nobody was told either
    else: d.status = "open"; _attempt(db, d)
    audit(db, a.handle, f"deadletter.{action}", f"{d.id} {d.source} {d.ref}"); db.commit(); return _json(d)

def deadletter_loop(stop, every_sec: int = 60):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: run_once(db)
        except Exception:
            import logging; logging.getLogger("vibeloop.deadletter").exception("dead-letter retry failed"); db.rollback()
        finally: db.close()
