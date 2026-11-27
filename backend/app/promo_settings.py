"""Promotion Centre master switch + kill switch + format switches (owner spec §21, contract §4).
  GET/PUT /admin/promotions/settings   marketing perm, audited.
    {enabled, nonSkippable, maxNonSkipSec (1–6), nonSkipDailyCap (1–2), formats: {<format>: bool}}
  POST /admin/promotions/kill          instant emergency stop (any marketing or ops staff), audited; never needs approval
  POST /admin/promotions/unkill        resume — four-eyes when maker-checker is on
/app-config → promotions {enabled, killedAt, nonSkippable, maxNonSkipSec, formats}. When killed (or disabled) the app hides
every promo/ad surface and the server serves none; announcements with priority "security" are never affected.
Owner decision (27 Nov, relayed by vibeloop2): non-skippable allowed only when switched on, ≤ 6 s, ≤ 2 per account per day."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm, user_perms

router = APIRouter()
MKT = perm("marketing")
FORMATS = ("image", "video", "carousel", "blink", "banner", "card", "link", "text", "audio", "qr", "lead", "event", "app_install", "toast", "popup", "fullscreen")
DEFAULTS = {"enabled": True, "killedAt": None, "nonSkippable": False, "maxNonSkipSec": 6, "nonSkipDailyCap": 2, "formats": {f: True for f in FORMATS}}


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("promotions", "settings")); v = (r.value if r else None) or {}
    return {**DEFAULTS, **v, "formats": {**DEFAULTS["formats"], **(v.get("formats") or {})}}

def live(db: Session) -> bool:
    s = settings(db); return bool(s["enabled"]) and not s["killedAt"]

def public(db: Session) -> dict:
    s = settings(db); return {k: s[k] for k in ("enabled", "killedAt", "nonSkippable", "maxNonSkipSec", "formats")}

def _save(db, s):
    db.merge(M.KV(ns="promotions", key="settings", value=s))
    from .routes_config import bump
    bump(db)

@router.get("/admin/promotions/settings")
def get_settings(a: M.User = Depends(MKT), db: Session = Depends(get_db)): return settings(db)

@router.put("/admin/promotions/settings")
def put_settings(b: dict, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    s = settings(db); cur = dict(s)
    for k, v in b.items():
        if k in ("enabled", "nonSkippable"):
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
        elif k == "maxNonSkipSec":
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 6: raise HTTPException(400, "maxNonSkipSec is 1–6 (owner cap)")
        elif k == "nonSkipDailyCap":
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 2: raise HTTPException(400, "nonSkipDailyCap is 1–2 (owner cap)")
        elif k == "formats":
            if not isinstance(v, dict) or any(f not in FORMATS or not isinstance(x, bool) for f, x in v.items()): raise HTTPException(400, f"formats: {{format: bool}} for {FORMATS}")
            v = {**s["formats"], **v}
        else: raise HTTPException(400, f"Unknown setting: {k}")
        s[k] = v
    if s["nonSkippable"] and not cur["nonSkippable"]:
        from . import makerchecker as MC  # turning on non-skippable ads is four-eyes when maker-checker is on
        if (g := MC.gate(db, a, "commission", "promotions.settings", b, 0, f"promotions settings {b}")): return g
    _save(db, s); audit(db, a.handle, "promotions.settings", str(b)[:300]); db.commit(); return s

def _kill_perm(db, a: M.User):
    if a.role == "owner": return
    p = user_perms(db, a)
    if "marketing.write" not in p and "ops.write" not in p: raise HTTPException(403, "Requires marketing.write or ops.write")

@router.post("/admin/promotions/kill")
def kill(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    _kill_perm(db, a); s = settings(db)
    if not s["killedAt"]: s["killedAt"] = M.now_ms(); _save(db, s)
    audit(db, a.handle, "promotions.kill", str(s["killedAt"])); db.commit(); return s

@router.post("/admin/promotions/unkill")
def unkill(a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    s = settings(db)
    if not s["killedAt"]: return s
    from . import makerchecker as MC
    if (g := MC.gate(db, a, "commission", "promotions.unkill", {}, 0, "resume promotions after kill switch")): return g
    s["killedAt"] = None; _save(db, s); audit(db, a.handle, "promotions.unkill", ""); db.commit(); return s

def _register():
    from . import makerchecker as MC
    MC.register("promotions.settings")(lambda db, p, ap: put_settings(p, ap, db))
    MC.register("promotions.unkill")(lambda db, p, ap: unkill(ap, db))
_register()
