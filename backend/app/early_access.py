"""L1415 creator early access (owner's 41 decisions, 12 Dec: GO behind an admin switch, OFF). features.earlyAccess.

A creator opens a Drop to paying fans first. Until the window ends, others see a locked card (no text, no media links) and
can pay to see it now; after the window everyone sees it as usual. Price and window are admin settings (none set = nobody can
sell), never hard-coded. Checkout is the normal order path (verified on the server, payments switches apply); a paid order is
the only key.

  PUT  /posts/{pid}/early-access {hours}    the author (eligible creator) opens it to paying fans first; {hours: 0} ends it now
  POST /posts/{pid}/early-access/buy         a fan pays the admin price
  GET/PUT /admin/early-access/settings       {pricePaise, maxHours} (perm config)"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import audit, current_user

router = APIRouter()
DEFAULTS = {"pricePaise": None, "maxHours": 48}


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("money", "early_access")); return {**DEFAULTS, **((r.value if r else None) or {})}

def _on(db: Session, u: M.User | None = None) -> bool:
    from .realtime import feature
    return feature(db, u, "earlyAccess") is True

def windows(db: Session) -> dict:
    r = db.get(M.KV, ("early", "posts")); now = M.now_ms()
    return {k: v for k, v in ((r.value if r else None) or {}).items() if (v or {}).get("until", 0) > now}

def not_early(db: Session) -> tuple:
    """For every list that can be read without signing in (public pages, embeds, the site map, search on the site): a Drop inside its paid window isn't there yet.
    Whichever way the switch stands now: somebody may have paid for it while it was on."""
    ids = list(windows(db)); return (M.Post.id.not_in(ids),) if ids else ()

def has_paid(db: Session, uid: str, pid: str) -> bool:
    return db.scalar(select(M.Order.id).where(M.Order.user_id == uid, M.Order.kind == "early", M.Order.ref_id == pid, M.Order.status == "paid").limit(1)) is not None

def lock(db: Session, d: dict, p: M.Post, me: M.User, w: dict | None = None) -> dict:
    """Called from serial.post_json: a locked Drop keeps its card but not its words or files."""
    if not _on(db, me): return d
    w = windows(db) if w is None else w
    e = w.get(p.id)
    if p.author_id == me.id:                     # the author sees it, and whether and until when it is early
        d["earlyAccess"] = {"mine": True, "until": e["until"] if e else None, "maxHours": settings(db)["maxHours"], "priced": bool(settings(db)["pricePaise"])}; return d
    if not e: return d
    from .realtime import feature
    from .place_prices import price_at
    price = price_at(db, me, "early:drop", settings(db)["pricePaise"]) if feature(db, me, "tips") is True else None      # paying is off: no buy button that only answers "Not enabled"
    if has_paid(db, me.id, p.id): d["earlyAccess"] = {"until": e["until"], "unlocked": True}; return d
    for k in ("text", "mediaUrl", "slides", "poll", "sound", "lens", "edit", "canvas"): d[k] = None
    d.pop("pictures", None); d["comments"], d["media"], d["view"] = [], [], {}      # media: the list of files (26 Dec: it stayed in the answer)
    d["earlyAccess"] = {"until": e["until"], "locked": True, "pricePaise": price}
    return d


class WindowIn(BaseModel):
    hours: int = Field(ge=0, le=720)


@router.put("/posts/{pid}/early-access")
def set_window(pid: str, b: WindowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    s = settings(db)
    if b.hours > (s["maxHours"] or 0): raise HTTPException(400, f"Early access can last at most {s['maxHours']} hours")
    if b.hours:
        from . import monetize_eligibility as ME
        if not ME.eligible(db, u): raise HTTPException(409, "You can't sell early access yet")
        if not ME.post_monetizable(db, pid): raise HTTPException(409, "This post is marked as a try-out. Turn that off on Edit post to sell early access")
        if not s["pricePaise"]: raise HTTPException(409, "Early access has no price yet")
    from .kvutil import kv_lock
    r = kv_lock(db, "early", "posts"); v = dict(r.value or {})
    if b.hours: v[pid] = {"until": M.now_ms() + b.hours * 3_600_000, "by": u.id}
    else: v.pop(pid, None)
    r.value = v; audit(db, u.handle, "early.window", f"{pid}: {b.hours}h"); db.commit()
    return {"ok": True, "until": v.get(pid, {}).get("until")}


class BuyIn(BaseModel):
    provider: str = Field(default="razorpay", pattern="^(razorpay|cashfree)$")


@router.post("/posts/{pid}/early-access/buy")
def buy(pid: str, b: BuyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    from .routes_money import create_order, gate
    gate(db, u, "tips")
    p = db.get(M.Post, pid); e = windows(db).get(pid) if p else None
    if not p or not e: raise HTTPException(404, "This Drop isn't in early access")
    if p.author_id == u.id: raise HTTPException(400, "It's your own Drop")
    if has_paid(db, u.id, pid): raise HTTPException(409, "You already have it")
    from .place_prices import price_at
    price = price_at(db, u, "early:drop", settings(db)["pricePaise"])
    if not price: raise HTTPException(409, "Early access has no price yet")
    from .routes_creator_money import paused
    if paused(db, p.author_id): raise HTTPException(409, "This creator has paused paid features")
    from .pay_orders import replay
    if (same := replay(db, u, "early", pid, p.author_id, price, "INR", pid)): return same      # the note create_order stores, else a second tap is called a different payment
    return create_order(db, u, kind="early", ref_id=pid, creator_id=p.author_id, amount=price, currency="INR", provider=b.provider,
                        description="Early access to a Drop", note=pid)


class SettingsIn(BaseModel):
    pricePaise: int | None = Field(default=None, ge=100, le=10_000_000)
    maxHours: int = Field(ge=1, le=720)


@router.get("/admin/early-access/settings")
def get_settings(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    return settings(db)

@router.put("/admin/early-access/settings")
def put_settings(b: SettingsIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    r = kv_lock(db, "money", "early_access"); old = r.value; r.value = b.model_dump()
    audit(db, a.handle, "early.settings", f"{old} -> {r.value}"[:300]); db.commit()
    return settings(db)
