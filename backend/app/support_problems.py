"""R67 section 10: the same problem asked by several people becomes a help article or a task for a staff member.

  GET  /admin/support/problems?days=      groups of similar support tickets from different people, and the tasks (support perm)
  POST /admin/support/problems            a task: title, its tickets, who does it
  POST /admin/support/problems/{id}       done or open again, another person, the help article that answers it
The article itself is an ordinary page: staff write a draft with POST /admin/pages (content perm) and publish it in Page Studio.
A person's own words are never copied into an article. features.supportProblems is OFF."""
import unicodedata
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm, STAFF_ROLES

BASE["features"].setdefault("supportProblems", False)
router = APIRouter()
SUP = perm("support")
NS = "supportProblem"
PEOPLE = 3          # fewer people than this is not a repeated problem
READ = 1000         # the newest tickets looked at
DAY = 86_400_000


def words(s: str) -> frozenset[str]:
    """Words of any Indian script: vowel signs belong to the word (\\w would cut there)."""
    t = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in (s or "").lower())
    return frozenset(w for w in t.split() if len(w) > 2)

def alike(a: frozenset, b: frozenset) -> bool: return bool(a and b) and len(a & b) / len(a | b) >= 0.5

def group(rows: list[dict]) -> list[dict]:
    """rows, newest first: {id, code, person, category, module, subject, open, at}. Each joins the first group it is like."""
    out: list[dict] = []; having: dict[tuple, list[dict]] = {}      # (category, module, word) -> groups with that word: only those can be alike
    for r in rows:
        w = words(r["subject"])
        if not w: continue
        keys = [(r["category"], r["module"], x) for x in sorted(w)]
        g = next((g for k in keys for g in having.get(k, ()) if alike(g["words"], w)), None)
        if not g:
            g = {"words": w, "subject": r["subject"], "category": r["category"], "module": r["module"], "people": set(), "tickets": [], "open": 0, "lastAt": r["at"]}
            out.append(g)
            for k in keys: having.setdefault(k, []).append(g)
        g["people"].add(r["person"]); g["tickets"].append({"id": r["id"], "ticket": r["code"]}); g["open"] += bool(r["open"])
    found = [{**{k: g[k] for k in ("subject", "category", "module", "tickets", "open", "lastAt")}, "people": len(g["people"])} for g in out if len(g["people"]) >= PEOPLE]
    return sorted(found, key=lambda g: (-g["people"], -g["lastAt"]))[:50]

def is_on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "supportProblems") is True

def _need_on(db: Session):
    if not is_on(db): raise HTTPException(403, "Repeated problems is turned off")

def _staff(db: Session, handle: str | None) -> str | None:
    if not (handle or "").strip(): return None
    h = "@" + handle.strip().lstrip("@"); u = db.scalar(select(M.User).where(M.User.handle == h))
    if not u or u.suspended or u.role not in STAFF_ROLES: raise HTTPException(400, "Choose a staff member")
    return h


@router.get("/admin/support/problems")
def problems(days: int = Query(30, ge=1, le=180), a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    if not is_on(db): return {"on": False, "groups": [], "tasks": []}
    from .support_desk import SUPPORT_CATS, OPEN_STATES, metas
    T = M.Ticket
    rows = db.execute(select(T.id, T.code, T.reporter_id, T.category, T.status, T.at).where(T.category.in_(SUPPORT_CATS), T.at >= M.now_ms() - days * DAY).order_by(T.at.desc()).limit(READ)).all()
    ms = metas(db, [r.id for r in rows])
    groups = group([{"id": r.id, "code": r.code, "person": r.reporter_id, "category": r.category, "module": ms.get(r.id, {}).get("module"),
                     "subject": ms.get(r.id, {}).get("subject") or "", "open": r.status in OPEN_STATES, "at": r.at} for r in rows])
    tasks = sorted(({"id": r.key, **r.value} for r in db.scalars(select(M.KV).where(M.KV.ns == NS))), key=lambda t: (t["done"], -t["at"]))
    for g in groups:
        ids = {t["id"] for t in g["tickets"]}; g["taskId"] = next((t["id"] for t in tasks if ids & set(t["tickets"])), None)
    return {"on": True, "groups": groups, "tasks": tasks[:200], "readAll": len(rows) < READ}

class TaskIn(BaseModel):
    title: str = Field(min_length=4, max_length=120); tickets: list[str] = Field(min_length=1, max_length=READ)
    assignee: str | None = Field(default=None, max_length=120); article: str | None = Field(default=None, max_length=60)

class TaskSet(BaseModel):
    done: bool | None = None; assignee: str | None = Field(default=None, max_length=120); article: str | None = Field(default=None, max_length=60)

def _article(db: Session, slug: str | None) -> str | None:
    from .support_help import HELP_KINDS
    if not slug: return None
    p = db.get(M.Page, slug)
    if not p or p.kind not in HELP_KINDS: raise HTTPException(400, "Help article not found")
    return slug

@router.post("/admin/support/problems")
def add(b: TaskIn, a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    from .support_desk import SUPPORT_CATS
    _need_on(db)
    ids = sorted(set(b.tickets))
    if len(db.scalars(select(M.Ticket.id).where(M.Ticket.id.in_(ids), M.Ticket.category.in_(SUPPORT_CATS))).all()) != len(ids): raise HTTPException(400, "Some of these tickets don't exist")
    v = {"title": b.title.strip(), "tickets": ids, "assignee": _staff(db, b.assignee), "article": _article(db, b.article), "done": False, "by": a.handle, "at": M.now_ms()}
    k = M.nid("sp"); db.add(M.KV(ns=NS, key=k, value=v)); audit(db, a.handle, "support.problem", f"{k} {v['title']} → {v['assignee'] or 'nobody'}"); db.commit()
    return {"id": k, **v}

@router.post("/admin/support/problems/{pid}")
def change(pid: str, b: TaskSet, a: M.User = Depends(SUP), db: Session = Depends(get_db)):
    _need_on(db)
    r = db.get(M.KV, (NS, pid), with_for_update=True)
    if not r: raise HTTPException(404, "Task not found")
    d = b.model_dump(exclude_unset=True); v = dict(r.value)
    if d.get("done") is not None: v["done"] = d["done"]
    if "assignee" in d: v["assignee"] = _staff(db, d["assignee"])
    if "article" in d: v["article"] = _article(db, d["article"])
    r.value = v; audit(db, a.handle, "support.problem_set", f"{pid} {d}"[:300]); db.commit()
    return {"id": pid, **v}
