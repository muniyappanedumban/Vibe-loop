"""SMS delivery tracking (vibeloop6, 20 Dec, after the SMS audit; switch smsTrack, OFF). Extends the admin OTP desk (GET /admin/otp).

  status     one KV row per sign-in SMS (ns "sms_status"): accepted (MSG91 took it), delivered / failed (MSG91's delivery report),
             pending (accepted, no report yet), unknown (accepted, no report after an hour). Never the code; the number only masked.
  report     POST /hooks/msg91/dlr?token=…  MSG91's delivery report (DLR) webhook. The token is an admin setting (PUT /admin/otp/sms/settings),
             never a file. Without a token set, every report is refused.
  skipped    codes not sent on purpose (sign-ups shut, or the number held by a sign-up this week): a count per day and reason, no number.
  GET /auth/signups   public, the same for everybody: {open}. The app says up front "New sign-ups are closed right now", so the answer to one number tells nothing.
  desk       GET /admin/otp/sms         the newest SMS with status, masked search by number (q), filter by status
             GET /admin/otp/sms/rates   1 h and 24 h counts per status, delivered rate, top failure reasons, and an alert line.
With the switch off nothing is recorded and the routes answer 404, as before."""
import hmac
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_ms, kv_put
from .perms import perm
from .security import audit

router = APIRouter(tags=["sms-track"]); NS, CFG = "sms_status", ("sms_track", "cfg")
BASE["features"].setdefault("smsTrack", False); META.setdefault("smsTrack", ("core", "vibeloop6", "normal", []))
STAFF = perm("security"); HOUR = 3_600_000
FAILED = {"2", "9", "16", "17", "25", "26", "28", "29", "failed", "rejected", "undelivered", "expired", "ndnc", "blocked"}
DELIVERED = {"1", "delivered", "delivrd", "success"}
ALERT_MIN_SENT, ALERT_RATE, ALERT_FAILS = 10, 80, 5      # an hour with 10+ SMS under 80% delivered, or 5+ failed, gives the alert line


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "smsTrack") is True


def _mask(phone: str) -> str:
    from .auth_otp import mask_phone
    return mask_phone(phone)


def record(db: Session, otp_id: str | None, phone: str, res: dict) -> None:
    """After MSG91 answered: accepted or failed, with its request id. Called by auth_otp.deliver; never raises into sign-in."""
    if db is None: return
    try:
        if not on(db): return
        ok = bool(res.get("ok")); rid = str(res.get("requestId") or "")[:80]
        kv_put(db, NS, otp_id or M.nid("sms"), {"at": M.now_ms(), "to": _mask(phone), "status": "accepted" if ok else "failed", "requestId": rid,
                                                 "plug": str(res.get("plug") or "")[:20], "reason": "" if ok else str(res.get("message") or "")[:160]})
        db.commit()
    except Exception:
        import logging; logging.getLogger("vibeloop.otp").warning("sms status not recorded"); db.rollback()


def status_of(v: dict, now: int) -> str:
    s = v.get("status") or "unknown"
    if s == "accepted": return "pending" if now - int(v.get("at") or 0) < HOUR else "unknown"
    return s


def _map(raw) -> str | None:
    s = str(raw or "").strip().lower()
    return "delivered" if s in DELIVERED else "failed" if s in FAILED else None


def _reports(body) -> list[tuple[str, str, str]]:
    """(requestId, status, reason) from MSG91's report shapes: {data:[...]}, a list, or one object; a report list per request or flat fields."""
    items = body.get("data", body) if isinstance(body, dict) else body
    items = items if isinstance(items, list) else [items]
    out = []
    for it in items:
        if not isinstance(it, dict): continue
        rid = str(it.get("requestId") or it.get("request_id") or it.get("reqId") or "")
        reps = it.get("report") if isinstance(it.get("report"), list) else [it]
        for rp in reps:
            if isinstance(rp, dict) and rid: out.append((rid, str(rp.get("status") or rp.get("desc") or ""), str(rp.get("desc") or rp.get("failureReason") or "")[:160]))
    return out


@router.post("/hooks/msg91/dlr")
async def dlr(req: Request, token: str = "", db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    want = str((db.get(M.KV, CFG) or M.KV(value={})).value.get("token") or "")
    if not want or not hmac.compare_digest(token.encode(), want.encode()): raise HTTPException(403, "Not allowed")
    try: body = await req.json()
    except Exception:
        form = await req.form(); body = dict(form)
    n = 0
    for rid, raw, why in _reports(body):
        st = _map(raw)
        if not st: continue
        row = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["requestId"].as_string() == rid).limit(1)).first()
        if not row: continue
        row.value = {**row.value, "status": st, "reason": "" if st == "delivered" else (why or str(raw))[:160], "reportAt": M.now_ms()}; n += 1
    db.commit()
    return {"ok": True, "matched": n}


@router.get("/admin/otp/sms")
def desk(q: str = "", status: str = "", limit: int = 100, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    from .auth_otp import normalize_phone
    p = normalize_phone(q) if q.strip() else None; digits = "".join(ch for ch in q if ch.isdigit())[-3:]
    match = (lambda to: to == _mask(p)) if p else (lambda to: to.endswith(digits)) if digits else (lambda to: True)      # a full number, or its last digits; the mask keeps three
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, ~M.KV.key.startswith("skip:")).order_by(kv_ms("at").desc()).limit(2000)).all()
    now, out = M.now_ms(), []
    for r in rows:
        v = r.value or {}; st = status_of(v, now)
        if not match(v.get("to") or ""): continue
        if status and st != status: continue
        out.append({"id": r.key, "at": v.get("at"), "to": v.get("to"), "status": st, "reason": v.get("reason") or "", "plug": v.get("plug") or "", "reportAt": v.get("reportAt")})
        if len(out) >= max(1, min(limit, 500)): break
    return out


def _skip_key(now: int) -> str: return f"skip:{(now + 19_800_000) // 86_400_000}"      # "today" is India's day, as on the page


def skipped(db: Session, why: str) -> None:
    try:
        if not on(db): return
        row = kv_lock(db, NS, _skip_key(M.now_ms()), default={}); row.value = {**(row.value or {}), why: int((row.value or {}).get(why) or 0) + 1}; db.commit()
    except Exception: db.rollback()


def signups_open(db: Session) -> bool:
    from .user_app import setting
    from .v2common import kill_on
    return not kill_on(db, "signups") and bool(setting(db, "access.signupOpen"))


@router.get("/auth/signups")
def signups(db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    return {"open": signups_open(db), "line": "" if signups_open(db) else "New sign-ups are closed right now. Only existing accounts get a code."}


@router.get("/admin/otp/sms/rates")
def rates(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    now = M.now_ms(); out = {}
    for name, span in (("hour", HOUR), ("day", 24 * HOUR)):
        c = {"accepted": 0, "delivered": 0, "failed": 0, "pending": 0, "unknown": 0}; why: dict[str, int] = {}
        for (v,) in db.execute(select(M.KV.value).where(M.KV.ns == NS, ~M.KV.key.startswith("skip:"), kv_ms("at") > now - span)):
            st = status_of(v or {}, now); c[st] = c.get(st, 0) + 1
            if st == "failed": k = (v.get("reason") or "no reason")[:60]; why[k] = why.get(k, 0) + 1
        sent = sum(c.values()); c["sent"] = sent
        c["deliveredPct"] = round(100 * c["delivered"] / sent) if sent else None
        c["topReasons"] = sorted(why.items(), key=lambda x: -x[1])[:5]; out[name] = c
    h = out["hour"]; alert = ""
    if h["failed"] >= ALERT_FAILS: alert = f"{h['failed']} SMS failed in the last hour. Check the MSG91 report and the DLT template."
    elif h["sent"] >= ALERT_MIN_SENT and (h["deliveredPct"] or 0) < ALERT_RATE: alert = f"Only {h['deliveredPct']}% of SMS delivered in the last hour. Check the MSG91 report and the DLT template."
    day = (db.get(M.KV, (NS, _skip_key(now))) or M.KV(value={})).value or {}
    out["notSentToday"] = {"signupsShut": int(day.get("signups_shut") or 0), "held": int(day.get("held") or 0)}; out["signupsOpen"] = signups_open(db)
    if out["notSentToday"]["signupsShut"] and not alert: alert = f"{out['notSentToday']['signupsShut']} codes were not sent today because sign-ups are shut. New numbers get no SMS until sign-ups open."
    out["alert"] = alert
    out["reportSet"] = bool((db.get(M.KV, CFG) or M.KV(value={})).value.get("token"))
    return out


class SmsCfg(BaseModel): token: str = Field("", max_length=120)
@router.put("/admin/otp/sms/settings")
def set_cfg(b: SmsCfg, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    """The delivery-report token MSG91 sends back (?token=…). Kept as an admin setting; never shown again."""
    row = kv_lock(db, *CFG, default={}); row.value = {**(row.value or {}), "token": b.token.strip()}
    audit(db, a.handle, "sms_track.token", "set" if b.token.strip() else "cleared"); db.commit()
    return {"ok": True, "reportSet": bool(b.token.strip())}
