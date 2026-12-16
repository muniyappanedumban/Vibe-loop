"""R90 / owner docs IOS §05, PAY §4: Admin Academy content system. Lessons the admin writes, short checks, progress, mandatory per role.
No new tables (KV):
  ("academy", <lessonId>)       {title, body, page?, roles[], questions[{q, options[], answer}], published, version, by, at}
  ("acadone", "<uid>:<lessonId>") {version, at, score}    — a staff member's pass; erased with the account (erase_extra BY_PERSON)
Routes:
  GET  /admin/academy/lessons                any staff: published lessons (editors also see drafts), with my status + what my role must do
  GET  /admin/academy/lessons/{lid}          any staff: one lesson, questions WITHOUT answers (editors get answers)
  POST /admin/academy/lessons/{lid}/check    any staff: {answers: [int]} → {score, of, passed}; all right = passed; never which were wrong; 5 tries an hour
  PUT  /admin/academy/lessons/{lid}          content.write: create / edit (any change to body or questions = new version: earlier passes need redoing)
  POST /admin/academy/starter                content.write: adds the RAJI lessons that are not there yet, as drafts; never overwrites a lesson
  GET  /admin/academy/progress               roles.read: per staff member, mandatory lessons done / not done (no answers, no scores of others' attempts)
Rules-based, no AI. Plain text body (shown as text, never as HTML)."""
import json
import re
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm, user_perms, STAFF_ROLES
from .security import audit

router = APIRouter(tags=["academy"])
NS, DONE = "academy", "acadone"
ID = re.compile(r"^[a-z0-9-]{3,40}$")
TRIES = 5      # checks per lesson per person per hour


class Question(BaseModel):
    q: str = Field(min_length=3, max_length=300)
    options: list[str] = Field(min_length=2, max_length=6)
    answer: int = Field(ge=0, le=5)


class LessonIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=10, max_length=20_000)
    page: str | None = Field(default=None, max_length=40)          # the admin page this lesson teaches (help link)
    roles: list[str] = Field(default_factory=list, max_length=len(STAFF_ROLES))   # mandatory for these staff roles
    questions: list[Question] = Field(default_factory=list, max_length=20)
    published: bool = False


def _editor(db: Session, u: M.User) -> bool: return u.role == "owner" or "content.write" in user_perms(db, u)


def _all(db: Session) -> dict[str, dict]:
    return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS).limit(500)) if isinstance(r.value, dict)}


def _done(db: Session, uid: str) -> dict[str, dict]:
    return {r.key.split(":", 1)[1]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == DONE, M.KV.key.startswith(f"{uid}:", autoescape=True))) if isinstance(r.value, dict)}


def _status(lesson: dict, done: dict | None) -> str:
    if not done: return "todo"
    return "done" if done.get("version") == lesson.get("version") else "redo"     # the lesson changed since: do it again


def _public(lid: str, v: dict, answers: bool) -> dict:
    qs = [{"q": q["q"], "options": q["options"], **({"answer": q["answer"]} if answers else {})} for q in v.get("questions") or []]
    return {"id": lid, "title": v["title"], "body": v["body"], "page": v.get("page"), "roles": v.get("roles") or [], "questions": qs,
            "published": bool(v.get("published")), "version": v.get("version", 1), "by": v.get("by") if answers else None, "at": v.get("at")}


@router.get("/admin/academy/lessons")
def lessons(u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    ed = _editor(db, u); mine = _done(db, u.id); out = []
    for lid, v in sorted(_all(db).items(), key=lambda kv: kv[1].get("title", "")):
        if not v.get("published") and not ed: continue
        out.append({"id": lid, "title": v["title"], "page": v.get("page"), "published": bool(v.get("published")), "version": v.get("version", 1),
                    "questions": len(v.get("questions") or []), "mandatory": u.role in (v.get("roles") or []), "status": _status(v, mine.get(lid)),
                    **({"roles": v.get("roles") or []} if ed else {})})
    must = [x for x in out if x["mandatory"] and x["published"]]
    return {"items": out, "editor": ed, **({"staffRoles": list(STAFF_ROLES)} if ed else {}), "seesProgress": u.role == "owner" or "roles.read" in user_perms(db, u), "mandatoryLeft": sum(1 for x in must if x["status"] != "done"), "mandatoryTotal": len(must)}


def _get(db: Session, lid: str, u: M.User) -> dict:
    r = db.get(M.KV, (NS, lid)); v = r.value if r and isinstance(r.value, dict) else None
    if not v or (not v.get("published") and not _editor(db, u)): raise HTTPException(404, "Lesson not found")
    return v


@router.get("/admin/academy/lessons/{lid}")
def lesson(lid: str, u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    v = _get(db, lid, u); d = _public(lid, v, _editor(db, u)); d["status"] = _status(v, _done(db, u.id).get(lid)); return d


class CheckIn(BaseModel): answers: list[int] = Field(max_length=20)


@router.post("/admin/academy/lessons/{lid}/check")
def check(lid: str, b: CheckIn, u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    v = _get(db, lid, u)
    if not v.get("published"): raise HTTPException(409, "Publish the lesson before taking its check")
    qs = v.get("questions") or []
    from .ratelimit import limiter, _deny
    if (retry := limiter.hit(f"acad:{u.id}:{lid}", TRIES, 3600)): _deny(retry)      # a few tries an hour: answers can't be found by trying (vibeloop2 M1)
    if len(b.answers) != len(qs): raise HTTPException(400, f"Answer all {len(qs)} questions")
    right = sum(1 for q, a in zip(qs, b.answers) if q["answer"] == a); passed = right == len(qs)
    if passed:
        db.merge(M.KV(ns=DONE, key=f"{u.id}:{lid}", value={"version": v.get("version", 1), "at": M.now_ms(), "score": right}))
        audit(db, u.handle, "academy.pass", f"{lid} v{v.get('version', 1)}")
    db.commit()
    return {"score": right, "of": len(qs), "passed": passed}      # never which ones were wrong


@router.post("/admin/academy/starter")
def starter(u: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    """Command 37: the RAJI lessons, in the lessons staff already have. Drafts: an editor reads, sets the roles and publishes."""
    made = []
    for lid, v in json.loads((Path(__file__).parent / "data" / "academy_raji.json").read_text("utf-8")).items():
        if db.get(M.KV, (NS, lid)): continue
        db.add(M.KV(ns=NS, key=lid, value={**LessonIn(**v).model_dump(), "version": 1, "by": u.handle, "at": M.now_ms()})); made.append(lid)
    if made: audit(db, u.handle, "academy.starter", ", ".join(made))
    db.commit(); return {"added": made}


@router.put("/admin/academy/lessons/{lid}")
def put_lesson(lid: str, b: LessonIn, u: M.User = Depends(perm("content.write")), db: Session = Depends(get_db)):
    if not ID.match(lid): raise HTTPException(400, "Lesson id: 3–40 of a-z, 0-9, -")
    if bad := [r for r in b.roles if r not in STAFF_ROLES]: raise HTTPException(400, f"Unknown staff roles: {', '.join(bad)}")
    for i, q in enumerate(b.questions):
        if q.answer >= len(q.options) or any(not o.strip() or len(o) > 200 for o in q.options): raise HTTPException(400, f"Question {i + 1}: options 1–200 characters and the answer one of them")
    r = db.get(M.KV, (NS, lid), with_for_update=True); old = r.value if r and isinstance(r.value, dict) else {}
    new = {"title": b.title.strip(), "body": b.body, "page": b.page, "roles": sorted(set(b.roles)), "questions": [q.model_dump() for q in b.questions], "published": b.published}
    changed = not old or old.get("body") != new["body"] or old.get("questions") != new["questions"]
    new.update(version=(old.get("version", 0) + 1) if changed else old.get("version", 1), by=u.handle, at=M.now_ms())
    db.merge(M.KV(ns=NS, key=lid, value=new)); audit(db, u.handle, "academy.lesson", f"{lid} v{new['version']} {'published' if b.published else 'draft'}"); db.commit()
    return _public(lid, new, True)


@router.get("/admin/academy/progress")
def progress(u: M.User = Depends(perm("roles.read")), db: Session = Depends(get_db)):
    ls = {k: v for k, v in _all(db).items() if v.get("published") and v.get("roles")}
    staff = db.scalars(select(M.User).where(M.User.role.in_(STAFF_ROLES)).order_by(M.User.handle).limit(1000)).all()
    done = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == DONE).limit(100_000)):
        uid, _, lid = r.key.partition(":"); done.setdefault(uid, {})[lid] = r.value
    rows = []
    for s in staff:
        must = [(k, v) for k, v in ls.items() if s.role in v["roles"]]
        st = {k: _status(v, done.get(s.id, {}).get(k)) for k, v in must}
        rows.append({"handle": s.handle, "role": s.role, "mandatory": len(must), "done": sum(1 for x in st.values() if x == "done"),
                     "left": [k for k, x in st.items() if x != "done"]})
    return {"staff": rows, "lessons": [{"id": k, "title": v["title"], "roles": v["roles"]} for k, v in ls.items()]}
