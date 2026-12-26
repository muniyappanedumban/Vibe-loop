"""v3 "Boosts": admin-created ads, shown labelled Sponsored, only for slabs (creator tiers) the admin enabled."""
import random
from typing import Literal
from fastapi import Query, APIRouter, Depends, HTTPException, Body, Header
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, require, audit
from . import config_resolver as R
from .routes_money import feature_on

router = APIRouter()
from .perms import perm
STAFF = perm("marketing")  # promos/Boosts are marketing; finance keeps read via marketing.read
SITE_PLACES = ("site_watch", "site_trending", "site_categories", "site_communities")   # one switch per website page: an ad shows on a page only when its own box is ticked
PLACES = ("feed", "explore", "settings") + SITE_PLACES  # never in Hush, calls or Vault. "settings" (the end of Control Room) and "site" (the public video website, vl9 21 Dec) have our own ads only: nobody can buy them
DEFAULT_SLABS = {"starter": {"enabled": False, "places": [], "frequency": 8}, "rising": {"enabled": True, "places": ["feed"], "frequency": 8},
                 "pro": {"enabled": False, "places": [], "frequency": 8}}

def ad_slabs(db: Session) -> dict:
    r = db.get(M.KV, ("ads", "slabs")); return r.value if r else DEFAULT_SLABS

@router.get("/ads/slot")
def slot(place: Literal["feed", "explore", "search", "settings", "flicks", "blinks", "video_pre", "video_post", "chat_list", "hush_inbox", "hush_moods", "hush_channels", "hush_directory"], lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180),
         form: Literal["mobile", "tablet", "computer"] | None = None, near: str | None = Query(None, max_length=40), q: str | None = Query(None, max_length=80),
         u: M.User = Depends(current_user), db: Session = Depends(get_db), x_app_version: str = Header(default="")):
    if near and (np := db.get(M.Post, near)) is not None and np.audience == "public" and not np.hidden: db.info["slot_topic"] = (np.interest or "").lower() or None      # the post just before: "never next to" topics (ads_reach)
    db.info["slot_query"] = (q or "").strip().lower()[:80] or None if place == "search" else None      # adKeywords: this request only, never stored; organic results never see it
    db.info["ad_form"] = form      # the kind of device, for this request only (ad_people)
    db.info["app_version"] = x_app_version[:20] or None   # R114 port: app-version targeting (ad_targeting)
    if place == "chat_list": return {"ad": None, "slab": None}  # older app builds still ask: they never get one (new builds ask hush_inbox)
    from .promo_settings import live
    if not live(db): return {"ad": None, "slab": None}  # Promotion Centre kill switch / master off
    from . import ads_free as FREE, ads_order as ORDER
    if (free_only := not feature_on(db, u, "ads")) and not FREE.serving(db, u): raise HTTPException(403, "Not enabled")      # paid ads are closed: only free ones, where they are open
    from .routes_advertisers import campaign_for_slot
    from .ads_auction import personalized
    # coarse ~1 km, used for this request only, never stored; and only for a person who agreed to personalised ads (an adult with consent on
    # record, while the admin has them on: R32). Anyone else: the point is ignored, so radius / map-area ads are never shown (vibeloop3 MED)
    # owner 4 Dec ("i need locations"): also only while the one place gate is open for this person (location_gate.allowed, vibeloop4); with no point
    # in the request, the coarse point the person agreed to keep for ads (ad_location.for_ads: its own consent, adults only, fresh only)
    from .location_gate import allowed as place_ok
    at = None
    if personalized(u, db) and place_ok(db, u):
        if lat is not None and lng is not None: at = (round(lat, 2), round(lng, 2))
        else:
            from .ad_location import for_ads as kept_point
            at = kept_point(db, u)
    # Hush: paid campaigns only, and only while the admin has that placement open (campaign_for_slot checks hush_on + known adult)
    split = ORDER.on(db) and place != "settings" and not place.startswith("hush_")      # adsOrder: our small own ads may stand between the campaigns
    if place != "settings" and (c := campaign_for_slot(db, u, place, at, free_only, True if split else None)): return c  # paid business campaigns first (own frequency/pacing rules)
    if place.startswith("hush_") or free_only: return {"ad": None, "slab": None}  # Hush: no house ads
    small = _small(db, u, place)
    if small["ad"] or not split: return small
    if c := campaign_for_slot(db, u, place, at, free_only, False): return c
    return {**small, "ad": ORDER.own_ad(db)}

def _small(db: Session, u: M.User, place: str) -> dict:
    """Our small own ads, by the person's slab."""
    slab = R.slab_for(R.followers(db, u.id), R.slabs(db)); rule = ad_slabs(db).get(slab) or {}
    if not rule.get("enabled") or place not in rule.get("places", []): return {"ad": None, "slab": slab}
    ads = [a for a in db.scalars(select(M.Ad).where(M.Ad.active == True)) if place in (a.places or [])]  # noqa: E712
    if not ads: return {"ad": None, "slab": slab}
    a = random.choice(ads); __import__("app.house_ads", fromlist=["count"]).count(a.id)   # scale: counted off the row, flushed by house_ads.flush_loop
    return {"ad": {"id": a.id, "title": a.title, "body": a.body, "cta": a.cta, "url": a.url, "sponsor": a.sponsor, "label": "Sponsored"},
            "slab": slab, "frequency": rule.get("frequency", 8)}

class AdIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[\w-]{3,40}$"); title: str = Field(min_length=1, max_length=80); body: str = Field(default="", max_length=200)
    cta: str = Field(default="Learn more", min_length=1, max_length=30); url: str = Field(pattern=r"^https://[^\s]{3,290}$"); sponsor: str = Field(min_length=1, max_length=80)
    places: list[Literal["feed", "explore", "settings"]] = Field(default_factory=lambda: ["feed"]); active: bool = True
def ad_json(a: M.Ad) -> dict:
    return {"id": a.id, "title": a.title, "body": a.body, "cta": a.cta, "url": a.url, "sponsor": a.sponsor, "places": a.places, "active": a.active, "demo": a.demo, "impressions": a.impressions + __import__("app.house_ads", fromlist=["pending"]).pending(a.id),
            "advertiserType": "house"}   # R26: admin house ads

@router.get("/admin/ads")
def admin_ads(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return [ad_json(x) for x in db.scalars(select(M.Ad).order_by(M.Ad.at))]

@router.put("/admin/ads")
def put_ads(items: list[AdIn] = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Full replace: ads missing from the list are deleted."""
    seen = {x.id: {k: v for k, v in ad_json(x).items() if k in AdIn.model_fields} for x in db.scalars(select(M.Ad))}
    if new := [it for it in items if it.active and it.model_dump() != seen.get(it.id)]:
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "publish", "house.ads", {"items": [it.model_dump() for it in items], "seen": seen, "by": a.id}, 0, f"house ads: {', '.join(x.title for x in new)}")): return g
    keep = set()
    for it in items:
        x = db.get(M.Ad, it.id) if it.id else None
        if not x: x = M.Ad(id=it.id or M.nid("ad")); db.add(x)
        x.title, x.body, x.cta, x.url, x.sponsor, x.places, x.active = it.title, it.body, it.cta, it.url, it.sponsor, list(dict.fromkeys(it.places)), it.active
        keep.add(x.id)
    db.flush()
    for x in db.scalars(select(M.Ad)):
        if x.id not in keep: db.delete(x)
    audit(db, a.handle, "ads.put", ",".join(sorted(keep))); db.commit(); return admin_ads(a, db)

def _register():
    from . import makerchecker as MC
    def do(db, p, ap):
        if {x.id: {k: v for k, v in ad_json(x).items() if k in AdIn.model_fields} for x in db.scalars(select(M.Ad))} != p["seen"]: raise HTTPException(409, "The ads were changed meanwhile. Nothing was published")
        return {"ads": len(put_ads([AdIn(**x) for x in p["items"]], MC.asker(db, p, "marketing.write"), db))}
    MC.register("house.ads")(do)
_register()

@router.get("/admin/ads/slabs")
def get_ad_slabs(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return ad_slabs(db)

@router.put("/admin/ads/slabs")
def put_ad_slabs(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    known = {s["key"] for s in R.slabs(db)}; out = {}
    for k, v in b.items():
        if k not in known: raise HTTPException(400, f"Unknown slab: {k}")
        if not isinstance(v, dict) or not isinstance(v.get("enabled"), bool): raise HTTPException(400, f"{k}: enabled must be true/false")
        pl = v.get("places", [])
        if not isinstance(pl, list) or any(p not in PLACES for p in pl): raise HTTPException(400, f"{k}: places are {", ".join(PLACES)} (no ads in Hush)")
        fq = v.get("frequency", 8)
        if not isinstance(fq, int) or not 3 <= fq <= 50: raise HTTPException(400, f"{k}: frequency must be 3–50 posts")
        out[k] = {"enabled": v["enabled"], "places": list(dict.fromkeys(pl)), "frequency": fq}
    db.merge(M.KV(ns="ads", key="slabs", value=out)); audit(db, a.handle, "ads.slabs", ",".join(f"{k}={v['enabled']}" for k, v in out.items())); db.commit(); return out
