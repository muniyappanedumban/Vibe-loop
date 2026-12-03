"""R78 Knowledge and Skills Assessment Centre (vibeloop8). features.assessments (r78_rewards.KEYS, OFF): every route 404 before the body is read.
Spec §8: separate tests of knowledge, logic, language and job skills, harder at each level; results are shown to the employers a person applies to only if the person
chooses (private by default). No "verified professional" label ever comes from a score: verification is done by people.

  GET  /assessments                         areas × levels that have enough published questions, my best score in each, cooldowns
  POST /assessments/start {area, level}     draws limits.assessmentQuestions items (no answers); one open attempt per person; 30 min
  POST /assessments/{id}/answer {itemId, pick}
  POST /assessments/{id}/finish             server scores (also done for an expired open attempt on the next start/list)
  GET  /me/assessments                      my results
  PUT  /me/assessments/{id}/shown {shown}   show one finished result to the employers I apply to (or hide it again)
  Staff (perm "content"): GET/POST /admin/assessments/items, PATCH /admin/assessments/items/{id} {active}
Age: need_adult today (MIN_AGE 18); limits.assessmentsMinAge (default 18) follows the platform if the owner lowers it.
Answers: stored only encrypted (crypto_store "enc:", MASTER_KEY, rotated by the R97 job like every other secret); never sent, never in an export."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import String, Text, BigInteger, SmallInteger, Boolean, JSON, ForeignKey, Index, select, func, text
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .perms import perm
from .security import current_user, audit

AREAS = ("knowledge", "logic", "language", "job")
LEVELS = 5
MINUTES = 30


class AssessmentItem(Base):
    __tablename__ = "assessment_items"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("aq"))
    area: Mapped[str] = mapped_column(String(12)); level: Mapped[int] = mapped_column(SmallInteger)
    lang: Mapped[str] = mapped_column(String(8), default="en", server_default="en")
    body: Mapped[dict] = mapped_column(JSON)                       # {question, options}: never the answer
    answer_enc: Mapped[str] = mapped_column(Text)                  # crypto_store.encrypt(str(index))
    active: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    author: Mapped[str] = mapped_column(String(40)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_assessment_items_pick", "area", "level", "active"),)


class AssessmentAttempt(Base):
    __tablename__ = "assessment_attempts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("att"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    area: Mapped[str] = mapped_column(String(12)); level: Mapped[int] = mapped_column(SmallInteger)
    items: Mapped[list] = mapped_column(JSON)                      # [{id, pick}] in the order shown
    score: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)   # percent, set when finished
    shown: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    started_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); expires_at: Mapped[int] = mapped_column(BigInteger)
    finished_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (Index("ix_assessment_attempts_user_at", "user_id", "started_at"),
                      Index("uq_assessment_attempts_open", "user_id", unique=True, postgresql_where=text("finished_at IS NULL"), sqlite_where=text("finished_at IS NULL")))


def _right(enc: str | None) -> int | None:
    from .crypto_store import decrypt
    v = decrypt(enc)
    return int(v) if v is not None and v.isdigit() else None


def _limit(db: Session, u: M.User | None, key: str, default: int, lo: int, hi: int) -> int:
    from .user_app import setting
    try: return max(lo, min(int(setting(db, key, u) or default), hi))
    except (TypeError, ValueError): return default


def _gate(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Before the body: OFF → 404. Then the age the admin set (never below the platform's adult rule while it is 18)."""
    from .r78_rewards import on
    if not on(db, u, "assessments"): raise HTTPException(404, "Not available")


def _old_enough(db: Session, u: M.User):
    from .adult import birth_of, ADD, ADULT, need_adult
    from .routes_trust import age_of
    least = _limit(db, u, "limits.assessmentsMinAge", ADULT, 13, 99)
    if least >= ADULT: need_adult(u, "The Assessment Centre is for adults (18+) for now"); return
    b = birth_of(u)
    if not b: raise HTTPException(403, ADD)
    if age_of(b) < least: raise HTTPException(403, f"The Assessment Centre is for people aged {least} or more")


router = APIRouter(tags=["assessments"], dependencies=[Depends(_gate)])
staff = APIRouter(tags=["assessments-admin"])


def _finish(db: Session, a: AssessmentAttempt, now: int) -> None:
    ids = [x["id"] for x in a.items]
    key = {i: _right(e) for i, e in db.execute(select(AssessmentItem.id, AssessmentItem.answer_enc).where(AssessmentItem.id.in_(ids or [""]))).all()}
    if lost := [i for i, k in key.items() if k is None]:
        import logging; logging.getLogger("vibeloop.assess").error("assessment answers unreadable (MASTER_KEY rotation?): %d items, e.g. %s", len(lost), lost[0])
    right = sum(1 for x in a.items if x.get("pick") is not None and key.get(x["id"]) is not None and int(x["pick"]) == key[x["id"]])
    a.score = round(100 * right / max(1, len(a.items))); a.finished_at = min(now, a.expires_at)


def _close_expired(db: Session, u: M.User, now: int) -> None:
    a = db.scalar(select(AssessmentAttempt).where(AssessmentAttempt.user_id == u.id, AssessmentAttempt.finished_at.is_(None)).with_for_update())
    if a and a.expires_at <= now: _finish(db, a, now); db.flush()


def _result(a: AssessmentAttempt) -> dict:
    return {"id": a.id, "area": a.area, "level": a.level, "score": a.score, "questions": len(a.items), "shown": a.shown,
            "startedAt": a.started_at, "finishedAt": a.finished_at, "expiresAt": a.expires_at, "label": "Scored by an automatic test, not a verification"}


def _sheet(db: Session, a: AssessmentAttempt) -> dict:
    """The questions in the order shown, with what was picked: never the answer."""
    rows = {x.id: x for x in db.scalars(select(AssessmentItem).where(AssessmentItem.id.in_([i["id"] for i in a.items])))}
    return {**_result(a), "leftMs": max(0, a.expires_at - M.now_ms()), "items": [{"id": i["id"], "question": rows[i["id"]].body["question"], "options": rows[i["id"]].body["options"], "pick": i.get("pick")} for i in a.items if i["id"] in rows]}

def _current(db: Session, u: M.User) -> dict | None:
    """The test that is open: the app may have been closed in the middle."""
    a = db.scalar(select(AssessmentAttempt).where(AssessmentAttempt.user_id == u.id, AssessmentAttempt.finished_at.is_(None))); return _sheet(db, a) if a else None


@router.get("/assessments")
def overview(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _old_enough(db, u); now = M.now_ms(); _close_expired(db, u, now); db.commit()
    q = _limit(db, u, "limits.assessmentQuestions", 10, 3, 50); cool = _limit(db, u, "limits.assessmentRetakeHours", 24, 0, 720) * 3_600_000
    have: dict = {}      # one test is in one language: the most questions any one language has
    for a, l, n in db.execute(select(AssessmentItem.area, AssessmentItem.level, func.count()).where(AssessmentItem.active.is_(True))
                              .group_by(AssessmentItem.area, AssessmentItem.level, AssessmentItem.lang)).all(): have[(a, l)] = max(n, have.get((a, l), 0))
    best = {(a, l): (s, f) for a, l, s, f in db.execute(select(AssessmentAttempt.area, AssessmentAttempt.level, func.max(AssessmentAttempt.score), func.max(AssessmentAttempt.finished_at))
                                                         .where(AssessmentAttempt.user_id == u.id, AssessmentAttempt.finished_at.is_not(None))
                                                         .group_by(AssessmentAttempt.area, AssessmentAttempt.level)).all()}
    return {"areas": [{"area": a, "levels": [{"level": l, "open": have.get((a, l), 0) >= q, "best": (best.get((a, l)) or (None,))[0],
                                              "nextAt": (best[(a, l)][1] + cool) if (a, l) in best and best[(a, l)][1] + cool > now else None}
                                             for l in range(1, LEVELS + 1)]} for a in AREAS], "current": _current(db, u), "questions": q, "minutes": _limit(db, u, "limits.assessmentMinutes", MINUTES, 5, 180)}


class StartIn(BaseModel): area: Literal[AREAS]; level: int = Field(ge=1, le=LEVELS); lang: str = Field(default="en", max_length=12)  # type: ignore[valid-type]


@router.post("/assessments/start")
def start(b: StartIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _old_enough(db, u); now = M.now_ms()
    db.get(M.User, u.id, with_for_update=True)                      # one start at a time per person
    _close_expired(db, u, now)
    if db.scalar(select(AssessmentAttempt.id).where(AssessmentAttempt.user_id == u.id, AssessmentAttempt.finished_at.is_(None))):
        raise HTTPException(409, "Finish the test you have open first")
    cool = _limit(db, u, "limits.assessmentRetakeHours", 24, 0, 720) * 3_600_000
    last = db.scalar(select(func.max(AssessmentAttempt.finished_at)).where(AssessmentAttempt.user_id == u.id, AssessmentAttempt.area == b.area, AssessmentAttempt.level == b.level))
    if last and last + cool > now: raise HTTPException(429, "You can take this test again later")
    n = _limit(db, u, "limits.assessmentQuestions", 10, 3, 50)
    live = (AssessmentItem.area == b.area, AssessmentItem.level == b.level, AssessmentItem.active.is_(True))
    langs = {x for x, k in db.execute(select(AssessmentItem.lang, func.count()).where(*live).group_by(AssessmentItem.lang)) if k >= n}      # those with enough questions
    lang = next((x for x in (b.lang, b.lang[:2], "en", *sorted(langs)) if x in langs), None)      # never two in one test
    ids = list(db.scalars(select(AssessmentItem.id).where(*live, AssessmentItem.lang == lang).limit(2000))) if lang else []
    if len(ids) < n: raise HTTPException(409, "This test isn't ready yet")
    pick = secrets.SystemRandom().sample(ids, n)
    a = AssessmentAttempt(user_id=u.id, area=b.area, level=b.level, items=[{"id": i, "pick": None} for i in pick], started_at=now, expires_at=now + _limit(db, u, "limits.assessmentMinutes", MINUTES, 5, 180) * 60_000)
    db.add(a); db.commit()
    return _sheet(db, a)


def _mine(db: Session, u: M.User, aid: str, lock: bool = True) -> AssessmentAttempt:
    a = db.get(AssessmentAttempt, aid, with_for_update=lock)
    if not a or a.user_id != u.id: raise HTTPException(404, "Test not found")
    return a


class AnswerIn(BaseModel): itemId: str = Field(min_length=1, max_length=40); pick: int = Field(ge=0, le=5)


@router.post("/assessments/{aid}/answer")
def answer(aid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _mine(db, u, aid); now = M.now_ms()
    if a.finished_at is not None: raise HTTPException(409, "This test is finished")
    if a.expires_at <= now: _finish(db, a, now); db.commit(); raise HTTPException(409, "Time is up: the test was scored")
    items = [dict(x) for x in a.items]
    hit = next((x for x in items if x["id"] == b.itemId), None)
    if not hit: raise HTTPException(404, "Not a question of this test")
    q = db.get(AssessmentItem, b.itemId)
    if q and b.pick >= len(q.body.get("options") or []): raise HTTPException(422, "Pick one of the options")
    hit["pick"] = b.pick; a.items = items; db.commit()
    return {"ok": True, "answered": sum(1 for x in items if x["pick"] is not None)}


@router.post("/assessments/{aid}/finish")
def finish(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _mine(db, u, aid)
    if a.finished_at is None: _finish(db, a, M.now_ms()); db.commit()
    return _result(a)


@router.get("/me/assessments")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(AssessmentAttempt).where(AssessmentAttempt.user_id == u.id, AssessmentAttempt.finished_at.is_not(None))
                      .order_by(AssessmentAttempt.finished_at.desc()).limit(200)).all()
    return {"items": [_result(a) for a in rows]}


class ShownIn(BaseModel): shown: bool


@router.put("/me/assessments/{aid}/shown")
def set_shown(aid: str, b: ShownIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _mine(db, u, aid)
    if a.finished_at is None: raise HTTPException(409, "Finish the test first")
    a.shown = b.shown; db.commit(); return _result(a)


def shown_results(db: Session, *uids: str) -> dict[str, list[dict]]:
    """For the employer a person applies to (job_board.py): only what they chose to show."""
    out: dict[str, list[dict]] = {}
    rows = db.scalars(select(AssessmentAttempt).where(AssessmentAttempt.user_id.in_(uids), AssessmentAttempt.shown.is_(True), AssessmentAttempt.finished_at.is_not(None))
                      .order_by(AssessmentAttempt.finished_at.desc()).limit(2000)).all() if uids else []
    for a in rows: out.setdefault(a.user_id, []).append({"area": a.area, "level": a.level, "score": a.score, "at": a.finished_at, "label": "Scored by an automatic test, not a verification"})
    return out


# ---------- staff ----------
class ItemIn(BaseModel):
    area: Literal[AREAS]; level: int = Field(ge=1, le=LEVELS); lang: str = Field(default="en", pattern=r"^[a-z]{2}(-[A-Z]{2})?$")  # type: ignore[valid-type]
    question: str = Field(min_length=5, max_length=1000); options: list[str] = Field(min_length=2, max_length=6); answer: int = Field(ge=0, le=5)


def _item_json(x: AssessmentItem) -> dict:
    return {"id": x.id, "area": x.area, "level": x.level, "lang": x.lang, "question": x.body["question"], "options": x.body["options"], "active": x.active, "at": x.at}


@staff.get("/admin/assessments/items")
def items(area: Literal[AREAS] | None = None, level: int | None = None, a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):  # type: ignore[valid-type]
    q = select(AssessmentItem)
    if area: q = q.where(AssessmentItem.area == area)
    if level: q = q.where(AssessmentItem.level == level)
    return {"items": [_item_json(x) for x in db.scalars(q.order_by(AssessmentItem.at.desc()).limit(500))]}


@staff.post("/admin/assessments/items")
def add_item(b: ItemIn, a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    opts = [o.strip() for o in b.options]
    if any(not o or len(o) > 200 for o in opts) or len(set(o.lower() for o in opts)) != len(opts): raise HTTPException(422, "Options must be different, 1-200 characters")
    if b.answer >= len(opts): raise HTTPException(422, "The answer must be one of the options")
    from .crypto_store import encrypt
    x = AssessmentItem(area=b.area, level=b.level, lang=b.lang, body={"question": b.question.strip(), "options": opts}, answer_enc=encrypt(str(b.answer)), author=a.id)
    db.add(x); db.flush()
    audit(db, a.handle, "assessments.item_add", f"{x.id} {b.area} L{b.level}"); db.commit(); return _item_json(x)


class ActiveIn(BaseModel): active: bool


@staff.patch("/admin/assessments/items/{iid}")
def set_active(iid: str, b: ActiveIn, a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    x = db.get(AssessmentItem, iid)
    if not x: raise HTTPException(404, "Question not found")
    x.active = b.active; audit(db, a.handle, "assessments.item_publish" if b.active else "assessments.item_unpublish", iid); db.commit(); return _item_json(x)
