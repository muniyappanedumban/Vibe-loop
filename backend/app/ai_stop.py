"""The emergency stop "AI generation" (owner, 29 Nov 2026: it stops AI AND render jobs) and a person's own "AI features" switch.

stopped(db)     asked where a job starts and again by every worker before every job. A read that fails counts as stopped.
refuse(db)      503 with one sentence, before anything is written
hold(ns, key)   a worker meets the stop: the job stays queued and is marked; resume() starts it again when the stop is off. Nothing is lost or failed.
own_off(u)      the person's switch: captions made by the server, and Saathi. Trimming, joining and effects are not AI and go on.
A job that already runs is not broken off, only a drawing of the 3D workshop (people3d.py): it may take an hour, so it goes back to its place within seconds. The safety check of uploads, reading a file's length and removing its location data are never stopped."""
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StrictBool
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import audit, current_user

router = APIRouter()
log = logging.getLogger("vibeloop.aistop")
KEY = "ai_generation"
WORDS = "Video and AI tools are paused for now. Please try again later"
OWN = "AI features are off in your settings"


def stopped(db: Session) -> bool:
    try: f = db.get(M.KV, ("kill", KEY), populate_existing=True); return f is not None and (f.value or {}).get("on") is not False
    except Exception: log.exception("the AI stop could not be read: counts as on"); db.rollback(); return True

def refuse(db: Session):
    if stopped(db): raise HTTPException(503, WORDS)

def now_stopped() -> bool:
    """For a worker thread: its own short session."""
    from .db import SessionLocal
    db = SessionLocal()
    try: return stopped(db)
    except Exception: return True
    finally: db.close()

def own_off(u: M.User) -> bool: return (u.settings or {}).get("aiEnabled") is False

def forget(db: Session, u: M.User):
    """Asked before a "no" is saved: what Saathi learned from this person goes (the other models ask ai.agreeing when they are built)."""
    if not own_off(u): from .ai_saathi import erase; erase(db, u.id)

class OwnIn(BaseModel): on: StrictBool
@router.get("/me/ai")
def get_own(u: M.User = Depends(current_user)): return {"on": not own_off(u)}

@router.put("/me/ai")
def put_own(b: OwnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The only way to switch it on again. Off also through PUT /settings (older apps)."""
    from .private_account import fresh_settings; fresh_settings(db, u)
    if not b.on: forget(db, u)
    u.settings = {**(u.settings or {}), "aiEnabled": b.on}; audit(db, u.handle, "settings.ai", "on" if b.on else "off"); db.commit(); return {"on": b.on}

def spend(db: Session, u: M.User, tool: str):
    """L1560 cost caps, set by the admin (limits.aiPerDay, limits.aiPerDayEach; 0 = none): one use of an AI tool counted for this person today (India day).
    Counted when the work is asked for, after the hourly write limit and before the tool's own checks: a request refused later (a bad link, a
    caption job that fails validation) has used one, and a refusal by the per-tool cap has used one of the total (accepted, vibeloop2 review:
    the limiter has no look-without-counting). 429 with the reset in Retry-After."""
    from .user_app import setting
    from .ratelimit import limiter
    from .activity import today
    day = today(M.now_ms()); left = 86_400 - int((M.now_ms() // 1000 + 19_800) % 86_400)      # seconds to India midnight
    for key, most in ((f"aiday:{day}:{u.id}", setting(db, "limits.aiPerDay", u)), (f"aiday:{day}:{tool}:{u.id}", setting(db, "limits.aiPerDayEach", u))):
        if most and limiter.hit(key, int(most), left):
            raise HTTPException(429, "You've used today's AI tools. They're back after midnight", headers={"Retry-After": str(left)})

def switch_off(sw: str, words: str) -> HTTPException:
    """The person's own switch is what stops this: the answer names it, so the app offers it in one tap and then goes on (mobile/src/lib/rajiSwitch.ts). "all" = PUT /me/ai;
    two that stop the same thing come together, with a comma."""
    return HTTPException(403, words, headers={"X-Raji-Switch": sw})

def refuse_own(u: M.User):
    if own_off(u): raise switch_off("all", OWN)

def hold(ns: str, key: str):
    from .db import SessionLocal
    db = SessionLocal()
    try:
        r = db.get(M.KV, (ns, key), with_for_update=True)
        if r and (r.value or {}).get("status") == "queued": r.value = {**r.value, "held": True}; db.commit()
    finally: db.close()

def resume(starts: dict, limit: int = 4) -> int:
    """Held jobs go on when the stop is off. One server takes each (skip locked); `starts`: ns → function(key, value)."""
    from .db import SessionLocal
    n = 0
    for ns, start in starts.items():
        db = SessionLocal(); todo = []
        try:
            if stopped(db): return n
            q = select(M.KV).where(M.KV.ns == ns, M.KV.value["status"].as_string() == "queued", M.KV.value["held"].as_boolean() == True).order_by(M.KV.key).limit(limit).with_for_update(skip_locked=True)  # noqa: E712
            for r in db.scalars(q):
                v = {k: x for k, x in r.value.items() if k != "held"}; r.value = v; todo.append((r.key, v))
            db.commit()
        finally: db.close()
        for key, v in todo: start(key, v); n += 1
    return n

def resume_all() -> int:
    import threading
    from . import cutroom, hls, studio_fx
    go = lambda fn, *a: threading.Thread(target=fn, args=a, daemon=True).start()  # noqa: E731
    return resume({cutroom.NS: lambda k, v: go(cutroom._run, k), studio_fx.NS: lambda k, v: go(studio_fx._run, k), hls.NS: lambda k, v: go(hls.build, k, v["url"]) if v.get("url") else None})
