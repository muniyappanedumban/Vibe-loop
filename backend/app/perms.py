"""Granular admin roles: a server-side role -> permission map.

Every admin route depends on `perm("<area>")` (read for GET/HEAD, write otherwise) or `perm("<area>.<read|write>")`.
`owner` always holds every permission; the other staff roles read their grants from the `staff_roles` table
(falling back to DEFAULT_MATRIX). Only the owner edits the matrix (`roles.manage`, not grantable).
Switch `security.granularRoles` (global): off -> staff checks fall back to owner-only."""
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

STAFF_ROLES = ("owner", "super_admin", "ops_admin", "moderator", "security_admin", "finance_admin", "marketing_admin", "analyst", "support", "rights_reviewer", "auditor", "admin")
EDITABLE_ROLES = ("super_admin", "ops_admin", "moderator", "security_admin", "finance_admin", "marketing_admin", "analyst", "support", "rights_reviewer", "auditor")
LEGACY = {"admin": "super_admin"}  # pre-matrix role name keeps working with super_admin grants

AREAS = {
    "users": "Members: look up / suspend accounts", "moderation": "Reports, appeals, scan queue, add-on moderation",
    "content": "Pages, blog, announcements", "support": "Reviews, Speak Up, help desk", "finance": "Payouts, refunds, reconciliation, store, plans",
    "marketing": "Promos, Boosts (sponsored cards), campaigns",
    "config": "Switches, app settings, zones, languages, integrations", "security": "Sessions, 2FA, abuse, E2EE",
    "privacy": "Privacy requests, retention", "ops": "Realtime, calls, push, uploads, health", "audit": "Paper trail",
    "analytics": "Dashboards and stats", "roles": "See the role matrix", "rights": "Media rights registry, licences, upload rights review",
}
READ_ONLY = {"audit", "analytics", "roles"}
PERMISSIONS = [f"{a}.{x}" for a in AREAS for x in (("read",) if a in READ_ONLY else ("read", "write"))]
ALL = set(PERMISSIONS)
OWNER_ONLY = "roles.manage"

def _rw(*areas): return [f"{a}.{x}" for a in areas for x in (("read",) if a in READ_ONLY else ("read", "write"))]
DEFAULT_MATRIX: dict[str, list[str]] = {
    "super_admin": list(PERMISSIONS),
    "ops_admin": _rw("config", "ops", "content") + ["users.read", "moderation.read", "support.read", "analytics.read", "audit.read"],
    "moderator": _rw("moderation") + ["users.read", "content.read", "support.read"],
    "security_admin": _rw("security", "privacy", "users") + ["moderation.read", "ops.read", "audit.read"],
    "finance_admin": _rw("finance") + ["users.read", "analytics.read", "audit.read", "marketing.read"],
    "marketing_admin": _rw("marketing", "content") + ["analytics.read", "users.read"],
    "analyst": ["analytics.read", "users.read", "finance.read", "moderation.read", "ops.read"],
    "support": _rw("support") + ["users.read", "moderation.read", "privacy.read", "content.read"],
    "rights_reviewer": _rw("rights") + ["content.read", "moderation.read", "users.read", "audit.read"],
    "auditor": [p for p in PERMISSIONS if p.endswith(".read")],  # read-only auditor: sees everything, changes nothing
}

def granular_on(db: Session, u) -> bool:
    from .user_app import setting
    return bool(setting(db, "security.granularRoles", u))

def role_perms(db: Session, role: str) -> set[str]:
    role = LEGACY.get(role, role)
    if role == "owner": return ALL | {OWNER_ONLY}
    if role not in EDITABLE_ROLES: return set()
    row = db.get(M.StaffRole, role)
    return set(row.perms if row else DEFAULT_MATRIX[role]) & ALL

def user_perms(db: Session, u) -> set[str]:
    if u.role == "owner": return ALL | {OWNER_ONLY}
    if u.role not in STAFF_ROLES or not granular_on(db, u): return set()
    return role_perms(db, u.role)

def is_staff(u) -> bool: return bool(u) and u.role in STAFF_ROLES

def perm(key: str | None = None):
    """Dependency. key=None: any staff role. 'area': read on GET/HEAD else write. 'area.read'/'area.write': exact."""
    def dep(request: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
        if u.role not in STAFF_ROLES and u.role != "owner": raise HTTPException(403, "Staff only")
        from .user_app import setting
        if not u.totp_secret and setting(db, "security.staffMfaRequired", u):
            raise HTTPException(403, "Turn on two-factor sign-in (Settings → Login & security) to use the admin console")
        if u.role == "owner": return u
        if not granular_on(db, u): raise HTTPException(403, "Staff roles are switched off — owner only")
        if key is None: return u
        need = key if "." in key else f"{key}.{'read' if request.method in ('GET', 'HEAD') else 'write'}"
        if need not in user_perms(db, u): raise HTTPException(403, f"Requires permission: {need}")
        return u
    return dep
