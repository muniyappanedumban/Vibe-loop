"""Members' email addresses in staff lists (features.staffEmailMask, OFF: as before). ON: only staff who may change accounts (users.write) get the whole address;
others get r***@example.in and can still find somebody by typing the complete address. Never by a part of it: that would give a hidden address away letter by letter."""
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("staffEmailMask", False)
META["staffEmailMask"] = ("core", "vibeloop3", "normal", [])


def whole(db: Session, a: M.User) -> bool:
    from .perms import user_perms
    from .realtime import feature
    return feature(db, None, "staffEmailMask") is not True or "users.write" in user_perms(db, a)

def member(u: M.User, a: M.User, show: bool) -> dict:
    from .serial import user_admin_json
    from .v2common import mask_email
    d = user_admin_json(u)
    return d if show or u.id == a.id else {**d, "email": mask_email(u.email)}

def match(db: Session, q: str, like: str, show: bool):
    from . import pii
    if show or pii.on(db): return pii.admin_match(db, q, like)      # encrypted addresses are only found whole anyway
    return or_(M.User.handle.ilike(like), M.User.name.ilike(like), func.lower(M.User.email) == q.strip().lower())
