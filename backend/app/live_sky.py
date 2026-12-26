"""Live sky (features.liveSky, OFF; owner yes 26 Dec 2026): the real sky over a person's state behind the greeting. The sun, the moon and the stars are worked out on the phone from the time and
the middle of the state (mobile/src/engines/skyRules.ts); no place of a person is read here, only the state in the profile. Works without any key: the weather is what our staff set for a state, for some hours.
  GET /sky/now -> {state, name, weather, high, air, warnings[{id, kind, words, until}], at}
  Staff: GET /admin/sky · PUT /admin/sky/{state} {weather, high, air, hours, reason} · POST /admin/sky/warnings {states, kind, words, hours, reason} · DELETE /admin/sky/warnings/{id}?reason=
A heat or bad-air warning comes by itself from the day's highest temperature and the air number (limits.heatFrom, limits.airFrom). `defaults.engines.skyWeather` off: only the sky of the clock, no weather.
KV livesky {STATE} {weather, high, air, until, at}; skywarn {id} {states, kind, words, until, at}."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .kvutil import kv_ms, kv_put
from .perms import perm
from .security import audit, current_user

KEY, NS, WARN = "liveSky", "livesky", "skywarn"
WEATHERS = {"clear": "Clear", "cloud": "Cloudy", "rain": "Rain", "storm": "Storm", "fog": "Fog", "hot": "Hot", "cold": "Cold"}
KINDS = {"heat": "Heat", "rain": "Heavy rain", "storm": "Storm", "air": "Bad air", "cold": "Cold wave", "fog": "Thick fog", "sea": "Rough sea", "other": "Something else"}
router = APIRouter(tags=["live-sky"])


def states() -> dict[str, str]:
    from .geo_india import STATES
    return {s[0]: s[1] for s in STATES}

def _limit(db: Session, path: str, usual: int, lo: int, hi: int) -> int:
    from .user_app import limit
    return limit(db, path, usual, lo, hi)

def weather_on(db: Session, u: M.User) -> bool:
    from .user_app import setting
    return setting(db, "defaults.engines.skyWeather", u) is not False

def warnings(db: Session, st: str, row: dict, now: int) -> list[dict]:
    """What to look out for in this state: what staff wrote first, then heat and air by their numbers (never twice the same kind)."""
    rows = db.scalars(select(M.KV).where(M.KV.ns == WARN, kv_ms("until") > now).order_by(kv_ms("at").desc()).limit(200))
    out = [{"id": r.key, "kind": r.value["kind"], "words": r.value["words"], "until": r.value["until"]} for r in rows if not r.value["states"] or st in r.value["states"]][:5]; have = {w["kind"] for w in out}
    if row.get("high") is not None and row["high"] >= _limit(db, "limits.heatFrom", 40, 30, 55) and "heat" not in have: out.append({"id": f"heat-{st}", "kind": "heat", "words": "", "until": row["until"]})
    if row.get("air") is not None and row["air"] >= _limit(db, "limits.airFrom", 200, 50, 500) and "air" not in have: out.append({"id": f"air-{st}", "kind": "air", "words": "", "until": row["until"]})
    return out

@router.get("/sky/now")
def now_(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    N.need(db, u, KEY)
    from .geo_india import where_of
    st, now = where_of(db, u)["state"], M.now_ms(); name = states().get(st); out = {"state": st if name else None, "name": name, "weather": None, "high": None, "air": None, "warnings": [], "at": now}
    if not name or not weather_on(db, u): return out
    row = N.get(db, NS, st); row = row if row.get("until", 0) > now else {}
    return {**out, "weather": row.get("weather"), "high": row.get("high"), "air": row.get("air"), "warnings": warnings(db, st, row, now)}


# ---------------------------------------------------------------- staff
class SkyIn(BaseModel):
    weather: Literal["clear", "cloud", "rain", "storm", "fog", "hot", "cold"] | None = None; high: int | None = Field(None, ge=-40, le=60); air: int | None = Field(None, ge=0, le=999)
    hours: int = Field(24, ge=1, le=72); reason: str = Field(min_length=5, max_length=200)
class WarnIn(BaseModel):
    states: list[str] = Field(default_factory=list, max_length=40); kind: Literal["heat", "rain", "storm", "air", "cold", "fog", "sea", "other"]; words: str = Field("", max_length=200); hours: int = Field(24, ge=1, le=168); reason: str = Field(min_length=5, max_length=200)

@router.get("/admin/sky")
def desk(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    now = M.now_ms(); rows = {r.key: r.value for r in N.rows(db, NS)}
    try:
        from .next_ads import cfg as ads
        said = ads(db).get("weather") or {}
    except Exception: said = {}      # the ads desk has its own weather for its own ads; here it is only a hint
    return {"weathers": [{"id": k, "name": n} for k, n in WEATHERS.items()], "kinds": [{"id": k, "name": n} for k, n in KINDS.items()], "heatFrom": _limit(db, "limits.heatFrom", 40, 30, 55), "airFrom": _limit(db, "limits.airFrom", 200, 50, 500),
            "states": [{"code": c, "name": n, **{k: (rows.get(c) or {}).get(k) if (rows.get(c) or {}).get("until", 0) > now else None for k in ("weather", "high", "air", "until")}, "ads": said.get(c)} for c, n in sorted(states().items(), key=lambda x: x[1])],
            "warnings": [{"id": r.key, **{k: r.value.get(k) for k in ("states", "kind", "words", "until", "at")}} for r in db.scalars(select(M.KV).where(M.KV.ns == WARN, kv_ms("until") > now).order_by(kv_ms("at").desc()).limit(200))]}

def _states(codes: list[str]) -> list[str]:
    ok = states(); out = sorted({c.upper()[:4] for c in codes})
    if bad := [c for c in out if c not in ok]: raise HTTPException(422, f"No such state: {bad[0]}")
    return out

@router.put("/admin/sky/{state}")
def set_sky(state: str, b: SkyIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    st, now = _states([state])[0], M.now_ms()
    if b.weather is None and b.high is None and b.air is None:
        if r := db.get(M.KV, (NS, st)): db.delete(r)
    else: kv_put(db, NS, st, {"weather": b.weather, "high": b.high, "air": b.air, "until": now + b.hours * N.HOUR, "at": now})
    audit(db, a.handle, "sky.set", f"{st} {b.weather or '-'} {b.high if b.high is not None else '-'} {b.air if b.air is not None else '-'} {b.hours} h: {b.reason}"); db.commit(); return desk(a, db)

@router.post("/admin/sky/warnings")
def warn(b: WarnIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    """`states` empty: the whole country. The words are for people, so they are written by a person."""
    st, now, words = _states(b.states), M.now_ms(), " ".join(b.words.split())
    if b.kind == "other" and len(words) < 5: raise HTTPException(422, "Write what people should know")
    i = M.nid("sw"); db.add(M.KV(ns=WARN, key=i, value={"states": st, "kind": b.kind, "words": words, "until": now + b.hours * N.HOUR, "at": now})); audit(db, a.handle, "sky.warning", f"{i} {b.kind} {','.join(st) or 'IN'} {b.hours} h: {b.reason}"); db.commit(); return desk(a, db)

@router.delete("/admin/sky/warnings/{i}")
def end_warning(i: str, reason: str = Query(min_length=5, max_length=200), a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (WARN, i[:40]))
    if not r: raise HTTPException(404, "Not found")
    db.delete(r); audit(db, a.handle, "sky.warning_end", f"{i}: {reason}"); db.commit(); return desk(a, db)

def sweep(db: Session) -> int:
    """Rows whose hours are over go (ideas26_clock)."""
    now, n = M.now_ms() - N.DAY, 0
    for r in db.scalars(select(M.KV).where(M.KV.ns.in_((NS, WARN)), kv_ms("until") < now).limit(500)): db.delete(r); n += 1
    db.commit(); return n
