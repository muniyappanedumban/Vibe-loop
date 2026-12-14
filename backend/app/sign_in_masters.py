"""R185 item 2 (owner, 8 Dec): global masters for the two sign-in methods, each ON by default. A master is a parent over the existing
switches: OFF refuses people who are not staff (staff are never locked out of the console). Released ON, so nothing changes until
an admin switches one off. Password: refused only after the password is right, so nobody learns more. Code: refused before a code is sent."""
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

for _k in ("passwordLogin", "codeLogin", "smsCodeLogin", "emailCodeLogin"):      # the last two (owner 14 Dec): the SMS code and the email code each have their own switch under codeLogin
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


def ways_on(db) -> dict:
    """The sign-in ways as the admin set them, for everybody: SMS code, email code, Google, password."""
    from .realtime import feature
    from .routes_integrations import get_config
    code = feature(db, None, "codeLogin") is True; g = get_config(db, "googleSignIn") or {}
    return {"sms": code and feature(db, None, "smsCodeLogin") is True, "email": code and feature(db, None, "emailCodeLogin") is True,
            "google": bool(g.get("enabled") and g.get("clientIds")), "password": feature(db, None, "passwordLogin") is True}

def way_off(db, way: str) -> bool:
    """True when this way (sms | email) is switched OFF. The same for every identifier. One way always stays open:
    with every way switched off, the SMS code still works and the error log says so."""
    w = ways_on(db)
    if w.get(way): return False
    if not any(w.values()) and way == "sms":
        import logging; logging.getLogger("vibeloop.otp").error("every sign-in way is switched OFF: the SMS code stays open so nobody is locked out. Turn one way ON in the admin panel")
        return False
    return True

WAY_WORDS = {"sms": "SMS code sign-in is switched off right now. Use your email code or Google.", "email": "Email code sign-in is switched off right now. Use your mobile number or Google."}
def need_way(db, way: str) -> None:
    from fastapi import HTTPException
    if way_off(db, way): raise HTTPException(403, WAY_WORDS[way])
