"""Leads, the rest (Growth Suite 06, owner yes 16 Dec 2026; features.leadMore under leadForms, OFF): tags and tasks on an answer, the same person in two forms put together, and one step back.

  GET    /lead-forms/{fid}/more                              {items: {<answer>: {tags, tasks, undo, with: [...], same: [...]}}, tags}
  PUT    /lead-forms/{fid}/responses/{rid}/tags              {tags}
  POST   /lead-forms/{fid}/responses/{rid}/tasks             {text, due}; PATCH and DELETE .../tasks/{tid}
  POST   /lead-forms/{fid}/responses/{rid}/undo              the last change of the step or of who looks after it
  POST   /lead-forms/{fid}/responses/{rid}/same {with}       both answers are one person; DELETE .../same: apart again
  GET    /lead-tasks                                         the open tasks of all forms, the soonest first

Only the form's owner. Putting two together only links them: each answer keeps its own form, yes, words, price and end date, so taking them apart loses nothing.
KV "leadmore" <answer> = {form, tags, tasks, last, group}. It goes with the answer (routes_leadforms: delete and purge_expired)."""
import secrets
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, routes_leadforms as LF
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("leadMore", False); META.setdefault("leadMore", ("glow", "vibeloop4", "normal", ["leadForms"]))
router = APIRouter(tags=["leads"]); NS, R, F = "leadmore", LF.LeadResponse, LF.LeadForm; WRITE = write_limit("react")
LIMITS = {"leadTags": 10, "leadTasks": 20}      # user_app.SETTINGS: the admin changes them


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "leadForms") is True and feature(db, u, "leadMore") is True
def _need(db: Session, u: M.User) -> None:
    if not on(db, u): raise HTTPException(404, "Not available")
def _limit(db: Session, k: str) -> int:
    from .user_app import limit
    return limit(db, f"limits.{k}", LIMITS[k], 1, 100)
def _val(db: Session, rid: str) -> dict:
    r = db.get(M.KV, (NS, rid)); return dict(r.value or {}) if r else {}
def _take(db: Session, u: M.User, fid: str, rid: str):
    """(form, answer, its row), locked."""
    _need(db, u); f, x = LF._resp(db, fid, rid, u); r = kv_lock(db, NS, rid); r.value = {"form": fid, **(r.value or {})}; return f, x, r

def moved(db: Session, f, x, was: tuple, back: bool) -> None:
    """routes_leadforms.triage, before its commit: what it was, so it can be undone once. back: money went back because of it, that can't be undone here."""
    if was == (x.status, x.assignee): return
    r = kv_lock(db, NS, x.id); r.value = {"form": f.id, **(r.value or {}), "last": {"was": list(was), "now": [x.status, x.assignee], "at": M.now_ms(), "money": back}}
def gone(db: Session, rid: str) -> None:
    if r := db.get(M.KV, (NS, rid)): db.delete(r)
def _undo(v: dict, x) -> bool: l = v.get("last"); return bool(l) and not l["money"] and l["now"] == [x.status, x.assignee]

@router.get("/lead-forms/{fid}/more")
def more(fid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); f = LF._own(db, fid, u); now = M.now_ms(); forms = dict(db.execute(select(F.id, F.name).where(F.owner_id == u.id)).all())
    mine = list(db.scalars(select(R).where(R.form_id == f.id, R.purge_at > now).order_by(R.at.desc()).limit(500))); who = {x.user_id for x in mine if x.user_id}
    allof = {x.id: x for x in (*mine, *(db.scalars(select(R).where(R.form_id.in_(forms), R.user_id.in_(who), R.purge_at > now)) if who else ()))}
    kv = {r.key: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(allof)))} if allof else {}; by: dict[str, list] = {}
    for x in allof.values():
        if x.user_id: by.setdefault(x.user_id, []).append(x)
    def line(x) -> dict: return {"id": x.id, "form": x.form_id, "name": forms.get(x.form_id, ""), "status": x.status, "at": x.at}
    out = {}
    for x in mine:
        v = kv.get(x.id, {}); g = v.get("group"); others = [y for y in by.get(x.user_id or "", []) if y.id != x.id]; same = [y for y in others if g and kv.get(y.id, {}).get("group") == g]
        out[x.id] = {"tags": v.get("tags") or [], "tasks": v.get("tasks") or [], "undo": _undo(v, x), "with": [line(y) for y in same], "same": [line(y) for y in others if y not in same]}
    return {"items": out, "tags": sorted({t for v in kv.values() for t in v.get("tags") or []})}

Tag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
class TagsIn(BaseModel): tags: list[Tag] = Field(max_length=100)
@router.put("/lead-forms/{fid}/responses/{rid}/tags")
def tags(fid: str, rid: str, b: TagsIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _, _, r = _take(db, u, fid, rid); ts = list({" ".join(t.split()).lower(): " ".join(t.split()) for t in b.tags}.values())
    if len(ts) > (most := _limit(db, "leadTags")): raise HTTPException(409, f"At most {most} tags")
    r.value = {**r.value, "tags": ts}; db.commit(); return {"tags": ts}

class TaskIn(BaseModel): text: str = Field(min_length=1, max_length=200); due: int | None = Field(None, ge=0, le=4_102_444_800_000)
class TaskChange(BaseModel): text: str | None = Field(None, min_length=1, max_length=200); due: int | None = Field(None, ge=0, le=4_102_444_800_000); done: bool | None = None      # due 0: no day
def _words(t: str) -> str:
    if not (t := " ".join(t.split())): raise HTTPException(422, "Write what has to be done")
    return t
@router.post("/lead-forms/{fid}/responses/{rid}/tasks")
def add_task(fid: str, rid: str, b: TaskIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _, _, r = _take(db, u, fid, rid); ts = r.value.get("tasks") or []
    if len(ts) >= (most := _limit(db, "leadTasks")): raise HTTPException(409, f"At most {most} tasks for one person. Delete one first")
    ts = [*ts, {"id": secrets.token_hex(5), "text": _words(b.text), "due": b.due or None, "done": None}]; r.value = {**r.value, "tasks": ts}; db.commit(); return {"tasks": ts}
def _task(r: M.KV, tid: str) -> dict:
    t = next((t for t in r.value.get("tasks") or [] if t["id"] == tid), None)
    if not t: raise HTTPException(404, "Not found")
    return t
@router.patch("/lead-forms/{fid}/responses/{rid}/tasks/{tid}")
def change_task(fid: str, rid: str, tid: str, b: TaskChange, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _, _, r = _take(db, u, fid, rid); t = dict(_task(r, tid))
    if b.text is not None: t["text"] = _words(b.text)
    if b.due is not None: t["due"] = b.due or None
    if b.done is not None: t["done"] = (t["done"] or M.now_ms()) if b.done else None
    ts = [t if x["id"] == tid else x for x in r.value["tasks"]]; r.value = {**r.value, "tasks": ts}; db.commit(); return {"tasks": ts}
@router.delete("/lead-forms/{fid}/responses/{rid}/tasks/{tid}")
def drop_task(fid: str, rid: str, tid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _, _, r = _take(db, u, fid, rid); _task(r, tid); ts = [x for x in r.value["tasks"] if x["id"] != tid]; r.value = {**r.value, "tasks": ts}; db.commit(); return {"tasks": ts}

@router.get("/lead-tasks")
def open_tasks(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); now = M.now_ms(); rows = db.execute(select(M.KV, R, F.name).join(R, R.id == M.KV.key).join(F, F.id == R.form_id).where(M.KV.ns == NS, F.owner_id == u.id, R.purge_at > now)).all()
    out = [{**t, "answer": x.id, "form": x.form_id, "formName": n, "late": bool(t["due"] and t["due"] < now)} for k, x, n in rows for t in (k.value or {}).get("tasks") or [] if not t["done"]]
    return {"items": sorted(out, key=lambda t: (t["due"] is None, t["due"] or 0))[:200]}

@router.post("/lead-forms/{fid}/responses/{rid}/undo")
def undo(fid: str, rid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _need(db, u); LF._resp(db, fid, rid, u); x = db.get(R, rid, with_for_update=True, populate_existing=True); r = db.get(M.KV, (NS, rid), with_for_update=True, populate_existing=True); v = dict(r.value or {}) if r else {}
    if x is None or x.status == "disputed" or not _undo(v, x): raise HTTPException(409, "Money went back with this step, so it can't be undone" if (v.get("last") or {}).get("money") else "There is nothing to undo")
    to, who = v.pop("last")["was"]
    if who and who not in LF.team(db, u.id): who = None      # no longer in the team
    x.status, x.assignee = to, who; r.value = v; audit(db, u.handle, "leadform.undo", f"{rid} {to}"); db.commit(); return {"id": rid, "status": x.status, "assignee": x.assignee}

class SameIn(BaseModel): with_: str = Field(alias="with", min_length=3, max_length=40)
@router.post("/lead-forms/{fid}/responses/{rid}/same")
def same(fid: str, rid: str, b: SameIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Only answers the same signed-in person gave to this owner's forms: never by a name or a number that looks alike."""
    _need(db, u); _, x = LF._resp(db, fid, rid, u); y = db.get(R, b.with_); g = db.get(F, y.form_id) if y else None
    if not y or y.id == x.id or not g or g.owner_id != u.id: raise HTTPException(404, "Response not found")
    if not x.user_id or x.user_id != y.user_id: raise HTTPException(409, "These two answers came from different accounts")
    a, c = (kv_lock(db, NS, i) for i in sorted((x.id, y.id))); forms = {x.id: x.form_id, y.id: y.form_id}; had = {(r.value or {}).get("group") for r in (a, c)} - {None}; new = min(had) if had else "lg_" + secrets.token_hex(8)
    for r in (a, c): r.value = {"form": forms[r.key], **(r.value or {}), "group": new}
    if len(had) == 2:      # two pairs become one
        for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["group"].as_string() == max(had)).order_by(M.KV.key).with_for_update()): r.value = {**r.value, "group": new}
    audit(db, u.handle, "leadform.same", f"{x.id} {y.id}"); db.commit(); return {"ok": True}
@router.delete("/lead-forms/{fid}/responses/{rid}/same")
def apart(fid: str, rid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _, _, r = _take(db, u, fid, rid); r.value = {k: v for k, v in r.value.items() if k != "group"}; audit(db, u.handle, "leadform.apart", rid); db.commit(); return {"ok": True}
