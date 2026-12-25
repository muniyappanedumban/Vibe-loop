"""R132 screen 59, "Blocked content: what is never allowed" (R127). A read-only staff page: the fixed rules beside what this server really
does about each one now, so the page never claims a check that isn't running. The rules are code: no setting can switch one off.
  GET /admin/safety/now     (moderation)   404 while features.safetyRules is OFF (default)"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import resolve
from .db import get_db
from .perms import perm

router = APIRouter(tags=["safety-now"])
# key, rule, the approved plan's action on a match (R132 prototype). "now" is worked out below, from the running system.
RULES = (
    ("adult", "18+ sexual content or nudity", "Block before posting, warn the person"),
    ("child", "Child sexual abuse material", "Block, keep evidence, report to the authorities, suspend"),
    ("terror", "Terrorism or violent extremism", "Block, alert staff at once, report to the authorities"),
    ("goods", "Illegal goods (drugs, weapons)", "Block, warn; the second time, suspend"),
    ("gambling", "Gambling or betting", "Block, warn"),
    ("hate", "Hate and threats", "Hide, send to review"),
)


def status(db: Session) -> dict:
    from .routes_advertisers import RESTRICTED
    from .routes_integrations import get_config
    from .routes_trust import ua
    cfg = get_config(db, "scanner"); hold = bool(ua(db, "safety.scanUploads"))
    scanner = bool(hold and cfg and cfg.get("enabled"))
    known = db.scalar(select(func.count()).select_from(M.BlockedHash)) if ua(db, "safety.hashBlocklist") else 0
    rows = []
    for key, rule, plan in RULES:
        now = []
        if known: now.append("Known bad files are refused")
        if scanner: now.append("New uploads are checked by the scanner" + ("; a child-safety match also alerts staff" if key == "child" else ""))
        elif hold: now.append("New uploads wait for staff to check them")
        now.append("People can report it")
        rows.append({"key": key, "rule": rule, "plan": plan, "now": now, "automatic": scanner})
    gaps = []
    if not hold: gaps.append("New photos and videos are not checked before others see them.")
    elif not scanner: gaps.append("No scanner is connected: every new upload waits for a person.")
    gaps.append("Text is not checked automatically, and the server cannot read end-to-end encrypted Hush messages.")
    if "gambling" in RESTRICTED: gaps.append("Ads: the gambling category can still be approved by staff, for adults only.")
    return {"rules": rows, "knownFiles": known, "scanner": scanner, "uploadsHeld": hold, "gaps": gaps}


@router.get("/admin/safety/now")
def safety_rules(a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    from .turn_on import is_on
    if not is_on(resolve(db, a), "safetyRules"): raise HTTPException(404, "Safety rules page is turned off")
    return status(db)
