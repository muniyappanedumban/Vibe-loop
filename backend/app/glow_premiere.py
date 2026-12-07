"""V2 F014 Community Premiere (glow.premiere → features.communityPremiere, OFF by default; vlq #349).

A creator schedules one of their own public video Drops. Sync needs no socket: at any moment the server says where the
video should be (now − startAt), so every viewer plays the same second. Optional chat is rate-limited and moderated.
  POST /premieres {postId, startAt, chat}      GET /premieres (upcoming + live)      GET /premieres/{id} (state + position)
  POST /premieres/{id}/join                    counts viewers up to the admin cap
  GET/POST /premieres/{id}/chat {text}         POST /premieres/{id}/chat/{mid}/hide (host or moderator)
  DELETE /premieres/{id}                       host cancels
Admin (config): KV glow/premiere {maxLive, maxViewers, minLeadMin, maxAheadDays, chatMaxLen, chatEverySec}.
OFF → no new premieres, joins or chat, and any upcoming/live premiere reads as ended (owner row F014: end safely).
Stored in KV (ns premiere) — no migration.
"""
from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .kvutil import kv_ms_col
from .security import current_user, audit
from .perms import perm, user_perms

router = APIRouter(tags=["glow-premiere"])
STAFF = perm("config")
NS = "premiere"
DEFAULTS = {"maxLive": 5, "maxViewers": 1000, "minLeadMin": 10, "maxAheadDays": 30, "chatMaxLen": 200, "chatEverySec": 5}


def limits(db: Session) -> dict:
    r = db.get(M.KV, ("glow", "premiere")); return {**DEFAULTS, **((r.value if r else None) or {})}

def _feature(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "communityPremiere")

def _status(st: dict, now: int, on: bool) -> str:
    if st.get("cancelled") or not on: return "ended"
    if now < st["startAt"]: return "upcoming"
    return "live" if now < st["startAt"] + int(st["durationSec"] * 1000) + 60_000 else "ended"

def _recent(db: Session, now: int):
    """Not the ones that are long over (no video lasts a day)."""
    ns, at = kv_ms_col(NS, "startAt"); return db.scalars(select(M.KV).where(ns, at > now - 2 * 86_400_000))

def pj(db: Session, k: M.KV, u: M.User, chat: bool = False) -> dict:
    st = k.value; now = M.now_ms(); s = _status(st, now, _feature(db, u)); h = db.get(M.User, st["host"])
    d = {"id": k.key, "postId": st["postId"], "title": st["title"], "startAt": st["startAt"], "durationSec": st["durationSec"], "status": s,
         "serverNow": now, "positionSec": round(min(st["durationSec"], max(0, (now - st["startAt"]) / 1000)), 1) if s == "live" else 0,
         "viewers": len(st.get("viewers", [])), "chat": st.get("chat", False), "host": {"id": h.id, "name": h.name, "handle": h.handle} if h else None, "mine": st["host"] == u.id}
    if chat:
        from .glow_visible import Viewer
        V = Viewer(db, u); d["messages"] = [m for m in st.get("messages", []) if not m.get("hidden") and V.person(m.get("by"))][-100:]
    return d

def _open(db: Session, st: dict, V) -> bool:
    """The host and the Drop as this person may see them now; the host always sees their own."""
    return st["host"] == V.me.id or (V.person(st["host"]) and V.post(db.get(M.Post, st["postId"])))

def _get(db: Session, pid: str, u: M.User, lock: bool = False) -> M.KV:
    from .glow_visible import Viewer
    k = db.get(M.KV, (NS, pid[:40]), with_for_update=True if lock else None, populate_existing=lock)   # lock: viewers and messages are one JSON value
    if not k or not _open(db, k.value, Viewer(db, u)): raise HTTPException(404, "Premiere not found")
    return k

class PremIn(BaseModel):
    postId: str = Field(max_length=40); startAt: int; chat: bool = True

@router.post("/premieres")
def create(b: PremIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _feature(db, u): raise HTTPException(403, "Not enabled")
    lim = limits(db); now = M.now_ms()
    if not now + lim["minLeadMin"] * 60_000 <= b.startAt <= now + lim["maxAheadDays"] * 86_400_000: raise HTTPException(400, f"Start {lim['minLeadMin']} min to {lim['maxAheadDays']} days from now")
    p = db.get(M.Post, b.postId)
    if not p or p.author_id != u.id or p.hidden or p.audience != "public" or p.media_kind != "video": raise HTTPException(400, "Premiere one of your own public video Drops")
    mf = db.get(M.MediaFile, (p.media_url or "").split("/")[-1].split(".")[0]); dur = float(mf.duration_sec) if mf and mf.duration_sec else 60.0
    live = [k for k in _recent(db, now) if _status(k.value, now, True) != "ended"]
    if len(live) >= lim["maxLive"]: raise HTTPException(429, "Too many premieres are scheduled right now — try another time")
    pid = M.nid("prm"); db.add(M.KV(ns=NS, key=pid, value={"postId": p.id, "title": (p.text or "")[:80], "host": u.id, "startAt": b.startAt, "durationSec": dur,
                                                           "chat": b.chat, "viewers": [], "messages": []}))
    audit(db, u.handle, "premiere.create", f"{pid} {p.id}"); db.commit(); return pj(db, db.get(M.KV, (NS, pid)), u)

@router.get("/premieres")
def list_premieres(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _feature(db, u): return []
    now = M.now_ms(); rows = [k for k in _recent(db, now) if _status(k.value, now, True) != "ended"]
    from .glow_visible import Viewer
    V = Viewer(db, u); rows = [k for k in rows if _open(db, k.value, V)]
    return [pj(db, k, u) for k in sorted(rows, key=lambda k: k.value["startAt"])[:50]]

@router.get("/premieres/{pid}")
def get_premiere(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return pj(db, _get(db, pid, u), u, chat=True)

@router.post("/premieres/{pid}/join")
def join(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    k = _get(db, pid, u, lock=True); d = pj(db, k, u)
    if d["status"] == "ended": raise HTTPException(409, "This premiere has ended")
    vs = list(k.value.get("viewers", []))
    if u.id not in vs:
        if len(vs) >= limits(db)["maxViewers"]: raise HTTPException(429, "This premiere is full")
        k.value = {**k.value, "viewers": [*vs, u.id]}; db.commit()
    return pj(db, k, u, chat=True)

class ChatIn(BaseModel): text: str = Field(min_length=1, max_length=500)

@router.post("/premieres/{pid}/chat")
def chat(pid: str, b: ChatIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    k = _get(db, pid, u, lock=True); d = pj(db, k, u); lim = limits(db); now = M.now_ms()
    if not k.value.get("chat"): raise HTTPException(403, "Chat is off for this premiere")
    if d["status"] != "live": raise HTTPException(409, "Chat opens when the premiere starts")
    if u.id not in k.value.get("viewers", []): raise HTTPException(403, "Join first")
    t = " ".join(b.text.split())[: lim["chatMaxLen"]]
    ms = list(k.value.get("messages", []))
    if any(m["by"] == u.id and now - m["at"] < lim["chatEverySec"] * 1000 for m in ms[-50:]): raise HTTPException(429, f"Slow mode: one message every {lim['chatEverySec']} s")
    ms.append({"id": M.nid("pm"), "by": u.id, "name": u.name, "text": t, "at": now}); k.value = {**k.value, "messages": ms[-500:]}; db.commit()
    return {"ok": True}

@router.post("/premieres/{pid}/chat/{mid}/hide")
def hide(pid: str, mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    mod = "moderation.write" in user_perms(db, u); k = db.get(M.KV, (NS, pid[:40]), with_for_update=True, populate_existing=True) if mod else _get(db, pid, u, lock=True)   # a moderator's blocks don't limit moderation
    if not k: raise HTTPException(404, "Premiere not found")
    if k.value["host"] != u.id and not mod: raise HTTPException(403, "Only the host or a moderator")
    k.value = {**k.value, "messages": [{**m, "hidden": True} if m["id"] == mid else m for m in k.value.get("messages", [])]}
    audit(db, u.handle, "premiere.chat_hide", f"{pid} {mid}"); db.commit(); return {"ok": True}

@router.delete("/premieres/{pid}")
def cancel(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    k = _get(db, pid, u, lock=True)
    if k.value["host"] != u.id: raise HTTPException(403, "Only the host")
    k.value = {**k.value, "cancelled": True}; db.commit(); return {"ok": True}

@router.get("/admin/glow/premiere")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return limits(db)

@router.put("/admin/glow/premiere")
def admin_put(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if set(b) - set(DEFAULTS): raise HTTPException(400, f"Settings: {', '.join(DEFAULTS)}")
    cur = {**limits(db), **b}
    rng = {"maxLive": (1, 100), "maxViewers": (2, 100_000), "minLeadMin": (0, 1440), "maxAheadDays": (1, 90), "chatMaxLen": (20, 500), "chatEverySec": (0, 300)}
    for k2, (lo, hi) in rng.items():
        if not isinstance(cur[k2], int) or not lo <= cur[k2] <= hi: raise HTTPException(400, f"{k2} must be {lo}–{hi}")
    db.merge(M.KV(ns="glow", key="premiere", value=cur)); audit(db, a.handle, "glow.premiere", str(cur)); db.commit(); return cur
