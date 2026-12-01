"""R44 item 3: screenshot protection, per mode, honest about what a phone can do.

The admin decides per mode (user_app defaults.hush/glow.screenshotProtection): off (not offered, the default), optional (each person
chooses), always (on for everyone). The server only stores and serves the answer; the app applies it:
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


def mode(db: Session, u: M.User | None, module: str) -> str:
    from .user_app import setting
    v = setting(db, f"defaults.{module}.screenshotProtection", u)
    return v if v in ("off", "optional", "always") else "off"      # unreadable: not offered (nothing is promised that isn't kept)


def on_for(db: Session, u: M.User, module: str) -> bool:
    m = mode(db, u, module)
    if m != "optional": return m == "always"
    if module == "hush": return bool(((u.settings or {}).get("hush") or {}).get("blockScreenshots"))
    return bool(((u.social or {}).get("screenProtect") or {}).get("glow"))


@router.get("/me/screen-protection")
def get_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"hush": on_for(db, u, "hush"), "glow": on_for(db, u, "glow"), "modes": {m: mode(db, u, m) for m in ("hush", "glow")}, "limits": LIMITS}


class GlowIn(BaseModel): glow: bool


@router.put("/me/screen-protection")
def put_glow(b: GlowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if mode(db, u, "glow") != "optional": raise HTTPException(403, "Screenshot protection isn't offered for Glow right now")
    from .private_account import fresh; fresh(db, u)
    so = dict(u.social or {}); so["screenProtect"] = {**(so.get("screenProtect") or {}), "glow": b.glow}; u.social = so
    audit(db, u.handle, "screen.protect", f"glow={b.glow}"); db.commit()
    return get_mine(u, db)
