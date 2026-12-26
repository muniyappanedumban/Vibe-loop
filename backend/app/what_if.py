"""What if (features.whatIf, OFF; owner yes 26 Dec 2026, engine 32): before a switch is turned on, how many people would get it, in which states, who would not and why, and about how much work it
brings. It asks the same rules the app asks (feature_center.why) for a fair sample of the people who used the app in the last week. It only reads: no switch moves here, on any server.
  GET /admin/what-if?key=      the answer, kept for later · GET /admin/what-if/past      what was said then, and how many people really used it since
Every guess says that it is one, and from what. KV whatif past {items}."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit

KEY, NS, SAMPLE = "whatIf", "whatif", 1500
WORDS = {"audience": "not in the groups the rule names", "plan": "not in the plan the rule names", "legal": "under the age the rule sets", "status": "it is still being tested, for named people only", "region": "in another state or town", "denied": "on the list of people without it",
         "platform": "on another kind of phone", "pref_off": "switched it off for themselves", "disabled": "the rule says off", "mode": "in the other half of the app", "business": "not in the business group the rule names"}
STAFF = perm("config"); router = APIRouter(tags=["admin"])


def _days(n: int, back: int = 0) -> list[str]: t = dt.date.fromisoformat(N.today()); return [(t - dt.timedelta(i + back)).isoformat() for i in range(1, n + 1)]

def _used(db: Session, flag: str, days: list[str]) -> float:
    """People a day who used this part, on average over these days."""
    U = M.FeatureUse; return (db.scalar(select(func.count()).select_from(U).where(U.flag == flag, U.day.in_(days))) or 0) / len(days)

def answer(db: Session, key: str) -> dict:
    from . import feature_center as FC, feature_registry as FR, step_down as SD
    from .config_resolver import resolve
    U = M.FeatureUse; week = _days(7); active = db.scalar(select(func.count(func.distinct(U.user_id))).where(U.day.in_(week))) or 0; total = db.scalar(select(func.count()).select_from(M.User).where(M.User.suspended.is_(False))) or 0
    pick = select(U.user_id).where(U.day.in_(week)).distinct().subquery() if active >= 20 else None; src = select(M.User).where(M.User.suspended.is_(False))
    if pick is not None: src = src.join(pick, pick.c.user_id == M.User.id)
    people = db.scalars(src.order_by(func.md5(M.User.id)).limit(SAMPLE)).all(); base = active if pick is not None else total; rule = FC.rules_of(db).get(key, {}); on = {**resolve(db, None, narrow=False)["features"], key: True}
    yes, no, states = 0, {}, {}
    for u in people:
        cfg = resolve(db, u, narrow=False); why = FC.why(key, rule, FC.Viewer(db, u, {**on, **{k: v for k, v in cfg["features"].items() if k != key}}, cfg.get("resolvedFor", {}).get("zone"), None))
        if why: no[why] = no.get(why, 0) + 1
        else: yes += 1; s = (u.state or "").upper() or "?"; states[s] = states.get(s, 0) + 1
    n = len(people); up = lambda x: round(x * base / n) if n else 0; needs = [k for k in (FR.META.get(key) or ("", "", "", []))[3]]; daily = active / 7 if active else 0
    near = [k for k in needs if k in on]; share = max((_used(db, k, week) for k in near), default=0.0) / max(1.0, _used_any(db, week)) if near else None
    guess = share if share else 0.15; day = min(up(yes), round(up(yes) * max(guess, 0.02))); peak = round(day * 6 * 0.1 / 60, 1)
    return {"key": key, "at": M.now_ms(), "on": resolve(db, None, narrow=False)["features"].get(key) is True, "people": {"accounts": total, "active": active, "asked": n, "get": up(yes), "not": up(n - yes)},
            "why": sorted(({"code": k, "words": WORDS.get(k, "the rule leaves them out"), "people": up(v)} for k, v in no.items()), key=lambda x: -x["people"])[:8], "states": sorted(({"state": k, "people": up(v)} for k, v in states.items()), key=lambda x: -x["people"])[:12],
            "needs": [{"id": k, "on": on.get(k) is True} for k in needs], "day": day, "guess": {"share": round(guess, 3), "from": near if share else [], "calls": 6, "peakShare": 0.1}, "peakPerMin": peak, "load": SD.load(), "week": round(daily)}

def _used_any(db: Session, days: list[str]) -> float:
    U = M.FeatureUse; return (db.scalar(select(func.count()).select_from(select(U.day, U.user_id).where(U.day.in_(days)).distinct().subquery())) or 0) / len(days)

@router.get("/admin/what-if")
def ask(key: str = Query(max_length=80), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import feature_center as FC
    N.need(db, a, KEY)
    if key not in FC.ids(): raise HTTPException(404, "Unknown feature")
    x = answer(db, key); r = kv_lock(db, NS, "past", {"items": []}); r.value = {"items": [{"key": key, "at": x["at"], "by": a.handle, "get": x["people"]["get"], "day": x["day"], "peakPerMin": x["peakPerMin"]}, *(r.value.get("items") or [])][:50]}
    audit(db, a.handle, "whatif.asked", key); db.commit(); return x

@router.get("/admin/what-if/past")
def past(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    N.need(db, a, KEY); out = []; now = dt.date.fromisoformat(N.today())
    for x in N.get(db, NS, "past").get("items") or []:
        d0 = dt.datetime.fromtimestamp(x["at"] / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).date(); days = [(d0 + dt.timedelta(i)).isoformat() for i in range(1, 8) if d0 + dt.timedelta(i) < now]
        out.append({**x, "really": round(_used(db, x["key"], days)) if days else None, "days": len(days)})
    return {"items": out}
