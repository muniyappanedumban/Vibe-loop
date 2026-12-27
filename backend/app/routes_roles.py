"""Role Matrix API: staff see their own grants; owner edits the role -> permission map (persisted in staff_roles)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from . import first_release
from .db import get_db
from .security import audit
from .perms import perm, user_perms, role_perms, granular_on, AREAS, PERMISSIONS, EDITABLE_ROLES, DEFAULT_MATRIX, OWNER_ONLY, ACTION_PERMS, LIMITED, ACTIONS
GRANTABLE = set(PERMISSIONS) | set(ACTION_PERMS) | set(LIMITED)

router = APIRouter()
from .stepup import require_step_up as _stepup   # EM-19-031: re-confirm identity before role / scope / break-glass changes

def owner_only(u: M.User = Depends(perm())) -> M.User:
    if u.role != "owner": raise HTTPException(403, f"Requires permission: {OWNER_ONLY}")
    return u

@router.get("/admin/me/permissions")
def my_perms(u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    from .realtime import feature
    return {"role": u.role, "perms": sorted(user_perms(db, u)), "granular": granular_on(db, u),
            "tools": {"savedFilters": feature(db, u, "adminSavedFilters") is True, "bulk": feature(db, u, "adminBulk") is True},      # helpers of the admin itself: every list asks here, not one by one
            "closed": [k for k, v in (("ads", first_release.no_ads()), ("payments", first_release.no_payments())) if v]}      # held by the server itself; the pages say so

@router.get("/admin/roles")
def matrix(u: M.User = Depends(perm("roles.read")), db: Session = Depends(get_db)):
    rows = {r.role: r for r in db.query(M.StaffRole).all()}
    return {"areas": [{"key": k, "label": v} for k, v in AREAS.items()], "permissions": PERMISSIONS, "roles": list(EDITABLE_ROLES),
            "actions": {"list": list(ACTIONS), "permissions": ACTION_PERMS, "note": "Implied by <area>.write unless the role lists an action for that area or <area>.limited"},
            "matrix": {r: sorted(role_perms(db, r)) for r in EDITABLE_ROLES},
            "custom": {r: {"by": x.updated_by, "at": x.updated_at} for r, x in rows.items()},
            "editable": u.role == "owner", "granular": granular_on(db, u)}

@router.get("/admin/staff/{uid}/can-do")
def can_do(uid: str, role: str | None = Query(None, max_length=40), u: M.User = Depends(perm("roles.read")), db: Session = Depends(get_db)):
    """UX 48: what one person may do in the admin now (a custom role and emergency access counted), and with `role` what that role would give and take."""
    t = db.get(M.User, uid)
    if not t: raise HTTPException(404, "Not found")
    now = user_perms(db, t)
    out = {"userId": t.id, "handle": t.handle, "role": t.role, "perms": sorted(now), "granular": granular_on(db, t), "areas": AREAS}
    if role is not None:
        if role not in EDITABLE_ROLES + ("owner", "creator", "editor", "viewer", "fan"): raise HTTPException(400, "Unknown role")
        new = role_perms(db, role)
        out["ifRole"] = {"role": role, "perms": sorted(new), "gain": sorted(new - now), "lose": sorted(now - new)}
    return out

class RolePerms(BaseModel): perms: list[str] = Field(max_length=len(GRANTABLE))

@router.put("/admin/roles/{role}")
def set_role(role: str, b: RolePerms, u: M.User = Depends(owner_only), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change"))):
    if role not in EDITABLE_ROLES: raise HTTPException(400, "Unknown or locked role")
    bad = [p for p in b.perms if p not in GRANTABLE]
    if bad: raise HTTPException(400, f"Unknown permission: {bad[0]}")
    perms = sorted(set(b.perms))
    row = db.get(M.StaffRole, role)
    if row: row.perms, row.updated_by, row.updated_at = perms, u.handle, M.now_ms()
    else: db.add(M.StaffRole(role=role, perms=perms, updated_by=u.handle, updated_at=M.now_ms()))
    audit(db, u.handle, "roles.set", f"{role}={','.join(perms)}"); db.commit()
    return {"role": role, "perms": perms}

@router.post("/admin/roles/{role}/reset")
def reset_role(role: str, u: M.User = Depends(owner_only), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change"))):
    if role not in EDITABLE_ROLES: raise HTTPException(400, "Unknown or locked role")
    if row := db.get(M.StaffRole, role): db.delete(row)
    audit(db, u.handle, "roles.reset", role); db.commit()
    return {"role": role, "perms": sorted(DEFAULT_MATRIX[role])}


# ---------- EM-19-020/021 custom roles + permission groups (owner only) ----------
import re as _re
from .perms import PERMISSION_GROUPS, CUSTOM_NS

@router.get("/admin/permission-groups")
def permission_groups(u: M.User = Depends(perm("roles.read"))):
    return {"groups": {k: sorted(v) for k, v in PERMISSION_GROUPS.items()}}

@router.get("/admin/custom-roles")
def custom_roles(u: M.User = Depends(perm("roles.read")), db: Session = Depends(get_db)):
    from sqlalchemy import select
    defs = {r.key[4:]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == CUSTOM_NS, M.KV.key.like("def:%")))}
    held = _holders(db)
    return {"roles": {n: {**v, "holders": sorted(held.get(n, {})), "handles": held.get(n, {})} for n, v in defs.items()}}

def _holders(db: Session) -> dict[str, dict[str, str]]:
    """Role name -> {person id: handle}. Someone since moved to another role no longer holds it (their old entry stays behind)."""
    from sqlalchemy import select
    named = {r.key[5:]: (r.value or {}).get("name") for r in db.scalars(select(M.KV).where(M.KV.ns == CUSTOM_NS, M.KV.key.like("user:%")))}
    out: dict[str, dict[str, str]] = {}
    for uid, handle in db.execute(select(M.User.id, M.User.handle).where(M.User.role == "custom", M.User.id.in_(named))): out.setdefault(named[uid], {})[uid] = handle
    return out

class CustomRoleIn(BaseModel):
    label: str = Field(min_length=2, max_length=60); groups: list[str] = Field(default_factory=list, max_length=20)
    perms: list[str] = Field(default_factory=list, max_length=len(GRANTABLE))

@router.put("/admin/custom-roles/{name}")
def put_custom_role(name: str, b: CustomRoleIn, u: M.User = Depends(owner_only), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change"))):
    if not _re.fullmatch(r"[a-z][a-z0-9_]{2,30}", name): raise HTTPException(400, "Role name: lowercase letters, digits and _ (3–31)")
    bad = [g for g in b.groups if g not in PERMISSION_GROUPS] + [p for p in b.perms if p not in GRANTABLE]
    if bad: raise HTTPException(400, f"Unknown group or permission: {bad[0]}")
    perms = sorted({p for g in b.groups for p in PERMISSION_GROUPS[g]} | set(b.perms))
    if not perms: raise HTTPException(400, "A role needs at least one permission")
    val = {"label": b.label, "groups": b.groups, "perms": perms, "by": u.handle, "at": M.now_ms()}
    from .kvutil import kv_put
    kv_put(db, CUSTOM_NS, f"def:{name}", val)
    audit(db, u.handle, "roles.custom_set", f"{name}={','.join(perms)}"); db.commit()
    return {"name": name, **val}

@router.delete("/admin/custom-roles/{name}")
def delete_custom_role(name: str, u: M.User = Depends(owner_only), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change"))):
    if _holders(db).get(name):
        raise HTTPException(409, "Someone still holds this role — reassign them first")
    row = db.get(M.KV, (CUSTOM_NS, f"def:{name}"))
    if not row: raise HTTPException(404, "No such role")
    db.delete(row); audit(db, u.handle, "roles.custom_delete", name); db.commit()
    return {"deleted": name}

class AssignIn(BaseModel): name: str = Field(min_length=3, max_length=31)

@router.post("/admin/users/{uid}/custom-role")
def assign_custom_role(uid: str, b: AssignIn, u: M.User = Depends(owner_only), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change"))):
    t = db.get(M.User, uid)
    from .review_account import marked
    if not t or t.role == "owner" or t.id == u.id or marked(db, t.id): raise HTTPException(404, "User not found")
    if not db.get(M.KV, (CUSTOM_NS, f"def:{b.name}")): raise HTTPException(404, "No such role")
    t.role = "custom"
    from .kvutil import kv_put
    kv_put(db, CUSTOM_NS, f"user:{uid}", {"name": b.name})
    audit(db, u.handle, "roles.custom_assign", f"{t.handle} → {b.name}"); db.commit()
    return {"userId": uid, "role": "custom", "customRole": b.name}
