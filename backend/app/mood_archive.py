"""Old Moods (owner's yes, 16 Dec; features.moodArchive, OFF): one more part of VibeArchive, where a person finds their own Moods after they ended.

Nothing is copied: a kept Mood is the same Status row and file, with a kv row "mood_kept" / <Mood> = {by, at}. The 72-hour clean-up (routes_chat.purge_moods) passes
those by, and nothing else changes: for everyone else it ends as before, because every reader asks when it ends. moods.remove is still the one way to take a Mood away.
  kv mood_keep / <person> = {on, at, told}      their own choice, OFF until they turn it on; only Moods posted after that are kept
Staff: the switch (for everyone), the same switch off for one person, limits.moodKeepMax, and numbers. No staff route opens anybody's kept Moods. Switched off by
staff: nothing new is kept and the old ones stay closed, but a person can still delete all of theirs."""
import copy
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, cast, func, or_, select, tuple_
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["moodArchive"])
KEY, CHOICE, KEPT, MAX = "moodArchive", "mood_keep", "mood_kept", "limits.moodKeepMax"

def kept_ids(): return select(M.KV.key).where(M.KV.ns == KEPT)

def offered(db: Session, u: M.User) -> bool:
    from .feature_center import may
    return may(db, u, KEY) and may(db, u, "vibeArchive") and may(db, u, "statuses")

def most(db: Session, u: M.User) -> int:
    from .user_app import setting
    return int(setting(db, MAX, u) or 0)

def _mine(u: M.User): return select(M.Status).where(M.Status.user_id == u.id, M.Status.id.in_(kept_ids()))
def count(db: Session, u: M.User) -> int: return db.scalar(select(func.count()).select_from(_mine(u).subquery())) or 0
def chosen(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (CHOICE, uid)); return r.value if r and isinstance(r.value, dict) else {}

def state(db: Session, u: M.User) -> dict:
    """For Mood settings. kept: also while staff have it off, so that a person can always delete theirs."""
    may, n, top = offered(db, u), count(db, u), most(db, u)
    return {"offered": may, "on": chosen(db, u.id).get("on") is True, "kept": n, "max": top, "full": n >= top}

def keep(db: Session, u: M.User, s: M.Status) -> None:
    """A Mood was just posted. Caller commits. Full: it isn't kept, nothing older goes by itself, and the person is told once."""
    if chosen(db, u.id).get("on") is not True or not offered(db, u): return
    from .kvutil import kv_lock
    row = kv_lock(db, CHOICE, u.id, {"on": True}); db.flush()      # two at the same moment: one after the other
    if count(db, u) < most(db, u):
        db.add(M.KV(ns=KEPT, key=s.id, value={"by": u.id, "at": M.now_ms()}))
        if row.value.get("told"): row.value = {**row.value, "told": False}
    elif not row.value.get("told"):
        from .v2common import chat_notice
        chat_notice(db, u.id, "status", "Your old Moods are full", "New Moods are not kept until you delete some old ones.", "OldMoods"); row.value = {**row.value, "told": True}

def forget(db: Session, sid: str) -> None:
    if r := db.get(M.KV, (KEPT, sid)): db.delete(r)

def _alive(db: Session, rows: list, u: M.User) -> set[str]:
    """Those still showing to others: they come here when they end."""
    from .moments import mood_ends, mood_life_ms
    from .routes_chat import MOOD_MAX_HOURS, mood_ttl
    now, ttl = M.now_ms(), mood_ttl(db, u); young = [s for s in rows if s.at > now - MOOD_MAX_HOURS * 3600_000]; ends = mood_ends(db, [s.id for s in young])
    return {s.id for s in young if s.at > now - mood_life_ms(db, s.id, ttl, ends)}

def counts(db: Session, u: M.User, rows: list) -> dict[str, dict]:
    """How many saw each and how many reacted; never who. The viewers rule holds: someone who doesn't tell what they saw isn't counted, and views are hidden while I don't share mine."""
    from .moods import rules, seen_ok
    views = list(db.scalars(select(M.StatusView).where(M.StatusView.status_id.in_([s.id for s in rows] or [""]))))
    who = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({v.viewer_id for v in views} or {""})))}; both = rules(db, u)["viewers"] and seen_ok(u)
    out = {s.id: {"views": 0 if both else None, "reactions": 0} for s in rows}
    for v in views:
        o = out[v.status_id]
        if v.moji: o["reactions"] += 1
        if both and (v.moji or seen_ok(who.get(v.viewer_id))): o["views"] += 1
    return out

def _need(db: Session, u: M.User):
    if not offered(db, u): raise HTTPException(404, "Old Moods aren't available right now")

def _json(db: Session, s: M.Status, u: M.User) -> dict:
    from .routes_chat import status_media
    return {"id": s.id, "kind": s.kind, "text": s.text, "moji": s.moji, "bg": s.bg, "at": s.at, "media": status_media(db, s, u)}


# ---------- the person ----------
class ChoiceIn(BaseModel): on: bool; delete: bool = False      # delete: with on=false, also every kept one

@router.put("/me/moods/archive/setting")
def choose(b: ChoiceIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.on: _need(db, u)      # turning it off always works
    if b.on and b.delete: raise HTTPException(400, "Choose one of the two")
    from .kvutil import kv_lock
    r = kv_lock(db, CHOICE, u.id, {}); was = r.value.get("on") is True
    if was != b.on: r.value = {"on": b.on, "at": M.now_ms()}
    if b.delete: _clear(db, u)
    db.commit(); return state(db, u)

def _clear(db: Session, u: M.User) -> int:
    """Every kept one: the ended go now, those still showing end at their time like any other Mood."""
    from .moods import remove
    rows = list(db.scalars(_mine(u))); live = _alive(db, rows, u)
    for s in rows:
        if s.id in live: forget(db, s.id)
        else: remove(db, s, u.handle)
        db.flush()
    return len(rows)

@router.get("/me/moods/archive")
def mine(before: str | None = Query(None, max_length=80), limit: int = Query(60, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """My ended Moods, newest first. before: `next` of the page before."""
    _need(db, u); q = _mine(u)
    if before:
        at, _, sid = before.partition("_")
        if not at.isdigit() or len(at) > 15: raise HTTPException(400, "That page doesn't exist")
        q = q.where(tuple_(M.Status.at, M.Status.id) < tuple_(int(at), sid))
    rows = list(db.scalars(q.order_by(M.Status.at.desc(), M.Status.id.desc()).limit(limit))); live = _alive(db, rows, u)
    return {"items": [_json(db, s, u) for s in rows if s.id not in live], "next": f"{rows[-1].at}_{rows[-1].id}" if len(rows) == limit else None, "waiting": len(live), **state(db, u)}

@router.delete("/me/moods/archive")
def delete_all(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Also while staff have it switched off."""
    n = _clear(db, u); db.commit(); return {"deleted": n, **state(db, u)}

def _one(db: Session, sid: str, u: M.User) -> M.Status:
    s = db.scalar(_mine(u).where(M.Status.id == sid[:40]))
    if not s or _alive(db, [s], u): raise HTTPException(404, "That Mood isn't here")
    return s

@router.get("/me/moods/archive/{sid}")
def one(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); s = _one(db, sid, u); return {**_json(db, s, u), **counts(db, u, [s])[s.id]}

@router.delete("/me/moods/archive/{sid}")
def delete_one(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .moods import remove
    remove(db, _one(db, sid, u), u.handle); db.commit(); return {"ok": True}


# ---------- staff ----------
def _off_for(db: Session) -> list[dict]:
    from .config_resolver import USER_NS
    ids = db.scalars(select(M.KV.key).where(M.KV.ns == USER_NS, M.KV.value["features"][KEY].as_string() == "false").limit(200)).all()
    return [{"id": x.id, "name": x.name, "handle": x.handle} for x in db.scalars(select(M.User).where(M.User.id.in_(ids or [""])).order_by(M.User.handle))]

@router.get("/admin/moods/archive")
def admin_numbers(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Numbers only. The switch and the largest number are on /admin/moods, with the other Mood settings."""
    kept = M.Status.id.in_(kept_ids())
    return {"people": db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == CHOICE, M.KV.value["on"].as_string() == "true")) or 0,
            "moods": db.scalar(select(func.count()).select_from(M.Status).where(kept)) or 0,
            "bytes": int(db.scalar(select(func.sum(cast(M.Status.media["size"].as_string(), BigInteger))).where(kept, M.Status.kind.in_(("photo", "video", "voice")))) or 0), "off": _off_for(db)}

class OneIn(BaseModel):
    user: str = Field(min_length=2, max_length=60); on: bool; reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/moods/archive/person")
def admin_person(b: OneIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Off for one person, or allowed again (their own settings layer, as for posting). It never turns it on for them: that is their choice."""
    from . import settings_guard as SG
    from .config_resolver import USER_NS
    from .routes_config import save_layer
    from .staff_security import outside_zones, staff_zones
    if len(b.reason.strip()) < 5: raise HTTPException(400, "Say why, in a few words")
    q = b.user.strip(); u = db.scalar(select(M.User).where(or_(M.User.id == q, M.User.handle == "@" + q.lstrip("@").lower())).limit(1))
    if not u: raise HTTPException(404, "No such person")
    if (z := staff_zones(db, a)) and outside_zones(db, z, u.id): raise HTTPException(403, "Your admin access doesn't cover this person")
    SG.hold_settings(db); cur = db.get(M.KV, (USER_NS, u.id)); layer = copy.deepcopy(cur.value) if cur else {}; f = layer.setdefault("features", {})
    if b.on: f.pop(KEY, None)
    else: f[KEY] = False
    if not f: layer.pop("features")
    save_layer(db, a, f"user:{u.id}", layer, commit=False)
    audit(db, a.handle, "moods.archive_on" if b.on else "moods.archive_off", f"{u.id} · {b.reason.strip()}"); db.commit(); db.info.clear()
    return admin_numbers(a, db)
