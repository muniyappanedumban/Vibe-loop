"""When somebody on the road arrives (owner, 16 Dec 2026: Vibe Store, live Quick and Lift map). features.liveEta, OFF.
The minutes come from our own road server (trip_route.py, TRAVEL_ROUTER_URL or the admin's box), never from an outside company. Without it, or while it is slow, the
caller's own estimate stays: nothing waits for a road. Worked out after the driver's phone got its answer, at most once in a while, and kept inside the live place, so it
goes with the place when the job ends. Two points are sent, no name and no order."""
import logging, math
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("liveEta", False); META.setdefault("liveEta", ("glow", "vibeloop4", "normal", []))
BASE["features"].setdefault("mapChoice", False); META.setdefault("mapChoice", ("glow", "vibeloop4", "normal", []))      # the person chooses which map shows the way; only the app reads it
EVERY, FRESH, MOVED = 40_000, 4 * 60_000, 300      # ask again after 40 s or 300 m; after 4 minutes an answer is too old to show
BY = {"two": "two", "three": "auto", "four": "car", "bike": "two", "scooter": "two", "auto": "auto", "car": "car"}
log = logging.getLogger(__name__)

def _metres(a: dict, b: dict) -> float:
    k = math.cos(math.radians((a["lat"] + b["lat"]) / 2)); return math.hypot(a["lat"] - b["lat"], (a["lng"] - b["lng"]) * k) * 111_195

def keep(old: dict | None, new: dict) -> dict:
    """The last answer moves along with a new place, until a fresh one comes."""
    return {**new, "eta": old["eta"]} if old and old.get("eta") else new

def due(live: dict | None, to: str) -> bool:
    e = (live or {}).get("eta")
    return bool(live) and (not e or e["to"] != to or live["at"] - e["at"] >= EVERY or _metres(live, e) >= MOVED)

def minutes(live: dict | None, to: str, now: int) -> int | None:
    """Minutes that are left for this way, or None: then the caller says its own estimate."""
    e = (live or {}).get("eta")
    if not e or e["to"] != to or not 0 <= now - e["at"] <= FRESH: return None
    return max(1, e["min"] - (now - e["at"]) // 60_000)

def shown(live: dict | None) -> dict | None:
    """The place as people get it: without our notes."""
    return {k: v for k, v in live.items() if k != "eta"} if live else None

def on(db, u) -> bool:
    from .realtime import feature
    return u is not None and feature(db, u, "liveEta") is True

def work_out(model, rid: str, to: str, goal: tuple, by: str) -> None:
    """In the background, with its own connection, and none held while the road server works. The place may have moved or gone since: only the answer is added."""
    from . import trip_route as R
    from .db import SessionLocal
    try:
        if goal[0] is None or goal[1] is None or not R.router_url(): return
        with SessionLocal() as db: live = getattr(db.get(model, rid), "live", None)
        if not due(live, to): return
        w = R.ask(R.RouteIn(start={"lat": live["lat"], "lng": live["lng"]}, to={"lat": goal[0], "lng": goal[1]}, by=BY.get(by, "car")), 4)[0]
        with SessionLocal() as db:
            j = db.get(model, rid, with_for_update=True)
            if j is None or not j.live: return
            j.live = {**j.live, "eta": {"to": to, "min": w["min"], "m": round(w["km"] * 1000), "at": live["at"], "lat": live["lat"], "lng": live["lng"]}}; db.commit()
    except Exception as e: log.info("arrival time not worked out: %s", type(e).__name__)
