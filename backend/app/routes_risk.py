"""Fraud & financial risk (Mission Control MC7). Reads orders, refunds, the ledger, sessions and reactions; writes flags.

Detectors (thresholds in KV risk/settings, all admin-editable):
  payment_velocity   one payer: too many paid orders in an hour, or too much spend in 24 h
  repeat_refunds     one payer: many refunds in 30 days
  creator_refunds    one creator: high share of their sales refunded (min sample) → payout risk
  circular_money     two accounts tipping / gifting each other within 7 days
  shared_device      payer and creator signed in from the same device id → self-dealing
  earnings_spike     creator's last-24h earnings far above their 30-day daily average, or a new account earning big
  fake_engagement    a post whose recent reactions mostly come from accounts created in the last 24 h
  ad_clicks          (adClickCheck, OFF) a campaign clicked mostly by new accounts, or one account clicking very many campaigns in a day
  coupon_abuse       (couponCheck, OFF) one coupon code paid with by several accounts signed in on one device
  failed_payments    (failedCheck, OFF) one person started very many payments in a day that did not go through (someone trying cards)
Flags are deduplicated per detector + subject + day. High-severity creator flags can put payouts on hold automatically
(ledger payout hold, reason "risk:<flag id>"). Staff review: dismiss, confirm, hold, release, suspend — all audited.
The scan runs in the background every scanEveryMin (advisory lock) and on demand."""
import datetime as dt, logging, threading
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, BigInteger, JSON, select, func, text, and_
from sqlalchemy.orm import Mapped, mapped_column, Session
from sqlalchemy.exc import IntegrityError
from .db import Base, get_db, SessionLocal
from . import models as M
from .security import audit
from .perms import STAFF_ROLES, perm, user_perms

router = APIRouter()
RISK = perm("finance")
log = logging.getLogger("vibeloop.risk")
H, DAY = 3_600_000, 86_400_000
LOCK = 0x5B5C0030
DEFAULTS = {"enabled": True, "scanEveryMin": 15, "autoHoldOnHigh": True,
            "velocityOrdersPerHour": 10, "velocitySpend24h": 2_000_000, "repeatRefunds30d": 3, "creatorRefundRatio": 0.3, "creatorRefundMinSales": 5,
            "spikeMultiplier": 10, "spikeMin24h": 500_000, "newAccountDays": 7, "newAccountEarnings": 200_000,
            "fakeEngagementWindowH": 6, "fakeEngagementMinReactions": 20, "fakeEngagementNewShare": 0.6,
            "adClickCheck": False, "adClicksMin": 30, "adClicksNewShare": 0.6, "adClicksPerPerson": 40,
            "couponCheck": False, "couponAccounts": 3, "failedCheck": False, "failedOrders24h": 10,
            "bookingCheck": False, "bookingMissed30d": 3, "bookingOff30d": 10, "bookingSameTime": 3, "driverCheck": False, "driverFarM": 1000, "driverFar30d": 3, "driverOff30d": 10,
            "inviteCheck": False, "inviteOnePhone": 3, "signupCheck": False, "signupOnePhone24h": 4, "staffCheck": False, "staffRefused24h": 10, "staffNightChanges": 30}


class RiskFlag(Base):
    __tablename__ = "risk_flags"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("rf"))
    kind: Mapped[str] = mapped_column(String(20), index=True)
    severity: Mapped[str] = mapped_column(String(6))  # low|medium|high
    subject_type: Mapped[str] = mapped_column(String(10))  # user|creator|post|order|campaign
    subject_id: Mapped[str] = mapped_column(String(40), index=True)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)  # open|confirmed|dismissed
    action: Mapped[str] = mapped_column(String(20), default="")
    dedupe: Mapped[str] = mapped_column(String(120), unique=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True); note: Mapped[str] = mapped_column(String(300), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("risk", "settings")); return {**DEFAULTS, **((r.value if r else None) or {})}

def today() -> str: from .activity import today as india_day; return india_day()      # an India day (was UTC: F-DAY)

def flag(db: Session, kind: str, severity: str, stype: str, sid: str, evidence: dict, cfg: dict, key: str | None = None) -> RiskFlag | None:
    dedupe = f"{kind}:{sid}:{key or today()}"
    if db.scalar(select(RiskFlag.id).where(RiskFlag.dedupe == dedupe)): return None
    f = RiskFlag(kind=kind, severity=severity, subject_type=stype, subject_id=sid, evidence=evidence, dedupe=dedupe)
    try:
        with db.begin_nested(): db.add(f); db.flush()
    except IntegrityError:  # another worker flagged it at the same moment
        return None
    if severity == "high" and stype == "creator" and cfg["autoHoldOnHigh"]:
        from . import ledger as L
        if not L.held(db, sid): f.action = "hold_due"   # put on by _holds, one creator at a time, so nobody waits for the whole scan
    return f


def _holds(db: Session) -> int:
    """Puts on the holds the scan found due, each in its own transaction. They are stored on the flag first, so a crash in between loses none:
    the next scan goes on with them. A flag staff have dismissed meanwhile is left alone;
    confirming one puts its hold on at once. Between the scan's commit and this, a payout request can still get through, and nothing later stops
    it: deciding and sending don't look at holds (staff see the hold there; refusing is owner question 42)."""
    from . import ledger as L
    n = 0
    for fid in db.scalars(select(RiskFlag.id).where(RiskFlag.action == "hold_due").order_by(RiskFlag.at)).all():
        try:
            f = _flag(db, fid)
            if f and f.action == "hold_due": n += _put_on(db, f)
            db.commit()
        except Exception: log.exception("risk hold for flag %s failed", fid); db.rollback()   # the next scan tries it again; the others go on now
    return n

def _put_on(db: Session, f: RiskFlag) -> int:
    from . import ledger as L
    L.creator_lock(db, f.subject_id)
    if L.held(db, f.subject_id): f.action = ""; return 0   # somebody else's hold is on: none of ours is needed
    L.set_hold(db, f.subject_id, True, f"risk:{f.id} {f.kind}", "risk-engine"); f.action = "auto_hold"; return 1

def _flag(db: Session, fid: str) -> RiskFlag | None:
    from .locks import took
    took(db, "flag", fid); return db.get(RiskFlag, fid, with_for_update=True, populate_existing=True)

# ---------------- detectors ----------------
def live_orders():
    return and_(M.Order.status.in_(("paid", "refunded")), ~M.Order.note.startswith("demo"), M.Order.provider.not_in(("credits", "parts")))      # service credits: that money came with the pack and was counted then

def d_velocity(db, cfg, now):
    out = []
    for uid, n in db.execute(select(M.Order.user_id, func.count()).where(live_orders(), M.Order.paid_at >= now - H).group_by(M.Order.user_id)
                            .having(func.count() >= cfg["velocityOrdersPerHour"])).all():
        out.append(flag(db, "payment_velocity", "medium", "user", uid, {"ordersLastHour": n}, cfg))
    for uid, s in db.execute(select(M.Order.user_id, func.sum(M.Order.amount)).where(live_orders(), M.Order.paid_at >= now - DAY).group_by(M.Order.user_id)
                            .having(func.sum(M.Order.amount) >= cfg["velocitySpend24h"])).all():
        out.append(flag(db, "payment_velocity", "high", "user", uid, {"spend24h": int(s)}, cfg, key=f"spend:{today()}"))
    return out

def d_refunds(db, cfg, now):
    from . import models_recon as R
    out = []
    rows = db.execute(select(M.Order.user_id, func.count()).join(R.Refund, R.Refund.order_id == M.Order.id)
                      .where(R.Refund.status.in_(("processed", "processing", "requested")), R.Refund.at >= now - 30 * DAY, M.Order.status != "voided").group_by(M.Order.user_id)).all()
    for uid, n in rows:
        if n >= cfg["repeatRefunds30d"]: out.append(flag(db, "repeat_refunds", "medium", "user", uid, {"refunds30d": n}, cfg))
    sales = dict(db.execute(select(M.Order.creator_id, func.count()).where(live_orders(), M.Order.creator_id.is_not(None), M.Order.paid_at >= now - 30 * DAY).group_by(M.Order.creator_id)).all())
    refunded = dict(db.execute(select(M.Order.creator_id, func.count(func.distinct(M.Order.id))).join(R.Refund, R.Refund.order_id == M.Order.id)
                               .where(M.Order.creator_id.is_not(None), R.Refund.status == "processed", R.Refund.at >= now - 30 * DAY).group_by(M.Order.creator_id)).all())
    for cid, n in sales.items():
        ratio = refunded.get(cid, 0) / n if n else 0
        if n >= cfg["creatorRefundMinSales"] and ratio >= cfg["creatorRefundRatio"]:
            out.append(flag(db, "creator_refunds", "high", "creator", cid, {"sales30d": n, "refunded30d": refunded.get(cid, 0), "ratio": round(ratio, 3)}, cfg))
    return out

def d_circular(db, cfg, now):
    out = []
    pairs = set(db.execute(select(M.Order.user_id, M.Order.creator_id).where(live_orders(), M.Order.kind.in_(("tip", "gift")), M.Order.creator_id.is_not(None),
                                                                              M.Order.paid_at >= now - 7 * DAY)).all())
    for a, b in pairs:
        if (b, a) in pairs and a < b:
            for cid in (a, b): out.append(flag(db, "circular_money", "high", "creator", cid, {"between": [a, b]}, cfg, key=f"{min(a, b)}-{max(a, b)}:{today()}"))
    return out

def d_shared_device(db, cfg, now):
    from sqlalchemy.orm import aliased
    P, C = aliased(M.AuthSession), aliased(M.AuthSession)      # who pays, who is paid: in one question, not two for every order
    rows = db.execute(select(M.Order.id, M.Order.user_id, M.Order.creator_id, func.count(func.distinct(P.device_id))).join(P, and_(P.user_id == M.Order.user_id, P.device_id != ""))
                      .join(C, and_(C.user_id == M.Order.creator_id, C.device_id == P.device_id))
                      .where(live_orders(), M.Order.paid_at >= now - DAY, M.Order.user_id != M.Order.creator_id).group_by(M.Order.id, M.Order.user_id, M.Order.creator_id)).all()
    return [flag(db, "shared_device", "high", "creator", creator, {"payer": payer, "orderId": oid, "devices": n}, cfg, key=f"{payer}:{today()}") for oid, payer, creator, n in rows]

def d_spike(db, cfg, now):
    from . import ledger as L
    out = []
    recent = dict(db.execute(select(L.LedgerEntry.creator_id, func.sum(L.LedgerEntry.net)).where(L.LedgerEntry.account == "creator", L.LedgerEntry.at >= now - DAY,
                             L.LedgerEntry.kind.not_in(("payout", "adjustment", "refund"))).group_by(L.LedgerEntry.creator_id)).all())
    for cid, amt in recent.items():
        amt = int(amt or 0)
        if amt <= 0: continue
        base = db.scalar(select(func.coalesce(func.sum(L.LedgerEntry.net), 0)).where(L.LedgerEntry.account == "creator", L.LedgerEntry.creator_id == cid,
                         L.LedgerEntry.at >= now - 31 * DAY, L.LedgerEntry.at < now - DAY, L.LedgerEntry.kind.not_in(("payout", "adjustment", "refund")))) or 0
        avg = int(base) / 30
        u = db.get(M.User, cid); age_days = (now - (u.created_at or now)) / DAY if u else 999
        if amt >= cfg["spikeMin24h"] and amt > cfg["spikeMultiplier"] * max(avg, 1):
            out.append(flag(db, "earnings_spike", "medium", "creator", cid, {"earned24h": amt, "avgDaily30d": round(avg)}, cfg))
        if age_days < cfg["newAccountDays"] and amt >= cfg["newAccountEarnings"]:
            out.append(flag(db, "earnings_spike", "high", "creator", cid, {"earned24h": amt, "accountAgeDays": round(age_days, 1)}, cfg, key=f"new:{today()}"))
    return out

def d_fake_engagement(db, cfg, now):
    out = []
    since = now - cfg["fakeEngagementWindowH"] * H
    for pid, n in db.execute(select(M.PostReaction.post_id, func.count()).where(M.PostReaction.at >= since).group_by(M.PostReaction.post_id)
                            .having(func.count() >= cfg["fakeEngagementMinReactions"])).all():
        new = db.scalar(select(func.count()).select_from(M.PostReaction).join(M.User, M.User.id == M.PostReaction.user_id)
                        .where(M.PostReaction.post_id == pid, M.PostReaction.at >= since, M.User.created_at >= now - DAY)) or 0
        if new / n >= cfg["fakeEngagementNewShare"]:
            p = db.get(M.Post, pid)
            out.append(flag(db, "fake_engagement", "medium", "post", pid, {"reactions": n, "fromNewAccounts": new, "authorId": p.author_id if p else None}, cfg))
    return out

def d_ad_clicks(db, cfg, now):
    """Paid clicks of yesterday, once a day: the index (campaign, day) also holds the day's impressions, too many to read every few minutes.
    Counted clicks only: the server has already refused repeats and clicks without a view."""
    if not cfg["adClickCheck"]: return []
    from .models_ads import AdEvent as E, Campaign as C
    from .routes_advertisers import day
    d = day(now - DAY); done = db.get(M.KV, ("risk", "adClicksDay"))
    if done and done.value.get("day") == d: return []
    ran = select(C.id).where(C.status.in_(("active", "paused", "completed")), C.start_at <= now, C.end_at >= now - 2 * DAY)
    w = (E.campaign_id.in_(ran), E.day == d, E.kind == "click")
    out = []; new = func.count().filter(M.User.created_at >= now - (cfg["newAccountDays"] + 1) * DAY)
    for cid, n, fresh in db.execute(select(E.campaign_id, func.count(), new).join(M.User, M.User.id == E.user_id).where(*w).group_by(E.campaign_id)
                                    .having(func.count() >= cfg["adClicksMin"])).all():
        if fresh / n >= cfg["adClicksNewShare"]:
            out.append(flag(db, "ad_clicks", "medium", "campaign", cid, {"clicks": n, "fromNewAccounts": fresh}, cfg, key=d))
    for uid, n in db.execute(select(E.user_id, func.count(func.distinct(E.campaign_id))).where(*w).group_by(E.user_id)
                             .having(func.count(func.distinct(E.campaign_id)) >= cfg["adClicksPerPerson"])).all():
        out.append(flag(db, "ad_clicks", "medium", "user", uid, {"campaigns": n}, cfg, key=d))
    db.merge(M.KV(ns="risk", key="adClicksDay", value={"day": d}))
    return out

def d_failed(db, cfg, now):
    if not cfg["failedCheck"]: return []
    O = M.Order; rows = db.execute(select(O.user_id, func.count()).where(O.status.in_(("failed", "expired")), O.at >= now - DAY, ~O.note.startswith("demo")).group_by(O.user_id).having(func.count() >= cfg["failedOrders24h"])).all()
    return [flag(db, "failed_payments", "medium", "user", uid, {"notCompleted24h": n}, cfg) for uid, n in rows]

def d_coupons(db, cfg, now):
    """A code counts once per person, so the way round it is more accounts. Families share phones: couponAccounts decides how many are too many.
    One flag per person and code, for whoever paid in the last day; another when the accounts have doubled."""
    if not cfg["couponCheck"]: return []
    from sqlalchemy.orm import aliased
    from .coupons import SOLD, note
    O, S = aliased(M.Order), aliased(M.AuthSession); used = M.Order.note.startswith(note("")) & M.Order.kind.in_(SOLD)
    rows = db.execute(select(M.Order.user_id, M.Order.note, func.count(func.distinct(O.user_id)))
                      .join(M.AuthSession, and_(M.AuthSession.user_id == M.Order.user_id, M.AuthSession.device_id != ""))
                      .join(S, S.device_id == M.AuthSession.device_id).join(O, and_(O.user_id == S.user_id, O.note == M.Order.note, O.kind.in_(SOLD), O.status.in_(("paid", "refunded"))))
                      .where(live_orders(), used, M.Order.paid_at >= now - DAY)
                      .group_by(M.Order.user_id, M.Order.note, M.AuthSession.device_id).having(func.count(func.distinct(O.user_id)) >= cfg["couponAccounts"])).all()
    most: dict = {}
    for uid, n, c in rows: most[uid, n] = max(c, most.get((uid, n), 0))      # several shared devices: the one with the most accounts
    return [flag(db, "coupon_abuse", "medium", "user", uid, {"coupon": n.removeprefix(note("")), "accountsOnDevice": c}, cfg, key=f"{n}:{c.bit_length()}") for (uid, n), c in most.items()]

DETECTORS = [d_velocity, d_refunds, d_circular, d_shared_device, d_spike, d_fake_engagement, d_ad_clicks, d_coupons, d_failed]

def scan(db: Session, force: bool = False) -> dict | None:
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": LOCK}): return None
    cfg = settings(db)
    if not cfg["enabled"] and not force: return {"skipped": "disabled"}
    now = M.now_ms(); made = []
    for d in DETECTORS:
        try:
            with db.begin_nested(): found = [f for f in d(db, cfg, now) if f]     # a failed query undoes only its own detector's part
            made += found
        except Exception: log.exception("risk detector %s failed", d.__name__)  # one broken detector never stops the others
    db.commit(); holds = _holds(db)
    return {"newFlags": len(made), "byKind": {k: sum(1 for f in made if f.kind == k) for k in {f.kind for f in made}},
            "autoHolds": holds}

def risk_loop(stop: threading.Event):
    while True:
        db = SessionLocal()
        try: every = int(settings(db)["scanEveryMin"]) * 60
        except Exception: every = 900  # noqa: BLE001
        finally: db.close()
        if stop.wait(max(60, every)): return
        db = SessionLocal()
        try: scan(db)
        except Exception: log.exception("risk scan failed"); db.rollback()
        finally: db.close()


# ---------------- API ----------------
def fj(f: RiskFlag, users: dict) -> dict:
    u = users.get(f.subject_id)
    return {"id": f.id, "kind": f.kind, "severity": f.severity, "subjectType": f.subject_type, "subjectId": f.subject_id,
            "subjectHandle": u.handle if u else None, "evidence": f.evidence, "status": f.status, "action": f.action, "reviewedBy": f.reviewed_by, "note": f.note, "at": f.at}

@router.get("/admin/risk/flags")
def list_flags(status: Literal["open", "confirmed", "dismissed"] | None = "open", kind: str | None = None, severity: str | None = None,
               subjectId: str | None = None, limit: int = Query(100, ge=1, le=500), sort: Literal["new", "likely"] = "new", a: M.User = Depends(RISK), db: Session = Depends(get_db)):
    """sort=likely: the newest 500, the likeliest real ones first (features.ai_fraud; while it is OFF the newest come first as before)."""
    from . import ai, ai_fraud as AF
    guess = ai.on(db, a, AF.NAME, "glow")
    q = select(RiskFlag).order_by(RiskFlag.at.desc()).limit(500 if guess and sort == "likely" else limit)
    for col, v in ((RiskFlag.status, status), (RiskFlag.kind, kind), (RiskFlag.severity, severity), (RiskFlag.subject_id, subjectId)):
        if v: q = q.where(col == v)
    rows = db.scalars(q).all()
    likely = {f.id: ai.answer(db, AF.NAME, "glow", AF.row(f), a) for f in rows} if guess else {}
    if likely and sort == "likely": rows = sorted(rows, key=lambda f: -likely[f.id]["score"])[:limit]   # equal ones stay newest first
    users = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_([r.subject_id for r in rows] or [""])))}
    return [{**fj(f, users), **({"likely": likely[f.id]} if f.id in likely else {})} for f in rows]

@router.get("/admin/risk/summary")
def summary(a: M.User = Depends(RISK), db: Session = Depends(get_db)):
    from . import ledger as L
    open_ = dict(db.execute(select(RiskFlag.severity, func.count()).where(RiskFlag.status == "open").group_by(RiskFlag.severity)).all())
    kinds = dict(db.execute(select(RiskFlag.kind, func.count()).where(RiskFlag.status == "open").group_by(RiskFlag.kind)).all())
    return {"open": {s: open_.get(s, 0) for s in ("high", "medium", "low")}, "openByKind": kinds,
            "payoutHolds": db.scalar(select(func.count()).select_from(L.PayoutHold)) or 0,
            "riskHolds": db.scalar(select(func.count()).select_from(L.PayoutHold).where(L.PayoutHold.reason.startswith("risk:"))) or 0}

@router.post("/admin/risk/scan")
def scan_now(a: M.User = Depends(RISK), db: Session = Depends(get_db)):
    r = scan(db, force=True)
    if r is None: raise HTTPException(409, "A scan is already running")
    audit(db, a.handle, "risk.scan", str(r)); db.commit(); return r

class ResolveIn(BaseModel):
    action: Literal["dismiss", "confirm", "hold", "release", "suspend"]
    note: str = Field(min_length=3, max_length=300)

def _end_hold(db: Session, uid: str, by: str):
    """A risk hold ends; a payment dispute that is still open keeps the payouts held under its own name."""
    from . import ledger as L
    L.end_hold(db, uid, by)

@router.post("/admin/risk/flags/{fid}/resolve")
def resolve(fid: str, b: ResolveIn, a: M.User = Depends(RISK), db: Session = Depends(get_db)):
    from . import ledger as L
    f = _flag(db, fid)
    if not f: raise HTTPException(404, "Flag not found")
    uid = f.subject_id if f.subject_type in ("user", "creator") else (f.evidence or {}).get("authorId")
    if b.action in ("hold", "release", "suspend") and not uid: raise HTTPException(400, "This flag has no account to act on")
    if uid == a.id and (a.role != "owner" or b.action == "suspend"): raise HTTPException(403, "Someone else must decide a flag about you")
    if b.action == "hold": L.set_hold(db, uid, True, f"risk:{f.id} {b.note}", a.handle); f.status = "confirmed"
    elif b.action == "release": _end_hold(db, uid, a.handle); f.status = "dismissed"
    elif b.action == "suspend":
        u = db.get(M.User, uid)
        if not u: raise HTTPException(404, "Account not found")
        # As on the Users page (PATCH /admin/users/{uid}); that it's really them, RISK has asked already (money_step_up)
        if "users.write" not in user_perms(db, a): raise HTTPException(403, "Requires permission: users.write")
        if u.role == "owner" or (u.role in STAFF_ROLES and a.role != "owner"): raise HTTPException(403, "Only the owner can change staff accounts")
        from .private_account import fresh_settings; fresh_settings(db, u)
        u.settings = {**(u.settings or {}), "suspendedAt": M.now_ms()}   # R114 (41b78a9dc): the appeal window counts from it
        u.suspended = True; u.token_version = (u.token_version or 0) + 1; from .session_end import drop_tokens; drop_tokens(db, uid); from .routes_orbit import end_for; end_for(db, uid); L.set_hold(db, uid, True, f"risk:{f.id} suspended", a.handle); f.status = "confirmed"
    elif b.action == "confirm":
        f.status = "confirmed"
        if f.action == "hold_due": _put_on(db, f)   # found, but the scan hadn't put it on yet
    else:
        f.status = "dismissed"
        if f.action == "auto_hold" and uid and (h := db.get(L.PayoutHold, uid, populate_existing=True)) and h.reason.startswith(f"risk:{f.id}"): _end_hold(db, uid, a.handle)
    f.action, f.reviewed_by, f.note = b.action, a.handle, b.note
    audit(db, a.handle, f"risk.{b.action}", f"{fid} {f.kind} {f.subject_id} {b.note}"); db.commit()
    return fj(f, {u.id: u for u in [db.get(M.User, f.subject_id)] if u})

@router.get("/admin/risk/settings")
def get_settings(a: M.User = Depends(RISK), db: Session = Depends(get_db)): return settings(db)

def _looser(was: dict, now: dict) -> dict:
    """What would be found or held less often than today."""
    def less(k, v): return was[k] and not v if isinstance(v, bool) else v < was[k] if k in ("newAccountDays", "fakeEngagementWindowH") else v > was[k]
    return {k: v for k, v in now.items() if k in DEFAULTS and less(k, v)}

@router.put("/admin/risk/settings")
def put_settings(b: dict, a: M.User = Depends(RISK), db: Session = Depends(get_db)):
    s = settings(db)
    for k, v in b.items():
        if k not in DEFAULTS: raise HTTPException(400, f"Unknown setting: {k}")
        if isinstance(DEFAULTS[k], bool):
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
        elif isinstance(DEFAULTS[k], float):
            if not isinstance(v, (int, float)) or not 0 < v <= 1: raise HTTPException(400, f"{k} must be between 0 and 1")
        elif not isinstance(v, int) or v < 1: raise HTTPException(400, f"{k} must be a positive whole number")
        s[k] = v
    if s["couponAccounts"] < 2: raise HTTPException(400, "couponAccounts must be at least 2: one person may use a code once")
    if s["scanEveryMin"] < 5: raise HTTPException(400, "scanEveryMin must be at least 5")
    was = settings(db)
    if (new := _looser(was, s)):
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "policy", "risk.settings", {k: v for k, v in s.items() if k in DEFAULTS and v != was.get(k)}, 0, f"Weaker fraud checks: {', '.join(f'{k}={v}' for k, v in new.items())}")): return g
    db.merge(M.KV(ns="risk", key="settings", value=s)); audit(db, a.handle, "risk.settings", str(b)); db.commit(); return s

from . import makerchecker as _MC  # noqa: E402
_MC.register("risk.settings")(lambda db, p, ap: put_settings(p, ap, db))
