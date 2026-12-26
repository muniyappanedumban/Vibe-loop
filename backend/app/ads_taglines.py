"""The list of ready taglines (owner 26 Dec, ads text §7): six groups that staff write and people pick from, always free to change. adsTaglineIdeas, OFF.
  GET /ads/taglines?group=             GET|PUT /admin/ads/taglines
RAJI writes more from one sentence (raji_ads.py); this is the only list. A line is checked like the words of an ad when staff save it."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import ads_sets as SETS, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import current_user

KEY, NAME = "adsTaglineIdeas", "taglines"
BASE["features"].setdefault(KEY, False); META[KEY] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads-taglines"]); READ, WRITE = perm("adreview"), perm("config")
NAMES = {"brand": "Brand", "product": "Product", "business": "Business", "creator": "Creator", "offers": "Offers", "app": "App and website"}
LINES = {"brand": ["Discover something better", "Make your brand stand out", "Your brand, more visible", "Get noticed. Grow faster"],
         "product": ["Discover your next favourite", "Quality worth discovering", "Find what you need", "Explore more. Choose better"],
         "business": ["Grow your business", "Reach more people", "Put your business in the spotlight", "Your business deserves more visibility"],
         "creator": ["Create. Promote. Grow", "Let your creativity reach further", "Your content deserves an audience"],
         "offers": ["Discover exclusive offers", "Limited-time special offers", "Explore more for less", "Don't miss what's new"],
         "app": ["Discover more", "Explore. Connect. Experience", "Everything starts with discovery"]}
Group = Literal[tuple(NAMES)]      # type: ignore[valid-type]


def groups(db: Session) -> list[dict]:
    v = SETS.load(db, NAME, LINES); return [{"id": k, "name": n, "lines": v[k]} for k, n in NAMES.items()]

@router.get("/ads/taglines")
def list_lines(group: Group | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, KEY) is not True: raise HTTPException(404, "Not found")
    return {"groups": [g for g in groups(db) if group in (None, g["id"]) and g["lines"]]}


class ListIn(SETS.Saved): groups: dict[Group, list[str]]

def _page(db: Session) -> dict:
    from .realtime import feature
    p = SETS.page(db, NAME, LINES); p.pop("settings"); return {**p, "on": feature(db, None, KEY) is True, "groups": groups(db)}

@router.get("/admin/ads/taglines")
def get_list(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _page(db)

@router.put("/admin/ads/taglines")
def put_list(b: ListIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .ads_words import refuse
    out = {}
    for k in NAMES:
        ls = list(dict.fromkeys(" ".join(str(x).split()) for x in b.groups.get(k, []) if str(x).strip()))
        if len(ls) > 60: raise HTTPException(400, f"{NAMES[k]}: at most 60 lines")
        if long := next((x for x in ls if len(x) > 80), None): raise HTTPException(400, f"{NAMES[k]}: at most 80 letters: “{long[:60]}”")
        for x in ls: refuse(db, {"tagline": x})
        out[k] = ls
    SETS.save(db, a, NAME, LINES, out, b); return _page(db)
