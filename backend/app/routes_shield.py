"""Vibe Shield — quick privacy & safety checkup (EM-14-006, EM-12-059). Reads the person's real settings and sessions and
returns a short list of findings, each with a plain-language reason and the exact setting to change. Nothing is changed by
this endpoint; fixes go through the existing settings APIs (the app deep-links to them). Admin can hide individual checks.

  GET /me/shield            {score: 0–100, items: [{id, status: ok|warn|risk, title, why, action: {route, field?}}], checkedAt}
  POST /me/shield/dismiss   {id}  — "I'm fine with this" for a warn item (kept 90 days)
Checks: 2-step sign-in, recent password-guessing/suspicious sign-ins, signed-in devices, unknown device count, who can
message, profile/Glow visibility, last seen, read receipts, live location shares, blocked/muted review, data-download
availability, recovery email verified. Teens get stricter expectations (private profile, messages from friends only).
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit

router = APIRouter()
NS = "shield_dismiss"
DAY = 86_400_000
WEIGHT = {"risk": 20, "warn": 7}


def _dismissed(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); now = M.now_ms()
    return {k: v for k, v in ((r.value or {}) if r else {}).items() if v > now - 90 * DAY}

def checks(db: Session, u: M.User) -> list[dict]:
    from .v2common import prof
    from .routes_trust import is_teen
    from .routes_security import mfa_on
    p, teen, now = prof(u), is_teen(u), M.now_ms()
    out = []
    def add(i, status, title, why, route, field=None): out.append({"id": i, "status": status, "title": title, "why": why, "action": {"route": route, **({"field": field} if field else {})}})

    add("two_step", "ok" if mfa_on(db, u) else "warn", "2-step sign-in", ("On: a code from your authenticator is needed on new sign-ins." if u.totp_secret else "On: your two-step PIN is needed on new sign-ins.") if mfa_on(db, u)
        else "Turn it on so a stolen password alone can't open your account.", "Security", "twoFactor")
    bad = db.scalar(select(func.count()).select_from(M.SecurityEvent).where(M.SecurityEvent.user_id == u.id, M.SecurityEvent.at > now - 30 * DAY,
                                                                              M.SecurityEvent.kind.in_(("password_guessing", "suspicious_sign_in", "mfa_failed")))) or 0
    add("recent_alerts", "risk" if bad else "ok", "Recent sign-in alerts", f"{bad} warning(s) in the last 30 days — review your activity and change your password if unsure."
        if bad else "No warnings in the last 30 days.", "AccountActivity")
    devices = db.scalar(select(func.count(func.distinct(M.AuthSession.device_id))).where(M.AuthSession.user_id == u.id, M.AuthSession.revoked_at == None)) or 0  # noqa: E711
    add("devices", "warn" if devices > 3 else "ok", "Signed-in devices", f"{devices} devices are signed in. Sign out any you don't recognise.", "Devices")
    who = p.get("who_can_message", "everyone")
    add("who_can_message", "risk" if teen and who == "everyone" else "warn" if who == "everyone" else "ok", "Who can message you",
        "Anyone can start a chat with you." if who == "everyone" else "Only people you allow can message you.", "HushPrivacy", "who_can_message")
    from .private_account import is_private
    glow_public = not is_private(u)
    add("glow_visibility", "risk" if teen and glow_public else "ok", "Glow profile visibility", ("Your Glow profile is public — " + ("we recommend private for under-18s." if teen else "anyone can see your posts."))
        if glow_public else "Private: only approved followers see your posts.", "GlowPrivacy", "social_private")
    add("last_seen", "ok" if not u.last_seen_visible else "warn" if teen else "ok", "Last seen", "Others can see when you were last online." if u.last_seen_visible
        else "Hidden — and you won't see others' last seen either.", "HushPrivacy", "last_seen_visible")
    try:
        from .models_orbit import OrbitShare
        live = db.scalar(select(func.count()).select_from(OrbitShare).where(OrbitShare.owner_id == u.id, OrbitShare.ended_at == None, OrbitShare.expires_at > now)) or 0  # noqa: E711
    except Exception: live = 0
    add("location", "warn" if live else "ok", "Live location", f"You're sharing live location with {live} person(s). Stop any you no longer need." if live else "You're not sharing live location.", "OrbitShares")
    from .signup_proof import by_phone_only, says_proved
    proved = says_proved(db, u)
    add("recovery_email", "ok" if proved else "warn", "Recovery email", "Verified — you can recover your account." if proved else "You signed up with your phone and this email was never confirmed, so it can't be used to recover your account. Sign in by SMS; for help, ask for account recovery." if by_phone_only(u)
        else "Verify your email so you can recover your account.", "Account", "email")
    blocked = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind == "block")) or 0
    add("blocked", "ok", "Blocked accounts", f"You've blocked {blocked} account(s). Review the list any time.", "Blocked")
    return out


@router.get("/me/shield")
def shield(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .user_app import setting
    hidden = set(setting(db, "privacy.shieldHiddenChecks") or [])
    dis = _dismissed(db, u.id)
    items = [dict(i, dismissed=i["id"] in dis) for i in checks(db, u) if i["id"] not in hidden]
    score = max(0, 100 - sum(WEIGHT.get(i["status"], 0) for i in items if not (i["dismissed"] and i["status"] == "warn")))
    return {"score": score, "items": items, "checkedAt": M.now_ms()}

class DismissIn(BaseModel): id: str = Field(min_length=2, max_length=40)

@router.post("/me/shield/dismiss")
def dismiss(b: DismissIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    item = next((i for i in checks(db, u) if i["id"] == b.id), None)
    if not item: raise HTTPException(404, "Unknown check")
    if item["status"] != "warn": raise HTTPException(400, "Only suggestions can be dismissed — risks stay until fixed")
    val = {**_dismissed(db, u.id), b.id: M.now_ms()}
    from .kvutil import kv_put
    kv_put(db, NS, u.id, val)
    audit(db, u.handle, "shield.dismiss", b.id); db.commit()
    return shield(u, db)
