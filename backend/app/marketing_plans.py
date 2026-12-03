"""R136 item 5 (features.marketingPlans, OFF): what marketing plans to do and what was spent on it. Nothing is paid from here: a spend is a record, and it is
refused unless an owner or the platform admin approved the plan and the plan's, the day's and the month's limits all still have room. Limits start at 0.
  GET/POST /admin/marketing/plans   PUT /admin/marketing/plans/{id}   POST .../{id}/{submit|approve|return|schedule|pause|resume|done} {reason}
  POST /admin/marketing/plans/{id}/spend {amount, note, key}          GET/PUT /admin/marketing/caps (PUT: owner or platform admin)"""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, ForeignKey, Index, Integer, String, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit

router = APIRouter(tags=["marketing"])
TOP, NS, IST = ("owner", "super_admin", "admin"), "marketing_caps", dt.timezone(dt.timedelta(hours=5, minutes=30))
MOVES = {"submit": (("draft",), "awaiting"), "approve": (("awaiting",), "approved"), "return": (("awaiting", "approved", "scheduled", "paused"), "draft"), "schedule": (("approved",), "scheduled"),
         "pause": (("approved", "scheduled"), "paused"), "resume": (("paused",), "approved"), "done": (("approved", "scheduled", "paused"), "done")}


class MarketingPlan(Base):
    __tablename__ = "marketing_plans"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("mp"))
    title: Mapped[str] = mapped_column(String(120)); day: Mapped[str] = mapped_column(String(10)); channel: Mapped[str] = mapped_column(String(20)); zone: Mapped[str] = mapped_column(String(60), default="")
    status: Mapped[str] = mapped_column(String(10), default="draft", index=True); budget_cap: Mapped[int] = mapped_column(Integer)      # paise
    by: Mapped[str] = mapped_column(String(40)); edited_by: Mapped[str] = mapped_column(String(40)); approved_by: Mapped[str | None] = mapped_column(String(40), nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class MarketingSpend(Base):
    __tablename__ = "marketing_spends"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("ms"))
    plan_id: Mapped[str] = mapped_column(ForeignKey("marketing_plans.id", ondelete="RESTRICT"), index=True); amount: Mapped[int] = mapped_column(Integer)
    note: Mapped[str] = mapped_column(String(300)); key: Mapped[str] = mapped_column(String(60)); by: Mapped[str] = mapped_column(String(40))
    day: Mapped[str] = mapped_column(String(10)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)      # day: in India
    __table_args__ = (UniqueConstraint("plan_id", "key", name="uq_marketing_spends_once"), Index("ix_marketing_spends_day", "day"))


def staff(a: M.User = Depends(perm("marketing")), db: Session = Depends(get_db)) -> M.User:
    from .realtime import feature
    if not feature(db, a, "marketingPlans"): raise HTTPException(404, "Not found")
    return a

def _top(a: M.User):
    if a.role not in TOP: raise HTTPException(403, "Only the owner or the platform admin can do this")

def _sum(db: Session, *w) -> int: return int(db.scalar(select(func.coalesce(func.sum(MarketingSpend.amount), 0)).where(*w)) or 0)

def _json(db: Session, p: MarketingPlan, spent: int | None = None) -> dict:
    return {"id": p.id, "title": p.title, "date": p.day, "channel": p.channel, "zone": p.zone, "status": p.status, "budgetCap": p.budget_cap, "spent": _sum(db, MarketingSpend.plan_id == p.id) if spent is None else spent, "by": p.by}

def _get(db: Session, pid: str) -> MarketingPlan:
    p = db.get(MarketingPlan, pid[:40], with_for_update=True)
    if not p: raise HTTPException(404, "Plan not found")
    return p

class PlanIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); date: dt.date; channel: Literal["app", "email", "sms", "social", "print", "event", "other"]
    zone: str = Field(default="", max_length=60); budgetCap: int = Field(ge=0, le=1_000_000_000)

@router.get("/admin/marketing/plans")
def plans(a: M.User = Depends(staff), db: Session = Depends(get_db)):
    ps = db.scalars(select(MarketingPlan).order_by(MarketingPlan.day.desc(), MarketingPlan.id.desc()).limit(300)).all(); S = MarketingSpend
    n = dict(db.execute(select(S.plan_id, func.sum(S.amount)).where(S.plan_id.in_([p.id for p in ps])).group_by(S.plan_id)).all())
    return [_json(db, p, int(n.get(p.id) or 0)) for p in ps]

@router.post("/admin/marketing/plans")
def add(b: PlanIn, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    p = MarketingPlan(title=b.title.strip(), day=b.date.isoformat(), channel=b.channel, zone=b.zone.strip(), budget_cap=b.budgetCap, by=a.id, edited_by=a.id); db.add(p); db.flush()
    audit(db, a.handle, "marketing.plan_add", f"{p.id} {b.budgetCap}"); db.commit(); return _json(db, p)

@router.put("/admin/marketing/plans/{pid}")
def edit(pid: str, b: PlanIn, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    p = _get(db, pid)
    if p.status != "draft": raise HTTPException(409, "Only a draft can be changed. Return the plan to draft first")      # what was approved stays what was approved
    p.title, p.day, p.channel, p.zone, p.budget_cap = b.title.strip(), b.date.isoformat(), b.channel, b.zone.strip(), b.budgetCap; p.edited_by = a.id
    audit(db, a.handle, "marketing.plan_edit", f"{p.id} {b.budgetCap}"); db.commit(); return _json(db, p)

class SpendIn(BaseModel): amount: int = Field(ge=100, le=1_000_000_000); note: str = Field(min_length=3, max_length=300); key: str = Field(min_length=8, max_length=60)

@router.post("/admin/marketing/plans/{pid}/spend")
def spend(pid: str, b: SpendIn, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    caps = kv_lock(db, NS, "caps", {}).value or {}; p = _get(db, pid); S = MarketingSpend      # the caps row first, always: two spends are counted one after the other
    old = db.scalar(select(S).where(S.plan_id == p.id, S.key == b.key))
    if old:
        if old.amount != b.amount: raise HTTPException(409, "This key was used for another amount")
        return _json(db, p)
    if p.status not in ("approved", "scheduled"): raise HTTPException(409, "An owner or the platform admin has to approve the plan first")
    day = dt.datetime.now(IST).date().isoformat()
    for name, limit, used in (("plan's budget", p.budget_cap, _sum(db, S.plan_id == p.id)), ("limit for today", int(caps.get("daily") or 0), _sum(db, S.day == day)),
                              ("limit for this month", int(caps.get("monthly") or 0), _sum(db, S.day >= day[:8] + "01", S.day <= day[:8] + "31"))):
        if used + b.amount > limit: raise HTTPException(409, f"That is over the {name} (₹{max(0, limit - used) / 100:g} left)")
    db.add(S(plan_id=p.id, amount=b.amount, note=b.note.strip(), key=b.key, by=a.id, day=day)); db.flush()
    audit(db, a.handle, "marketing.spend", f"{p.id} {b.amount} {b.note.strip()[:120]}"); db.commit(); return _json(db, p)

class MoveIn(BaseModel): reason: str = Field(min_length=3, max_length=300)

@router.post("/admin/marketing/plans/{pid}/{action}")
def move(pid: str, action: Literal["submit", "approve", "return", "schedule", "pause", "resume", "done"], b: MoveIn, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    p = _get(db, pid); frm, to = MOVES[action]
    if action == "approve":
        _top(a)
        if a.id in (p.by, p.edited_by) and a.role != "owner": raise HTTPException(403, "Somebody else has to approve a plan you wrote or changed")
    if p.status not in frm: raise HTTPException(409, f"The plan is {p.status}")
    p.status = to
    if action == "approve": p.approved_by = a.id
    audit(db, a.handle, f"marketing.plan_{action}", f"{p.id} {b.reason.strip()[:200]}"); db.commit(); return _json(db, p)


class CapsIn(BaseModel): daily: int = Field(ge=0, le=1_000_000_000); monthly: int = Field(ge=0, le=2_000_000_000); reason: str = Field(min_length=5, max_length=300)

def _caps(db: Session) -> dict:
    v = (db.get(M.KV, (NS, "caps")) or M.KV(value={})).value or {}; day = dt.datetime.now(IST).date().isoformat(); S = MarketingSpend
    return {"daily": int(v.get("daily") or 0), "monthly": int(v.get("monthly") or 0), "spentToday": _sum(db, S.day == day), "spentThisMonth": _sum(db, S.day >= day[:8] + "01", S.day <= day[:8] + "31")}

@router.get("/admin/marketing/caps")
def caps(a: M.User = Depends(staff), db: Session = Depends(get_db)): return _caps(db)

@router.put("/admin/marketing/caps")
def put_caps(b: CapsIn, a: M.User = Depends(staff), db: Session = Depends(get_db)):
    _top(a); r = kv_lock(db, NS, "caps", {}); old = r.value; r.value = {"daily": b.daily, "monthly": b.monthly}
    audit(db, a.handle, "marketing.caps", f"{old} -> {r.value} {b.reason.strip()}"[:300]); db.commit(); return _caps(db)
