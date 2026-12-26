"""Taglines (owner 19 Dec, vibeloop7). features.taglines, OFF.
  GET  /taglines?lang=en|ta|hi      every place that is on for this person: {on, rotate, lines: {place: [line, ...]}}
  GET/PUT /me/taglines {off}        the person's own off switch (Settings > Look)
  GET  /public/taglines?place=website  no sign-in, the website and store lines only; {"on": false} while off
  GET/PUT /admin/taglines           the Taglines page: each place on/off, its lines in EN/TA/HI, rotate off/daily/open,
                                    POST /admin/taglines/reset puts the old lines back
No emoji in any line. Tamil and Hindi fall back to English until the admin types them."""
import re
import time
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("taglines", False); META["taglines"] = ("both", "vibeloop7", "normal", [])
router = APIRouter(tags=["taglines"])
WRITE = perm("config")
LANGS = ("en", "ta", "hi")
ROTATE = ("off", "daily", "open")
PUBLIC = ("website", "store")          # the only places the public route gives out by name
BEFORE = ("splash", "signin", "welcome1", "welcome2", "welcome3", "loading")   # shown before sign-in (place=app)
ICONS = ("indiaFlag", "adhiyaman", "hogenakkal", "people")
DEFAULT: dict[str, list[str]] = {
    "splash": ["India's own super app", "{indiaFlag}", "Crafted in Dharmapuri"],   # owner 21 Dec: under the logo; "{indiaFlag}" draws the flag glyph, the admin may remove or move it
    "signin": ["Tap in.", "One India. One People."],
    "welcome1": ["Your vibe. Your world. One app."], "welcome2": ["Swipe less. Live more."], "welcome3": ["Built different. Born desi."],
    "loading": ["Vibe. Loop. Repeat.", "All vibes. No limits.", "Loop in. Vibe out."],
    "empty": ["Out of the loop? Not anymore."], "caughtup": ["Vibe check: passed."],
    "about": ["Small town. Big flex.", "From Dharmapuri, with swag."],
    "sharemark": ["Made on LoopVib", "Loop in. Vibe out."], "invite": ["Join the loop. Feel the vibe."],
    "website": ["Everything. Everywhere. LoopVib.", "Loop in. Vibe out."], "store": ["Loop in. Vibe out."],
    "notify": ["Stay in the loop."],
    # one line per module, on its home, empty and loading screens
    "m.glow": ["Shine your way."], "m.hush": ["Talk freely. Stay private."], "m.videos": ["Watch. Make. Go viral."],
    "m.blinks": ["Moments that vanish, memories that stay."], "m.shop": ["Shop local. Feel global."], "m.food": ["Hungry? We got you."],
    "m.quickstore": ["Need it now? Done."], "m.homeservices": ["Help at home, in a tap."], "m.lift": ["Ride together. Save together."],
    "m.parcel": ["Send it. Track it. Done."], "m.travel": ["Explore Bharat your way."], "m.map": ["Every street, every story."],
    "m.raji": ["Your personal agent, 24/7."], "m.games": ["Play. Win. Repeat."], "m.studio": ["Create like a pro."],
    "m.ads": ["Grow your brand, your way."], "m.business": ["Your shop, India's stage."], "m.wallet": ["Every rupee, in the loop."],
    "m.pets": ["Love on four legs."], "m.party": ["Better together."], "m.safety": ["Your safety, first, always."], "m.settings": ["Your app. Your rules."],
}
PLACES = tuple(DEFAULT)
# the splash tag in the person's language until the admin writes their own (other lines stay English)
LANG_DEFAULT: dict[str, dict[str, list[str]]] = {"splash": {
    "ta": ["இந்தியாவின் சொந்த சூப்பர் ஆப்", "{indiaFlag}", "தர்மபுரியில் உருவானது"], "hi": ["भारत का अपना सुपर ऐप", "{indiaFlag}", "धर्मपुरी में बना"]}}
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("settings", "taglines")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    places = v.get("places") or {}
    return {"rotate": v.get("rotate") if v.get("rotate") in ROTATE else "off",
            "places": {p: {"on": bool((places.get(p) or {}).get("on", True)), "lines": {"en": DEFAULT[p], **LANG_DEFAULT.get(p, {}), **((places.get(p) or {}).get("lines") or {})}} for p in PLACES}}

def _me_off(db: Session, uid: str) -> bool:
    r = db.get(M.KV, ("taglineMe", uid)); return bool(r is not None and isinstance(r.value, dict) and r.value.get("off"))

def _pick(lines: dict, lang: str) -> list[str]:
    return lines.get(lang) or lines.get("en") or []


@router.get("/taglines")
def mine(lang: str = Query("en", max_length=4), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "taglines") or _me_off(db, u.id): return {"on": False, "lines": {}}
    s = settings(db); lang = lang if lang in LANGS else "en"
    lines = {p: _pick(v["lines"], lang) for p, v in s["places"].items() if v["on"]}
    from .festival_looks import current      # on a festival its greeting stands first while the app loads; nothing on a day of remembrance
    if "loading" in lines and (f := current(db, u)) and not f["calm"]: lines["loading"] = [f.get("own") or f["greet"], *lines["loading"]]
    return {"on": True, "rotate": s["rotate"], "lines": lines}

class MeIn(BaseModel): off: bool

@router.get("/me/taglines")
def me_get(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"off": _me_off(db, u.id)}

@router.put("/me/taglines")
def me_put(b: MeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    row = kv_lock(db, "taglineMe", u.id, {}); row.value = {"off": b.off}; db.commit()
    return {"off": b.off}

@router.get("/public/taglines")
def public(place: str = Query("website", max_length=12), lang: str = Query("en", max_length=4), db: Session = Depends(get_db)):
    from .realtime import feature
    if place not in (*PUBLIC, "app"): raise HTTPException(404, "No such place")
    if not feature(db, None, "taglines"): return {"on": False}
    if place == "app":          # before sign-in: the splash, sign-in, welcome and loading lines only, in the asked language
        s = settings(db); lang = lang if lang in LANGS else "en"
        return {"on": True, "rotate": s["rotate"], "lines": {p: _pick(v["lines"], lang) for p, v in s["places"].items() if p in BEFORE and v["on"]}}
    v = settings(db)["places"][place]
    if not v["on"]: return {"on": False}
    return {"on": True, "lines": {k: _pick(v["lines"], k) for k in LANGS}, "icons": list(ICONS)}


# ---------------------------------------------------------------- the admin
class PlaceIn(BaseModel):
    on: bool = True; lines: dict[str, list[str]] = Field(default_factory=dict)

class TaglinesIn(BaseModel):
    rotate: str = "off"; places: dict[str, PlaceIn] = Field(default_factory=dict)

@router.get("/admin/taglines")
def admin_get(a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = settings(db)
    return {**s, "langs": list(LANGS), "rotates": list(ROTATE), "default": DEFAULT}

@router.put("/admin/taglines")
def admin_put(b: TaglinesIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if b.rotate not in ROTATE: raise HTTPException(422, "Rotate is off, daily or open")
    for p, v in b.places.items():
        if p not in PLACES: raise HTTPException(422, f"No such place: {p}")
        for k, ls in v.lines.items():
            if k not in LANGS: raise HTTPException(422, f"No such language: {k}")
            if len(ls) > 5 or any(not 1 <= len(x.strip()) <= 80 for x in ls): raise HTTPException(422, "Up to 5 lines of 1 to 80 letters")
            if any(_EMOJI.search(x) for x in ls): raise HTTPException(422, "No emoji in taglines")
    row = kv_lock(db, "settings", "taglines", {})
    row.value = {"rotate": b.rotate, "places": {p: {"on": v.on, "lines": {k: [x.strip() for x in ls] for k, ls in v.lines.items() if ls}} for p, v in b.places.items()}, "at": int(time.time() * 1000)}
    audit(db, a.handle, "taglines.save", f"rotate {b.rotate}, places {sorted(b.places)}"); db.commit()
    return admin_get(a, db)

@router.post("/admin/taglines/reset")
def admin_reset(a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    row = kv_lock(db, "settings", "taglines", {}); row.value = {"rotate": "off", "places": {}, "at": int(time.time() * 1000)}
    audit(db, a.handle, "taglines.reset", "back to the old lines"); db.commit()
    return admin_get(a, db)
