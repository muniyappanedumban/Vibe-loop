"""Ad delivery diagnostics (vlq #363, vibeloop4): the advertiser-side ranking explanation. Every auction records, for
each eligible campaign, what actually happened: won, outranked by a higher-ranked ad, frequency cap reached for that
person, paced out (budget spread over the day), or below the floor price. Counts are real auction outcomes, kept per
IST day; nothing is estimated or modelled. Private chats and the Vault never run auctions (Hush is ad-free).

  GET /business/campaigns/{cid}/delivery?days=7 → {days: [{date, won, outranked, freqCapped, pacedOut, belowFloor}], totals, tips}
Counters are buffered in memory and flushed to kv (ns "addeliv", key "<cid>:<YYYYMMDD>") every minute by a job.
"""
import threading, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user

router = APIRouter()
OUTCOMES = ("won", "outranked", "freqCapped", "pacedOut", "belowFloor")
IST = timezone(timedelta(hours=5, minutes=30))
_buf: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: dict.fromkeys(OUTCOMES, 0))
_lock = threading.Lock()


def _day(ms: int | None = None) -> str:
    return datetime.fromtimestamp((ms or int(time.time() * 1000)) / 1000, IST).strftime("%Y%m%d")


def record(outcomes: dict[str, str], now_ms: int | None = None) -> None:
    """outcomes: {campaign id: one of OUTCOMES} for one auction."""
    if not outcomes: return
    d = _day(now_ms)
    with _lock:
        for cid, o in outcomes.items():
            if o in OUTCOMES: _buf[(cid, d)][o] += 1


def flush(db: Session) -> int:
    with _lock:
        items = list(_buf.items()); _buf.clear()
    from sqlalchemy import select
    from sqlalchemy.dialects.postgresql import insert
    for (cid, d), cnt in items:
        key = f"{cid}:{d}"   # race-safe read-modify-write: insert if missing, then lock the row
        db.execute(insert(M.KV).values(ns="addeliv", key=key, value=dict.fromkeys(OUTCOMES, 0)).on_conflict_do_nothing(index_elements=[M.KV.ns, M.KV.key]))
        row = db.scalars(select(M.KV).where(M.KV.ns == "addeliv", M.KV.key == key).with_for_update().execution_options(populate_existing=True)).one()
        cur = dict(row.value or {}); row.value = {k: int(cur.get(k, 0)) + int(cnt.get(k, 0)) for k in OUTCOMES}
    db.commit(); return len(items)


def flush_loop(stop: threading.Event, every_sec: float = 60.0):
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: flush(db)
        except Exception: db.rollback()
        finally: db.close()


def tips(t: dict) -> list[str]:
    seen = sum(t.values())
    if not seen: return ["Your ad hasn't been in any auction yet. Check that it's approved, active, and that its targeting matches real people."]
    out = []
    if t["outranked"] > t["won"]: out.append("Other ads ranked higher more often than yours. Ranking is your bid × how often people engage with the ad: a higher bid or a more engaging ad helps.")
    if t["belowFloor"]: out.append("Some auctions were below the minimum price. Raise your bid to at least the floor.")
    if t["pacedOut"]: out.append("Your daily budget was spread across the day, so the ad paused at times. A higher daily budget gives it more chances.")
    if t["freqCapped"]: out.append("Some people had already seen your ad as many times as your frequency limit allows. That's working as set.")
    return out or ["Your ad is winning most of the auctions it enters."]


@router.get("/business/campaigns/{cid}/delivery")
def delivery(cid: str, days: int = Query(7, ge=1, le=90), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import owned_campaign
    owned_campaign(db, u, cid)
    flush(db)   # include this process's not-yet-written counts
    now = datetime.now(IST); rows = []
    for i in range(days - 1, -1, -1):
        d = (now - timedelta(days=i)).strftime("%Y%m%d"); r = db.get(M.KV, ("addeliv", f"{cid}:{d}"))
        v = dict(r.value) if r else {}
        rows.append({"date": f"{d[:4]}-{d[4:6]}-{d[6:]}", **{k: int(v.get(k, 0)) for k in OUTCOMES}})
    tot = {k: sum(r[k] for r in rows) for k in OUTCOMES}
    entered = sum(tot.values())
    return {"days": rows, "totals": tot, "auctions": entered, "winRate": round(tot["won"] / entered, 3) if entered else None,
            "tips": tips(tot), "note": "Measured auction outcomes only. One auction = one chance to show in one placement to one person."}
