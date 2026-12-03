"""V2 F008 Community Questions (glow.questions → features.communityQuestions) and F012 Creator Requests
(glow.requests → features.creatorRequests), both OFF by default (vlq #349, owner F-table rows verbatim in .coord).

  POST /asks {kind: question|request, creatorId?, text}   submit (daily quota, open-count cap; admin limits)
  GET  /asks?kind=&creatorId=&sort=top|new                 open items, most-voted first
  POST /asks/{id}/vote  DELETE /asks/{id}/vote             one vote per person (requests and questions)
  POST /asks/{id}/answer {postId}                          the named creator (or, for open questions, anyone) links
                                                           their own public video Drop as the answer
  DELETE /asks/{id}                                        author withdraws; reports go through /reports (ask:<id>)
Admin (moderation): GET /admin/asks, POST /admin/asks/{id}/hide|restore; limits in KV glow/asks.
OFF → new submissions and votes are refused (403); existing items stay readable for their authors.
"""
from typing import Literal
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import update, String, Integer, BigInteger, Index, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import current_user, audit
from .perms import perm

router = APIRouter(tags=["glow-asks"])
MOD = perm("moderation")
FLAG = {"question": "communityQuestions", "request": "creatorRequests"}
DEFAULTS = {"perDay": 5, "maxOpen": 20, "minChars": 10}
DAY = 86_400_000


class GlowAsk(Base):
    __tablename__ = "glow_asks"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("ask"))
    kind: Mapped[str] = mapped_column(String(10)); author_id: Mapped[str] = mapped_column(String(40))
    creator_id: Mapped[str | None] = mapped_column(String(40), nullable=True); text: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | answered | hidden | withdrawn
    answer_post_id: Mapped[str | None] = mapped_column(String(40), nullable=True); votes: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_glow_asks_kind_creator", "kind", "creator_id", "status"), Index("ix_glow_asks_author", "author_id", "at"))   # = migration e7f9b1d3c5a8

class GlowAskVote(Base):
    __tablename__ = "glow_ask_votes"
    ask_id: Mapped[str] = mapped_column(String(40), primary_key=True); user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def limits(db: Session) -> dict:
    r = db.get(M.KV, ("glow", "asks")); return {**DEFAULTS, **((r.value if r else None) or {})}

def _on(db: Session, u: M.User, kind: str):
    from .realtime import feature
    if kind not in FLAG: raise HTTPException(404, "Not found")
    if not (feature(db, u, "communityQuestions") if kind == "question" else feature(db, u, "creatorRequests")):  # literals: test_switches_closed reads them (FLAG maps the same)
        raise HTTPException(403, "Not enabled")

def _is_on(db: Session, u: M.User, kind: str) -> bool:
    try: _on(db, u, kind); return True
    except HTTPException: return False

def _visible(V, a: GlowAsk) -> bool: return V.person(a.author_id) and (not a.creator_id or V.person(a.creator_id))

def aj(db: Session, a: GlowAsk, me: M.User, V=None, voted: set | None = None) -> dict:
    from .glow_visible import Viewer
    V = V or Viewer(db, me); ans = a.answer_post_id if a.answer_post_id and V.post(db.get(M.Post, a.answer_post_id)) else None
    au = db.get(M.User, a.author_id); cr = db.get(M.User, a.creator_id) if a.creator_id else None
    return {"id": a.id, "kind": a.kind, "text": a.text, "status": a.status, "votes": a.votes, "at": a.at, "answerPostId": ans,
            "author": {"id": au.id, "handle": au.handle, "name": au.name} if au else None, "creator": {"id": cr.id, "handle": cr.handle, "name": cr.name} if cr else None,
            "mine": a.author_id == me.id, "voted": (a.id in voted) if voted is not None else db.get(GlowAskVote, (a.id, me.id)) is not None}


class AskIn(BaseModel):
    kind: Literal["question", "request"]; creatorId: str | None = Field(default=None, max_length=40); text: str = Field(max_length=500)

@router.post("/asks")
def create(b: AskIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, b.kind); lim = limits(db); t = " ".join(b.text.split())
    if len(t) < lim["minChars"]: raise HTTPException(400, f"Write at least {lim['minChars']} characters")
    if b.kind == "request" and not b.creatorId: raise HTTPException(400, "Pick the creator you're asking")
    if b.creatorId:
        c = db.get(M.User, b.creatorId)
        if not c or c.suspended or c.id == u.id: raise HTTPException(404, "Creator not found")
        from .v2common import blocked_between
        if blocked_between(db, u.id, c.id): raise HTTPException(404, "Creator not found")
    now = M.now_ms()
    if (db.scalar(select(func.count()).select_from(GlowAsk).where(GlowAsk.author_id == u.id, GlowAsk.at >= now - DAY)) or 0) >= lim["perDay"]:
        raise HTTPException(429, f"You can post {lim['perDay']} a day")
    if (db.scalar(select(func.count()).select_from(GlowAsk).where(GlowAsk.author_id == u.id, GlowAsk.status == "open")) or 0) >= lim["maxOpen"]:
        raise HTTPException(429, "Too many open items — wait for answers or withdraw some")
    a = GlowAsk(kind=b.kind, author_id=u.id, creator_id=b.creatorId, text=t); db.add(a)
    if b.creatorId: db.add(M.Notice(user_id=b.creatorId, module="social", kind="system", title=f"New {'question' if b.kind == 'question' else 'content request'} from {u.name}", body=t[:120], route="Asks", params={"kind": b.kind}))
    db.commit(); return aj(db, a, u)

@router.get("/asks")
def list_asks(kind: Literal["question", "request"], creatorId: str | None = Query(None, max_length=40), sort: Literal["top", "new"] = "top",
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .glow_visible import Viewer
    V = Viewer(db, u); q = select(GlowAsk).where(GlowAsk.kind == kind, GlowAsk.status.in_(("open", "answered")), V.authors(GlowAsk.author_id))
    if not _is_on(db, u, kind): q = q.where(GlowAsk.author_id == u.id)        # OFF: only authors keep read (their own), as the module says
    if creatorId: q = q.where(GlowAsk.creator_id == creatorId)
    q = q.order_by(GlowAsk.votes.desc(), GlowAsk.at.desc()) if sort == "top" else q.order_by(GlowAsk.at.desc())
    rows = list(db.scalars(q.limit(100)))
    V.warm([x for a in rows for x in (a.author_id, a.creator_id)])         # batched: people, my votes and answer posts in 3 queries for the page
    ids = [a.id for a in rows]
    voted = set(db.scalars(select(GlowAskVote.ask_id).where(GlowAskVote.ask_id.in_(ids or [""]), GlowAskVote.user_id == u.id)))
    ps = [a.answer_post_id for a in rows if a.answer_post_id]
    _posts = db.scalars(select(M.Post).where(M.Post.id.in_(ps))).all() if ps else []      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
    return [aj(db, a, u, V, voted) for a in rows if _visible(V, a)]

def _ask(db: Session, aid: str, u: M.User) -> GlowAsk:
    from .glow_visible import Viewer
    a = db.get(GlowAsk, aid)
    if not a or a.status in ("hidden", "withdrawn") or (a.author_id != u.id and not _visible(Viewer(db, u), a)): raise HTTPException(404, "Not found")
    return a

@router.post("/asks/{aid}/vote")
def vote(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _ask(db, aid, u); _on(db, u, a.kind)
    if not db.get(GlowAskVote, (a.id, u.id)):
        db.add(GlowAskVote(ask_id=a.id, user_id=u.id)); db.flush()
        db.execute(update(GlowAsk).where(GlowAsk.id == a.id).values(votes=GlowAsk.votes + 1))   # in SQL: two votes at once count as two
    db.commit(); return aj(db, a, u)

@router.delete("/asks/{aid}/vote")
def unvote(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _ask(db, aid, u); v = db.get(GlowAskVote, (a.id, u.id))
    if v: db.delete(v); db.flush(); db.execute(update(GlowAsk).where(GlowAsk.id == a.id, GlowAsk.votes > 0).values(votes=GlowAsk.votes - 1))
    db.commit(); return aj(db, a, u)

class AnswerIn(BaseModel): postId: str = Field(max_length=40)

@router.post("/asks/{aid}/answer")
def answer(aid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _ask(db, aid, u); _on(db, u, a.kind)
    if a.creator_id and a.creator_id != u.id: raise HTTPException(403, "Only the creator asked can answer")
    p = db.get(M.Post, b.postId)
    if not p or p.author_id != u.id or p.hidden or p.audience != "public": raise HTTPException(400, "Answer with one of your own public Drops")
    a.answer_post_id, a.status = p.id, "answered"
    db.add(M.Notice(user_id=a.author_id, module="social", kind="system", title=f"{u.name} answered your {'question' if a.kind == 'question' else 'request'}", body=a.text[:120], route="PostDetail", params={"id": p.id}))
    db.commit(); return aj(db, a, u)

@router.delete("/asks/{aid}")
def withdraw(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _ask(db, aid, u)
    if a.author_id != u.id: raise HTTPException(403, "Only the author can withdraw")
    a.status = "withdrawn"; db.commit(); return {"ok": True}

@router.get("/admin/asks")
def admin_list(kind: str | None = None, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    q = select(GlowAsk).order_by(GlowAsk.at.desc()).limit(300)
    if kind: q = q.where(GlowAsk.kind == kind)
    return {"limits": limits(db), "items": [{"id": x.id, "kind": x.kind, "text": x.text, "status": x.status, "votes": x.votes, "authorId": x.author_id, "creatorId": x.creator_id, "at": x.at} for x in db.scalars(q)]}

@router.post("/admin/asks/{aid}/{action}")
def admin_action(aid: str, action: Literal["hide", "restore"], a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    x = db.get(GlowAsk, aid)
    if not x: raise HTTPException(404, "Not found")
    if x.status == "withdrawn": raise HTTPException(409, "Its author took it back")      # "restore" must not make it public again
    x.status = "hidden" if action == "hide" else ("answered" if x.answer_post_id else "open")
    audit(db, a.handle, f"asks.{action}", aid); db.commit(); return {"id": x.id, "status": x.status}

@router.put("/admin/asks/limits")
def put_limits(b: dict = Body(...), a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    cur = limits(db)
    for k, (lo, hi) in {"perDay": (1, 100), "maxOpen": (1, 500), "minChars": (1, 200)}.items():
        if k in b:
            if not isinstance(b[k], int) or not lo <= b[k] <= hi: raise HTTPException(400, f"{k} must be {lo}–{hi}")
            cur[k] = b[k]
    if set(b) - set(DEFAULTS): raise HTTPException(400, f"Limits: {', '.join(DEFAULTS)}")
    db.merge(M.KV(ns="glow", key="asks", value=cur)); audit(db, a.handle, "asks.limits", str(cur)); db.commit(); return cur
