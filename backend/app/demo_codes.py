"""R114 port of eab5882a9. Demo sign-in codes (DEMO_OTP=1: dev and staging) are returned in the response because no SMS/email is connected.
A staff or owner account's real code is NEVER returned: it would let anyone who knows the handle sign in as staff.
They get a code of the same shape that verifies nothing, as an unknown account does, so the answer doesn't show who is
staff. An account sharing an email with a staff account counts too. Staff sign in with their password (app.set_password)
and 2FA. Every place that returns a demo code must call shown()."""
import secrets
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

def protected(db: Session, u: M.User | None) -> bool:
    from .perms import STAFF_ROLES
    if u is None: return True                       # no such account: nothing real to show
    if u.role in STAFF_ROLES: return True
    if not u.email: return False
    try: from .pii import email_is; same = email_is(db, u.email)       # R113: through the blind index once that is on
    except ImportError: same = M.User.email == u.email
    return db.scalar(select(M.User.id).where(same, M.User.role.in_(STAFF_ROLES)).limit(1)) is not None

def shown(db: Session, u: M.User | None, code: str) -> str:
    """The code to put in the response: the real one only for an ordinary account."""
    if not protected(db, u): return code
    while (fake := f"{secrets.randbelow(10**6):06d}") == code: pass
    return fake
