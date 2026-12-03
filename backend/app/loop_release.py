"""PRD release & distribution items (vlq #229), on top of Loops → Release Gate → Publish. KV only, no migration.

  GET  /loops/{id}/release-notes        PRD-173 notes written from the Loop's real reactions (no AI, nothing invented)
  PUT  /loops/{id}/public-post {postId} PRD-174 link the public Drop to the private Loop it came from (owner only)
  GET  /posts/{pid}/learnings           PRD-174 the author sees the Loop's score, notes and notes on why it shipped
  PUT  /posts/{pid}/expiry {at|null}    PRD-181 a Drop hides itself at a set time (window = admin limits.postExpiryMinMin / postExpiryMaxDays, default 10 min – 365 days)
  expiry_loop                           hides due Drops every minute (author keeps them; they can unhide)
PRD-184 (fan asks to remove content, with a reason) = Speak Up report on the post (target post) — already on develop.
"""
import threading
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user, audit

router = APIRouter(tags=["loops"])
MIN = 60_000; YEAR = 365 * 86_400_000; WORDS_FROM = 2000      # the newest reactions with words
STOP = {"the", "a", "an", "and", "or", "it", "is", "this", "to", "of", "in", "i", "you", "but", "so", "for", "on", "with", "was", "too", "very", "more", "my"}


def _own_loop(db: Session, u: M.User, lid: str) -> M.Loop:
    lp = db.get(M.Loop, lid)
    if not lp or lp.owner_id != u.id: raise HTTPException(404, "Loop not found")
    return lp


def _own_post(db: Session, u: M.User, pid: str) -> M.Post:
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    return p


def _kv(db, ns, key):
    r = db.get(M.KV, (ns, key)); return r.value if r else None


def _put(db, ns, key, v):
    r = db.get(M.KV, (ns, key))
    if r: r.value = v
    else: db.add(M.KV(ns=ns, key=key, value=v))


@router.get("/loops/{lid}/release-notes")
def release_notes(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    lp = _own_loop(db, u, lid)
    by_v: dict = {}      # counted by the database: a popular Loop has more reactions than fit in memory
    for v, k, n in db.execute(select(M.Reaction.version, M.Reaction.kind, func.count()).where(M.Reaction.loop_id == lid).group_by(M.Reaction.version, M.Reaction.kind)): by_v.setdefault(v, Counter())[k] = n
    if not by_v: return {"notes": [], "text": "No reactions yet — nothing to summarise.", "reactions": 0}
    texts = db.scalars(select(M.Reaction.text).where(M.Reaction.loop_id == lid, M.Reaction.text != "").order_by(M.Reaction.at.desc()).limit(WORDS_FROM))
    words = Counter(w for t in texts for w in "".join(ch.lower() if ch.isalnum() else " " for ch in (t or "")).split() if len(w) > 2 and w not in STOP)
    notes = []
    for v, c in sorted(by_v.items()):
        n = sum(c.values())
        notes.append(f"Version {v}: {n} reactions — {c.get('share', 0)} would share, {c.get('skip', 0)} would skip, {c.get('work', 0) + c.get('needs', 0)} said needs work.")
    if len(by_v) > 1:
        best = max(by_v.items(), key=lambda kv: kv[1].get("share", 0) / max(1, sum(kv[1].values())))[0]
        notes.append(f"Version {best} had the highest share rate.")
    if words: notes.append("Most mentioned: " + ", ".join(w for w, _ in words.most_common(5)) + ".")
    if lp.notes: notes.append(f"Your note: {lp.notes[0][:140]}")
    return {"notes": notes, "text": " ".join(notes), "reactions": sum(sum(c.values()) for c in by_v.values()), "source": "counts and words from this Loop's reactions only"}


class LinkIn(BaseModel):
    postId: str = Field(max_length=40)


@router.put("/loops/{lid}/public-post")
def link_post(lid: str, b: LinkIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    lp = _own_loop(db, u, lid); p = _own_post(db, u, b.postId)
    _put(db, "loopPost", p.id, lp.id); audit(db, u.handle, "loop.public_link", f"{lp.id} → {p.id}"); db.commit()
    return {"loopId": lp.id, "postId": p.id}


@router.get("/posts/{pid}/learnings")
def learnings(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _own_post(db, u, pid)   # private learnings: the author only
    lid = _kv(db, "loopPost", p.id)
    lp = db.get(M.Loop, lid) if lid else None
    if not lp: return {"linked": False}
    return {"linked": True, "loop": {"id": lp.id, "title": lp.title, "status": lp.status, "notes": lp.notes[:10], "failReason": lp.fail_reason},
            "releaseNotes": release_notes(lp.id, u, db)["notes"]}


def expiry_window(db: Session, u: M.User) -> tuple[int, int]:
    """Admin limits (config limits.postExpiryMinMin / postExpiryMaxDays, per layer), clamped to sane bounds."""
    from . import config_resolver as R
    lim = R.resolve(db, u).get("limits") or {}
    lo = max(1, min(int(lim.get("postExpiryMinMin", 10) or 10), 1440))
    hi = max(1, min(int(lim.get("postExpiryMaxDays", 365) or 365), 3650))
    return lo, max(hi, 1)

class ExpiryIn(BaseModel):
    at: int | None = None


@router.put("/posts/{pid}/expiry")
def set_expiry(pid: str, b: ExpiryIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _own_post(db, u, pid); now = M.now_ms()
    lo_min, hi_days = expiry_window(db, u)
    if b.at is not None and not (now + lo_min * MIN <= b.at <= now + hi_days * 86_400_000):
        raise HTTPException(400, f"Pick a time between {lo_min} minutes and {hi_days} days from now")
    idx = dict(_kv(db, "postExpiry", "index") or {})
    if b.at is None: idx.pop(p.id, None)
    else: idx[p.id] = b.at
    if len(idx) > 50_000: raise HTTPException(409, "Too many expiring Drops right now")
    _put(db, "postExpiry", "index", idx); audit(db, u.handle, "post.expiry", f"{p.id} {b.at}"); db.commit()
    return {"postId": p.id, "expiresAt": b.at}


def expire_due(db: Session) -> int:
    r = db.get(M.KV, ("postExpiry", "index"), with_for_update=True)
    if not r or not r.value: return 0
    now = M.now_ms(); due = [k for k, v in r.value.items() if v <= now]
    for pid in due:
        if (p := db.get(M.Post, pid)): from .routes_archive import taken_away; taken_away(db, p)
    if due: r.value = {k: v for k, v in r.value.items() if k not in due}; audit(db, "system", "post.expired", f"{len(due)} drops")
    db.commit(); return len(due)


def expiry_loop(stop: threading.Event, every_sec: int = 60):
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: expire_due(db)
        except Exception: db.rollback(); __import__("logging").getLogger("vibeloop").exception("Drop expiry failed")
        finally: db.close()
