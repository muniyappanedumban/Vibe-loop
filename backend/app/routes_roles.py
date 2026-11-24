"""Role Matrix API: staff see their own grants; owner edits the role -> permission map (persisted in staff_roles)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import audit
from .perms import perm, user_perms, role_perms, granular_on, AREAS, PERMISSIONS, EDITABLE_ROLES, DEFAULT_MATRIX, OWNER_ONLY

router = APIRouter()

def owner_only(u: M.User = Depends(perm())) -> M.User:
    if u.role != "owner": raise HTTPException(403, f"Requires permission: {OWNER_ONLY}")
    return u

@router.get("/admin/me/permissions")
def my_perms(u: M.User = Depends(perm()), db: Session = Depends(get_db)):
    return {"role": u.role, "perms": sorted(user_perms(db, u)), "granular": granular_on(db, u)}

@router.get("/admin/roles")
def matrix(u: M.User = Depends(perm("roles.read")), db: Session = Depends(get_db)):
    rows = {r.role: r for r in db.query(M.StaffRole).all()}
    return {"areas": [{"key": k, "label": v} for k, v in AREAS.items()], "permissions": PERMISSIONS, "roles": list(EDITABLE_ROLES),
            "matrix": {r: sorted(role_perms(db, r)) for r in EDITABLE_ROLES},
            "custom": {r: {"by": x.updated_by, "at": x.updated_at} for r, x in rows.items()},
            "editable": u.role == "owner", "granular": granular_on(db, u)}

class RolePerms(BaseModel): perms: list[str] = Field(max_length=len(PERMISSIONS))

@router.put("/admin/roles/{role}")
def set_role(role: str, b: RolePerms, u: M.User = Depends(owner_only), db: Session = Depends(get_db)):
    if role not in EDITABLE_ROLES: raise HTTPException(400, "Unknown or locked role")
    bad = [p for p in b.perms if p not in PERMISSIONS]
    if bad: raise HTTPException(400, f"Unknown permission: {bad[0]}")
    perms = sorted(set(b.perms))
    row = db.get(M.StaffRole, role)
    if row: row.perms, row.updated_by, row.updated_at = perms, u.handle, M.now_ms()
    else: db.add(M.StaffRole(role=role, perms=perms, updated_by=u.handle, updated_at=M.now_ms()))
    audit(db, u.handle, "roles.set", f"{role}={','.join(perms)}"); db.commit()
    return {"role": role, "perms": perms}

@router.post("/admin/roles/{role}/reset")
def reset_role(role: str, u: M.User = Depends(owner_only), db: Session = Depends(get_db)):
    if role not in EDITABLE_ROLES: raise HTTPException(400, "Unknown or locked role")
    if row := db.get(M.StaffRole, role): db.delete(row)
    audit(db, u.handle, "roles.reset", role); db.commit()
    return {"role": role, "perms": sorted(DEFAULT_MATRIX[role])}
