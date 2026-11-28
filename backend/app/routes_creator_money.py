"""PRD monetisation extras (vlq #228) on top of the existing tips/orders engine — no new tables.

- PRD-142 tip jar with a visible goal (raised = paid tips since the jar opened, refunds excluded)
- PRD-159 pause monetisation: while paused, new tips to this creator are refused
- PRD-157 creator refund policy (shown before paying; the platform refund rules still apply)
- PRD-160 private fan lifetime value (only the creator sees their own fans)
- PRD-154 earnings forecast from the creator's own history (labelled as an estimate)
"""
import datetime as dt
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit

router = APIRouter(tags=["creator-money"])
NS = "creator"
PAID = ("paid",)


def _get(db: Session, key: str, default=None):
    r = db.get(M.KV, (NS, key)); return r.value if r else default


def _put(db: Session, key: str, value) -> None:
    r = db.get(M.KV, (NS, key))
    if r: r.value = value
    else: db.add(M.KV(ns=NS, key=key, value=value))


def _creator(db: Session, cid: str) -> M.User:
    c = db.get(M.User, cid)
    if not c or c.suspended: raise HTTPException(404, "User not found")
    return c


def paused(db: Session, cid: str) -> bool:
    return bool((_get(db, f"pause:{cid}") or {}).get("paused"))


def raised(db: Session, cid: str, since: int) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(M.Order.amount), 0)).where(
        M.Order.creator_id == cid, M.Order.kind == "tip", M.Order.status.in_(PAID), M.Order.paid_at >= since)) or 0)


# ---------- tip jar (PRD-142) ----------
class JarIn(BaseModel):
    title: str = Field(min_length=1, max_length=80); goal: int = Field(ge=100, le=100_000_000)  # paise


def _jar_json(db, cid, j):
    if not j: return None
    got = raised(db, cid, j["openedAt"])
    return {**j, "raised": got, "percent": min(100, got * 100 // j["goal"]), "reached": got >= j["goal"]}


@router.put("/me/tip-jar")
def put_jar(b: JarIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    old = _get(db, f"jar:{u.id}")
    j = {"title": b.title, "goal": b.goal, "openedAt": (old or {}).get("openedAt") or int(time.time() * 1000)}
    _put(db, f"jar:{u.id}", j); audit(db, u.id, "tipjar.set", f"goal={b.goal}"); db.commit()
    return _jar_json(db, u.id, j)


@router.delete("/me/tip-jar")
def close_jar(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"jar:{u.id}"))
    if r: db.delete(r); audit(db, u.id, "tipjar.close"); db.commit()
    return {"ok": True}


@router.get("/creators/{cid}/tip-jar")
def get_jar(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _creator(db, cid)
    return {"jar": None if paused(db, cid) else _jar_json(db, cid, _get(db, f"jar:{cid}")), "paused": paused(db, cid),
            "refundPolicy": _get(db, f"refund:{cid}")}


# ---------- pause (PRD-159) + refund policy (PRD-157) ----------
class PauseIn(BaseModel):
    paused: bool; reason: str = Field(default="", max_length=200)


@router.put("/me/monetisation/pause")
def set_pause(b: PauseIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _put(db, f"pause:{u.id}", {"paused": b.paused, "reason": b.reason, "at": int(time.time() * 1000)})
    audit(db, u.id, "monetisation.pause" if b.paused else "monetisation.resume", b.reason); db.commit()
    return {"paused": b.paused}


class RefundIn(BaseModel):
    days: int = Field(ge=0, le=30); text: str = Field(default="", max_length=600)


@router.put("/me/refund-policy")
def set_refund(b: RefundIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = {"days": b.days, "text": b.text.strip(), "note": "VibeLoop's own refund rules always apply as well."}
    _put(db, f"refund:{u.id}", p); audit(db, u.id, "refundpolicy.set", f"days={b.days}"); db.commit()
    return p


# ---------- private analytics (PRD-160, PRD-154) ----------
@router.get("/me/earn/fans")
def fans(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(select(M.Order.user_id, func.sum(M.Order.amount), func.count(), func.min(M.Order.paid_at), func.max(M.Order.paid_at))
                      .where(M.Order.creator_id == u.id, M.Order.status.in_(PAID)).group_by(M.Order.user_id)
                      .order_by(func.sum(M.Order.amount).desc()).limit(100)).all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([r[0] for r in rows])))} if rows else {}
    return [{"userId": r[0], "handle": getattr(users.get(r[0]), "handle", None), "lifetime": int(r[1]), "payments": r[2], "first": r[3], "last": r[4]} for r in rows]


def _month_start(d: dt.datetime) -> dt.datetime: return dt.datetime(d.year, d.month, 1, tzinfo=dt.timezone.utc)


@router.get("/me/earn/forecast")
def forecast(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    cur = _month_start(dt.datetime.now(dt.timezone.utc)); months = []
    s = cur
    for _ in range(6):
        p = _month_start(s - dt.timedelta(days=1)); months.insert(0, (p, s)); s = p
    hist = []
    for a, b in months:
        amt = db.scalar(select(func.coalesce(func.sum(M.Order.amount), 0)).where(
            M.Order.creator_id == u.id, M.Order.status.in_(PAID), M.Order.paid_at >= int(a.timestamp() * 1000), M.Order.paid_at < int(b.timestamp() * 1000)))
        hist.append({"month": a.strftime("%Y-%m"), "amount": int(amt or 0)})
    last3 = [h["amount"] for h in hist[-3:]]; avg = sum(last3) // 3
    lo, hi = min(last3), max(last3)
    return {"history": hist, "next": {"month": cur.strftime("%Y-%m"), "estimate": avg, "low": lo, "high": hi},
            "basis": "average of your last 3 full months; an estimate, not a promise"}
