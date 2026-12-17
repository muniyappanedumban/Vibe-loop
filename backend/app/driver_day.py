"""My driver day (owner 16 Dec, the page about our other apps; features.driverMyDay, OFF): a goal, what stays after petrol, papers that end soon, a break, and the usual busy hours. All of it only for the delivery person.
Added to GET /me/driver/day as `more`; nothing there when the switch is off. Amounts of other apps are typed in until those apps are joined.
  PUT  /me/driver/goal {paise | null}      POST /me/driver/income {paise, note}
KV: driverday {uid}:{day} gets "income"; {uid}:goal holds {"paise"}."""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, shop_base as B, shop_drivers as D
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .models_shop_drivers import ShopDriver, ShopJob
from .ratelimit import write_limit

NAME = "driverMyDay"; BASE["features"].setdefault(NAME, False); META.setdefault(NAME, ("glow", "vibeloop6", "normal", ["shop", "shopDrivers"]))
BASE["features"].setdefault("driverAids", False); META.setdefault("driverAids", ("glow", "vibeloop6", "normal", ["shop", "shopDrivers"]))      # read aloud, the papers card, petrol near me: app only
B.NUMBERS.update({"driverBreakH": (5, 1, 12, "My driver day: a break is suggested after so many hours"), "driverPaperDays": (30, 5, 90, "My driver day: a paper that ends within so many days is shown"), "driverBusyLeast": (20, 10, 1000, "My driver day: busy hours are said from so many jobs on")})
router = APIRouter(tags=["driver-day"]); WRITE = write_limit("shop_driver")

def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return D.on(db, u) and feature(db, u, NAME) is True
def busy(db: Session, pin: str) -> list[int] | None:
    """[from, to] hours of the two busiest hours near this work place, from four weeks of real jobs. None: too few to say."""
    n = [0] * 24
    for at in db.scalars(select(ShopJob.at).where(ShopJob.from_pin == pin, ShopJob.at >= M.now_ms() - 28 * B.DAY).order_by(ShopJob.at.desc()).limit(5000)): n[datetime.fromtimestamp(at / 1000, B.IST).hour] += 1
    if not pin or sum(n) < B.rule(db, "driverBusyLeast"): return None
    h = max(range(23), key=lambda i: n[i] + n[i + 1]); return [h, h + 2]
def more(db: Session, u: M.User, d: ShopDriver, v: dict, pay: int | None, today: bool) -> dict | None:
    if not on(db, u): return None
    r = db.get(M.KV, ("driverday", f"{u.id}:goal")); typed = sum(x["paise"] for x in v.get("income") or []); spent = sum(x["paise"] for x in v.get("costs") or []); earned = (pay or 0) + typed; now = M.now_ms(); remind = []
    if today:
        soon = now + B.rule(db, "driverPaperDays") * B.DAY; hours = int((now - d.on_since) // B.HOUR) if d.on_since else 0
        remind = [{"kind": "paper", "paper": p["kind"], "until": p["until"]} for p in D.papers(db, u.id, D.cfg(db)["papers"]) if p.get("until") and now < p["until"] <= soon] + ([{"kind": "break", "hours": hours}] if hours >= B.rule(db, "driverBreakH") else [])
    return {"goal": (r.value or {}).get("paise") if r else None, "typed": typed, "earned": earned, "known": pay is not None or typed > 0, "left": earned - spent, "busy": busy(db, d.pin) if today else None, "remind": remind}

def _who(db: Session, u: M.User) -> None:
    if not on(db, u) or not db.get(ShopDriver, u.id): raise HTTPException(404, "Not available")
class Goal(BaseModel): paise: int | None = Field(None, gt=0, le=10_000_000)
@router.put("/me/driver/goal")
def goal(b: Goal, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _who(db, u); r = kv_lock(db, "driverday", f"{u.id}:goal"); r.value = {"paise": b.paise}; db.commit(); return {"goal": b.paise}
class Income(BaseModel): paise: int = Field(gt=0, le=10_000_000); note: str = Field("", max_length=40)
@router.post("/me/driver/income")
def income(b: Income, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _who(db, u); r = kv_lock(db, "driverday", f"{u.id}:{D._day()}"); have = r.value.get("income") or []
    if len(have) >= 50: raise HTTPException(409, "That is enough for one day")
    r.value = {**r.value, "income": [*have, {"paise": b.paise, "note": b.note.strip(), "at": M.now_ms()}]}; db.commit(); return {"income": r.value["income"]}
