"""Vibe Reach A01 · several brands under one advertiser (owner spec §03 "switch authorized brands without duplicate
registration"). Reuses the Promotion Centre brand directory (brands.Brand, ownership "external" = linked to an Adworks
advertiser) instead of a new table. An advertiser adds its own brands; staff still verify them (a brand isn't
"verified" because the advertiser says so). A campaign picks one of its advertiser's active brands in
creative.brandId; the Sponsored label then names that brand. Hush/Glow rules, budgets and billing stay per advertiser.
  GET  /business/brands                 this advertiser's brands
  POST /business/brands                 add {name, website?, logoUrl?}  (max MAX_BRANDS active)
  PUT  /business/brands/{id}            edit name/website/logo (not verified/ownership/advertiser)
  POST /business/brands/{id}/archive    hide it from new campaigns (running ones keep their label)
"""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .brands import Brand, bj

router = APIRouter()
MAX_BRANDS = 20
URL = r"^(https://\S{4,290})?$"

class BizBrandIn(BaseModel):
    name: str = Field(min_length=2, max_length=120); website: str = Field(default="", max_length=300, pattern=URL); logoUrl: str = Field(default="", max_length=300, pattern=r"^(https://\S{4,290}|/media/[\w.-]+)?$")

def _adv(db: Session, u: M.User):
    from .routes_advertisers import my_adv
    return my_adv(db, u)

def _mine(db: Session, adv_id: str, bid: str) -> Brand:
    b = db.get(Brand, bid)
    if not b or b.advertiser_id != adv_id or b.ownership != "external": raise HTTPException(404, "Brand not found")
    return b

def _slug(db: Session, name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "brand"; s, n = base, 1
    while db.scalar(select(Brand.id).where(Brand.slug == s)): n += 1; s = f"{base}-{n}"
    return s

@router.get("/business/brands")
def my_brands(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _adv(db, u)
    return [bj(b) for b in db.scalars(select(Brand).where(Brand.advertiser_id == a.id, Brand.ownership == "external").order_by(Brand.name))]

@router.post("/business/brands")
def add_brand(b: BizBrandIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _adv(db, u)
    n = db.scalar(select(func.count()).select_from(Brand).where(Brand.advertiser_id == a.id, Brand.status == "active")) or 0
    from .user_app import setting as _st
    mx = int(_st(db, "limits.adsMaxBrands") or MAX_BRANDS)   # R96: admin value
    from .enterprise import brand_limit
    mx = brand_limit(db, a.id) or mx      # a company has its own number
    if n >= mx: raise HTTPException(409, f"At most {mx} active brands per business")
    if db.scalar(select(Brand.id).where(Brand.advertiser_id == a.id, func.lower(Brand.name) == b.name.strip().lower(), Brand.status == "active")): raise HTTPException(409, "You already have a brand with that name")
    from .media_publish import goes_live; goes_live(db, b.logoUrl, u.id, "The logo")
    x = Brand(name=b.name.strip(), slug=_slug(db, b.name), ownership="external", advertiser_id=a.id, website=b.website, logo_url=b.logoUrl, links={}, verified=False, by=u.handle)
    db.add(x); audit(db, u.handle, "business.brand.create", f"{a.id} {x.name}"); db.commit(); return bj(x)

@router.put("/business/brands/{bid}")
def edit_brand(bid: str, b: BizBrandIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _adv(db, u); x = _mine(db, a.id, bid)
    renamed = x.name != b.name.strip()
    from .media_publish import goes_live; goes_live(db, b.logoUrl, u.id, "The logo")
    x.name, x.website, x.logo_url, x.updated_at = b.name.strip(), b.website, b.logoUrl, M.now_ms()
    if renamed: x.verified = False   # a new name needs staff verification again
    audit(db, u.handle, "business.brand.edit", f"{bid}"); db.commit(); return bj(x)

@router.post("/business/brands/{bid}/archive")
def archive_brand(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _adv(db, u); x = _mine(db, a.id, bid); x.status = "archived"; x.updated_at = M.now_ms()
    audit(db, u.handle, "business.brand.archive", bid); db.commit(); return bj(x)

def check_campaign_brand(db: Session, adv_id: str, creative: dict):
    """creative.brandId, if given, must be one of this advertiser's active brands (no borrowing another business's brand)."""
    bid = (creative or {}).get("brandId")
    if not bid: return
    b = db.get(Brand, str(bid))
    if not b or b.advertiser_id != adv_id or b.status != "active": raise HTTPException(400, "Pick one of your own active brands")

def sponsor_name(db: Session, adv, creative: dict) -> str:
    bid = (creative or {}).get("brandId")
    if bid and (b := db.get(Brand, str(bid))) and b.advertiser_id == adv.id and b.status != "archived": return b.name
    return adv.business_name if adv else ""
