"""R155 QueueLive: a verified business opens a line, people take a number, and the business calls the next one. Every position is counted from the numbers really waiting;
no waiting time is guessed. Appointments are the service bookings that exist (routes_services.py).
  Glow: find lines (GET /queues?q=). Hush: take a number and follow it.
  GET /queues · GET /queues/{id} · POST /queues · PUT /queues/{id} (business) · POST /queues/{id}/next {missed} (business)
  POST /queues/{id}/ticket · DELETE /queues/{id}/ticket (always possible) · GET /me/tickets"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, String, delete, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .feature_center import PLATFORM_OK, limit, may
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["queues"])
PLATFORM_OK.add("queueLive")
LINES_MAX = 5


class LoopQueue(Base):
    __tablename__ = "loop_queues"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("lq")); owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(80)); area: Mapped[str] = mapped_column(String(60)); open: Mapped[bool] = mapped_column(Boolean, default=True)
    most: Mapped[int] = mapped_column(Integer); last: Mapped[int] = mapped_column(Integer, default=0); stopped: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)      # stopped: by staff


class LoopTicket(Base):
    __tablename__ = "loop_tickets"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("lt")); queue_id: Mapped[str] = mapped_column(ForeignKey("loop_queues.id", ondelete="CASCADE"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True); number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(8), default="waiting"); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)      # waiting | called | done | missed | left
    __table_args__ = (Index("ix_loop_tickets_line", "queue_id", "status", "number"),)


def need(db: Session, u: M.User, side: str | None = None):
    if not any(may(db, u, "queueLive", s) for s in ([side] if side else ["hush", "glow"])): raise HTTPException(404, "Not available")

def provider(db: Session, u: M.User | None) -> bool:
    from .routes_services import _verified_provider
    return bool(u and not u.suspended and _verified_provider(db, u))

def get(db: Session, u: M.User, qid: str, lock: bool = False) -> LoopQueue:
    from .loop_sessions import hidden_from
    q = db.get(LoopQueue, qid, with_for_update=lock or None, populate_existing=lock)
    if not q or (q.owner_id != u.id and (q.stopped or hidden_from(db, u, [q.owner_id]) or not provider(db, db.get(M.User, q.owner_id)))): raise HTTPException(404, "Not found")
    return q

def mine(db: Session, qid: str, uid: str) -> LoopTicket | None:
    return db.scalar(select(LoopTicket).where(LoopTicket.queue_id == qid, LoopTicket.user_id == uid, LoopTicket.status.in_(("waiting", "called"))).limit(1))

def waiting(db: Session, qid: str, before: int | None = None) -> int:
    s = select(func.count()).select_from(LoopTicket).where(LoopTicket.queue_id == qid, LoopTicket.status == "waiting")
    return db.scalar(s.where(LoopTicket.number < before) if before is not None else s) or 0

def show(db: Session, q: LoopQueue, u: M.User) -> dict:
    from .loop_sessions import hidden_from
    from .v2common import user_json
    t = mine(db, q.id, u.id); gone = hidden_from(db, u, [q.owner_id]); now = db.scalar(select(LoopTicket).where(LoopTicket.queue_id == q.id, LoopTicket.status == "called").order_by(LoopTicket.number.desc()).limit(1))
    return {"id": q.id, "title": q.title, "area": q.area, "open": q.open and not q.stopped, "stopped": q.stopped, "most": q.most, "waiting": waiting(db, q.id), "serving": now.number if now else None, "isOwner": q.owner_id == u.id,
            "owner": None if q.owner_id in gone else user_json(db.get(M.User, q.owner_id)), "my": {"number": t.number, "status": t.status, "ahead": waiting(db, q.id, t.number) if t.status == "waiting" else 0} if t else None}

def after(db: Session, q: LoopQueue, says: list[tuple[str, str]] = ()):
    """Commit, then everybody in the line sees the new numbers; only whose turn it is gets a push."""
    from .push import queue
    from .realtime import publish
    ids = [q.owner_id, *db.scalars(select(LoopTicket.user_id).where(LoopTicket.queue_id == q.id, LoopTicket.status.in_(("waiting", "called"))))]; qid = q.id; db.commit()
    publish(ids, {"type": "loop.queue", "id": qid})
    for uid, title in says: queue(uid, "addon", title, "Open to see it", {"route": "QueueLine", "params": {"id": qid}, "feature": "queueLive"})


class QueueIn(BaseModel): title: str = Field(min_length=3, max_length=80); area: str = Field(min_length=2, max_length=60); most: int = Field(default=50, ge=1, le=500); open: bool = True

def save(db: Session, q: LoopQueue, b: QueueIn):
    from .routes_meetings import check_words
    t, a = " ".join(b.title.split()), " ".join(b.area.split())
    if len(t) < 3 or len(a) < 2: raise HTTPException(400, "Add a name and an area")
    check_words(t, a); q.title, q.area, q.most, q.open = t, a, b.most, b.open

@router.post("/queues")
def create(b: QueueIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_trust import assert_not_restricted
    need(db, u, "glow"); assert_not_restricted(u)
    if not provider(db, u): raise HTTPException(403, "Only verified professionals and organisations can open a line")
    most = LINES_MAX if (n := limit(db, u, "queueLive")) is None else n; db.get(M.User, u.id, with_for_update=True)
    if (db.scalar(select(func.count()).select_from(LoopQueue).where(LoopQueue.owner_id == u.id)) or 0) >= most: raise HTTPException(429, f"Your plan allows {most} lines")
    q = LoopQueue(owner_id=u.id); save(db, q, b); db.add(q); db.flush(); audit(db, u.handle, "queue.create", q.id); db.commit(); return show(db, q, u)

@router.get("/queues")
def listing(q: str | None = Query(None, max_length=60), before: str | None = Query(None, max_length=80), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from fastapi import Response
    from .leaving import away_sql
    from .paging import page
    need(db, u); r = Response(); s = select(LoopQueue).where(or_(LoopQueue.owner_id == u.id, LoopQueue.open & ~LoopQueue.stopped & away_sql(LoopQueue.owner_id, u.id)))
    if not may(db, u, "queueLive", "glow"): s = s.where(or_(LoopQueue.owner_id == u.id, LoopQueue.id.in_(select(LoopTicket.queue_id).where(LoopTicket.user_id == u.id))))
    if q and q.strip(): s = s.where(or_(LoopQueue.title.icontains(q.strip(), autoescape=True), LoopQueue.area.icontains(q.strip(), autoescape=True)))
    rows = page(db, s, LoopQueue.at, LoopQueue.id, 30, before, r); ok = {i: provider(db, db.get(M.User, i)) for i in {x.owner_id for x in rows}}
    return {"items": [{"id": x.id, "title": x.title, "area": x.area, "open": x.open, "isOwner": x.owner_id == u.id} for x in rows if ok[x.owner_id] or x.owner_id == u.id], "next": r.headers.get("X-Next-Cursor"), "mayOpen": provider(db, u) and may(db, u, "queueLive", "glow")}

@router.get("/me/tickets")
def tickets(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "hush")
    return {"items": [{"queueId": q.id, "title": q.title, "number": t.number, "status": t.status, "at": t.at} for t, q in db.execute(select(LoopTicket, LoopQueue).join(LoopQueue, LoopQueue.id == LoopTicket.queue_id).where(LoopTicket.user_id == u.id).order_by(LoopTicket.at.desc()).limit(50))]}

@router.get("/queues/{qid}")
def one(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): need(db, u); return show(db, get(db, u, qid), u)

@router.put("/queues/{qid}")
def edit(qid: str, b: QueueIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); q = get(db, u, qid, lock=True)
    if q.owner_id != u.id: raise HTTPException(403, "Only the business can do this")
    save(db, q, b); after(db, q); return show(db, q, u)

class NextIn(BaseModel): missed: bool = False

@router.post("/queues/{qid}/next")
def call_next(qid: str, b: NextIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The one who was called is done (or didn't come); the next number is called."""
    need(db, u); q = get(db, u, qid, lock=True)
    if q.owner_id != u.id: raise HTTPException(403, "Only the business can do this")
    for t in db.scalars(select(LoopTicket).where(LoopTicket.queue_id == qid, LoopTicket.status == "called")): t.status = "missed" if b.missed else "done"
    ts = list(db.scalars(select(LoopTicket).where(LoopTicket.queue_id == qid, LoopTicket.status == "waiting").order_by(LoopTicket.number).limit(2))); says = []
    if ts: ts[0].status = "called"; says.append((ts[0].user_id, f"It's your turn: number {ts[0].number}"))
    if len(ts) > 1: says.append((ts[1].user_id, f"You're next: number {ts[1].number}"))
    db.flush(); after(db, q, says); return show(db, q, u)

@router.post("/queues/{qid}/ticket")
def take(qid: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    need(db, u, "hush"); q = get(db, u, qid, lock=True)      # one after the other: no number twice
    if q.owner_id == u.id: raise HTTPException(400, "This is your own line")
    if mine(db, qid, u.id): return show(db, q, u)
    if not q.open or q.stopped: raise HTTPException(409, "This line is closed")
    if waiting(db, qid) >= q.most: raise HTTPException(409, "This line is full")
    q.last += 1; db.add(LoopTicket(queue_id=qid, user_id=u.id, number=q.last)); db.flush(); after(db, q); return show(db, q, u)

@router.delete("/queues/{qid}/ticket")
def leave(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    q = db.get(LoopQueue, qid, with_for_update=True); t = mine(db, qid, u.id) if q else None
    if not t: raise HTTPException(404, "You're not in this line")
    t.status = "left"; db.flush(); after(db, q); return {"ok": True}


def tidy(db: Session) -> int:
    """Old numbers say where somebody was: gone after 30 days."""
    n = db.execute(delete(LoopTicket).where(LoopTicket.status.in_(("done", "missed", "left")), LoopTicket.at < M.now_ms() - 30 * 86_400_000)).rowcount; db.commit(); return n

def _report_target():
    from .routes_speakup import register_target
    def info(db, i): q = db.get(LoopQueue, i); return q and {"label": q.title, "userId": q.owner_id, "status": "stopped" if q.stopped else "open" if q.open else "closed"}
    def remove(db, i):
        q = db.get(LoopQueue, i, with_for_update=True)
        if q: q.stopped = True; after(db, q)
        return f"stopped line:{i}" if q else None
    register_target("loop_queue", others_only=True, info=info, visible=lambda db, u, i: db.get(LoopQueue, i) is not None, remove=remove)

_report_target()
