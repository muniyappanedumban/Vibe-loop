"""Staff access controls (EM-19, vlq #215). Enforced on every admin API call through perms.perm().

  * Session lifetime: a staff token older than security.staffSessionHours (default 12) must sign in again (owner included).
  * Admin IP allow-list: security.adminIpAllow (comma-separated IPs / CIDRs; empty = any). The owner is never locked out —
    the owner is exempt, so a bad list can always be fixed.
  * Scope per staff member (kv ns "staff_scope", key = user id): {modules: [hush|glow], zones: [state codes]}. Module scope is
    enforced from the admin path (routes tagged hush/glow below, plus ?module=); zone scope is exposed via staff_zones() for
    region-aware routes and enforced when a request names ?zone= / ?state=. Unscoped staff see everything their role allows.
  * Break-glass (emergency access): a security_admin with 2FA can grant themselves full staff permissions for ≤ 60 minutes
    with a reason. The owner and every security admin are notified; it is audited and expires on its own; it can be ended early.
  * Private content: no role, including break-glass, has a permission that reads end-to-end encrypted messages — the server
    can't decrypt them. Staff reach user content only through reports and lawful requests (see test).

  GET/PUT /admin/staff/{uid}/scope · POST /admin/break-glass {reason, minutes} · DELETE /admin/break-glass · GET /admin/break-glass
"""
import ipaddress
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit, proved_within
from .perms import perm

router = APIRouter()
from .stepup import require_step_up as _stepup   # EM-19-031: re-confirm identity before role / scope / break-glass changes
SCOPE_NS, BG_NS = "staff_scope", "breakglass"
BG_MAX_MIN = 60
HUSH_PATHS = ("/admin/chat", "/admin/conv", "/admin/calls", "/admin/e2ee", "/admin/hush", "/admin/channels", "/admin/towns", "/admin/moods")
GLOW_PATHS = ("/admin/posts", "/admin/feed", "/admin/flicks", "/admin/blinks", "/admin/sparks", "/admin/glow", "/admin/sounds", "/admin/ranking", "/admin/trends")


def _setting(db: Session, key: str):
    from .user_app import setting
    return setting(db, key)

SCOPE_EXTRA = {"campaignIds": [], "readOnly": False, "draftOnly": False, "canApprove": False, "moneyVisible": False, "export": False, "endsAt": None}

def scope(db: Session, uid: str) -> dict:
    """modules/zones (EM-19, always enforced) + R136 item 6 fields, enforced only while features.staff_scopes is ON (missing = today)."""
    r = db.get(M.KV, (SCOPE_NS, uid)); v = dict(r.value) if r else {}
    return {"modules": v.get("modules") or [], "zones": v.get("zones") or [], **{k: v.get(k, d) for k, d in SCOPE_EXTRA.items()}, "set": r is not None}

def scopes_on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "staff_scopes") is True

APPROVE_TAILS = ("/approve", "/publish", "/send", "/release", "/resume")
EXPORT_MARKS = ("/export", ".csv", "/download")

def enforce_scope(db: Session, u: M.User, request: Request, key: str | None) -> None:
    """R136 item 6. Only staff with a saved scope and only while features.staff_scopes is ON; owner never limited."""
    if u.role == "owner": return
    sc = scope(db, u.id)
    if not sc["set"] or not scopes_on(db): return      # most staff have no saved scope: one keyed read, no config resolve
    from .route_path import route_path
    path, write = route_path(request.scope), request.method not in ("GET", "HEAD")
    if sc["endsAt"] and M.now_ms() >= int(sc["endsAt"]): raise HTTPException(403, "Your admin access has ended")
    if sc["readOnly"] and write: raise HTTPException(403, "Your admin access is read-only")
    if write and path.endswith(APPROVE_TAILS) and (sc["draftOnly"] or not sc["canApprove"]): raise HTTPException(403, "Your admin access can prepare but not approve or publish")
    if any(m in path for m in EXPORT_MARKS) and not sc["export"]: raise HTTPException(403, "Your admin access can't export")
    from .perms import MONEY_AREAS
    if key and key.split(".")[0] in MONEY_AREAS and not sc["moneyVisible"]: raise HTTPException(403, "Your admin access doesn't include money")
    cid = request.path_params.get("cid")
    if sc["campaignIds"] and cid and "/campaigns/" in path and cid not in sc["campaignIds"]: raise HTTPException(403, "Your admin access doesn't cover this campaign")

def staff_zones(db: Session, u: M.User) -> list[str] | None:
    """Zones a staff member is limited to, or None for all."""
    if u.role == "owner": return None
    z = scope(db, u.id)["zones"]; return z or None

def _module_of(path: str, query_module: str | None) -> str | None:
    if query_module in ("hush", "glow"): return query_module
    if path.startswith(HUSH_PATHS): return "hush"
    if path.startswith(GLOW_PATHS): return "glow"
    return None

def _ip_ok(ip: str, allow: str) -> bool:
    nets = [x.strip() for x in (allow or "").split(",") if x.strip()]
    if not nets: return True
    try: a = ipaddress.ip_address(ip)
    except ValueError: return False
    for n in nets:
        try:
            if a in ipaddress.ip_network(n, strict=False): return True
        except ValueError: continue
    return False

def enforce_staff(db: Session, u: M.User, request: Request):
    hours = int(_setting(db, "security.staffSessionHours") or 12)
    if not proved_within(request.headers.get("authorization", ""), hours * 3600):   # no proof time (older session, e-mail change, device sign-in): sign in, the owner too
        raise HTTPException(401, "Admin session expired — sign in again")
    if u.role == "owner": return
    from .ratelimit import client_ip
    if not _ip_ok(client_ip(request), _setting(db, "security.adminIpAllow") or ""):
        raise HTTPException(403, "The admin console isn't available from this network")
    sc = scope(db, u.id)
    from .route_path import route_path
    mod = _module_of(route_path(request.scope), request.query_params.get("module"))
    if sc["modules"] and mod and mod not in sc["modules"]: raise HTTPException(403, f"Your admin access doesn't cover {mod.capitalize()}")
    z = request.query_params.get("zone") or request.query_params.get("state")
    if sc["zones"] and z and z not in sc["zones"]: raise HTTPException(403, f"Your admin access doesn't cover {z}")


def break_glass_active(db: Session, u: M.User) -> bool:
    r = db.get(M.KV, (BG_NS, u.id))
    return bool(r and (r.value or {}).get("until", 0) > M.now_ms())


# ---------- API ----------
def _owner_or_security(u: M.User):
    if u.role not in ("owner", "security_admin", "super_admin"): raise HTTPException(403, "Only the owner or a security admin can do that")

class ScopeIn(BaseModel):
    modules: list[str] = Field(default_factory=list, max_length=2); zones: list[str] = Field(default_factory=list, max_length=60)
    reason: str = Field(min_length=3, max_length=300)
    # R136 item 6 (enforced while features.staff_scopes is ON)
    campaignIds: list[str] = Field(default_factory=list, max_length=200); readOnly: bool = False; draftOnly: bool = False; canApprove: bool = False
    moneyVisible: bool = False; export: bool = False; endsAt: int | None = Field(default=None, ge=0)

@router.get("/admin/staff/{uid}/scope")
def get_scope(uid: str, u: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    _owner_or_security(u); s = scope(db, uid); s.pop("set", None); return {"userId": uid, **s, "enforced": scopes_on(db)}

@router.put("/admin/staff/{uid}/scope")
def put_scope(uid: str, b: ScopeIn, u: M.User = Depends(perm("security")), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change"))):
    _owner_or_security(u)
    from .perms import STAFF_ROLES
    t = db.get(M.User, uid)
    if not t or t.role not in STAFF_ROLES or t.role == "owner": raise HTTPException(404, "Staff member not found")
    if any(m not in ("hush", "glow") for m in b.modules): raise HTTPException(400, "modules: hush and/or glow")
    zones = sorted({z.strip().upper() for z in b.zones if z.strip()})
    if any(len(z) > 12 for z in zones): raise HTTPException(400, "Zone codes are short (e.g. TN, KA)")
    if b.endsAt is not None and b.endsAt <= M.now_ms(): raise HTTPException(400, "endsAt must be in the future")
    if t.id == u.id: raise HTTPException(403, "Somebody else sets your own access")
    before = scope(db, uid); before.pop("set", None)
    val = {"modules": sorted(set(b.modules)), "zones": zones, "campaignIds": sorted({c.strip() for c in b.campaignIds if c.strip()})[:200], "readOnly": b.readOnly,
           "draftOnly": b.draftOnly, "canApprove": b.canApprove and not b.draftOnly and not b.readOnly, "moneyVisible": b.moneyVisible, "export": b.export, "endsAt": b.endsAt}
    from .kvutil import kv_put
    kv_put(db, SCOPE_NS, uid, val)
    audit(db, u.handle, "staff.scope", f"{t.handle} {before} → {val} · {b.reason[:120]}"); db.commit()
    return {"userId": uid, **val}

class BreakGlassIn(BaseModel): reason: str = Field(min_length=10, max_length=500); minutes: int = Field(default=30, ge=5, le=BG_MAX_MIN)

@router.post("/admin/break-glass")
def break_glass(b: BreakGlassIn, u: M.User = Depends(perm()), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change"))):
    if u.role != "security_admin": raise HTTPException(403, "Emergency access is for security admins")
    if not u.totp_secret: raise HTTPException(403, "Turn on two-factor sign-in first")
    until = M.now_ms() + b.minutes * 60_000
    val = {"until": until, "reason": b.reason, "at": M.now_ms()}
    from .kvutil import kv_put
    kv_put(db, BG_NS, u.id, val)
    for w in db.scalars(select(M.User).where(M.User.role.in_(("owner", "security_admin")), M.User.id != u.id)):
        db.add(M.Notice(user_id=w.id, kind="security", title=f"Emergency admin access used by {u.handle}", body=f"{b.minutes} min · {b.reason[:200]}"))
    audit(db, u.handle, "staff.break_glass", f"{b.minutes}min · {b.reason[:200]}"); db.commit()
    try:
        from .push import queue
        for w in db.scalars(select(M.User.id).where(M.User.role == "owner")): queue(w, "security", "Emergency admin access used", f"{u.handle}: {b.reason[:120]}", {}, force=True)
    except Exception: pass
    return {"active": True, "until": until}

@router.get("/admin/break-glass")
def break_glass_status(u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    r = db.get(M.KV, (BG_NS, u.id)); v = (r.value or {}) if r else {}
    return {"active": v.get("until", 0) > M.now_ms(), "until": v.get("until"), "reason": v.get("reason")}

@router.delete("/admin/break-glass")
def end_break_glass(u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    r = db.get(M.KV, (BG_NS, u.id))
    if r: r.value = {**(r.value or {}), "until": 0, "endedAt": M.now_ms()}
    audit(db, u.handle, "staff.break_glass_end", ""); db.commit()
    return {"active": False}
