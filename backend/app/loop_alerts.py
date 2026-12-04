"""R155: "tell me about new ones". A person asks to hear about new public sessions or posts of a module, everywhere or in one area; own function "alerts" (OFF).
At most one alert every 3 hours per person and module. Sent by the clock (routes_hiring.hiring_loop), so publishing never waits for it.

  PUT /loop-alerts/{module} {area} · DELETE /loop-alerts/{module} (always possible). What somebody asked for is in the module's options ("alert").
  Staff: GET /admin/loop-modules/stats: the last 30 days of every module, counts only."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, ForeignKey, Index, String, func, literal, select, text, union
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .loop_chat import LoopRecord
from .loop_modules import MODULES, POST_MODULES, SESSION_MODULES
from .loop_posts import LoopPost, LoopReply, tell as tell_post
from .loop_queue import LoopQueue, LoopTicket
from .loop_sessions import LoopSession, LoopSessionPerson, adult, commit_then_tell, tell as tell_session
from .ratelimit import write_limit
from .perms import perm
from .security import current_user

router = APIRouter(tags=["loop-sessions"])
STAFF = perm("moderation")
GAP, DAY = 3 * 3_600_000, 86_400_000
PER_ITEM, PER_RUN = 500, 2000      # who waited longest goes first, so over time everybody gets some


class LoopAlert(Base):
    __tablename__ = "loop_alerts"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True); module: Mapped[str] = mapped_column(String(20), primary_key=True)
    area: Mapped[str] = mapped_column(String(60), default=""); last_at: Mapped[int] = mapped_column(BigInteger, default=0); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_loop_alerts_due", "module", "last_at"), Index("ix_loop_alerts_area", "module", text("lower(area)"), "last_at"))


def on(db: Session, u: M.User, module: str) -> bool:
    from .feature_center import may
    return module in SESSION_MODULES + POST_MODULES and may(db, u, module, "glow", "alerts")

def mine(db: Session, u: M.User, module: str) -> dict:
    """For the options of a module."""
    a = db.get(LoopAlert, (u.id, module)); return {"alerts": on(db, u, module), "alert": a.area if a else None}

class AlertIn(BaseModel): area: str = Field(default="", max_length=60)

@router.put("/loop-alerts/{module}")
def ask(module: str, b: AlertIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    if not on(db, u, module): raise HTTPException(404, "Not available")
    adult(u); area = " ".join(b.area.split())
    db.merge(LoopAlert(user_id=u.id, module=module, area=area, last_at=M.now_ms() - GAP)); db.commit()      # only what is published from now on (tidy looks at what wasn't announced yet)
    return mine(db, u, module)

@router.delete("/loop-alerts/{module}")
def stop(module: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if a := db.get(LoopAlert, (u.id, module)): db.delete(a); db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- clock
def _new(db: Session, model) -> list[str]:
    return list(db.scalars(select(model.id).where(model.alerted == False, model.side == "glow", model.status == "open").order_by(model.at).limit(100)))      # noqa: E712

def tidy(db: Session) -> int:
    sent = 0
    for model, tell in ((LoopSession, tell_session), (LoopPost, tell_post)):
        for i in _new(db, model):
            if sent >= PER_RUN: return sent      # the rest next time
            x = db.scalar(select(model).where(model.id == i, model.alerted == False, model.status == "open").with_for_update(skip_locked=True))      # noqa: E712
            if not x: continue
            x.alerted = True; sent += _tell(db, x, x.host_id if model is LoopSession else x.owner_id, tell); commit_then_tell(db)
    return sent

def _tell(db: Session, x, owner: str, tell) -> int:
    from .adult import is_known_adult
    from .leaving import away_sql
    now, n = M.now_ms(), 0; until = x.starts_at if isinstance(x, LoopSession) else x.expires_at
    if x.at < now - 2 * DAY or until < now: return 0      # waited too long to be news
    q = select(LoopAlert).where(LoopAlert.module == x.module, LoopAlert.last_at <= now - GAP, LoopAlert.user_id != owner, away_sql(LoopAlert.user_id, owner))
    qs = [q.where(func.lower(LoopAlert.area) == k) for k in (x.area.strip().lower(), "")] if x.area else [q]      # one by one: each is a short walk along the index
    due = sorted((a for s in qs for a in db.scalars(s.order_by(LoopAlert.last_at).limit(PER_ITEM).with_for_update(skip_locked=True))), key=lambda a: a.last_at)
    for a in due[:PER_ITEM]:
        u = db.get(M.User, a.user_id); a.last_at = now
        if not u or not is_known_adult(u) or not on(db, u, x.module): continue
        tell(db, x, u.id, f"New in {MODULES[x.module][0]}", x.title, by=owner); n += 1
    return n


# ---------------------------------------------------------------- staff
@router.get("/admin/loop-modules/stats")
def stats(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .cache import cache
    return cache.get_or_set("loop_stats", 300, lambda: count(db))      # people over 30 days: counted once in 5 minutes

def count(db: Session) -> dict:
    """Counts only. SafeCircle isn't counted: who asked for help is nobody's number. Money isn't either: none moves here."""
    now = M.now_ms(); since = now - 30 * DAY; S, P, R = LoopSession, LoopPost, LoopRecord
    out = {k: {"name": v[0], **{s: {"people": 0, "today": 0, "made": 0, "active": 0, "waiting": 0, "done": 0, "ended": 0, "reports": 0} for s in ("hush", "glow")}} for k, v in MODULES.items() if k != "safeCircle"}
    group = {"review": "waiting", "waiting": "waiting", "open": "active", "live": "active", "agreed": "active", "doing": "active", "called": "active", "done": "done", "approved": "done"}      # anything else: ended
    def add(rows):
        for m, side, status, n in rows:
            if m in out: out[m][side]["made"] += n; out[m][side][group.get(status, "ended")] += n
    for X in (S, P): add(db.execute(select(X.module, X.side, X.status, func.count()).where(X.at > since).group_by(X.module, X.side, X.status)))
    add(db.execute(select(R.module, literal("hush"), R.status, func.count()).where(R.at > since).group_by(R.module, R.status)))
    add(db.execute(select(literal("queueLive"), literal("hush"), LoopTicket.status, func.count()).where(LoopTicket.at > since).group_by(LoopTicket.status)))
    who = union(select(S.module.label("m"), S.side.label("s"), S.host_id.label("u"), S.at.label("t")).where(S.at > since),
                select(S.module, S.side, LoopSessionPerson.user_id, LoopSessionPerson.at).join(S, S.id == LoopSessionPerson.session_id).where(LoopSessionPerson.at > since, LoopSessionPerson.status.in_(("asked", "accepted", "left"))),
                select(P.module, P.side, P.owner_id, P.at).where(P.at > since),
                select(P.module, P.side, LoopReply.user_id, LoopReply.at).join(P, P.id == LoopReply.post_id).where(LoopReply.at > since, LoopReply.status != "shared"),
                select(R.module, literal("hush"), R.user_id, R.at).where(R.at > since), select(literal("queueLive"), literal("hush"), LoopTicket.user_id, LoopTicket.at).where(LoopTicket.at > since),
                select(literal("queueLive"), literal("glow"), LoopQueue.owner_id, LoopQueue.at).where(LoopQueue.at > since)).subquery()
    for key, t in (("people", since), ("today", now - DAY)):
        for m, side, n in db.execute(select(who.c.m, who.c.s, func.count(func.distinct(who.c.u))).where(who.c.t > t).group_by(who.c.m, who.c.s)):
            if m in out: out[m][side][key] = n
    for X, kind in ((S, "session"), (P, "loop_post")):
        for m, side, n in db.execute(select(X.module, X.side, func.count()).join(M.Ticket, M.Ticket.target_id == X.id).where(M.Ticket.target_type == kind, M.Ticket.at > since).group_by(X.module, X.side)):
            if m in out: out[m][side]["reports"] += n
    return out
