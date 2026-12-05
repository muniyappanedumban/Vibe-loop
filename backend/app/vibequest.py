"""R167.11 VibeQuest, missions side (tab vibeloop4; places side is quest_checkin.py, bg vibeloop8). features.vibeQuest (registered once centrally, OFF)
AND the person's own choice (feature_center.may) AND adults only (is_known_adult), asked at every door.
A mission is a short list of places, set by staff; a person starts one, and each step is done when they checked in there after starting
(quest_checkin.checked_in: their own rows only). No points, no money, no ranking against other people, nothing shown to anybody else.
  GET    /quests                        missions that are on now, with this person's own progress
  POST   /quests/{qid}/start            start (again from zero if started before)
  DELETE /quests/{qid}/start            leave it; always allowed, also with the switch off
  GET    /admin/quests  PUT /admin/quests   staff (perm config), audited; at most 50 missions of at most 10 places
Stored: kv quests/list (staff's), kv questrun "{uid}:{qid}" {owner, qid, started, done?}: in Download my data, erased with the account."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import current_user, audit

router = APIRouter(tags=["vibequest"])
KEY, DEFS, RUN = "vibeQuest", "quests", "questrun"
STAFF = perm("config")


def _open(db: Session, u: M.User) -> None:
    from .realtime import feature
    from .feature_center import may
    from .adult import is_known_adult
    if feature(db, u, KEY) is not True or not may(db, u, KEY): raise HTTPException(404, "Not found")
    if not is_known_adult(u): raise HTTPException(403, "Missions are for adults")


def missions(db: Session) -> list[dict]:
    r = db.get(M.KV, (DEFS, "list")); return list((r.value or {}).get("items") or []) if r else []


def _live(m: dict, now: int) -> bool:
    return m.get("active") is True and (m.get("from") or 0) <= now and (not m.get("until") or now < m["until"])


def progress(db: Session, u: M.User, m: dict) -> dict:
    from .quest_checkin import checked_in
    r = db.get(M.KV, (RUN, f"{u.id}:{m['id']}")); run = (r.value or {}) if r else {}
    out = {"id": m["id"], "title": m["title"], "places": [s["name"] for s in m["steps"]], "until": m.get("until"), "started": run.get("started")}
    if not run.get("started"): return {**out, "done": [False] * len(m["steps"]), "complete": False}
    done = [checked_in(db, u.id, s["name"], run["started"]) for s in m["steps"]]
    if all(done) and not run.get("done"):
        r.value = {**run, "done": M.now_ms()}
    return {**out, "done": done, "complete": all(done), "completedAt": (r.value or {}).get("done")}


@router.get("/quests")
def list_quests(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, u); now = M.now_ms()
    items = [progress(db, u, m) for m in missions(db) if _live(m, now)]
    db.commit(); return {"items": items}


@router.post("/quests/{qid}/start")
def start(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, u)
    m = next((m for m in missions(db) if m["id"] == qid[:40] and _live(m, M.now_ms())), None)
    if not m: raise HTTPException(404, "No such mission")
    db.merge(M.KV(ns=RUN, key=f"{u.id}:{m['id']}", value={"owner": u.id, "qid": m["id"], "started": M.now_ms()})); db.commit()
    return progress(db, u, m)


@router.delete("/quests/{qid}/start")
def leave(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (RUN, f"{u.id}:{qid[:40]}"))
    if r and (r.value or {}).get("owner") == u.id: db.delete(r); db.commit()
    return {"ok": True}


class StepIn(BaseModel): name: str = Field(min_length=2, max_length=120)
class MissionIn(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{1,39}$"); title: str = Field(min_length=2, max_length=80)
    steps: list[StepIn] = Field(min_length=1, max_length=10); active: bool = False; from_: int = Field(default=0, alias="from"); until: int | None = None
class MissionsIn(BaseModel):
    items: list[MissionIn] = Field(max_length=50); reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/quests")
def admin_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return {"items": missions(db)}


@router.put("/admin/quests")
def admin_put(b: MissionsIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .serial import safe_place
    if len({m.id for m in b.items}) != len(b.items): raise HTTPException(400, "Each mission needs its own id")
    items = []
    for m in b.items:
        names = [safe_place(" ".join(s.name.split())) for s in m.steps]
        if not all(names): raise HTTPException(400, f"{m.id}: places are names, never coordinates")
        if m.until is not None and m.until <= m.from_: raise HTTPException(400, f"{m.id}: until must be after from")
        items.append({"id": m.id, "title": m.title.strip(), "steps": [{"name": n} for n in names], "active": m.active, "from": m.from_, "until": m.until})
    db.merge(M.KV(ns=DEFS, key="list", value={"items": items, "by": a.handle, "at": M.now_ms()}))
    audit(db, a.handle, "quests.put", f"{len(items)} missions: {b.reason}"[:500]); db.commit()
    return {"items": items}
