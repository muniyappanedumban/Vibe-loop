"""EM-22 Vibe Pulse · one operations overview, plus aggregate-only app telemetry. No per-person data is stored by Pulse.

  GET  /admin/pulse/overview?days=7          (analytics.read)
    people       active today / in the window, active by state (verified accounts: /admin/bi/overview) (groups under K_MIN folded)
    modules      Hush: people who sent messages · Glow: people who posted or viewed; module switches (telemetry)
    content      uploads by kind (photo / video / audio / file), new posts by kind, new Blinks
    messaging    delivery latency p50/p95 (message → first delivered receipt), delivered share
    calls        setup success rate, median time to answer
    support      tickets opened, first staff response p50, resolution p50 (Speak Up history)
    push         sent / failed / skipped, success rate
    money        subscription and service (price book) revenue per day (paid, live-mode orders)
    storage      media bytes stored, by kind
    database     connections in use, a timed probe query
    app          sessions, version adoption, crash-free sessions, playback start time / rebuffers (telemetry)
  POST /telemetry/session {appVersion, platform, module, previousSessionCrashed}   once per app launch
  POST /telemetry/event {kind: module_switch|playback, from?, to?, startupMs?, rebuffers?}
Telemetry is counted into daily KV totals (no user id, no device id); signed-in only, rate limited."""
import datetime as dt
import time
from typing import Literal
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func, text
from sqlalchemy.orm import Session
from .cache import cache
from .db import get_db
from . import models as M
from .security import current_user
from .perms import perm

router = APIRouter()
ANA = perm("analytics")
DAY = 86_400_000
K_MIN = 20


def _day(ms: int | None = None) -> str: from .activity import today; return today(ms)      # an India day (was UTC: F-DAY)

def _bump(db: Session, key: str, field: str, by: int = 1):
    try:
        with db.begin_nested():
            db.execute(text("""INSERT INTO kv (ns, key, value) VALUES ('pulse', :k, CAST(:v AS JSON))
                ON CONFLICT (ns, key) DO UPDATE SET value = CAST((COALESCE(kv.value::jsonb, '{}'::jsonb) || jsonb_build_object(CAST(:f AS TEXT),
                    COALESCE((kv.value->>CAST(:f AS TEXT))::bigint, 0) + CAST(:by AS BIGINT))) AS JSON)"""),
                       {"k": key[:80], "v": '{"%s": %d}' % (field.replace('"', ''), by), "f": field[:60], "by": by})
    except Exception:
        pass

def _pct(xs: list, p: float):
    xs = sorted(xs); return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None

def _sum_kv(db: Session, prefix: str, days: list[str]) -> dict:
    out: dict = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == "pulse", M.KV.key.in_([f"{prefix}:{d}" for d in days]))):
        for k, v in (r.value or {}).items(): out[k] = out.get(k, 0) + int(v)
    return out


class SessionIn(BaseModel):
    appVersion: str = Field(pattern=r"^\d{1,4}(\.\d{1,4}){0,3}$"); platform: Literal["android", "ios", "web"]
    module: Literal["glow", "hush"] = "glow"; previousSessionCrashed: bool = False

@router.post("/telemetry/session")
def session(b: SessionIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    enforce_write("promo_event", u.id, client_ip(req))
    d = _day(); _bump(db, f"sessions:{d}", "total"); _bump(db, f"sessions:{d}", f"{b.platform}:{b.appVersion}")
    _bump(db, f"sessions:{d}", f"module:{b.module}")
    if b.previousSessionCrashed: _bump(db, f"sessions:{d}", "crashedBefore")
    db.commit(); return {"ok": True}

class EventIn(BaseModel):
    kind: Literal["module_switch", "playback"]; to: Literal["glow", "hush"] | None = None
    startupMs: int | None = Field(default=None, ge=0, le=120_000); rebuffers: int | None = Field(default=None, ge=0, le=1000)

@router.post("/telemetry/event")
def event(b: EventIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    enforce_write("promo_event", u.id, client_ip(req))
    d = _day()
    if b.kind == "module_switch" and b.to: _bump(db, f"events:{d}", f"switch_to_{b.to}")
    if b.kind == "playback" and b.startupMs is not None:
        _bump(db, f"events:{d}", "plays"); _bump(db, f"events:{d}", "startupMsTotal", b.startupMs); _bump(db, f"events:{d}", "rebuffers", b.rebuffers or 0)
    db.commit(); return {"ok": True}


@router.get("/admin/pulse/overview")
def overview(days: int = Query(7, ge=1, le=90), a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    now = M.now_ms(); since = now - days * DAY; dl = [_day(now - i * DAY) for i in range(days)]
    from . import activity as AC
    t = AC.today()
    by_state = dict(db.execute(select(M.User.state, func.count(func.distinct(AC.ActiveDay.user_id))).join(M.User, M.User.id == AC.ActiveDay.user_id)
                               .where(AC.ActiveDay.day >= AC.day_add(t, -days + 1)).group_by(M.User.state)).all())
    from .small_groups import folded   # R114 port (7739831b9): one rule for every place that counts people by place
    people = {"activeToday": AC.distinct_between(db, t, t), "activeInWindow": AC.distinct_between(db, AC.day_add(t, -days + 1), t),
              "verified": "see /admin/bi/overview (verified accounts, EM-22-007)",
              "byState": folded(by_state)}
    hush_people = db.scalar(select(func.count(func.distinct(M.ChatMsg.sender))).where(M.ChatMsg.at >= since, M.ChatMsg.at <= M.now_ms())) or 0
    glow_people = db.scalar(select(func.count(func.distinct(M.Post.author_id))).where(M.Post.at >= since)) or 0
    ev = _sum_kv(db, "events", dl); ss = _sum_kv(db, "sessions", dl)
    modules = {"hushMessagers": hush_people, "glowPosters": glow_people, "switchesToHush": ev.get("switch_to_hush", 0), "switchesToGlow": ev.get("switch_to_glow", 0),
               "sessionsByModule": {k[7:]: v for k, v in ss.items() if k.startswith("module:")}}
    content = {"uploadsByKind": dict(db.execute(select(M.MediaFile.kind, func.count()).where(M.MediaFile.at >= since).group_by(M.MediaFile.kind)).all()),
               "postsByKind": dict(db.execute(select(M.Post.kind, func.count()).where(M.Post.at >= since).group_by(M.Post.kind)).all()),
               "blinks": db.scalar(select(func.count()).select_from(M.Spark).where(M.Spark.at >= since)) or 0}
    lat = [d_ - at for at, d_ in db.execute(select(M.ChatMsg.at, func.min(M.MessageReceipt.delivered_at)).join(M.MessageReceipt, M.MessageReceipt.message_id == M.ChatMsg.id)
                                         .where(M.ChatMsg.at >= since, M.MessageReceipt.delivered_at.isnot(None)).group_by(M.ChatMsg.id, M.ChatMsg.at).order_by(M.ChatMsg.at.desc()).limit(20000)).all() if d_ and d_ >= at]
    span = (M.ChatMsg.at >= since, M.ChatMsg.at <= now); sent = db.scalar(select(func.count()).select_from(M.ChatMsg).where(*span)) or 0
    there = db.scalar(select(func.count(func.distinct(M.ChatMsg.id))).join(M.MessageReceipt, M.MessageReceipt.message_id == M.ChatMsg.id).where(*span, M.MessageReceipt.delivered_at.isnot(None))) or 0
    messaging = {"sent": sent, "deliveredShare": round(there / sent, 4) if sent else None, "deliveryMsP50": _pct(lat, .5), "deliveryMsP95": _pct(lat, .95)}
    calls_rows = db.execute(select(M.Call.status, M.Call.started_at, M.Call.answered_at).where(M.Call.started_at >= since)).all()
    ans = [x.answered_at - x.started_at for x in calls_rows if x.answered_at]
    calls = {"started": len(calls_rows), "answeredShare": round(len(ans) / len(calls_rows), 4) if calls_rows else None, "answerMsP50": _pct(ans, .5)}
    tickets = db.scalars(select(M.Ticket).where(M.Ticket.at >= since).order_by(M.Ticket.at.desc()).limit(20000)).all()
    fr = [next((h["at"] for h in (t_.history or [])[1:] if h.get("by")), None) for t_ in tickets]
    res = [next((h["at"] for h in (t_.history or []) if h.get("status") in ("actioned", "closed")), None) for t_ in tickets]
    support = {"opened": db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.at >= since)) or 0, "firstResponseMsP50": _pct([f - t_.at for f, t_ in zip(fr, tickets) if f], .5),
               "resolutionMsP50": _pct([r - t_.at for r, t_ in zip(res, tickets) if r], .5)}
    ps = dict(db.execute(select(M.PushSend.status, func.count()).where(M.PushSend.at >= since).group_by(M.PushSend.status)).all())
    ps["sent"] = ps.get("sent", 0) + ps.get("delivered", 0)      # push.WENT_OUT
    push = {**ps, "successRate": round(ps.get("sent", 0) / (ps.get("sent", 0) + ps.get("failed", 0)), 4) if ps.get("sent", 0) + ps.get("failed", 0) else None}
    subs = db.execute(select(M.Order.paid_at, M.Order.amount).where(M.Order.kind == "subscription", M.Order.status == "paid", M.Order.test_mode.is_(False), M.Order.paid_at >= since)).all()
    rev: dict = {}
    for p_at, amt in subs: rev[_day(p_at)] = rev.get(_day(p_at), 0) + amt
    svc = db.execute(select(M.Order.paid_at, M.Order.amount).where(M.Order.kind == "service", M.Order.status == "paid", M.Order.test_mode.is_(False), M.Order.provider != "credits", M.Order.paid_at >= since)).all()
    srev: dict = {}  # EM-22-027: professional/V2 services paid through the price book (kind "service"); credit-paid orders (#173) excluded — the pack purchase was the revenue
    for p_at, amt in svc: srev[_day(p_at)] = srev.get(_day(p_at), 0) + amt
    storage = {"bytes": int(db.scalar(select(func.coalesce(func.sum(M.MediaFile.size), 0))) or 0),
               "byKind": {k: int(v) for k, v in db.execute(select(M.MediaFile.kind, func.coalesce(func.sum(M.MediaFile.size), 0)).group_by(M.MediaFile.kind)).all()}}
    t0 = time.perf_counter(); db.execute(text("SELECT 1")); probe = round((time.perf_counter() - t0) * 1000, 2)
    try: conns = db.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()"))
    except Exception: conns = None
    plays = ev.get("plays", 0)
    app = {"sessions": ss.get("total", 0), "crashFreeShare": round(1 - ss.get("crashedBefore", 0) / ss["total"], 4) if ss.get("total") else None,
           "versions": sorted([{"platform": k.split(":")[0], "version": k.split(":")[1], "sessions": v} for k, v in ss.items() if k.count(":") == 1 and not k.startswith("module:")],
                              key=lambda x: -x["sessions"]),
           "playbackStartMsAvg": round(ev.get("startupMsTotal", 0) / plays) if plays else None, "rebuffersPerPlay": round(ev.get("rebuffers", 0) / plays, 3) if plays else None}
    return {"days": days, "people": people, "modules": modules, "content": content, "messaging": messaging, "calls": calls, "support": support, "push": push,
            "money": {"subscriptionRevenueByDay": dict(sorted(rev.items())), "serviceRevenueByDay": dict(sorted(srev.items())), "serviceOrders": len(svc)}, "storage": storage, "database": {"probeMs": probe, "connections": conns}, "app": app,
            "notes": {"privacy": f"Counts only; groups under {K_MIN} people are folded.", "notMeasuredHere": "How busy the server is and what the AI costs are not measured here."}}



# ---------- EM-22-017 API usage (this process since start; per route template) ----------
import threading as _th
_API: dict = {}; _API_LOCK = _th.Lock(); _API_SINCE = M.now_ms()


def record_api(method: str, route: str, status: int, ms: float):
    k = f"{method} {route}"
    with _API_LOCK:
        a = _API.get(k)
        if a is None:
            if len(_API) >= 2000: return  # bounded
            a = _API[k] = {"n": 0, "err4": 0, "err5": 0, "msTotal": 0.0, "msMax": 0.0}
        a["n"] += 1; a["msTotal"] += ms; a["msMax"] = max(a["msMax"], ms)
        if 400 <= status < 500: a["err4"] += 1
        elif status >= 500: a["err5"] += 1


@router.get("/admin/pulse/api-usage")
def api_usage(limit: int = Query(50, ge=1, le=500), a: M.User = Depends(ANA)):
    with _API_LOCK: rows = [{"route": k, "calls": v["n"], "clientErrors": v["err4"], "serverErrors": v["err5"],
                              "avgMs": round(v["msTotal"] / v["n"], 1), "maxMs": round(v["msMax"], 1)} for k, v in _API.items()]
    rows.sort(key=lambda r: -r["calls"])
    return {"since": _API_SINCE, "scope": "this API process since it started (each process counts its own)", "routes": rows[:limit],
            "totals": {"calls": sum(r["calls"] for r in rows), "serverErrors": sum(r["serverErrors"] for r in rows)}}


# ---------- EM-22-029 user retention cohorts (D1 / D7 / D30) ----------
@router.get("/admin/pulse/retention")
def retention(weeks: int = Query(8, ge=1, le=26), a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    """Signup cohorts by week; share of each cohort active on day 1, 7 and 30 after signing up (IST days, from active_days).
    Cohorts under K_MIN people are reported as too small (privacy)."""
    return cache.get_or_set(f"pulse_retention:{weeks}", 600, lambda: _retention(db, weeks))


# The sign-up day is the Indian calendar day, as activity.today(). (user_id, day) is the key of active_days: at most one row for each join.
_BACK = text("""WITH n AS (SELECT id, DATE '1970-01-01' + CAST(floor((created_at + 19800000) / 86400000.0) AS integer) AS d FROM users WHERE created_at >= :since AND role = 'user')
  SELECT to_char(n.d, 'YYYY-MM-DD'), count(*), count(a.day), count(b.day), count(c.day) FROM n
  LEFT JOIN active_days a ON a.user_id = n.id AND a.day = to_char(n.d + 1, 'YYYY-MM-DD')
  LEFT JOIN active_days b ON b.user_id = n.id AND b.day = to_char(n.d + 7, 'YYYY-MM-DD')
  LEFT JOIN active_days c ON c.user_id = n.id AND c.day = to_char(n.d + 30, 'YYYY-MM-DD') GROUP BY n.d""")

def _retention(db: Session, weeks: int) -> dict:
    """Counted in the database: no account is loaded here, however many joined."""
    from . import activity as AC
    t = AC.today(); groups: dict = {}
    for d0, people, *came in db.execute(_BACK, {"since": M.now_ms() - weeks * 7 * DAY}):
        wk = dt.date.fromisoformat(d0).isocalendar(); g = groups.setdefault(f"{wk[0]}-W{wk[1]:02d}", {"size": 0, "d1": [0, 0], "d7": [0, 0], "d30": [0, 0]}); g["size"] += people
        for (n, k), x in zip(((1, "d1"), (7, "d7"), (30, "d30")), came):
            if AC.day_add(d0, n) <= t: g[k][1] += people; g[k][0] += x
    out = []
    for key in sorted(groups):
        g = groups[key]
        if g["size"] < K_MIN: out.append({"week": key, "size": "fewer than %d" % K_MIN}); continue
        out.append({"week": key, "size": g["size"], **{k: (round(g[k][0] / g[k][1], 3) if g[k][1] else None) for k in ("d1", "d7", "d30")}})
    return {"cohorts": out, "note": "share of people from each signup week who used the app on that day after signing up; None = not reached yet"}


# ---------- #54 adoption: how many people used each switch-gated feature ----------
_SEEN: set = set(); _SEEN_LOCK = _th.Lock(); _SEEN_DAY = [""]


def note_use(db: Session, uid: str, flag: str):
    """Called when realtime.feature() lets a signed-in person through a switch. One insert per person, feature and day per process;
    the table's key keeps it to one row however many processes see it. Never in the way of the request."""
    d = _day(); k = (flag, uid)
    with _SEEN_LOCK:
        if _SEEN_DAY[0] != d: _SEEN.clear(); _SEEN_DAY[0] = d
        if k in _SEEN or len(_SEEN) > 200_000: return
        _SEEN.add(k)
    try:
        with db.begin_nested():
            db.execute(text("INSERT INTO feature_use (day, flag, user_id) VALUES (:d, :f, :u) ON CONFLICT DO NOTHING"), {"d": d, "f": flag[:60], "u": uid})
    except Exception:
        with _SEEN_LOCK: _SEEN.discard(k)


def adoption_sweep(db: Session) -> int:
    """Drop days older than 35 (the dashboard reads 30)."""
    cut = _day(M.now_ms() - 35 * DAY)
    n = db.execute(text("DELETE FROM feature_use WHERE day < :c"), {"c": cut}).rowcount or 0; db.commit(); return n


@router.get("/admin/pulse/adoption")
def adoption(a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    """People who used each switch-gated feature in the last 7 and 30 India days, with the switch's current state.
    Fewer than K_MIN people shows as null with "under", so a small feature can't point at a person."""
    now = M.now_ms(); d7, d30 = _day(now - 6 * DAY), _day(now - 29 * DAY)
    rows = db.execute(text("""SELECT flag, COUNT(DISTINCT user_id) FILTER (WHERE day >= :d7), COUNT(DISTINCT user_id)
                              FROM feature_use WHERE day >= :d30 GROUP BY flag"""), {"d7": d7, "d30": d30}).all()
    from .config_resolver import BASE
    feats = BASE.get("features", {})
    try:
        from .config_resolver import resolve
        live = resolve(db, None).get("features", {})
    except Exception:
        live = feats
    used = {f: (int(a7), int(a30)) for f, a7, a30 in rows}
    def k(n): return n if n >= K_MIN else None
    out = [{"flag": f, "on": bool(live.get(f)), "people7d": k(used.get(f, (0, 0))[0]), "people30d": k(used.get(f, (0, 0))[1]),
            "under": K_MIN if (0 < used.get(f, (0, 0))[1] < K_MIN) else None} for f in sorted(set(feats) | set(used))]
    out.sort(key=lambda r: (-(r["people30d"] or 0), r["flag"]))
    return {"from7": d7, "from30": d30, "minShown": K_MIN, "features": out,
            "note": "Counted when the server checks a switch for a signed-in person; features the app gates only on the phone are not seen here."}


def adoption_loop(stop, every_sec: float = 6 * 3600):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: adoption_sweep(db)
        except Exception: __import__("logging").getLogger("pulse").exception("adoption sweep failed")
