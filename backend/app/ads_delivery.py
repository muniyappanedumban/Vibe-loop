"""Why an ad did or did not show (R114 port of e8454ee5f). features.adsDelivery, OFF: nothing is counted and the route answers 404.
Every real auction says what happened to each campaign in it: won, outranked, the person had seen it enough, the day's budget was being spread,
or the bid was under the minimum. Real counts per IST day, never estimated; no person is stored. Shown only as totals of a week or more, in tens, from 50 auctions up:
a day's exact count for an ad aimed at a tiny area would show when somebody was online.
  GET /business/campaigns/{cid}/delivery?days=7 → {totals, auctions, winRate, tips}; auctions null = too few to show
Counts wait in memory and are written once a minute by each process (KV "addeliv", key "<campaign>:<YYYYMMDD>"), kept 90 days."""
import threading, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user

router = APIRouter(tags=["ads"])
OUTCOMES = ("won", "outranked", "freqCapped", "pacedOut", "belowFloor", "cantPay")
IST = timezone(timedelta(hours=5, minutes=30)); KEEP_DAYS = 90; FLOOR = 50
_buf: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: dict.fromkeys(OUTCOMES, 0)); _lock = threading.Lock()


def on(db: Session) -> bool:
    """Asked on every ad request, so from the cached config (never the config rows)."""
    from .config_resolver import resolve
    return resolve(db, None)["features"].get("adsDelivery") is True


def _day(ms: int | None = None, back: int = 0) -> str:
    return (datetime.fromtimestamp((ms or int(time.time() * 1000)) / 1000, IST) - timedelta(days=back)).strftime("%Y%m%d")


def record(outcome: dict[str, str], now_ms: int | None = None) -> None:
    d = _day(now_ms)
    with _lock:
        for cid, o in outcome.items(): _buf[(cid, d)][o] += 1


def flush(db: Session) -> int:
    with _lock: items = sorted(_buf.items()); _buf.clear()      # sorted: two processes lock the rows in the same order
    try:
        for (cid, d), cnt in items:
            key = f"{cid}:{d}"
            db.execute(insert(M.KV).values(ns="addeliv", key=key, value=dict.fromkeys(OUTCOMES, 0)).on_conflict_do_nothing(index_elements=[M.KV.ns, M.KV.key]))
            row = db.scalars(select(M.KV).where(M.KV.ns == "addeliv", M.KV.key == key).with_for_update().execution_options(populate_existing=True)).one()
            row.value = {k: int((row.value or {}).get(k, 0)) + cnt[k] for k in OUTCOMES}
        db.commit()
    except Exception:
        db.rollback()
        with _lock:                                             # not written: counted again next time
            for k, cnt in items:
                for o in OUTCOMES: _buf[k][o] += cnt[o]
        raise
    return len(items)


def purge(db: Session) -> None:
    db.execute(delete(M.KV).where(M.KV.ns == "addeliv", func.right(M.KV.key, 8) < _day(back=KEEP_DAYS))); db.commit()


def flush_loop(stop: threading.Event, every_sec: float = 60.0):
    purged = ""
    while not stop.wait(every_sec):
        if not _buf and purged == _day(): continue
        db = SessionLocal()
        try:
            flush(db)
            if purged != _day(): purge(db); purged = _day()
        except Exception: db.rollback(); __import__("logging").getLogger("vibeloop").exception("ad delivery counts weren't saved")
        finally: db.close()
    if _buf:      # the last minute, when the server stops
        with SessionLocal() as db: flush(db)


def tips(t: dict) -> list[str]:
    if not sum(t.values()): return ["Your ad hasn't been in any auction yet. Check that it's approved, running, and that its audience isn't too narrow."]
    out = []
    if t["outranked"] > t["won"]: out.append("Other ads ranked higher more often than yours. A higher bid, or an ad more people respond to, ranks higher.")
    if t["belowFloor"]: out.append("Your bid was sometimes under the minimum price. Raise it to at least the minimum.")
    if t.get("cantPay"): out.append("There wasn't enough money for one more result. Add money, or raise the daily or total budget.")
    if t["pacedOut"]: out.append("Your budget is spread across the day, so the ad paused at times. A higher daily budget gives it more chances.")
    if t["freqCapped"]: out.append("Some people had already seen your ad as often as your limit allows. That is working as set.")
    return out or ["Your ad wins most of the auctions it enters."]


@router.get("/business/campaigns/{cid}/delivery")
def delivery(cid: str, days: int = Query(7), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not available")
    if days not in (7, 28, KEEP_DAYS): raise HTTPException(422, "days is 7, 28 or 90")      # 8 days less 7 days would be one day
    from .routes_advertisers import owned_campaign
    owned_campaign(db, u, cid)
    rows = db.scalars(select(M.KV.value).where(M.KV.ns == "addeliv", M.KV.key.in_([f"{cid}:{_day(back=i)}" for i in range(days)]))).all()
    raw = {k: sum(int((r or {}).get(k, 0)) for r in rows) for k in OUTCOMES}
    if 0 < sum(raw.values()) < FLOOR: return {"totals": None, "auctions": None, "winRate": None, "tips": ["Too few auctions so far to show numbers. Check again in a few days."], "note": ""}
    tot = {k: (v + 5) // 10 * 10 for k, v in raw.items()}; n = sum(tot.values())
    return {"totals": tot, "auctions": n, "winRate": round(tot["won"] / n, 2) if n else None, "tips": tips(tot), "note": f"Real auction results of the last {days} days, rounded to tens."}
