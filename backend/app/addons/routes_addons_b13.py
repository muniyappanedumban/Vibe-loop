"""LoopVib add-ons, batch 13 (Glow) — each one switchable in User App Settings (addons.glow.*).

  Curious Corner  ask the community a question with tags; anyone answers (one answer each, editable); upvote answers;
                  the asker marks the best answer; best answers earn points on a leaderboard.
  Wander Lists    a user's curated, ordered list of places in a city — each stop is a Hidden Gem or free text; others follow it
                  and get a nudge when it changes.
  Tongue Swap     post the languages you speak and are learning; find people whose languages complement yours; send a
                  buddy request they can accept or decline.
  Lend-a-Hand     post a volunteering need (cause, place, date, slots); people sign up; the organiser confirms or declines.
"""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, ForeignKey, UniqueConstraint, select, func, or_
from sqlalchemy.orm import Session, Mapped, mapped_column
from ..db import get_db
from .. import models as M
from ..adult import is_known_adult, may_meet, need_adult
from ..models import Base, nid, now_ms
from ..security import current_user, require, audit
from ..routes_addons import on, need, push, who, push_always

router = APIRouter()
from ..perms import perm
STAFF = perm("moderation")
DAY = 86_400_000
UID = lambda: mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)  # noqa: E731

# ============================== models ==============================
class B13Question(Base):
    __tablename__ = "b13_questions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("qq"))
    user_id: Mapped[str] = UID(); title: Mapped[str] = mapped_column(String(140)); body: Mapped[str] = mapped_column(String(1000), default="")
    tags: Mapped[list] = mapped_column(JSON, default=list); best_answer_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B13Answer(Base):
    __tablename__ = "b13_answers"
    __table_args__ = (UniqueConstraint("question_id", "user_id", name="uq_b13_answer_q_user"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("qa"))
    question_id: Mapped[str] = mapped_column(ForeignKey("b13_questions.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = UID()
    text: Mapped[str] = mapped_column(String(1000)); upvotes: Mapped[list] = mapped_column(JSON, default=list)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B13Guide(Base):
    __tablename__ = "b13_guides"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("wl"))
    user_id: Mapped[str] = UID(); title: Mapped[str] = mapped_column(String(80)); city: Mapped[str] = mapped_column(String(60), index=True)
    blurb: Mapped[str] = mapped_column(String(300), default=""); stops: Mapped[list] = mapped_column(JSON, default=list)
    followers: Mapped[list] = mapped_column(JSON, default=list); updated_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B13LangProfile(Base):
    __tablename__ = "b13_lang_profiles"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("lp"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    speaks: Mapped[list] = mapped_column(JSON, default=list); learning: Mapped[list] = mapped_column(JSON, default=list)
    note: Mapped[str] = mapped_column(String(200), default=""); open: Mapped[bool] = mapped_column(Boolean, default=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B13LangRequest(Base):
    __tablename__ = "b13_lang_requests"
    __table_args__ = (UniqueConstraint("from_id", "to_id", name="uq_b13_lang_req_pair"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("lr"))
    from_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    to_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    message: Mapped[str] = mapped_column(String(200), default=""); status: Mapped[str] = mapped_column(String(10), default="pending", index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B13Need(Base):
    __tablename__ = "b13_needs"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("vn"))
    user_id: Mapped[str] = UID(); cause: Mapped[str] = mapped_column(String(20), index=True); title: Mapped[str] = mapped_column(String(80))
    place: Mapped[str] = mapped_column(String(120)); details: Mapped[str] = mapped_column(String(500), default="")
    starts_at: Mapped[int] = mapped_column(BigInteger, index=True); slots: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B13Signup(Base):
    __tablename__ = "b13_signups"
    __table_args__ = (UniqueConstraint("need_id", "user_id", name="uq_b13_signup_need_user"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("vs"))
    need_id: Mapped[str] = mapped_column(ForeignKey("b13_needs.id", ondelete="CASCADE"), index=True); user_id: Mapped[str] = UID()
    note: Mapped[str] = mapped_column(String(140), default=""); status: Mapped[str] = mapped_column(String(10), default="pending")
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

# ============================== helpers ==============================
def blocked_ids(db: Session, uid: str) -> set[str]:
    """Everyone I blocked plus everyone who blocked me."""
    from ..leaving import Away     # away_ids() ∪ pending deletions == away_ids() (it holds them): asked about the people in hand, no platform-wide set
    return Away(db, uid)

def not_restricted(u: M.User):
    from ..routes_trust import assert_not_restricted
    assert_not_restricted(u)

def visible_user(db: Session, uid: str) -> bool:
    t = db.get(M.User, uid); return bool(t and not t.suspended)

# ============================== Curious Corner (Q&A) ==============================
QK = "addons.glow.curiousCorner"; QN = "Curious Corner"
TAG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,23}$")

def clean_tags(v: list[str]) -> list[str]:
    out: list[str] = []
    for t in v:
        t = t.strip().lstrip("#").lower().replace(" ", "-")
        if not TAG_RE.match(t): raise ValueError(f"Tag '{t[:24]}' must be 2-24 letters, numbers or dashes")
        if t not in out: out.append(t)
    if not out: raise ValueError("Add at least one tag")
    return out

def answer_json(db: Session, a: B13Answer, me: M.User, best_id: str | None) -> dict:
    up = a.upvotes or []
    return {"id": a.id, "text": a.text, "at": a.at, "user": who(db, a.user_id), "mine": a.user_id == me.id,
            "upvotes": len(up), "upvoted": me.id in up, "best": a.id == best_id}

def answer_counts(db: Session, rows: list) -> dict[str, int]:
    return dict(db.execute(select(B13Answer.question_id, func.count()).where(B13Answer.question_id.in_([q.id for q in rows])).group_by(B13Answer.question_id)).all())

def question_json(db: Session, q: B13Question, me: M.User, full: bool = False, hide: set[str] | None = None, count: int | None = None) -> dict:
    n = count if count is not None else db.scalar(select(func.count()).select_from(B13Answer).where(B13Answer.question_id == q.id)) or 0
    out = {"id": q.id, "title": q.title, "body": q.body, "tags": q.tags or [], "at": q.at, "user": who(db, q.user_id), "mine": q.user_id == me.id,
           "answers": n, "solved": q.best_answer_id is not None}
    if full:
        hide = hide if hide is not None else blocked_ids(db, me.id)
        _all = list(db.scalars(select(B13Answer).where(B13Answer.question_id == q.id))); hide.load(a.user_id for a in _all) if hasattr(hide, "load") else None
        rows = [a for a in _all if a.user_id not in hide]
        rows.sort(key=lambda a: (a.id != q.best_answer_id, -len(a.upvotes or []), a.at))
        out["list"] = [answer_json(db, a, me, q.best_answer_id) for a in rows]
        out["myAnswer"] = next((x for x in out["list"] if x["mine"]), None)
    return out

def get_question(db: Session, qid: str, u: M.User) -> B13Question:
    q = db.get(B13Question, qid)
    if not q or q.user_id in blocked_ids(db, u.id) or not visible_user(db, q.user_id): raise HTTPException(404, "Question not found")
    return q

def points_for(db: Session, u: M.User | None, uid: str) -> int:
    n = db.scalar(select(func.count()).select_from(B13Question).join(B13Answer, B13Answer.id == B13Question.best_answer_id).where(B13Answer.user_id == uid)) or 0
    return n * int(on(db, u, "addons.glow.curiousBestPoints"))

@router.get("/addons/b13/questions")
def q_list(tag: str | None = Query(None, max_length=24), q: str | None = Query(None, max_length=80), filter: str = Query("all", pattern=r"^(all|open|solved|mine)$"),
           u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, QK, QN)
    hide = blocked_ids(db, u.id)
    s = select(B13Question).order_by(B13Question.at.desc()).limit(300)
    if q and q.strip(): s = s.where(B13Question.title.ilike(f"%{q.strip().replace('%', '').replace('_', '')}%"))
    if filter == "mine": s = s.where(B13Question.user_id == u.id)
    elif filter == "open": s = s.where(B13Question.best_answer_id.is_(None))
    elif filter == "solved": s = s.where(B13Question.best_answer_id.is_not(None))
    t = tag.strip().lstrip("#").lower() if tag else None
    from ..leaving import pre
    from ..v2common import people
    rows = pre(hide, db.scalars(s)); _people = people(db, (x.user_id for x in rows))
    rows = [x for x in rows if x.user_id not in hide and (not t or t in (x.tags or [])) and visible_user(db, x.user_id)]
    tags: dict[str, int] = {}
    for x in db.scalars(select(B13Question).order_by(B13Question.at.desc()).limit(300)):
        if x.user_id in hide: continue
        for tg in x.tags or []: tags[tg] = tags.get(tg, 0) + 1
    n = answer_counts(db, rows[:60])
    return {"questions": [question_json(db, x, u, count=n.get(x.id, 0)) for x in rows[:60]], "tags": [k for k, _ in sorted(tags.items(), key=lambda kv: -kv[1])[:20]],
            "myPoints": points_for(db, u, u.id)}

class QuestionIn(BaseModel):
    title: str = Field(min_length=10, max_length=140); body: str = Field(default="", max_length=1000); tags: list[str] = Field(min_length=1, max_length=5)
    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str]) -> list[str]: return clean_tags(v)
@router.post("/addons/b13/questions")
def q_create(b: QuestionIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, QK, QN); not_restricted(u)
    today = now_ms() - DAY
    n = db.scalar(select(func.count()).select_from(B13Question).where(B13Question.user_id == u.id, B13Question.at > today)) or 0
    if n >= (cap := int(on(db, u, "addons.glow.curiousQuestionsPerDay"))): raise HTTPException(429, f"You can ask {cap} questions a day — try again tomorrow")
    q = B13Question(user_id=u.id, title=b.title.strip(), body=b.body.strip(), tags=b.tags); db.add(q); db.commit()
    return question_json(db, q, u, True)

@router.get("/addons/b13/questions/leaders")
def q_leaders(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, QK, QN)
    per = int(on(db, u, "addons.glow.curiousBestPoints")); hide = blocked_ids(db, u.id)
    rows = db.execute(select(B13Answer.user_id, func.count()).join(B13Question, B13Question.best_answer_id == B13Answer.id)
                      .group_by(B13Answer.user_id).order_by(func.count().desc()).limit(40)).all()
    out = [{"user": who(db, uid), "best": n, "points": n * per} for uid, n in rows if uid not in hide and visible_user(db, uid)]
    return {"perBest": per, "leaders": out[:20], "myPoints": points_for(db, u, u.id)}

@router.get("/addons/b13/questions/{qid}")
def q_get(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, QK, QN); return question_json(db, get_question(db, qid, u), u, True)

@router.delete("/addons/b13/questions/{qid}")
def q_delete(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, QK, QN)
    q = db.get(B13Question, qid)
    if not q or q.user_id != u.id: raise HTTPException(404, "Question not found")
    db.delete(q); db.commit(); return {"ok": True}

class AnswerIn(BaseModel): text: str = Field(min_length=2, max_length=1000)
@router.post("/addons/b13/questions/{qid}/answer")
def q_answer(qid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One answer per person per question — answering again edits it."""
    need(db, u, QK, QN); not_restricted(u)
    q = get_question(db, qid, u)
    if q.user_id == u.id: raise HTTPException(400, "You can't answer your own question")
    a = db.scalar(select(B13Answer).where(B13Answer.question_id == qid, B13Answer.user_id == u.id))
    if a: a.text = b.text.strip()
    else:
        a = B13Answer(question_id=qid, user_id=u.id, text=b.text.strip(), upvotes=[]); db.add(a)
        push(q.user_id, "New answer to your question", f"{u.name}: {b.text.strip()[:80]}", "CuriousQuestion", {"id": q.id})
    db.commit(); return question_json(db, q, u, True)

def get_answer(db: Session, aid: str, u: M.User) -> tuple[B13Answer, B13Question]:
    a = db.get(B13Answer, aid)
    if not a or a.user_id in blocked_ids(db, u.id) or not visible_user(db, a.user_id): raise HTTPException(404, "Answer not found")
    return a, get_question(db, a.question_id, u)

@router.post("/addons/b13/answers/{aid}/upvote")
def a_upvote(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, QK, QN); not_restricted(u)
    a, q = get_answer(db, aid, u)
    if a.user_id == u.id: raise HTTPException(400, "You can't upvote your own answer")
    up = list(a.upvotes or [])
    if u.id in up: up.remove(u.id)
    else: up.append(u.id)
    a.upvotes = up; db.commit(); return answer_json(db, a, u, q.best_answer_id)

@router.post("/addons/b13/answers/{aid}/best")
def a_best(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Asker marks (or un-marks) the best answer. Picking another answer moves the badge."""
    need(db, u, QK, QN)
    a, q = get_answer(db, aid, u)
    if q.user_id != u.id: raise HTTPException(403, "Only the person who asked can pick the best answer")
    if q.best_answer_id == a.id: q.best_answer_id = None
    else:
        q.best_answer_id = a.id
        pts = int(on(db, u, "addons.glow.curiousBestPoints"))
        push(a.user_id, "Your answer was picked as the best", f"+{pts} points · {q.title[:80]}", "CuriousQuestion", {"id": q.id})
    db.commit(); return question_json(db, q, u, True)

@router.delete("/addons/b13/answers/{aid}")
def a_delete(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, QK, QN)
    a = db.get(B13Answer, aid)
    if not a or a.user_id != u.id: raise HTTPException(404, "Answer not found")
    q = db.get(B13Question, a.question_id)
    if q and q.best_answer_id == a.id: q.best_answer_id = None
    db.delete(a); db.commit(); return {"ok": True}

@router.get("/admin/addons/b13/questions")
def admin_q_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    rows = list(db.scalars(select(B13Question).order_by(B13Question.at.desc()).limit(100)))
    from ..v2common import people
    _people = people(db, (q.user_id for q in rows)); n = answer_counts(db, rows)
    return [question_json(db, q, a, count=n.get(q.id, 0)) for q in rows]
@router.delete("/admin/addons/b13/questions/{qid}")
def admin_q_delete(qid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if q := db.get(B13Question, qid): db.delete(q)
    audit(db, a.handle, "addons.curious_question_remove", qid); db.commit(); return {"ok": True}
@router.delete("/admin/addons/b13/answers/{aid}")
def admin_a_delete(aid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if x := db.get(B13Answer, aid):
        q = db.get(B13Question, x.question_id)
        if q and q.best_answer_id == x.id: q.best_answer_id = None
        db.delete(x)
    audit(db, a.handle, "addons.curious_answer_remove", aid); db.commit(); return {"ok": True}

# ============================== Wander Lists (Local Guides) ==============================
GK = "addons.glow.wanderLists"; GN = "Wander Lists"
def city_norm(c: str) -> str: return " ".join(w.capitalize() for w in c.strip().split())

def gem_model():
    from .routes_addons_b4 import B4Gem
    return B4Gem

def stop_json(db: Session, s: dict) -> dict:
    out = {"name": s.get("name", ""), "note": s.get("note", ""), "gemId": s.get("gemId"), "area": s.get("area", ""), "gem": None}
    if s.get("gemId") and (g := db.get(gem_model(), s["gemId"])):
        out.update(name=g.name, area=g.area, gem={"id": g.id, "category": g.category, "why": g.why, "upvotes": len(g.upvotes or [])})
    return out

def guide_json(db: Session, g: B13Guide, me: M.User, full: bool = False) -> dict:
    f = g.followers or []
    out = {"id": g.id, "title": g.title, "city": g.city, "blurb": g.blurb, "at": g.at, "updatedAt": g.updated_at, "user": who(db, g.user_id),
           "mine": g.user_id == me.id, "stopCount": len(g.stops or []), "followers": len(f), "following": me.id in f}
    if full: out["stops"] = [stop_json(db, s) for s in g.stops or []]
    return out

def get_guide(db: Session, gid: str, u: M.User) -> B13Guide:
    g = db.get(B13Guide, gid)
    if not g or g.user_id in blocked_ids(db, u.id) or not visible_user(db, g.user_id): raise HTTPException(404, "Guide not found")
    return g

class StopIn(BaseModel):
    gemId: str | None = Field(default=None, max_length=40); name: str = Field(default="", max_length=80)
    area: str = Field(default="", max_length=60); note: str = Field(default="", max_length=200)
class GuideIn(BaseModel):
    title: str = Field(min_length=3, max_length=80); city: str = Field(min_length=2, max_length=60); blurb: str = Field(default="", max_length=300)
    stops: list[StopIn] = Field(min_length=1, max_length=50)

def build_stops(db: Session, u: M.User, stops: list[StopIn]) -> list[dict]:
    cap = int(on(db, u, "addons.glow.wanderListMaxStops"))
    if len(stops) > cap: raise HTTPException(400, f"A list can hold up to {cap} stops")
    out = []; shut = blocked_ids(db, u.id)
    for i, s in enumerate(stops):
        if s.gemId:
            if not on(db, u, "addons.glow.hiddenGems"): raise HTTPException(400, "Hidden Gems is turned off — add this stop as free text")
            g = db.get(gem_model(), s.gemId)
            if not g or g.user_id in shut: raise HTTPException(400, f"Stop {i + 1}: that Hidden Gem no longer exists")
            out.append({"gemId": g.id, "name": g.name, "area": g.area, "note": s.note.strip()})
        else:
            if len(s.name.strip()) < 2: raise HTTPException(400, f"Stop {i + 1} needs a place name")
            out.append({"gemId": None, "name": s.name.strip(), "area": s.area.strip(), "note": s.note.strip()})
    keys = [(x["gemId"] or x["name"].lower()) for x in out]
    if len(set(keys)) != len(keys): raise HTTPException(400, "Each place can only appear once in a list")
    return out

@router.get("/addons/b13/guides")
def guide_list(city: str | None = Query(None, max_length=60), view: str = Query("all", pattern=r"^(all|mine|following)$"),
               u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, GK, GN)
    s = select(B13Guide).order_by(B13Guide.updated_at.desc()).limit(300)
    if city and city.strip(): s = s.where(B13Guide.city == city_norm(city))
    if view == "mine": s = s.where(B13Guide.user_id == u.id)
    hide = blocked_ids(db, u.id)
    from ..leaving import pre
    from ..v2common import people
    rows = pre(hide, db.scalars(s)); _people = people(db, (g.user_id for g in rows))
    rows = [g for g in rows if g.user_id not in hide and visible_user(db, g.user_id) and (view != "following" or u.id in (g.followers or []))]
    cities = [c for c, in db.execute(select(B13Guide.city).group_by(B13Guide.city).order_by(func.count().desc()).limit(20))]
    return {"cities": cities, "guides": [guide_json(db, g, u) for g in rows[:60]]}

@router.get("/addons/b13/guides/gem-picks")
def guide_gem_picks(q: str | None = Query(None, max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Hidden Gems you can drop into a list (empty when Hidden Gems is off)."""
    need(db, u, GK, GN)
    if not on(db, u, "addons.glow.hiddenGems"): return {"enabled": False, "gems": []}
    G = gem_model(); s = select(G).order_by(G.at.desc()).limit(200)
    if q and q.strip():
        k = f"%{q.strip().replace('%', '').replace('_', '')}%"; s = s.where(or_(G.name.ilike(k), G.area.ilike(k)))
    hide = blocked_ids(db, u.id)
    return {"enabled": True, "gems": [{"id": g.id, "name": g.name, "area": g.area, "category": g.category} for g in __import__("app.leaving", fromlist=["pre"]).pre(hide, db.scalars(s)) if g.user_id not in hide][:40]}

@router.post("/addons/b13/guides")
def guide_create(b: GuideIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, GK, GN); not_restricted(u)
    if (db.scalar(select(func.count()).select_from(B13Guide).where(B13Guide.user_id == u.id)) or 0) >= 30: raise HTTPException(429, "You can keep up to 30 lists")
    g = B13Guide(user_id=u.id, title=b.title.strip(), city=city_norm(b.city), blurb=b.blurb.strip(), stops=build_stops(db, u, b.stops), followers=[])
    db.add(g); db.commit(); return guide_json(db, g, u, True)

@router.get("/addons/b13/guides/{gid}")
def guide_get(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, GK, GN); return guide_json(db, get_guide(db, gid, u), u, True)

@router.put("/addons/b13/guides/{gid}")
def guide_update(gid: str, b: GuideIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, GK, GN); not_restricted(u)
    g = get_guide(db, gid, u)
    if g.user_id != u.id: raise HTTPException(403, "Only the author can edit this list")
    g.title = b.title.strip(); g.city = city_norm(b.city); g.blurb = b.blurb.strip(); g.stops = build_stops(db, u, b.stops); g.updated_at = now_ms()
    for f in (g.followers or [])[:200]: push(f, "A Wander List you follow was updated", f"{g.title} · {len(g.stops)} stops", "WanderList", {"id": g.id})
    db.commit(); return guide_json(db, g, u, True)

@router.post("/addons/b13/guides/{gid}/follow")
def guide_follow(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, GK, GN)
    g = get_guide(db, gid, u)
    if g.user_id == u.id: raise HTTPException(400, "You can't follow your own list")
    f = list(g.followers or [])
    if u.id in f: f.remove(u.id)
    else:
        f.append(u.id)
        if len(f) in (1, 10, 50, 100): push(g.user_id, "People are following your Wander List", f"{g.title}: {len(f)} follower{'s' if len(f) > 1 else ''}", "WanderList", {"id": g.id})
    g.followers = f; db.commit(); return guide_json(db, g, u, True)

@router.delete("/addons/b13/guides/{gid}")
def guide_delete(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, GK, GN)
    g = db.get(B13Guide, gid)
    if not g or g.user_id != u.id: raise HTTPException(404, "Guide not found")
    db.delete(g); db.commit(); return {"ok": True}

@router.get("/admin/addons/b13/guides")
def admin_guides(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return [guide_json(db, g, a) for g in db.scalars(select(B13Guide).order_by(B13Guide.at.desc()).limit(100))]
@router.delete("/admin/addons/b13/guides/{gid}")
def admin_guide_delete(gid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if g := db.get(B13Guide, gid): db.delete(g)
    audit(db, a.handle, "addons.wander_list_remove", gid); db.commit(); return {"ok": True}

# ============================== Tongue Swap (Language Buddy Board) ==============================
LK = "addons.glow.tongueSwap"; LN = "Tongue Swap"
LANGS = {"en": "English", "hi": "Hindi", "bn": "Bengali", "ta": "Tamil", "te": "Telugu", "kn": "Kannada", "ml": "Malayalam", "mr": "Marathi",
         "gu": "Gujarati", "pa": "Punjabi", "ur": "Urdu", "or": "Odia", "as": "Assamese", "es": "Spanish", "fr": "French", "de": "German",
         "it": "Italian", "pt": "Portuguese", "ru": "Russian", "ar": "Arabic", "ja": "Japanese", "ko": "Korean", "zh": "Mandarin", "tr": "Turkish", "id": "Indonesian"}

def lang_list(v: list[str]) -> list[str]:
    out: list[str] = []
    for c in v:
        c = c.strip().lower()
        if c not in LANGS: raise ValueError(f"Unknown language '{c[:10]}'")
        if c not in out: out.append(c)
    return out

def profile_json(db: Session, p: B13LangProfile, me: M.User) -> dict:
    return {"user": who(db, p.user_id), "speaks": p.speaks or [], "learning": p.learning or [], "note": p.note, "open": p.open, "at": p.at, "mine": p.user_id == me.id}

def my_profile(db: Session, u: M.User) -> B13LangProfile | None: return db.scalar(select(B13LangProfile).where(B13LangProfile.user_id == u.id))

def complement(a: B13LangProfile, b: B13LangProfile) -> tuple[list[str], list[str]]:
    """(languages b can teach a, languages a can teach b)"""
    return [x for x in a.learning or [] if x in (b.speaks or [])], [x for x in b.learning or [] if x in (a.speaks or [])]

def request_json(db: Session, r: B13LangRequest, me: M.User) -> dict:
    other = r.to_id if r.from_id == me.id else r.from_id
    return {"id": r.id, "message": r.message, "status": r.status, "at": r.at, "incoming": r.to_id == me.id, "user": who(db, other)}

class LangProfileIn(BaseModel):
    speaks: list[str] = Field(min_length=1, max_length=8); learning: list[str] = Field(min_length=1, max_length=5)
    note: str = Field(default="", max_length=200); open: bool = True
    @field_validator("speaks", "learning")
    @classmethod
    def _langs(cls, v: list[str]) -> list[str]: return lang_list(v)

@router.get("/addons/b13/lang")
def lang_home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, LK, LN)
    p = my_profile(db, u); hide = blocked_ids(db, u.id)
    reqs = [r for r in db.scalars(select(B13LangRequest).where(or_(B13LangRequest.from_id == u.id, B13LangRequest.to_id == u.id)).order_by(B13LangRequest.at.desc()))
            if (r.to_id if r.from_id == u.id else r.from_id) not in hide]
    rj = [request_json(db, r, u) for r in reqs]
    return {"languages": LANGS, "profile": profile_json(db, p, u) if p else None,
            "incoming": [r for r in rj if r["incoming"] and r["status"] == "pending"], "outgoing": [r for r in rj if not r["incoming"] and r["status"] == "pending"],
            "buddies": [r for r in rj if r["status"] == "accepted"]}

@router.put("/addons/b13/lang/profile")
def lang_profile_save(b: LangProfileIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, LK, LN); not_restricted(u)
    if set(b.speaks) & set(b.learning): raise HTTPException(400, "A language can't be in both 'speak' and 'learning'")
    p = my_profile(db, u)
    if p: p.speaks = b.speaks; p.learning = b.learning; p.note = b.note.strip(); p.open = b.open; p.at = now_ms()
    else: p = B13LangProfile(user_id=u.id, speaks=b.speaks, learning=b.learning, note=b.note.strip(), open=b.open); db.add(p)
    db.commit(); return profile_json(db, p, u)

@router.delete("/addons/b13/lang/profile")
def lang_profile_delete(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, LK, LN)
    if p := my_profile(db, u): db.delete(p)
    for r in db.scalars(select(B13LangRequest).where(or_(B13LangRequest.from_id == u.id, B13LangRequest.to_id == u.id), B13LangRequest.status == "pending")): db.delete(r)
    db.commit(); return {"ok": True}

@router.get("/addons/b13/lang/matches")
def lang_matches(lang: str | None = Query(None, max_length=5), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, LK, LN)
    me = my_profile(db, u)
    if not me: raise HTTPException(409, "Set up your languages first")
    hide = blocked_ids(db, u.id)
    pending = {r.to_id: r.status for r in db.scalars(select(B13LangRequest).where(B13LangRequest.from_id == u.id))}
    pending.update({r.from_id: ("incoming" if r.status == "pending" else r.status) for r in db.scalars(select(B13LangRequest).where(B13LangRequest.to_id == u.id))})
    out = []
    from ..v2common import people
    rows = __import__("app.leaving", fromlist=["pre"]).pre(hide, db.scalars(select(B13LangProfile).where(B13LangProfile.open == True, B13LangProfile.user_id != u.id).limit(1000)))  # noqa: E712
    _people = people(db, (p.user_id for p in rows))
    for p in rows:
        if p.user_id in hide or not visible_user(db, p.user_id): continue
        teach_me, teach_them = complement(me, p)
        if not teach_me or not teach_them or (lang and lang not in teach_me) or not may_meet(db, u, db.get(M.User, p.user_id)): continue
        out.append({**profile_json(db, p, u), "teachesYou": teach_me, "learnsFromYou": teach_them, "request": pending.get(p.user_id), "score": len(teach_me) + len(teach_them)})
    out.sort(key=lambda x: (-x["score"], -x["at"]))
    return out[:50]

class LangReqIn(BaseModel): to: str = Field(min_length=1, max_length=40); message: str = Field(default="", max_length=200)
@router.post("/addons/b13/lang/requests")
def lang_request(b: LangReqIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, LK, LN); not_restricted(u)
    from ..leaving import blocked_between
    if b.to == u.id: raise HTTPException(400, "You can't buddy up with yourself")
    me = my_profile(db, u)
    if not me: raise HTTPException(409, "Set up your languages first")
    them = db.scalar(select(B13LangProfile).where(B13LangProfile.user_id == b.to))
    if not them or not them.open or not visible_user(db, b.to) or blocked_between(db, u.id, b.to) or not may_meet(db, u, db.get(M.User, b.to)): raise HTTPException(404, "That person isn't on the board")
    teach_me, teach_them = complement(me, them)
    if not teach_me or not teach_them: raise HTTPException(400, "Your languages don't complement each other")
    if db.scalar(select(B13LangRequest).where(B13LangRequest.from_id == b.to, B13LangRequest.to_id == u.id)): raise HTTPException(409, "They already sent you a request — check your inbox")
    if old := db.scalar(select(B13LangRequest).where(B13LangRequest.from_id == u.id, B13LangRequest.to_id == b.to)):
        raise HTTPException(409, "You're already buddies" if old.status == "accepted" else "You already asked this person")
    n = db.scalar(select(func.count()).select_from(B13LangRequest).where(B13LangRequest.from_id == u.id, B13LangRequest.at > now_ms() - DAY)) or 0
    if n >= (cap := int(on(db, u, "addons.glow.tongueSwapRequestsPerDay"))): raise HTTPException(429, f"You can send {cap} buddy requests a day")
    r = B13LangRequest(from_id=u.id, to_id=b.to, message=b.message.strip(), status="pending"); db.add(r); db.commit()
    push(b.to, "New language buddy request", f"{u.name} can help with {', '.join(LANGS[x] for x in teach_them)}", "TongueSwap")
    return request_json(db, r, u)

class RespondIn(BaseModel): accept: bool
@router.post("/addons/b13/lang/requests/{rid}/respond")
def lang_respond(rid: str, b: RespondIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, LK, LN)
    r = db.get(B13LangRequest, rid)
    if not r or r.to_id != u.id: raise HTTPException(404, "Request not found")
    if r.status != "pending": raise HTTPException(409, "You already answered this request")
    if b.accept and (r.from_id in blocked_ids(db, u.id) or not visible_user(db, r.from_id) or not may_meet(db, u, db.get(M.User, r.from_id))): raise HTTPException(404, "Request not found")
    r.status = "accepted" if b.accept else "declined"; db.commit()
    if b.accept: push(r.from_id, "You have a new language buddy", f"{u.name} accepted — say hi in chat", "TongueSwap")
    return request_json(db, r, u)

@router.delete("/addons/b13/lang/requests/{rid}")
def lang_request_delete(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Sender cancels a pending request, or either side ends an accepted buddy pair."""
    need(db, u, LK, LN)
    r = db.get(B13LangRequest, rid)
    if not r or u.id not in (r.from_id, r.to_id) or (r.status == "pending" and r.from_id != u.id) or r.status == "declined": raise HTTPException(404, "Request not found")
    db.delete(r); db.commit(); return {"ok": True}

@router.get("/admin/addons/b13/lang")
def admin_lang(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return [profile_json(db, p, a) for p in db.scalars(select(B13LangProfile).order_by(B13LangProfile.at.desc()).limit(100))]
@router.delete("/admin/addons/b13/lang/{uid}")
def admin_lang_delete(uid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if p := db.scalar(select(B13LangProfile).where(B13LangProfile.user_id == uid)): db.delete(p)
    audit(db, a.handle, "addons.tongue_swap_profile_remove", uid); db.commit(); return {"ok": True}

# ============================== Lend-a-Hand (Volunteer Board) ==============================
VK = "addons.glow.lendAHand"; VN = "Lend-a-Hand"
CAUSES = {"environment": "Environment", "animals": "Animals", "education": "Education", "health": "Health", "elders": "Elder care",
          "food": "Food relief", "community": "Community", "disaster": "Disaster relief", "other": "Other"}
CAUSE_RE = r"^(environment|animals|education|health|elders|food|community|disaster|other)$"

def signup_json(db: Session, s: B13Signup) -> dict:
    return {"id": s.id, "user": who(db, s.user_id), "note": s.note, "status": s.status, "at": s.at}

def need_json(db: Session, n: B13Need, me: M.User, full: bool = False) -> dict:
    sups = list(db.scalars(select(B13Signup).where(B13Signup.need_id == n.id).order_by(B13Signup.at)))
    conf = sum(1 for s in sups if s.status == "confirmed"); mine = next((s for s in sups if s.user_id == me.id), None)
    out = {"id": n.id, "cause": n.cause, "causeLabel": CAUSES.get(n.cause, n.cause), "title": n.title, "place": n.place, "details": n.details,
           "startsAt": n.starts_at, "slots": n.slots, "confirmed": conf, "pending": sum(1 for s in sups if s.status == "pending"),
           "full": conf >= n.slots, "status": n.status, "past": n.starts_at <= now_ms(), "at": n.at, "organiser": who(db, n.user_id),
           "mine": n.user_id == me.id, "mySignup": signup_json(db, mine) if mine else None}
    if full and n.user_id == me.id: out["signups"] = [signup_json(db, s) for s in sups]
    return out

def get_need(db: Session, vid: str, u: M.User) -> B13Need:
    n = db.get(B13Need, vid)
    if not n or n.user_id in blocked_ids(db, u.id) or not visible_user(db, n.user_id): raise HTTPException(404, "Need not found")
    return n

@router.get("/addons/b13/needs")
def need_list(cause: str | None = Query(None, pattern=CAUSE_RE), view: str = Query("upcoming", pattern=r"^(upcoming|mine|joined)$"),
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, VK, VN)
    s = select(B13Need)
    if view == "upcoming": s = s.where(B13Need.starts_at > now_ms(), B13Need.status == "open").order_by(B13Need.starts_at)
    elif view == "mine": s = s.where(B13Need.user_id == u.id).order_by(B13Need.starts_at.desc())
    else: s = s.where(B13Need.id.in_(select(B13Signup.need_id).where(B13Signup.user_id == u.id))).order_by(B13Need.starts_at.desc())
    if cause: s = s.where(B13Need.cause == cause)
    hide = blocked_ids(db, u.id)
    from ..v2common import people
    rows = __import__("app.leaving", fromlist=["pre"]).pre(hide, db.scalars(s.limit(200))); _people = people(db, (n.user_id for n in rows))
    return {"causes": CAUSES, "needs": [need_json(db, n, u) for n in [n for n in rows if n.user_id not in hide and visible_user(db, n.user_id) and (view != "upcoming" or n.user_id == u.id or (is_known_adult(u) and is_known_adult(db.get(M.User, n.user_id))))][:60]]}

class NeedIn(BaseModel):
    cause: str = Field(pattern=CAUSE_RE); title: str = Field(min_length=5, max_length=80); place: str = Field(min_length=2, max_length=120)
    details: str = Field(default="", max_length=500); startsAt: int; slots: int = Field(ge=1, le=500)
@router.post("/addons/b13/needs")
def need_create(b: NeedIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, VK, VN); not_restricted(u); need_adult(u, "Volunteering here is for adults (18+)")
    if not now_ms() + 3_600_000 <= b.startsAt <= now_ms() + 120 * DAY: raise HTTPException(400, "The date must be between 1 hour and 120 days away")
    if b.slots > (cap := int(on(db, u, "addons.glow.lendAHandMaxSlots"))): raise HTTPException(400, f"Up to {cap} volunteer slots per need")
    open_n = db.scalar(select(func.count()).select_from(B13Need).where(B13Need.user_id == u.id, B13Need.status == "open", B13Need.starts_at > now_ms())) or 0
    if open_n >= 10: raise HTTPException(429, "You can have 10 open needs at a time")
    n = B13Need(user_id=u.id, cause=b.cause, title=b.title.strip(), place=b.place.strip(), details=b.details.strip(), starts_at=b.startsAt, slots=b.slots)
    db.add(n); db.commit(); return need_json(db, n, u, True)

@router.get("/addons/b13/needs/{vid}")
def need_get(vid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, VK, VN); n = get_need(db, vid, u); known = is_known_adult(u) and is_known_adult(db.get(M.User, n.user_id))
    if not known and n.user_id != u.id and not db.scalar(select(B13Signup.id).where(B13Signup.need_id == vid, B13Signup.user_id == u.id)): raise HTTPException(404, "Need not found")      # the place is for who may come
    return need_json(db, n, u, True)

class SignupIn(BaseModel): note: str = Field(default="", max_length=140)
@router.post("/addons/b13/needs/{vid}/signup")
def need_signup(vid: str, b: SignupIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, VK, VN); not_restricted(u); need_adult(u, "Volunteering here is for adults (18+)")
    n = get_need(db, vid, u)
    if n.user_id == u.id: raise HTTPException(400, "You're organising this one")
    if n.status != "open" or n.starts_at <= now_ms() or not is_known_adult(db.get(M.User, n.user_id)): raise HTTPException(409, "Sign-ups for this need are closed")
    if db.scalar(select(B13Signup).where(B13Signup.need_id == vid, B13Signup.user_id == u.id)): raise HTTPException(409, "You've already signed up")
    conf = db.scalar(select(func.count()).select_from(B13Signup).where(B13Signup.need_id == vid, B13Signup.status == "confirmed")) or 0
    if conf >= n.slots: raise HTTPException(409, "All slots are filled")
    db.add(B13Signup(need_id=vid, user_id=u.id, note=b.note.strip(), status="pending")); db.commit()
    push(n.user_id, "New volunteer sign-up", f"{u.name} wants to help with {n.title[:60]}", "LendAHandNeed", {"id": n.id})
    return need_json(db, n, u, True)

@router.delete("/addons/b13/needs/{vid}/signup")
def need_withdraw(vid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, VK, VN)
    n = db.get(B13Need, vid)   # also across a block: one who was let in may always go
    if not n: raise HTTPException(404, "Need not found")
    s = db.scalar(select(B13Signup).where(B13Signup.need_id == vid, B13Signup.user_id == u.id))
    if not s: raise HTTPException(404, "You haven't signed up")
    was = s.status; db.delete(s); db.commit()
    if was == "confirmed": push_always(n.user_id, "A volunteer dropped out", f"Someone can no longer make {n.title[:60]}", "LendAHandNeed", {"id": n.id})
    if n.user_id in blocked_ids(db, u.id): return {"id": n.id, "withdrawn": True}
    return need_json(db, n, u, True)

class DecideIn(BaseModel): confirm: bool
@router.post("/addons/b13/signups/{sid}/decide")
def signup_decide(sid: str, b: DecideIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, VK, VN)
    s = db.get(B13Signup, sid)
    n = db.get(B13Need, s.need_id) if s else None
    if not s or not n: raise HTTPException(404, "Sign-up not found")
    if n.user_id != u.id: raise HTTPException(403, "Only the organiser can confirm volunteers")
    n = db.get(B13Need, n.id, with_for_update=True, populate_existing=True)   # the places are counted under it: two confirmations at once can't both take the last
    s = db.get(B13Signup, sid, with_for_update=True, populate_existing=True)
    if not s or not n: raise HTTPException(404, "Sign-up not found")
    if b.confirm and s.status != "confirmed":
        if not is_known_adult(db.get(M.User, s.user_id)): raise HTTPException(409, "This person can't be confirmed")
        conf = db.scalar(select(func.count()).select_from(B13Signup).where(B13Signup.need_id == n.id, B13Signup.status == "confirmed")) or 0
        if conf >= n.slots: raise HTTPException(409, "All slots are already filled")
    s.status = "confirmed" if b.confirm else "declined"
    k = db.get(M.KV, ("b13_told", s.id)); told = list(((k.value if k else None) or {}).get("told") or []); first = s.status not in told   # each answer is told once, however often it is turned over
    if first: db.merge(M.KV(ns="b13_told", key=s.id, value={"told": [*told, s.status]}))
    db.commit()
    if first: push_always(s.user_id, "You're confirmed to volunteer" if b.confirm else "Volunteer sign-up update",
         f"{n.title[:60]} · {n.place[:40]}" if b.confirm else f"The organiser couldn't fit you in for {n.title[:60]}", "LendAHandNeed", {"id": n.id})
    return need_json(db, n, u, True)

class NeedStatusIn(BaseModel): status: str = Field(pattern=r"^(open|closed)$")
@router.post("/addons/b13/needs/{vid}/status")
def need_status(vid: str, b: NeedStatusIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, VK, VN)
    n = get_need(db, vid, u)
    if n.user_id != u.id: raise HTTPException(403, "Only the organiser can change this")
    n.status = b.status; db.commit(); return need_json(db, n, u, True)

@router.delete("/addons/b13/needs/{vid}")
def need_delete(vid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, VK, VN)
    n = db.get(B13Need, vid)
    if not n or n.user_id != u.id: raise HTTPException(404, "Need not found")
    for s in db.scalars(select(B13Signup).where(B13Signup.need_id == vid, B13Signup.status != "declined")):
        push_always(s.user_id, "A volunteering need was cancelled", n.title[:80], "LendAHand")
    db.delete(n); db.commit(); return {"ok": True}

@router.get("/admin/addons/b13/needs")
def admin_needs(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return [need_json(db, n, a) for n in db.scalars(select(B13Need).order_by(B13Need.at.desc()).limit(100))]
@router.delete("/admin/addons/b13/needs/{vid}")
def admin_need_delete(vid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if n := db.get(B13Need, vid): db.delete(n)
    audit(db, a.handle, "addons.lend_a_hand_remove", vid); db.commit(); return {"ok": True}

# ============================== admin overview ==============================
@router.get("/admin/addons/b13")
def admin_b13(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    wk = now_ms() - 7 * DAY
    c = lambda model: db.scalar(select(func.count()).select_from(model).where(model.at > wk)) or 0  # noqa: E731
    items = [("Curious Corner", "curiousCorner", c(B13Question) + c(B13Answer)), ("Wander Lists", "wanderLists", c(B13Guide)),
             ("Tongue Swap", "tongueSwap", c(B13LangProfile) + c(B13LangRequest)), ("Lend-a-Hand", "lendAHand", c(B13Need) + c(B13Signup))]
    return {"title": "Glow Extras · Batch 13", "module": "glow",
            "items": [{"name": n, "flag": f"addons.glow.{k}", "on": bool(on(db, None, f"addons.glow.{k}")), "week": w} for n, k, w in items]}
