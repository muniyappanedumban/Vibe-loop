"""CAT10K M027 Security (02601-02700) — sign-in, 2FA, sessions, events and new-device alerts already exist in routes_security.
Adds: trusted devices (mark a session's device as trusted; "sign out other devices" can keep them) and a security checkup
that scores the account from real state (2FA, recovery codes, stale sessions, private-chat PIN, recent failed unlocks)."""
import copy, time
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user, current_sid

router = APIRouter()
def on(db, area, p=1): return CAT.enabled(CAT.state(db), CAT.item_id(27, area, p), "hush") or CAT.enabled(CAT.state(db), CAT.item_id(27, area, p), "glow")
def need(db, area, p=1):
    if not on(db, area, p): raise HTTPException(403, f"Feature {CAT.item_id(27, area, p)} is turned off")
TRUSTED, CHECKUP = 8, 10
def trusted(u) -> list: return list(copy.deepcopy((u.settings or {}).get("trustedDevices") or []))

@router.put("/me/sessions/{ses_id}/trust")
def trust(ses_id: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, TRUSTED); s = db.get(M.AuthSession, ses_id)
    if not s or s.user_id != u.id or s.revoked_at or not s.device_id: raise HTTPException(404, "No such device")
    t = [d for d in trusted(u) if d != s.device_id]
    if b.get("trusted"): t = (t + [s.device_id])[-10:]
    u.settings = {**(u.settings or {}), "trustedDevices": t}
    from .routes_security import event
    event(db, u, "device_trusted" if b.get("trusted") else "device_untrusted", s.device_name, "")
    db.commit(); return {"trustedDevices": t}

@router.post("/me/sessions/revoke-untrusted")
def revoke_untrusted(u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    need(db, TRUSTED); keep = set(trusted(u)); n = 0
    for s in db.scalars(select(M.AuthSession).where(M.AuthSession.user_id == u.id, M.AuthSession.revoked_at == None, M.AuthSession.id != (sid or ""))):  # noqa: E711
        if s.device_id not in keep: s.revoked_at = M.now_ms(); n += 1
    from .routes_security import event
    event(db, u, "sessions_revoked", f"{n} untrusted device(s)", ""); db.commit(); return {"ok": True, "revoked": n}

@router.get("/me/security/checkup")
def checkup(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, CHECKUP); now = int(time.time() * 1000); items = []
    def add(key, ok, label, fix): items.append({"key": key, "ok": bool(ok), "label": label, "fix": None if ok else fix})
    add("twoFactor", u.totp_secret, "Two-step sign-in is on", "Turn on two-step sign-in in Security")
    if u.totp_secret:
        codes = db.scalar(select(func.count()).select_from(M.RecoveryCode).where(M.RecoveryCode.user_id == u.id, M.RecoveryCode.used_at == None)) or 0  # noqa: E711
        add("recoveryCodes", codes > 0, "You have unused recovery codes", "Create new recovery codes")
    stale = db.scalar(select(func.count()).select_from(M.AuthSession).where(M.AuthSession.user_id == u.id, M.AuthSession.revoked_at == None, M.AuthSession.last_seen < now - 30 * 86400000)) or 0  # noqa: E711
    add("staleSessions", stale == 0, "No devices idle for 30+ days", f"Sign out {stale} old device(s)")
    pc = (u.settings or {}).get("privateChats") or {}
    add("privatePin", pc.get("pinHash"), "Private chats have a PIN", "Set a private-chat PIN")
    fails = sum(1 for a in pc.get("audit", []) if a.get("action") == "unlock_failed" and a.get("at", 0) > now - 7 * 86400000)
    add("unlockFailures", fails < 3, "No repeated wrong PINs this week", f"{fails} wrong PIN tries this week — check who has your phone")
    add("trustedDevices", trusted(u), "You marked your own devices as trusted", "Mark your phone as trusted")
    score = round(100 * sum(i["ok"] for i in items) / len(items))
    return {"score": score, "items": items}
