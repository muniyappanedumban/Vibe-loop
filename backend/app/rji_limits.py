"""RAJI prices for an area or one person, and limits beyond the daily ones (RAJI_GAPS rows 26 and 27). Switch rjiPricesLimits, OFF: the plan's own price and the daily limits only.
Nothing here is invented: no area, person or limit is set until staff type it. 0 or empty = no limit.
  GET /admin/rji/prices                 PUT {areas: {"TN": {"plus": {"month": 14900}}}}      a state code or a zone key; paise
  PUT /admin/rji/prices/person/{uid}    {"plus": {"month": 9900}}; {} = back to the usual price
  GET/PUT /admin/rji/limits             {"free": {"month": {"chat": 1000}, "voiceMin": 10, "docChars": 6000, "atOnce": 1}}
Which price wins: the person's, then the area's (state before zone), then the plan's."""
import datetime as dt, time, uuid
from contextlib import contextmanager
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import is_staff, perm
from .security import audit

router = APIRouter(); NS = "rji"; FIN = perm("finance"); CFG = perm("config"); SWITCH = "rjiPricesLimits"
LEASE_SEC = 180      # a request that died gives its place back after this
Tier = Literal["free", "plus", "pro", "business", "enterprise"]


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, SWITCH) is True
def _kv(db: Session, key: str) -> dict: r = db.get(M.KV, (NS, key)); return dict((r.value if r else None) or {})

# ---------------------------------------------------------------- prices
def priced(db: Session, u: M.User, plans: dict) -> dict:
    """The plans with the prices this person pays: the same numbers on the list and at checkout. A rule for a place (place_prices) counts on top; a price set for one person stays."""
    from .place_prices import price_at
    own = _kv(db, f"price:{u.id}") if on(db, u) else {}
    return {t: v if t == "free" or v["custom"] else {**v, **{k: price_at(db, u, f"rji:{t}:{k}", v.get(k)) for k in ("month", "quarter", "year") if not (own.get(t) or {}).get(k)}} for t, v in _set(db, u, plans).items()}

def _set(db: Session, u: M.User, plans: dict) -> dict:
    if not on(db, u): return plans
    from .config_resolver import zone_for, zones
    from .india_states import codes
    areas = _kv(db, "prices"); st = (u.state or "").upper(); p = u.profile or {}; z = zone_for("IN", zones(db), st, str(p.get("district") or ""), str(p.get("pin") or "")).upper()
    layers = [areas.get(z) or {}, *(areas.get(c) or {} for c in sorted(codes(st))), _kv(db, f"price:{u.id}")]      # later ones win
    out = {t: dict(v) for t, v in plans.items()}
    for layer in layers:
        for t, x in layer.items():
            if t in out and not out[t]["custom"]: out[t].update({k: v for k, v in x.items() if k in ("month", "quarter", "year") and v})
    return out

class Price(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: int | None = Field(default=None, ge=100, le=100_000_000); quarter: int | None = Field(default=None, ge=100, le=300_000_000); year: int | None = Field(default=None, ge=100, le=1_000_000_000)
Paid = Literal["plus", "pro", "business"]
class PricesIn(BaseModel): areas: dict[Annotated[str, Field(min_length=2, max_length=40)], dict[Paid, Price]] = Field(max_length=200)

def _clean(x: dict) -> dict: return {t: v for t, p in x.items() if (v := p.model_dump(exclude_none=True))}

@router.get("/admin/rji/prices")
def get_prices(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .config_resolver import zones
    return {"areas": _kv(db, "prices"), "zones": sorted(zones(db)), "on": on(db, None)}

@router.put("/admin/rji/prices")
def put_prices(b: PricesIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .config_resolver import zones
    from .gst import STATE_BY_NAME
    known = {z.upper() for z in zones(db)} | {k for k in STATE_BY_NAME if len(k) == 2}; bad = next((k for k in b.areas if k.upper() not in known), None)
    if bad: raise HTTPException(422, f"Unknown area {bad}: use a state code or a zone name")
    row = kv_lock(db, NS, "prices", {}); row.value = {k.upper(): v for k, x in b.areas.items() if (v := _clean(x))}
    audit(db, a.handle, "rji.prices", str(row.value)[:200]); db.commit(); return get_prices(a, db)

@router.put("/admin/rji/prices/person/{uid}")
def put_person(uid: str, b: dict[Paid, Price], a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if not db.get(M.User, uid): raise HTTPException(404, "No such user")
    row = kv_lock(db, NS, f"price:{uid}", {}); row.value = _clean(b); audit(db, a.handle, "rji.price.person", f"{uid} {row.value}"[:200]); db.commit()
    return {"prices": row.value}

@router.get("/admin/rji/prices/person/{uid}")
def get_person(uid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)): return {"prices": _kv(db, f"price:{uid}")}

# ---------------------------------------------------------------- limits
class Limit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: dict[str, Annotated[int, Field(ge=0, le=10_000_000)]] = Field(default_factory=dict)
    voiceMin: int = Field(default=0, ge=0, le=100_000); docChars: int = Field(default=0, ge=0, le=12_000); atOnce: int = Field(default=0, ge=0, le=20)

def limits(db: Session, tier: str) -> dict: return {"month": {}, "voiceMin": 0, "docChars": 0, "atOnce": 0, **(_kv(db, "limits").get(tier) or {})}

@router.get("/admin/rji/limits")
def get_limits(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    from .rji_ai import CATALOGUE
    from .rji_plans import TIERS
    return {"on": on(db, None), "limits": {t: limits(db, t) for t in TIERS}, "features": {f: c[0] for f, c in CATALOGUE.items() if any(type(v) is int for v in c[3]) and f not in ("memory", "team", "integrations")}}

@router.put("/admin/rji/limits")
def put_limits(b: dict[Tier, Limit], a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    from .rji_ai import CATALOGUE
    if (bad := next((f for x in b.values() for f in x.month if f not in CATALOGUE), None)): raise HTTPException(422, f"unknown feature {bad}")
    row = kv_lock(db, NS, "limits", {}); row.value = {**(row.value or {}), **{t: x.model_dump() for t, x in b.items()}}
    audit(db, a.handle, "rji.limits", ",".join(sorted(b))); db.commit(); return get_limits(a, db)

def _month() -> str: return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")
def used(db: Session, uid: str) -> dict: return _kv(db, f"month:{uid}:{_month()}")
def _add(db: Session, uid: str, key: str, n: int) -> None:
    row = kv_lock(db, NS, f"month:{uid}:{_month()}", {}); v = dict(row.value or {}); v[key] = int(v.get(key) or 0) + n; row.value = v; db.flush()

def take(db: Session, u: M.User, fid: str, tier: str, name: str, count: bool) -> None:
    """Called by rji_ai.gate, after the daily limit. The row is locked before it is read, so two requests at once can't both take the last one."""
    if is_staff(u) or not on(db, u): return
    cap = limits(db, tier)["month"].get(fid) or 0
    if not count and not cap: return
    if count: kv_lock(db, NS, f"month:{u.id}:{_month()}", {})
    if cap and int(used(db, u.id).get(fid) or 0) + (1 if count else 0) > cap: raise HTTPException(429, f"This month's limit for {name} is {cap}. It starts again on the 1st.")
    if count: _add(db, u.id, fid, 1)

def voice_left(db: Session, u: M.User, tier: str) -> int | None:
    """Seconds of speech left this month; None = no limit."""
    if is_staff(u) or not on(db, u) or not (cap := limits(db, tier)["voiceMin"]): return None
    return max(0, cap * 60 - int(used(db, u.id).get("voiceSec") or 0))

def voice_open(db: Session, u: M.User, tier: str) -> None:
    if voice_left(db, u, tier) == 0: raise HTTPException(429, "Your talking time for this month is used up. You can still type. It starts again on the 1st.")
def voice_used(db: Session, u: M.User, sec: float) -> None:
    if on(db, u) and sec > 0: _add(db, u.id, "voiceSec", int(sec + 0.999))

def doc_ok(db: Session, u: M.User, tier: str, n: int) -> None:
    if is_staff(u) or not on(db, u): return
    if (cap := limits(db, tier)["docChars"]) and n > cap: raise HTTPException(413, f"This text is too long for your plan: {n:,} letters, and the most is {cap:,}. Send it in parts.")

@contextmanager
def place(db: Session, u: M.User, tier: str):
    """One of the person's places for answers being written right now. Kept in its own short session: the caller's work is neither saved early nor held."""
    cap = 0 if is_staff(u) or not on(db, u) else limits(db, tier)["atOnce"]
    if not cap: yield; return
    from .db import SessionLocal
    me, key = uuid.uuid4().hex[:12], f"busy:{u.id}"
    with SessionLocal() as s:
        row = kv_lock(s, NS, key, {}); v = {k: t for k, t in (row.value or {}).items() if t > time.time()}
        if len(v) >= cap: s.rollback(); raise HTTPException(429, "RAJI is still writing your last answer. Try again in a moment.")
        row.value = {**v, me: time.time() + LEASE_SEC}; s.commit()
    try: yield
    finally:
        with SessionLocal() as s: row = kv_lock(s, NS, key, {}); row.value = {k: t for k, t in (row.value or {}).items() if k != me}; s.commit()

def left(db: Session, u: M.User, tier: str) -> list[dict]:
    """What is left, in plain words, for the person's own screen. Only what has a limit."""
    from .rji_ai import CATALOGUE, usage, value_for
    day, out = usage(db, u.id), []; v = value_for(db, u, "chat")[1]
    if is_staff(u): return out
    if type(v) is int: out.append({"what": "Questions today", "left": max(0, v - int(day.get("chat") or 0)), "of": v})
    if not on(db, u): return out
    n = used(db, u.id); lim = limits(db, tier)
    out += [{"what": f"{CATALOGUE[f][0].replace('AI chat', 'Questions')} this month", "left": max(0, c - int(n.get(f) or 0)), "of": c} for f, c in lim["month"].items() if c and f in CATALOGUE]
    if lim["voiceMin"]: out.append({"what": "Talking minutes this month", "left": (voice_left(db, u, tier) or 0) // 60, "of": lim["voiceMin"]})
    return out
