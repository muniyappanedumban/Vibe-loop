"""R155 LearnLive quizzes: the host writes questions in a shared session (loop_sessions.py), asks them one by one while it is live, and the people inside answer once.
Own function "quizzes" (OFF). The right answer is nobody's but the host's until the question is closed or the session is over. The host sees who answered what; the others see totals.

  GET  /loop-sessions/{sid}/quiz · POST /loop-sessions/{sid}/quiz {q, options, correct} (host)
  POST /loop-sessions/{sid}/quiz/{qid} {action: ask|close} (host) · /quiz/{qid}/answer {choice} · DELETE /quiz/{qid} (host)"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, ForeignKey, Integer, JSON, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .loop_sessions import LoopSession, adult, fn, get, hidden_from, hosted, people
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["loop-sessions"])
QUIZ_MAX = 30


class LoopQuiz(Base):
    __tablename__ = "loop_quizzes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("lq"))
    session_id: Mapped[str] = mapped_column(ForeignKey("loop_sessions.id", ondelete="CASCADE"), index=True)
    host_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    q: Mapped[str] = mapped_column(String(200)); options: Mapped[list] = mapped_column(JSON); correct: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(8), default="draft")      # draft | open | closed
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class LoopQuizAnswer(Base):
    __tablename__ = "loop_quiz_answers"
    quiz_id: Mapped[str] = mapped_column(ForeignKey("loop_quizzes.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    choice: Mapped[int] = mapped_column(Integer); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def need_quiz(db: Session, u: M.User, s: LoopSession):
    if s.module != "learnLive" or not fn(db, u, s.module, s.side, "quizzes"): raise HTTPException(404, "Quizzes are turned off")

def question(db: Session, sid: str, qid: str, lock: bool = True) -> LoopQuiz:
    q = db.get(LoopQuiz, qid, with_for_update=lock or None, populate_existing=True)
    if not q or q.session_id != sid: raise HTTPException(404, "Question not found")
    return q

def show(db: Session, s: LoopSession, me: M.User) -> dict:
    host = s.host_id == me.id; inside = [p.user_id for p in people(db, s.id, "accepted")]
    qs = [q for q in db.scalars(select(LoopQuiz).where(LoopQuiz.session_id == s.id).order_by(LoopQuiz.at, LoopQuiz.id)) if host or q.status != "draft"]
    given: dict[str, dict[str, int]] = {q.id: {} for q in qs}
    for a in db.scalars(select(LoopQuizAnswer).where(LoopQuizAnswer.quiz_id.in_(list(given)), LoopQuizAnswer.user_id.in_(inside))): given[a.quiz_id][a.user_id] = a.choice
    items = []
    for q in qs:
        status = "closed" if q.status == "open" and s.status != "live" else q.status; told = host or status == "closed"
        items.append({"id": q.id, "q": q.q, "options": q.options, "status": status, "my": given[q.id].get(me.id), "answered": len(given[q.id]),
                      "correct": q.correct if told else None, "counts": [sum(c == i for c in given[q.id].values()) for i in range(len(q.options))] if told else None})
    out = {"items": items}
    over = {q.id: q.correct for q, i in zip(qs, items) if i["status"] == "closed"}
    def right(uid): return sum(given[i].get(uid) == c for i, c in over.items())
    if over and not host: out["score"] = {"right": right(me.id), "of": len(over)}
    if over and host:
        gone = hidden_from(db, me, inside)
        out["scores"] = [{"userId": i, "right": right(i), "of": len(over)} for i in inside if i not in gone]
    return out

def finish(db: Session, s: LoopSession):
    """Everybody's screen loads again. No notice and no push: they are in the session."""
    ids = [s.host_id, *(p.user_id for p in people(db, s.id, "accepted"))]; sid, status = s.id, s.status; db.commit()
    from .realtime import publish
    publish(ids, {"type": "loop.session", "id": sid, "status": status})


@router.get("/loop-sessions/{sid}/quiz")
def listing(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, p = get(db, u, sid); need_quiz(db, u, s)
    if s.host_id != u.id and (not p or p.status != "accepted"): raise HTTPException(403, "Only people in the session can see this")
    return show(db, s, u)

class QuizIn(BaseModel):
    q: str = Field(min_length=3, max_length=200); options: list[str] = Field(min_length=2, max_length=4); correct: int = Field(ge=0, le=3)

@router.post("/loop-sessions/{sid}/quiz")
def add(sid: str, b: QuizIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    s = hosted(db, u, sid); need_quiz(db, u, s); adult(u)
    if s.status not in ("open", "live"): raise HTTPException(409, "This session is over")
    opts = [o.strip() for o in b.options]; q = b.q.strip()
    if len(q) < 3 or any(not o or len(o) > 80 for o in opts) or len({o.lower() for o in opts}) < len(opts): raise HTTPException(400, "Write a question and 2 to 4 different answers of up to 80 letters")
    if b.correct >= len(opts): raise HTTPException(400, "Choose the right answer")
    for w in (q, *opts): check_words(w)
    if (db.scalar(select(func.count()).select_from(LoopQuiz).where(LoopQuiz.session_id == sid)) or 0) >= QUIZ_MAX: raise HTTPException(409, f"Up to {QUIZ_MAX} questions")
    db.add(LoopQuiz(session_id=sid, host_id=u.id, q=q, options=opts, correct=b.correct)); db.commit(); return show(db, s, u)

class StepIn(BaseModel): action: str = Field(pattern="^(ask|close)$")

@router.post("/loop-sessions/{sid}/quiz/{qid}")
def step(sid: str, qid: str, b: StepIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = hosted(db, u, sid); need_quiz(db, u, s); q = question(db, sid, qid)
    if s.status != "live": raise HTTPException(409, "Questions are asked while the session is live")
    if q.status != {"ask": "draft", "close": "open"}[b.action]: raise HTTPException(409, "This question was already asked" if b.action == "ask" else "This question isn't open")
    q.status = "open" if b.action == "ask" else "closed"; finish(db, s); return show(db, s, u)

class ChoiceIn(BaseModel): choice: int = Field(ge=0, le=3)

@router.post("/loop-sessions/{sid}/quiz/{qid}/answer")
def answer(sid: str, qid: str, b: ChoiceIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    s, p = get(db, u, sid); need_quiz(db, u, s)
    if not p or p.status != "accepted" or s.host_id == u.id: raise HTTPException(403, "Only people who joined can answer")
    q = question(db, sid, qid)      # the lock: one answer each, none after closing
    if q.status == "draft": raise HTTPException(404, "Question not found")
    if q.status != "open" or s.status != "live": raise HTTPException(409, "This question is closed")
    if b.choice >= len(q.options): raise HTTPException(400, "Choose one of the answers")
    if db.get(LoopQuizAnswer, (qid, u.id)): raise HTTPException(409, "You already answered")
    db.add(LoopQuizAnswer(quiz_id=qid, user_id=u.id, choice=b.choice)); db.commit(); return show(db, s, u)

@router.delete("/loop-sessions/{sid}/quiz/{qid}")
def delete(sid: str, qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = hosted(db, u, sid, gate=False); db.delete(question(db, sid, qid)); finish(db, s); return show(db, s, u)
