"""EM-21-031 dead-letter queue: work that failed for a temporary reason is kept and retried instead of being lost.

dead_letter(db, source, ref, payload, error) stores one failed item. A handler per source retries it with backoff
(1, 5, 30, 120, 720 minutes); after the last attempt it is marked dropped and stays visible to staff. Staff can list,
retry now or drop (Admin, ops permission, audited). Wired today: push notifications that Expo refused or could not be
reached for (not 'DeviceNotRegistered', which is permanent), and safety alerts by e-mail (security_push). Other sources register a handler in HANDLERS.
The retry loop runs in the worker (`run_once` every minute through jobs.start, leader-locked)."""
import time
from typing import Callable, Literal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import String, Text, Integer, BigInteger, JSON, Index, select, func, case
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .models import now_ms
from .security import audit
from .perms import perm

router = APIRouter()
OPS = perm("ops")
BACKOFF_MIN = [1, 5, 30, 120, 720]
HELP_MIN = [1, 1, 2, 5, 10, 15, 20]   # a call for help is written before its first try, and is worth nothing after an hour
HELP = ("SilentCheck", "HelpNow")      # calls for help: params.help says which
URGENT = (*HELP, "SafeArrival")
def duty(db: Session, by: str, call: str, route: str, who: list[str], title: str, body: str, loud=lambda uid: True, more: dict | None = None) -> list[int]:
    """The duty to tell, written with the call itself: one letter for each person. now(ids) sends them after the commit; the loop tries again while the call is still true (safe_arrival.still_true)."""
    rows = [DeadLetter(source="push", ref=f"help:{call}:{i}"[:80], next_at=now_ms(), payload={"uid": i, "by": by, "kind": "addon", "title": title, "body": body, "data": {"route": route, "params": {**(more or {}), "help": call}}, "module": None, "force": loud(i)}) for i in who]
    db.add_all(rows); db.flush(); return [r.id for r in rows]
def _route(d) -> str | None:
    x = d.payload.get("data") if isinstance(d.payload, dict) else None
    return x.get("route") if isinstance(x, dict) else None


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


def dead_letter(db: Session, source: str, ref: str, payload: dict, error: str, by: str | None = None):
    """by: whose name stands in it, when it is somebody else's: an erasure finds it by that (erase_extra)."""
    if by: payload = {**payload, "by": by}
    db.add(DeadLetter(source=source, ref=ref[:80], payload=payload, error=error[:500], next_at=now_ms() + BACKOFF_MIN[0] * 60_000))

def _retry_push(p: dict) -> bool:
    """Re-send through the normal path (all user switches and quiet hours are re-checked, unless it went out forced the first time). True when Expo accepted it."""
    from . import push
    from .db import SessionLocal
    from .safe_arrival import came_through, still_true
    with SessionLocal() as db:
        if not still_true(db, p["uid"], p.get("data") or {}): return "over" if isinstance(p.get("data"), dict) and p["data"].get("route") in HELP else True   # nothing to say any more; a call for help that wasn't sent never counts as taken
    ok = push.send_now(p["uid"], p["kind"], p["title"], p["body"], p.get("data") or {}, module=p.get("module"), force=p.get("force") is True, **({"only": p.get("tokenKey"), "row": p.get("row")} if p["kind"] == "campaign" else {}))   # rows stored before have no "force": not forced, as they were
    if ok:
        with SessionLocal() as db: came_through(db, p["uid"], p.get("data") or {})
    return ok

def _retry_mail(p: dict):
    from .security_push import retry_mail
    return retry_mail(p)

HANDLERS: dict[str, Callable[[dict], bool]] = {"push": _retry_push, "mail": _retry_mail}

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
    if ok == "over": d.status = "dropped"
    elif ok: d.status = "done"
    elif _route(d) in HELP and d.attempts <= len(HELP_MIN): d.next_at = now_ms() + HELP_MIN[d.attempts - 1] * 60_000; d.error = (err or d.error)[:500]
    elif d.attempts >= len(BACKOFF_MIN): d.status = "dropped"; d.error = (err or d.error)[:500]; _given_up(d)
    else: d.next_at = now_ms() + BACKOFF_MIN[d.attempts] * 60_000; d.error = (err or d.error)[:500]

def now(ids: list[int]) -> None:
    """Letters that were written as a duty, right after their commit. Each is claimed as the loop claims it, so one of the two sends it.
    At least once, not exactly once: what Expo took and whose commit failed is sent again. Right for an alarm."""
    from .db import SessionLocal
    for i in ids:
        with SessionLocal() as db:
            try:
                d = db.scalar(select(DeadLetter).where(DeadLetter.id == i, DeadLetter.status == "open", DeadLetter.attempts == 0).with_for_update(skip_locked=True))
                if d: _attempt(db, d)
                db.commit()
            except Exception:
                db.rollback(); import logging; logging.getLogger("vibeloop.deadletter").exception("a letter was not sent at once; the loop does")

HELD_PAUSE_SEC = 0.5
def help_not_delivered(db: Session, uid: str, check: str) -> None:
    """Expo had taken a call for help and the phone never got it: it isn't counted as sent any more, and is tried again while that is worth something (still_true)."""
    q = select(DeadLetter).where(DeadLetter.ref == f"help:{check}:{uid}"[:80], DeadLetter.status == "done"); d = None
    for n in range(3):      # held by the try that is just ending: asked again, never waited for in the database
        d = db.scalar(q.with_for_update(skip_locked=True).execution_options(populate_existing=True)); db.rollback() if d is None else None
        if d is not None or db.scalar(q.with_only_columns(DeadLetter.id)) is None: break
        db.rollback(); time.sleep(HELD_PAUSE_SEC)
    if d:
        if d.attempts > len(HELP_MIN): d.status = "dropped"
        else: d.status, d.next_at = "open", now_ms() + HELP_MIN[max(0, d.attempts - 1)] * 60_000
    db.commit()

ROUND_SEC = 45      # then the next round begins, with the alarms that came due meanwhile at its head
def run_once(db: Session, limit: int = 100) -> int:
    """One letter, one transaction: claimed and asked again under its row, tried, committed. Who is killed at the hundredth has finished ninety-nine, and no row is held while another is sent. Alarms first."""
    due = [DeadLetter.status == "open", DeadLetter.next_at <= now_ms()]; n = 0
    ids = list(db.scalars(select(DeadLetter.id).where(*due).order_by(case((DeadLetter.payload[("data", "route")].as_string().in_(URGENT), 0), else_=1), DeadLetter.next_at, DeadLetter.id).limit(limit))); db.commit()
    end = time.monotonic() + ROUND_SEC
    for i in ids:
        if time.monotonic() > end: break
        d = db.scalar(select(DeadLetter).where(DeadLetter.id == i, *due).with_for_update(skip_locked=True).execution_options(populate_existing=True))
        if d:
            n += 1
            if d.source in HANDLERS: _attempt(db, d)
        db.commit()
    return n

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
