"""L1257 Script Together (features.scriptTogether, OFF): a creator writes a video script, and the people on their creator team with the
editor role (creator_team.may "scripts.edit") write it with them. No new invite system: the team is the L1557 one, with all its checks
(switch, blocks, age) made again at every call.
  GET    /scripts                       my scripts and the scripts I may edit for other creators (title, version, at; no text)
  POST   /scripts {title, text?}        a new script of mine (at most 50)
  GET    /scripts/{owner}/{sid}         one script with its text and the last 20 versions (who and when, no text)
  PUT    /scripts/{owner}/{sid} {text, title?, version}   save; 409 with the latest when somebody saved first (nothing is lost:
                                        the app shows both and the writer chooses)
  DELETE /scripts/{owner}/{sid}         the owner only
KV ns "script", key "<owner>:<sid>" {title, text, version, by, at, log:[{by, at, version}]}: erased and exported with the owner.
Each save tells the owner and the team (realtime "script") so open copies reload."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit
from . import creator_team as CT

BASE["features"].setdefault("scriptTogether", False); META["scriptTogether"] = ("glow", "vibeloop9", "normal", [])
router = APIRouter()
NS, MAX, LOG = "script", 50, 20
PERM = "scripts.edit"


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "scriptTogether"): raise HTTPException(404, "Not available")


def _row(db: Session, owner: str, sid: str, u: M.User) -> M.KV:
    r = db.get(M.KV, (NS, f"{owner[:40]}:{sid[:20]}"))
    if not r or not CT.may(db, owner, u, PERM): raise HTTPException(404, "Not found")
    return r


def _team(db: Session, owner: str) -> list[str]:
    rows = db.scalars(select(M.KV).where(M.KV.ns == CT.NS, M.KV.key.startswith(owner + ":", autoescape=True))).all()
    return [r.key.split(":", 1)[1] for r in rows if (r.value or {}).get("status") == "accepted" and (r.value or {}).get("role") == "editor"]


def _head(r: M.KV) -> dict:
    o, s = r.key.split(":", 1); v = r.value or {}
    return {"owner": o, "id": s, "title": v.get("title"), "version": v.get("version", 1), "at": v.get("at")}


class NewIn(BaseModel): title: str = Field(min_length=1, max_length=80); text: str = Field(default="", max_length=20000)
class SaveIn(BaseModel): text: str = Field(max_length=20000); title: str | None = Field(default=None, min_length=1, max_length=80); version: int = Field(ge=1)


@router.get("/scripts")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    own = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(u.id + ":", autoescape=True))).all()
    teams = db.scalars(select(M.KV).where(M.KV.ns == CT.NS, M.KV.key.endswith(":" + u.id, autoescape=True))).all()
    others = []
    for t in teams:
        o = t.key.split(":", 1)[0]
        if CT.may(db, o, u, PERM):
            others += db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(o + ":", autoescape=True))).all()
    return {"mine": [_head(r) for r in own], "shared": [_head(r) for r in others]}


@router.post("/scripts")
def new(b: NewIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u)
    n = len(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.startswith(u.id + ":", autoescape=True))).all())
    if n >= MAX: raise HTTPException(409, f"Up to {MAX} scripts")
    sid = secrets.token_hex(5); now = M.now_ms()
    r = M.KV(ns=NS, key=f"{u.id}:{sid}", value={"title": b.title.strip(), "text": b.text, "version": 1, "by": u.id, "at": now, "log": [{"by": u.id, "at": now, "version": 1}]})
    db.add(r); db.commit(); return _head(r)


@router.get("/scripts/{owner}/{sid}")
def one(owner: str, sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = _row(db, owner, sid, u); v = r.value or {}
    return {**_head(r), "text": v.get("text", ""), "by": v.get("by"), "log": v.get("log", []), "mine": owner == u.id}


@router.put("/scripts/{owner}/{sid}")
def save(owner: str, sid: str, b: SaveIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u)
    r = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key == f"{owner[:40]}:{sid[:20]}").with_for_update()).first()
    if not r or not CT.may(db, owner, u, PERM): raise HTTPException(404, "Not found")
    v = dict(r.value or {})
    if b.version != v.get("version", 1):
        db.rollback(); raise HTTPException(409, {"message": "Someone saved a newer version", "latest": {"text": v.get("text", ""), "version": v.get("version", 1), "by": v.get("by")}})
    now = M.now_ms(); ver = v.get("version", 1) + 1
    v.update(text=b.text, version=ver, by=u.id, at=now, log=[*v.get("log", []), {"by": u.id, "at": now, "version": ver}][-LOG:])
    if b.title: v["title"] = b.title.strip()
    r.value = v
    if u.id != owner: audit(db, u.handle, "script.edit", f"{owner}:{sid} v{ver}")
    db.commit()
    from .realtime import publish
    publish(list({owner, *_team(db, owner)} - {u.id}), {"type": "script", "owner": owner, "id": sid, "version": ver})
    return _head(r)


@router.delete("/scripts/{owner}/{sid}")
def remove(owner: str, sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if owner != u.id: raise HTTPException(404, "Not found")
    r = db.get(M.KV, (NS, f"{owner[:40]}:{sid[:20]}"))
    if not r: raise HTTPException(404, "Not found")
    db.delete(r); db.commit(); return {"removed": True}      # works with the switch off too
