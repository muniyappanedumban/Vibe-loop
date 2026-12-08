"""R185 item 2 (owner, 8 Dec): global masters for the two sign-in methods, each ON by default. A master is a parent over the existing
switches: OFF refuses people who are not staff (staff are never locked out of the console). Released ON, so nothing changes until
an admin switches one off. Password: refused only after the password is right, so nobody learns more. Code: refused before a code is sent."""
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

for _k in ("passwordLogin", "codeLogin"):
    BASE["features"].setdefault(_k, True)
    META[_k] = ("core", "vibeloop2", "normal", [])


def _staff(u: M.User | None) -> bool:
    from .perms import STAFF_ROLES
    return u is not None and (u.role in STAFF_ROLES or getattr(u, "role", "") == "owner")


def password_off(db, u: M.User | None) -> bool:
    """True when password sign-in is switched OFF for this person (or nobody known). Staff are never refused."""
    from .realtime import feature
    return not _staff(u) and feature(db, u, "passwordLogin") is not True


def code_off(db, u: M.User | None) -> bool:
    """True when code sign-in is switched OFF. The same answer for EVERY identifier, staff included: a difference between staff and
    everyone else would let anyone find staff accounts by asking for codes. Staff keep password sign-in (password_off never refuses them)."""
    from .realtime import feature
    return feature(db, None, "codeLogin") is not True      # read for nobody: the global value, the same for every identifier (no per-account layer can tell them apart)
