"""What a new account starts with, from the admin's "defaults for new accounts". Only at the moment it is made: an existing account's values are its own.
A saved value that makes nothing narrower than today changes nothing; what can't be read counts as today's."""
from sqlalchemy.orm import Session
from . import models as M

FADE = {"1h": 3600, "24h": 86400, "7d": 604800}

def _ask(db: Session, path: str):
    from .user_app import setting
    try: return setting(db, path)
    except Exception: return None   # a damaged setting never stops a sign-up

def apply_defaults(db: Session, u: M.User) -> None:
    """After apply_age: what protects a teen is never made wider here."""
    from .short_id import on_new_account; on_new_account(db, u)      # R138 A: an ID from the start while features.short_id is ON
    p, hush = dict(u.profile or {}), {}
    if _ask(db, "defaults.glow.privateProfile") is True: p["social_private"] = True
    who = _ask(db, "defaults.hush.whoCanMessage")
    if who in ("friends", "nobody"): p["who_can_message"] = who
    if _ask(db, "defaults.hush.readReceipts") is False: p["chat_read_receipts"] = False
    if _ask(db, "defaults.hush.lastSeen") in ("friends", "nobody"): u.last_seen_visible = False   # there is one switch for everybody: the narrower of the two
    if _ask(db, "defaults.hush.typing") is False: hush["typingVisible"] = False
    if sec := FADE.get(x if isinstance(x := _ask(db, "defaults.hush.fadeTimer"), str) else ""): hush["defaultFadeSec"] = sec
    u.profile = p
    if hush: u.settings = {**(u.settings or {}), "hush": {**((u.settings or {}).get("hush") or {}), **hush}}

def may_sign_up(db: Session, birth: str | None) -> int | None:
    """The same door for every way in: the kill switch, the admin's switch, the age. Returns the age."""
    from fastapi import HTTPException
    from .routes_trust import check_age
    from .user_app import setting
    from .v2common import kill_on
    if kill_on(db, "signups"): raise HTTPException(503, "Sign-ups are paused by the platform (kill switch)")
    if not setting(db, "access.signupOpen"): raise HTTPException(403, "Sign-ups are closed right now")
    return check_age(db, birth)
