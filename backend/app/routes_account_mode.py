"""Account modes (HGV2-02, vlq #152; master spec V2 §01): General / Individual Professional / Organisation, the HUSH / GLOW /
BOTH platform choice (asked once, remembered), and a personal ↔ work switch with separately scoped notifications.

  GET /me/account-mode   → current mode, platform, context, what is available and why not, notification scopes
  PUT /me/account-mode   {mode?, platform?, context?, notifications?, password?, totp?}
Rules:
  * Professional and Organisation are adults only (owner decision 16) and never for suspended accounts.
  * Organisation needs an authorised seat in a verified organisation (kv ns "org_seat", written by the workspace, #154).
  * Moving UP in privilege (general → professional/organisation, professional ↔ organisation) re-checks who you are:
    a token issued in the last 10 minutes, or your password, or a current authenticator code. Moving down, switching
    platform or switching personal ↔ work never asks again.
  * "work" context exists only outside general mode; leaving professional/organisation drops back to personal.
  * Personal and work notifications are scoped separately: notify_allowed() is what senders of work/personal pushes consult.
State lives in the server-only kv table (ns "acct_mode"), so no migration is needed; account_mode() is the read helper for
the flag engine (#151) and every module that gates on account type. Every change is audited + a security event.
"""
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit, proved_within, verify_password
from .ratelimit import enforce, client_ip

router = APIRouter()
NS = "acct_mode"
MODES = ("general", "professional", "organisation")
PLATFORMS = ("hush", "glow", "both")
CONTEXTS = ("personal", "work")
RANK = {"general": 0, "professional": 1, "organisation": 2}
FRESH_SEC = 600
NOTIFY_DEFAULT = {"personal": {"push": True, "email": True}, "work": {"push": True, "email": True, "quietHours": None}}


def _row(db: Session, uid: str) -> M.KV | None: return db.get(M.KV, (NS, uid))

def state(db: Session, u: M.User) -> dict:
    v = dict((_row(db, u.id).value if _row(db, u.id) else {}) or {})
    return {"mode": v.get("mode", "general"), "platform": v.get("platform"), "context": v.get("context", "personal"),
            "notifications": {k: {**NOTIFY_DEFAULT[k], **((v.get("notifications") or {}).get(k) or {})} for k in CONTEXTS},
            "changedAt": v.get("changedAt")}

def account_mode(db: Session, u: M.User) -> str:
    """general | professional | organisation — for feature flags and module gates."""
    return state(db, u)["mode"]

def notify_allowed(db: Session, uid: str, scope: str, channel: str = "push") -> bool:
    """Whether a personal/work-scoped notification may go out on this channel."""
    u = db.get(M.User, uid)
    if not u or scope not in CONTEXTS: return True
    return bool(state(db, u)["notifications"][scope].get(channel, True))

def _adult(u: M.User) -> bool:
    from .adult import is_known_adult
    return is_known_adult(u)

def _org_seat(db: Session, uid: str) -> bool:
    r = db.get(M.KV, ("org_seat", uid))
    return bool(r and (r.value or {}).get("active") and (r.value or {}).get("verified"))

def availability(db: Session, u: M.User) -> dict:
    out = {"general": {"ok": True}}
    from .realtime import feature
    if feature(db, u, "accountTypes") is False: why = "Changing to this account type is turned off right now"      # people who have it keep it, and can always go back to General
    elif u.suspended: why = "Not available while the account is restricted"
    elif not _adult(u): why = "Professional and organisation accounts are for adults (18+). Add your date of birth in Edit profile if it is missing."
    else: why = None
    out["professional"] = {"ok": why is None, **({"reason": why} if why else {})}
    if why is None and not _org_seat(db, u.id): why = "Needs a seat in a verified organisation — your organisation admin adds you"
    out["organisation"] = {"ok": why is None, **({"reason": why} if why else {})}
    return out

def _fresh(db: Session, u: M.User, authorization: str, password: str | None, totp: str | None) -> bool:
    if proved_within(authorization, FRESH_SEC): return True
    if password and u.password_hash and verify_password(password, u.password_hash): return True
    if totp and u.totp_secret:
        from .routes_security import use_totp
        return use_totp(db, u, totp)
    return False


def view(db: Session, u: M.User) -> dict:
    s = state(db, u)
    return {**s, "chosen": s["platform"] is not None, "available": availability(db, u), "modes": MODES, "platforms": PLATFORMS}

@router.get("/me/account-mode")
def get_mode(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return view(db, u)


class Scope(BaseModel):
    push: bool | None = None; email: bool | None = None
    quietHours: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$")

class ModeIn(BaseModel):
    mode: str | None = Field(default=None, pattern="^(general|professional|organisation)$")
    platform: str | None = Field(default=None, pattern="^(hush|glow|both)$")
    context: str | None = Field(default=None, pattern="^(personal|work)$")
    notifications: dict[str, Scope] | None = None
    password: str | None = Field(default=None, max_length=200); totp: str | None = Field(default=None, pattern=r"^\d{6}$")

@router.put("/me/account-mode")
def put_mode(b: ModeIn, req: Request, authorization: str = Header(default=""), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    cur = state(db, u); new = dict(cur); changes = []
    if b.mode and b.mode != cur["mode"]:
        av = availability(db, u)[b.mode]
        if not av["ok"]: raise HTTPException(403, av["reason"])
        if RANK[b.mode] > RANK[cur["mode"]] or {b.mode, cur["mode"]} == {"professional", "organisation"}:
            enforce("mfa_verify", u.id, ip=client_ip(req))   # re-auth attempts are rate limited like 2FA
            if not _fresh(db, u, authorization, b.password, b.totp):
                from .routes_security import ONCE
                raise HTTPException(401, "Confirm it's you: enter your password or authenticator code to switch to this account type" + (f". {ONCE}" if b.totp else ""))
        new["mode"] = b.mode; changes.append(f"mode {cur['mode']}→{b.mode}")
        if b.mode == "general": new["context"] = "personal"
    if b.platform and b.platform != cur["platform"]: new["platform"] = b.platform; changes.append(f"platform→{b.platform}")
    if b.context and b.context != new["context"]:
        if b.context == "work" and new["mode"] == "general": raise HTTPException(400, "Work view needs a professional or organisation account")
        new["context"] = b.context; changes.append(f"context→{b.context}")
    if b.notifications:
        for k, sc in b.notifications.items():
            if k not in CONTEXTS: raise HTTPException(400, f"Unknown notification scope {k}")
            new["notifications"][k] = {**new["notifications"][k], **sc.model_dump(exclude_none=True)}
        changes.append("notifications")
    if not changes: return view(db, u)
    new["changedAt"] = M.now_ms()
    from .kvutil import kv_put
    kv_put(db, NS, u.id, new)   # race-safe: parallel first-time saves can't collide on the key
    if any(c.startswith("mode") for c in changes):
        from .routes_security import event
        event(db, u, "account_mode", "; ".join(c for c in changes if c.startswith("mode")), client_ip(req))
    audit(db, u.handle, "account.mode", "; ".join(changes)); db.commit()
    return view(db, u)


# ---------- admin ----------
from .perms import perm  # noqa: E402

@router.get("/admin/users/{uid}/account-mode")
def admin_get(uid: str, a: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    s = state(db, u)
    return {"userId": uid, "mode": s["mode"], "platform": s["platform"], "context": s["context"], "changedAt": s["changedAt"], "available": availability(db, u)}

class AdminModeIn(BaseModel):
    mode: str = Field(pattern="^(general|professional)$"); reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/users/{uid}/account-mode")
def admin_set(uid: str, b: AdminModeIn, a: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    """Staff may only move an account DOWN (e.g. misuse of professional tools). Upgrades are the user's own choice."""
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    cur = state(db, u)
    if RANK[b.mode] >= RANK[cur["mode"]]: raise HTTPException(400, "Staff can only move an account to a lower mode")
    new = {**cur, "mode": b.mode, "context": "personal" if b.mode == "general" else cur["context"], "changedAt": M.now_ms()}
    from .kvutil import kv_put
    kv_put(db, NS, uid, new)
    db.add(M.Notice(user_id=uid, kind="system", title="Your account type changed", body=f"The LoopVib team moved your account to {b.mode}. Reason: {b.reason}"))
    audit(db, a.handle, "admin.account_mode", f"{u.handle} {cur['mode']}→{b.mode} · {b.reason[:120]}"); db.commit()
    return admin_get(uid, a, db)
