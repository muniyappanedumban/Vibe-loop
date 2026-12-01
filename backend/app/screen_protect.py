"""R44 item 3: screenshot protection, per mode, honest about what a phone can do.

Two layers per mode (owner spec 1 Dec 21:20): the admin switch (user_app defaults.hush/glow.screenshotProtection, OFF by default) decides
whether it is offered; the person's own on/off counts only while it is. In force = admin_on AND user_on. The server stores, enforces and
serves both layers; the app applies the answer:
  - Android: FLAG_SECURE, so screenshots and screen recording come out black;
  - iPhone: nothing can block a screenshot; the app can only notice one and tell the sender (POST /messages/{mid}/screenshot exists).
Nobody is promised more than that: the words in `limits` go to the app as they are.
GET /me/screen-protection → {hush, glow, modes, limits}; PUT /me/screen-protection {glow} (Hush is in /me/hush-settings blockScreenshots)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit, current_user

router = APIRouter()
LIMITS = {"android": "Screenshots and screen recording are blocked in protected places.",
          "ios": "iPhone can't block screenshots. The other person is told when one is taken.",
          "always": "Nobody can stop a photo of a screen taken with another phone."}


from .config_resolver import BASE
BASE["features"].setdefault("screenProtection", False)     # the global master (owner spec 21:20), above the two per-mode switches


def offered(db: Session, u: M.User | None, module: str) -> bool:
    """Layer 1, the admin's: the global master AND this mode's switch. Only a plain true offers it (unreadable: not offered)."""
    from .realtime import feature
    from .user_app import setting
    if not feature(db, u, "screenProtection"): return False
    if module == "hush": return setting(db, "defaults.hush.screenshotProtection", u) is True     # literal paths: the registry scan reads them
    return setting(db, "defaults.glow.screenshotProtection", u) is True


def chosen(u: M.User, module: str) -> bool:
    """Layer 2, the person's own choice, kept even while not offered (it counts again when the admin offers it again)."""
    if module == "hush": return ((u.settings or {}).get("hush") or {}).get("blockScreenshots") is True
    return ((u.social or {}).get("screenProtect") or {}).get("glow") is True


def on_for(db: Session, u: M.User, module: str) -> bool: return offered(db, u, module) and chosen(u, module)


@router.get("/me/screen-protection")
def get_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {m: {"offered": offered(db, u, m), "mine": chosen(u, m), "inForce": on_for(db, u, m)} for m in ("hush", "glow")} | {"limits": LIMITS}


class GlowIn(BaseModel): glow: bool


@router.put("/me/screen-protection")
def put_glow(b: GlowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.glow and not offered(db, u, "glow"): raise HTTPException(403, "Screenshot protection isn't offered for Glow right now")   # off is always allowed
    from .private_account import fresh; fresh(db, u)
    so = dict(u.social or {}); so["screenProtect"] = {**(so.get("screenProtect") or {}), "glow": b.glow}; u.social = so
    audit(db, u.handle, "screen.protect", f"glow={b.glow}"); db.commit()
    return get_mine(u, db)
