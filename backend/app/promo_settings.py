"""Promotion Centre master switch + kill switch + format switches (owner spec §04 §21, contract §4).
  GET/PUT /admin/promotions/settings   marketing perm, audited.
    {enabled, nonSkippable, maxNonSkipSec (1–6), nonSkipDailyCap (1–2), formats: {<format>: bool}}
  POST /admin/promotions/kill          instant emergency stop (marketing.write or ops.write), audited; never needs approval
  POST /admin/promotions/unkill        resume — needs a second person when maker-checker is on (action "policy")
/app-config → promotions {enabled, killedAt, nonSkippable, maxNonSkipSec, formats}.

While promotions are off or stopped (`live()` is false) the server serves no promotion, no in-app message, no business
ad (/ads/slot), no "From LoopVib" promo (/promos) and applies no Spark Boost; the app hides those surfaces. Announcements
with priority "security" are never affected (announce_rules.py); other announcements wait until promotions are back.

Format switches: every key in FORMATS is a format that really exists, and switching it off stops it being served —
PROMO_FORMATS for Promotion Centre items (promotions.py; "toast" covers toast_top and toast_bottom) and AD_FORMATS for
business-ad creatives (routes_ad_creatives.for_slot).
Owner decision (27 Nov, relayed by vibeloop2): non-skippable allowed only when switched on, ≤ 6 s, ≤ 2 per account per day.
Switching it on needs a second person when maker-checker is on."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm, user_perms

router = APIRouter()
MKT = perm("marketing")
PROMO_FORMATS = ("image", "video", "banner", "card", "text", "fullscreen", "toast", "popup")
AD_FORMATS = ("carousel", "blink", "flick", "click_to_chat", "lead_form", "audio", "event", "group_invite", "banner_ad", "job_ad", "product_ad", "service_ad", "collection_ad")  # image, video + text are shared with PROMO_FORMATS
OFF_UNTIL_ON = ("event", "group_invite", "banner_ad", "job_ad", "product_ad", "service_ad", "collection_ad")   # R90 (owner docs ADV §07): new ad formats start OFF; marketing turns each on here
FORMATS = PROMO_FORMATS + AD_FORMATS
DEFAULTS = {"enabled": True, "killedAt": None, "nonSkippable": False, "maxNonSkipSec": 6, "nonSkipDailyCap": 2, "eventCap": 20, "formats": {f: f not in OFF_UNTIL_ON for f in FORMATS},
            "looks": {}, "places": {}, "products": {}, "ownDirect": False, "notInterested": False, "appCheck": False, "tapResults": False}      # owner 15 Dec admin promotions: new places, each product and direct publishing start OFF (promo_plus)


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("promotions", "settings")); v = (r.value if r else None) or {}
    if not isinstance(v, dict): v = {"enabled": None}                      # a row nobody can read: no promotions
    fm = v.get("formats") if isinstance(v.get("formats"), dict) else {}
    out = {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS and k != "formats"}, "formats": {**DEFAULTS["formats"], **{k: x is True for k, x in fm.items() if k in FORMATS}}}
    out["looks"] = {k: x for k, x in (out["looks"] if isinstance(out["looks"], dict) else {}).items() if isinstance(x, bool)}
    out["places"] = {k: x for k, x in (out["places"] if isinstance(out["places"], dict) else {}).items() if isinstance(x, bool)}
    out["products"] = {k: x for k, x in (out["products"] if isinstance(out["products"], dict) else {}).items() if isinstance(x, bool)}
    return {**out, "ownDirect": out["ownDirect"] is True, "notInterested": out["notInterested"] is True, "appCheck": out["appCheck"] is True, "tapResults": out["tapResults"] is True, "enabled": out["enabled"] is True, "nonSkippable": out["nonSkippable"] is True,
            **{k: out[k] if type(out[k]) is int and lo <= out[k] <= hi else DEFAULTS[k] for k, lo, hi in (("maxNonSkipSec", 1, 6), ("nonSkipDailyCap", 1, 2), ("eventCap", 1, 20))}}

def live(db: Session) -> bool:
    from .first_release import no_ads
    s = settings(db); return not no_ads() and bool(s["enabled"]) and not s["killedAt"]

def format_on(db: Session, fmt: str) -> bool:
    """Is this format switched on? Read once per request (kept on the session) — delivery asks for every candidate."""
    f = db.info.get("promo_formats")
    if f is None: f = db.info["promo_formats"] = settings(db)["formats"]
    return bool(f.get("toast" if fmt.startswith("toast") else fmt, fmt not in OFF_UNTIL_ON))

def public(db: Session) -> dict:
    from .first_release import no_ads
    s = settings(db); return {"places": [k for k, on in s["places"].items() if on], "notInterested": s["notInterested"] is True, "appCheck": s["appCheck"], "tapResults": s["tapResults"], **{k: s[k] for k in ("enabled", "killedAt", "nonSkippable", "maxNonSkipSec", "formats")}, **({"enabled": False} if no_ads() else {})}

def _save(db: Session, s: dict):
    db.merge(M.KV(ns="promotions", key="settings", value=s)); db.info.pop("promo_formats", None)
    from .routes_config import bump
    bump(db)

@router.get("/admin/promotions/settings")
def get_settings(a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from .promo_plus import NEW_FORMATS, NEW_SURFACES
    from .promotions import SHOP_SURFACES, SURFACES
    from .routes_app_family import live as family
    from .shop_banners import PAGES, slots
    return {**settings(db), "promoFormats": list(PROMO_FORMATS), "adFormats": ["image", "video", *AD_FORMATS], "newLooks": list(NEW_FORMATS), "newPlaces": list(NEW_SURFACES), "allPlaces": [x for x in SURFACES if x != "launch" and x not in SHOP_SURFACES],      # the shop's are switched in its own desk
            "shopPlaces": [{"id": k, "name": x["name"], "surface": PAGES[x["page"]], "on": x["on"] is True} for k, x in slots(db).items()],
            "productList": [{"id": k, "name": x.get("name", k)} for k, x in family(db)["apps"].items()]}

@router.put("/admin/promotions/settings")
def put_settings(b: dict, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    s = settings(db); was_non_skip = s["nonSkippable"]
    for k, v in b.items():
        if k in ("enabled", "nonSkippable"):
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
        elif k == "maxNonSkipSec":
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 6: raise HTTPException(400, "maxNonSkipSec is 1–6 (owner cap)")
        elif k == "nonSkipDailyCap":
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 2: raise HTTPException(400, "nonSkipDailyCap is 1–2 (owner cap)")
        elif k == "eventCap":      # B16 (hardcoded audit): events of one type counted per promotion, person and day; only lower than 20, so reach can't be inflated
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 20: raise HTTPException(400, "eventCap is 1–20")
        elif k in ("ownDirect", "notInterested", "appCheck", "tapResults"):
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
        elif k in ("looks", "places", "products"):
            from .promotions import SURFACES
            from .promo_plus import NEW_FORMATS
            known = {"looks": NEW_FORMATS, "places": SURFACES}.get(k)
            if not isinstance(v, dict) or any(not isinstance(x, bool) or (known and f not in known) for f, x in v.items()): raise HTTPException(400, f"{k}: {{name: true/false}}")
            v = {**s[k], **v}
        elif k == "formats":
            if not isinstance(v, dict) or any(f not in FORMATS or not isinstance(x, bool) for f, x in v.items()): raise HTTPException(400, f"formats: {{format: true/false}} for {', '.join(FORMATS)}")
            v = {**s["formats"], **v}
        else: raise HTTPException(400, f"Unknown setting: {k}")
        s[k] = v
    if s["nonSkippable"] and not was_non_skip:
        from . import makerchecker as MC  # switching on non-skippable promotions is a policy change: second person when maker-checker is on
        if (g := MC.gate(db, a, "policy", "promotions.settings", b, 0, f"promotions settings {b}"[:300])): return g
    _save(db, s); audit(db, a.handle, "promotions.settings", str(b)[:300]); db.commit()
    return get_settings(a, db)

def _kill_perm(db: Session, a: M.User):
    if a.role == "owner": return
    p = user_perms(db, a)
    if "marketing.write" not in p and "ops.write" not in p: raise HTTPException(403, "Requires permission: marketing.write or ops.write")

class KillIn(BaseModel): reason: str = Field(default="", max_length=200)

@router.post("/admin/promotions/kill")
def kill(b: KillIn | None = None, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    """Emergency stop. One call, no approval; pressing it again changes nothing. A reason is kept in the audit log; leaving it out never delays the stop."""
    _kill_perm(db, a); s = settings(db)
    if not s["killedAt"]: s["killedAt"] = M.now_ms(); _save(db, s); audit(db, a.handle, "promotions.kill", f"{s['killedAt']} {b.reason.strip() if b else ''}".strip())
    db.commit(); return get_settings(a, db)

@router.post("/admin/promotions/unkill")
def unkill(a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    s = settings(db)
    if not s["killedAt"]: return get_settings(a, db)
    from . import makerchecker as MC
    if a.role != "owner" and not MC._executing.get() and (g := MC.stop_off(db, a, "promotions.unkill", {}, "resume promotions after the kill switch")): return g
    if (g := MC.gate(db, a, "policy", "promotions.unkill", {}, 0, "resume promotions after the kill switch")): return g   # the owner too, while maker-checker is on (as before)
    s["killedAt"] = None; _save(db, s); audit(db, a.handle, "promotions.unkill", ""); db.commit()
    return get_settings(a, db)

def _register():
    from . import makerchecker as MC
    MC.register("promotions.settings")(lambda db, p, ap: put_settings(p, ap, db))
    MC.register("promotions.unkill")(lambda db, p, ap: unkill(ap, db))
_register()
