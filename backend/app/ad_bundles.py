"""Ad bundles (features.adBundles, OFF; the plan of 25 Nov, owner's list of old wishes): several places for an ad, some days and one price, put together by staff.

A bundle only fills in the campaign form. The price is the campaign's whole budget: the same draft, checks, review, ad wallet and limits as any other
campaign, and never more than that is spent. No reach or number of views is promised. A bundle without a price isn't offered.

  GET /business/ad-bundles            what this business may choose now
  GET/PUT /admin/ads/bundles          the list (staff: marketing); the PUT says what it saw, so two people don't overwrite each other"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("adBundles", False); META.setdefault("adBundles", ("ads", "vibeloop8", "normal", ["adsManager"]))
NS, KEY = "ad_bundles", "all"
router = APIRouter(tags=["ads"]); STAFF = perm("marketing")

class Bundle(BaseModel):
    name: str = Field(min_length=2, max_length=60); line: str = Field(default="", max_length=140); placements: list[str] = Field(min_length=1, max_length=9)
    days: int = Field(ge=1, le=365); price: int | None = Field(default=None, ge=100, le=1_000_000_000); on: bool = False      # price: paise, nothing filled in
class BundlesIn(BaseModel): items: list[Bundle] = Field(max_length=50); seen: int = Field(ge=0)

def _all(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); return r.value if r and isinstance(r.value, dict) else {"items": [], "n": 0}

def _places() -> tuple:
    from typing import get_args
    from .routes_advertisers import CampaignIn
    return get_args(get_args(CampaignIn.model_fields["placements"].annotation)[0])

@router.get("/business/ad-bundles")
def offered(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_advertisers import my_adv, policy
    if not feature(db, u, "adBundles"): raise HTTPException(404, "Not available")
    my_adv(db, u); p = policy(db); open_ = set(p.get("placements") or ())
    return {"items": [{k: b[k] for k in ("name", "line", "placements", "days", "price")} for b in _all(db)["items"]
                      if b.get("on") and b.get("price") and b["price"] >= int(p.get("minBudget") or 0) and set(b["placements"]) <= open_]}

@router.get("/admin/ads/bundles")
def staff_list(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    v = _all(db); return {"items": v["items"], "seen": v["n"], "places": list(_places())}

@router.put("/admin/ads/bundles")
def staff_put(b: BundlesIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    known = set(_places())
    for x in b.items:
        if set(x.placements) - known or len(set(x.placements)) != len(x.placements): raise HTTPException(400, f"{x.name}: choose places from the list, each once")
        if x.price is not None and x.price % 100: raise HTTPException(400, f"{x.name}: the price is whole rupees")
        if x.on and x.price is None: raise HTTPException(400, f"{x.name}: give it a price before you switch it on")
    r = kv_lock(db, NS, KEY, {"items": [], "n": 0})
    if int((r.value or {}).get("n", 0)) != b.seen: raise HTTPException(409, "Somebody else changed the bundles. Load them again")
    r.value = {"items": [x.model_dump() for x in b.items], "n": b.seen + 1}
    audit(db, a.handle, "ads.bundles", f"{len(b.items)} bundles, {sum(x.on for x in b.items)} on"); db.commit(); return staff_list(a, db)
