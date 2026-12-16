"""What a group is, said by its admins (owner's module 48, 17 Dec): family, team, brand, support or college. features.groupKinds, OFF.
A label on the group we have (Conv.state["_g"]["kind"], PATCH /conv/{id}/group {kind}); no second kind of chat. Members see it and get a folder for it in their list.
may_make: the admin's rule who may make a new group (limits.groupMakers; everyone at the start, so nothing changes by itself)."""
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("groupKinds", False); META["groupKinds"] = ("hush", "vibeloop6", "normal", [])


def on(db: Session, u: M.User) -> bool:
    """Asked for every group of a chat list: once for a person in one request."""
    k = ("group_kinds", u.id)
    if k not in db.info:
        from .feature_center import may
        db.info[k] = may(db, u, "groupKinds")
    return db.info[k]


def may_make(db: Session, u: M.User) -> None:
    from .adult import is_known_adult
    from .perms import STAFF_ROLES
    from .user_app import setting
    rule = setting(db, "limits.groupMakers", u)
    if rule == "everyone" or u.role in STAFF_ROLES: return
    if rule == "adults" and is_known_adult(u): return
    if rule == "checked" and u.verified is True: return
    raise HTTPException(403, "New groups are for people aged 18 or over now" if rule == "adults" else "New groups are for people whose account was checked. You can ask for the check in Settings")
