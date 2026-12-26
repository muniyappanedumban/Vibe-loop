"""What photos, videos and calls would cost to run, per month (owner "OK all", 15 Dec 2026; gap ENT-07/08 cost model). Switch mediaCostModel (OFF).

The admin types the prices (paise; from the supplier's price page, nothing is read from a supplier account or paid). LoopVib measures:
  storage     GB stored now (clean files, not blocked)
  traffic     GB sent from /media and /hls this month: counted only while the switch is on (before that the line says "not counted")
  transcoding minutes of video uploaded this month x the number of HLS sizes the admin expects
  TURN        voice and video call minutes this month x the bitrate below x the share of calls that need a relay
  work        hours the server worked on films, clips and 3D people (studio_desk.took)
  SFU         group call minutes x people who joined (an upper bound: somebody who left early counts the whole call)
Each line is quantity x price. Nothing is added to the bills on the Costs page: this is an estimate beside them.

  GET /admin/media-costs/model?month=YYYY-MM     the lines and the total (finance.read)
  GET/PUT /admin/media-costs/rates               the prices and assumptions, with `was` + a reason (finance)
"""
import calendar, datetime as dt, threading
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models_group_calls import GroupCall
from .perms import perm
from .security import audit

router = APIRouter(tags=["costs"])
SWITCH, NS, GB = "mediaCostModel", "mediacost", 10**9
BASE["features"].setdefault(SWITCH, False); META[SWITCH] = ("both", "vibeloop5", "normal", ["admin"])
DEFAULT = {"storagePerGBMonth": 0, "trafficPerGB": 0, "transcodePerMin": 0, "turnPerGB": 0, "sfuPerPersonMin": 0,
           "workPerHour": 0, "hlsSizes": 4, "relaySharePct": 20, "voiceKbps": 40, "videoKbps": 800}
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


class Rates(BaseModel):
    storagePerGBMonth: int = Field(ge=0, le=10_000_000, strict=True); trafficPerGB: int = Field(ge=0, le=10_000_000, strict=True)
    transcodePerMin: int = Field(ge=0, le=10_000_000, strict=True); turnPerGB: int = Field(ge=0, le=10_000_000, strict=True)
    sfuPerPersonMin: int = Field(ge=0, le=10_000_000, strict=True); workPerHour: int = Field(default=0, ge=0, le=10_000_000, strict=True); hlsSizes: int = Field(ge=1, le=8, strict=True)
    relaySharePct: int = Field(ge=0, le=100, strict=True); voiceKbps: int = Field(ge=8, le=512, strict=True); videoKbps: int = Field(ge=64, le=20_000, strict=True)

class RatesIn(BaseModel):
    rates: Rates; was: Rates; reason: str = Field(min_length=3, max_length=200)


def _rates(db: Session) -> dict:
    r = db.get(M.KV, ("settings", "mediaCostRates")); return {**DEFAULT, **((r.value or {}) if r else {})}

def _month_now() -> str: return dt.datetime.now(IST).strftime("%Y-%m")

def _span(month: str) -> tuple[int, int]:
    y, m = map(int, month.split("-")); a = dt.datetime(y, m, 1, tzinfo=IST); b = a + dt.timedelta(days=calendar.monthrange(y, m)[1])
    return int(a.timestamp() * 1000), int(b.timestamp() * 1000)


# ------------------------------------------------------------ traffic: counted in memory, written every few minutes while the switch is on
_out, _lock = 0, threading.Lock()

def count_out(n: int) -> None:
    """Called by the media and HLS file answers with the bytes they send. A plain add: no database on the way out."""
    global _out
    if n > 0:
        with _lock: _out += n

def _flush(db: Session) -> None:
    global _out
    from .kvutil import kv_lock
    from .realtime import feature
    with _lock: n, _out = _out, 0
    if not n or not feature(db, None, SWITCH): return
    r = kv_lock(db, NS, _month_now(), {}); v = dict(r.value or {}); v["trafficBytes"] = int(v.get("trafficBytes", 0)) + n; r.value = v; db.commit()

def loop(stop):
    from .db import SessionLocal
    while not stop.wait(300):
        try:
            with SessionLocal() as db: _flush(db)
        except Exception: pass      # the next round tries again; a lost count only lowers an estimate


# ------------------------------------------------------------ the estimate
def model(db: Session, month: str) -> dict:
    from .studio_desk import took
    p = _rates(db); a, b = _span(month)
    stored = int(db.scalar(select(func.coalesce(func.sum(M.MediaFile.size), 0)).where(M.MediaFile.scan_status != "blocked")) or 0)
    vid_s = float(db.scalar(select(func.coalesce(func.sum(M.MediaFile.duration_sec), 0)).where(M.MediaFile.kind == "video", M.MediaFile.at >= a, M.MediaFile.at < b)) or 0)
    secs = {"audio": 0.0, "video": 0.0}
    for media, s, e in db.execute(select(M.Call.media, M.Call.answered_at, M.Call.ended_at).where(M.Call.answered_at >= a, M.Call.answered_at < b, M.Call.ended_at.is_not(None))):
        secs["video" if media == "video" else "audio"] += max(0, (e - s) / 1000)
    sfu = 0.0
    for s, e, ppl in db.execute(select(GroupCall.started_at, GroupCall.ended_at, GroupCall.participants).where(GroupCall.started_at >= a, GroupCall.started_at < b, GroupCall.ended_at.is_not(None))):
        sfu += max(0, (e - s) / 60000) * len(ppl or [])
    t = db.get(M.KV, (NS, month)); traffic = (t.value or {}).get("trafficBytes") if t else None
    relay_gb = sum(secs[k] * p["videoKbps" if k == "video" else "voiceKbps"] * 1000 / 8 for k in secs) * 2 / GB * p["relaySharePct"] / 100   # both ways through the relay
    lines = [
        {"part": "storage", "qty": round(stored / GB, 3), "unit": "GB", "price": p["storagePerGBMonth"]},
        {"part": "traffic", "qty": round(traffic / GB, 3) if traffic is not None else None, "unit": "GB", "price": p["trafficPerGB"]},
        {"part": "transcoding", "qty": round(vid_s / 60 * p["hlsSizes"], 1), "unit": "min", "price": p["transcodePerMin"]},
        {"part": "turn", "qty": round(relay_gb, 3), "unit": "GB", "price": p["turnPerGB"]},
        {"part": "sfu", "qty": round(sfu, 1), "unit": "person-min", "price": p["sfuPerPersonMin"]},
        {"part": "work", "qty": round(sum(x["min"] for x in took(db, a, b)) / 60, 2), "unit": "hour", "price": p["workPerHour"]},
    ]
    for x in lines: x["cost"] = None if x["qty"] is None else round(x["qty"] * x["price"])
    return {"month": month, "lines": lines, "total": sum(x["cost"] or 0 for x in lines), "rates": p,
            "callMinutes": {k: round(v / 60, 1) for k, v in secs.items()}, "notCounted": [x["part"] for x in lines if x["qty"] is None]}


def _on(db: Session) -> None:
    from .realtime import feature
    if not feature(db, None, SWITCH): raise HTTPException(404, "Not found")

@router.get("/admin/media-costs/model")
def get_model(month: str | None = Query(default=None, pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    _on(db); month = month or _month_now()
    if month > _month_now(): raise HTTPException(400, "That month hasn't started")
    return model(db, month)

@router.get("/admin/media-costs/rates")
def get_rates(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)): return {"rates": _rates(db), "on": _feature(db)}

def _feature(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, SWITCH)

@router.put("/admin/media-costs/rates")
def put_rates(b: RatesIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    r = kv_lock(db, "settings", "mediaCostRates", {}); now = {**DEFAULT, **(r.value or {})}
    if now != b.was.model_dump(): db.rollback(); raise HTTPException(409, "Somebody changed these prices since you opened them. Load them again.")
    new = b.rates.model_dump(); r.value = new
    ch = ", ".join(f"{k} {now[k]}->{new[k]}" for k in new if new[k] != now[k]) or "no change"
    audit(db, a.handle, "costs.media_rates", f"({b.reason}): {ch}"); db.commit(); return {"rates": new}
