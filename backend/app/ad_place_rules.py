"""Two more kinds of rule in the one check of an ad (page 99 E075; routes_ad_creatives.check). features.adsPictureArea, OFF.
  picture   too small, a very long shape, very dark; and the same word lists as the ad's text, read out of the picture by read_text.py (our own server). A picture nobody could read is said, never passed as read.
  area      staff's own list: a kind of ad, or words, that may not run in some states, with the reason. And an ad that names a state it is not shown in is looked at by staff.
  GET|PUT /admin/ads/place-rules {minSide, readWords, areas: [{category?, words, states, level, why}], reason}
No law is written here: LoopVib knows only the rules its staff wrote. The reading happens when an ad is sent for review (look), before anything is locked, and stays with the ad (creative.safety.pictures)."""
import logging, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .geo_india import STATES
from .perms import perm
from .security import audit

KEY = "adsPictureArea"
BASE["features"].setdefault(KEY, False); META.setdefault(KEY, ("glow", "vibeloop15", "normal", ["adsManager"]))
router = APIRouter(tags=["ads"]); MOD = perm("moderation"); log = logging.getLogger("vibeloop")
NAMES = {c: n for c, n, *_ in STATES}
DEFAULTS = {"minSide": 600, "readWords": True, "areas": []}
AREA = ("area_rule", "area_mismatch")
LONGEST_SHAPE, DARK = 3.0, 30      # a side three times the other; the middle light of the whole picture, 0 to 255


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, KEY) is True
def rules(db: Session) -> dict:
    r = db.get(M.KV, ("ads", "placeRules")); return {**DEFAULTS, **(r.value if r and isinstance(r.value, dict) else {})}

def _measure(path: str, read: bool) -> dict:
    from PIL import Image, ImageOps
    from . import image_limits, read_text  # noqa: F401  a picture that is too big is refused
    with Image.open(path) as i:
        w, h = i.size; g = ImageOps.exif_transpose(i).convert("L"); g.thumbnail((64, 64)); px = list(g.getdata())
    t = read_text.words(path) if read else None
    return {"w": w, "h": h, "light": round(sum(px) / max(1, len(px))), "words": None if t is None else " ".join(t.split())[:1500]}

def look(db: Session, media: list | None) -> dict:
    """{mediaId: {w, h, light, words}} of the ad's pictures. Commits first: nothing of the database is held while a picture is read. A file that can't be opened is {}."""
    from . import render
    from .routes_ad_creatives import media_url
    if not on(db): return {}
    files = [(mf.id, media_url(mf)) for m in media or [] if (mf := db.get(M.MediaFile, (m or {}).get("mediaId") or "")) and mf.kind == "image"]; read = rules(db)["readWords"]; out = {}
    db.commit()
    for mid, url in files:
        path = render.path_of(url)
        try: out[mid] = _measure(path, read) if path else {}
        except Exception: log.info("an ad picture could not be measured"); out[mid] = {}
        finally: render.release(path)
    return out

def reaches(t: dict, code: str) -> bool | None:
    """Can people of this state get the ad? None: not known from its settings (a town, a circle, PIN codes)."""
    z = t.get("zone") or {}
    if code in (z.get("excludeStates") or []): return False
    if code in (z.get("states") or []) or any(str(d).startswith(code + ":") for d in z.get("districts") or []): return True
    if z.get("pins") or any(t.get(k) for k in ("cities", "radius", "polygon", "areas", "zones")): return None
    return not (z.get("states") or z.get("districts"))

def _says(words: list[str], low: str) -> str | None: return next((w for w in words if re.search(rf"(?<!\w){re.escape(w.lower())}(?!\w)", low)), None)

def flags(db: Session, cr, c, text: str, lists: dict) -> list[dict]:
    """Added to the list of routes_ad_creatives.check: the same shape {level, code, detail}."""
    if not on(db): return []
    r = rules(db); out: list[dict] = []; seen = (cr.safety or {}).get("pictures") or {}; add = lambda level, code, detail: out.append({"level": level, "code": code, "detail": detail})  # noqa: E731
    for n, m in enumerate(cr.media or [], 1):
        p = seen.get((m or {}).get("mediaId") or "")
        if p is None:      # nobody and nothing looked at it: said, never passed as read
            if (mf := db.get(M.MediaFile, (m or {}).get("mediaId") or "")) and mf.kind == "image": add("review", "picture_not_read", f"picture {n} was not looked at; a person looks at it")
            continue
        if not p.get("w"): add("review", "picture_not_opened", f"picture {n} could not be opened"); continue
        w, h = p["w"], p["h"]
        if min(w, h) < r["minSide"]: add("review", "picture_small", f"picture {n} is {w} x {h}; {r['minSide']} on the short side looks sharp")
        if max(w, h) > LONGEST_SHAPE * min(w, h): add("review", "picture_shape", f"picture {n} is very long; its edges are cut off on a phone")
        if p.get("light", 255) < DARK: add("review", "picture_dark", f"picture {n} is very dark")
        if p.get("words") is None:
            if r["readWords"]: add("review", "picture_not_read", f"the words in picture {n} were not read; a person looks at them")
            continue
        low = p["words"].lower(); text += " " + p["words"]
        for t in lists["blockedTerms"]:
            if t.lower() in low: add("block", "picture_blocked_term", f"{t} (in picture {n})")
        for t in lists["reviewTerms"]:
            if t.lower() in low: add("review", "picture_claim_term", f"{t} (in picture {n})")
    t = c.targeting or {}; low = text.lower(); cat = str(t.get("category") or "").strip().lower()
    for a in r["areas"]:
        hit = (a.get("category") and a["category"] == cat) or _says(a.get("words") or [], low)
        if not hit: continue
        yes = [s for s in a["states"] if reaches(t, s)]; maybe = [s for s in a["states"] if reaches(t, s) is None]
        if yes: add(a["level"], "area_rule", f"{a['why']}. Leave out {', '.join(NAMES.get(s, s) for s in yes)}")
        elif maybe: add("review", "area_rule", f"{a['why']}. It may be shown in {', '.join(NAMES.get(s, s) for s in maybe)}")
    named = [s for s, n in NAMES.items() if s != "DH" and _says([n], low) and reaches(t, s) is False]
    if named: add("review", "area_mismatch", f"the ad names {', '.join(NAMES[s] for s in named)}, but it is not shown there")
    return out

def of_campaign(db: Session, c) -> list[tuple]:
    """[(ad, its area flags)] with the areas the campaign has now: they can be changed after an ad was looked at, and so can staff's rules."""
    if not on(db): return []
    from sqlalchemy import select
    from .routes_ad_creatives import AdCreative, check
    return [(cr, f) for cr in db.scalars(select(AdCreative).where(AdCreative.campaign_id == c.id, AdCreative.status.in_(("pending", "approved")))) if (f := [x for x in check(db, cr, c) if x["code"] in AREA])]

def campaign_ok(db: Session, c) -> None:
    """Asked when a campaign is sent and when staff say yes to it. A block stops it; what a person should look at is written on the ad for staff."""
    for cr, got in of_campaign(db, c):
        if bad := next((x for x in got if x["level"] == "block"), None): raise HTTPException(400, f"Change the areas of the campaign first: {bad['detail']}")
        cr.safety = {**(cr.safety or {}), "flags": [x for x in (cr.safety or {}).get("flags") or [] if x["code"] not in AREA] + got}


class AreaIn(BaseModel):
    category: str = Field(default="", max_length=30); words: list[str] = Field(default_factory=list, max_length=50); states: list[str] = Field(min_length=1, max_length=40)
    level: Literal["block", "review"] = "review"; why: str = Field(min_length=5, max_length=160)
class RulesIn(BaseModel):
    minSide: int = Field(default=600, ge=100, le=2000); readWords: bool = True; areas: list[AreaIn] = Field(default_factory=list, max_length=100); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/ads/place-rules")
def get_rules(a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from . import read_text
    from .routes_advertisers import CATEGORIES, RESTRICTED
    return {"on": on(db), "rules": rules(db), "categories": [*CATEGORIES, *RESTRICTED], "states": [{"id": c, "name": n} for c, n in NAMES.items()], "reads": read_text.languages(),
            "say": "Rules about areas are only the ones written here. Words in pictures are read by a program on our own server; without it staff look at every picture."}

@router.put("/admin/ads/place-rules")
def put_rules(b: RulesIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from .routes_advertisers import CATEGORIES, RESTRICTED
    rows = []
    for x in b.areas:
        w = [v for v in dict.fromkeys(y.strip() for y in x.words) if 2 <= len(v) <= 60]; cat = x.category.strip().lower(); st = list(dict.fromkeys(s.upper() for s in x.states))
        if not (cat or w): raise HTTPException(422, "Each area rule needs a kind of ad or some words")
        if cat and cat not in (*CATEGORIES, *RESTRICTED): raise HTTPException(422, "Pick one of the listed kinds of ad")
        if bad := [s for s in st if s not in NAMES]: raise HTTPException(422, f"Not a state: {bad[0][:10]}")
        rows.append({"category": cat, "words": w, "states": st, "level": x.level, "why": x.why.strip().rstrip(".")})
    db.merge(M.KV(ns="ads", key="placeRules", value={"minSide": b.minSide, "readWords": b.readWords, "areas": rows})); audit(db, a.handle, "ads.placeRules", f"{len(rows)} area rules: {b.reason}"[:300]); db.commit(); return get_rules(a, db)
