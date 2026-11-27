"""Promotion Centre · Brand directory (owner spec §03, gap map #213). Unlimited brands; each promotion will carry a
brand_id. Ownership: own (VibeLoop / Dendo brands) · partner · external (linked to an Adworks advertiser — reused, not
duplicated). When a brand has assigned admins, only they (and the owner) create or change its promotions (promotions.py). Marketing perm; every change audited.
  GET  /admin/brands?q&status            list (+ per-brand promotion counts once promotions carry brand_id)
  POST /admin/brands                     create
  PUT  /admin/brands/{id}                edit
  POST /admin/brands/{id}/archive|restore
  PUT  /admin/brands/{id}/admins         {userIds: [...]}  staff accounts only
  GET  /brands/{id}                      public card: name, logo, verified (for "Sponsored by …" labels)"""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, BigInteger, Boolean, Text, select, or_, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit
from .perms import perm, STAFF_ROLES

router = APIRouter()
MKT = perm("marketing")


class Brand(Base):
    __tablename__ = "brands"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("brd"))
    name: Mapped[str] = mapped_column(String(120)); slug: Mapped[str] = mapped_column(String(60), unique=True)
    ownership: Mapped[str] = mapped_column(String(10))  # own | partner | external
    advertiser_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    website: Mapped[str] = mapped_column(String(300), default=""); logo_url: Mapped[str] = mapped_column(String(300), default="")
    links: Mapped[dict] = mapped_column(__import__("sqlalchemy").JSON, default=dict)
    verified: Mapped[bool] = mapped_column(Boolean, default=False); status: Mapped[str] = mapped_column(String(10), default="active", index=True)
    admins: Mapped[list] = mapped_column(__import__("sqlalchemy").JSON, default=list)
    notes: Mapped[str] = mapped_column(Text, default=""); by: Mapped[str] = mapped_column(String(120), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); updated_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def bj(b: Brand) -> dict:
    return {"id": b.id, "name": b.name, "slug": b.slug, "ownership": b.ownership, "advertiserId": b.advertiser_id, "website": b.website, "logoUrl": b.logo_url,
            "links": b.links or {}, "verified": b.verified, "status": b.status, "admins": b.admins or [], "notes": b.notes, "at": b.at, "updatedAt": b.updated_at}

def slugify(s: str) -> str: return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "brand"

class BrandIn(BaseModel):
    name: str = Field(min_length=2, max_length=120); ownership: str = Field(pattern="^(own|partner|external)$")
    advertiserId: str | None = Field(default=None, max_length=40)
    website: str = Field(default="", max_length=300, pattern=r"^(https://.*)?$"); logoUrl: str = Field(default="", max_length=300, pattern=r"^(https://.*|/media/[\w.-]+)?$")
    links: dict[str, str] = Field(default_factory=dict); verified: bool = False; notes: str = Field(default="", max_length=2000)

def _apply(db: Session, b: Brand, x: BrandIn):
    if x.ownership == "external":
        from .models_ads import Advertiser
        if not x.advertiserId or not db.get(Advertiser, x.advertiserId): raise HTTPException(400, "External brands link to an Adworks advertiser (advertiserId)")
    elif x.advertiserId: raise HTTPException(400, "Only external brands link to an advertiser")
    if len(x.links) > 10 or any(not k.isalnum() or len(k) > 20 or not v.startswith("https://") or len(v) > 300 for k, v in x.links.items()): raise HTTPException(400, "links: up to 10 {name: https URL}")
    b.name, b.ownership, b.advertiser_id, b.website, b.logo_url, b.links, b.verified, b.notes = x.name.strip(), x.ownership, x.advertiserId, x.website, x.logoUrl, x.links, x.verified, x.notes
    b.updated_at = M.now_ms()

def _get(db, bid) -> Brand:
    b = db.get(Brand, bid)
    if not b: raise HTTPException(404, "Brand not found")
    return b

@router.get("/admin/brands")
def list_brands(q: str | None = Query(None, max_length=80), status: str | None = Query("active", pattern="^(active|archived)$"), a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    s = select(Brand).order_by(Brand.name)
    if status: s = s.where(Brand.status == status)
    if q: s = s.where(or_(Brand.name.ilike(f"%{q}%"), Brand.slug == q.lower()))
    return [bj(b) for b in db.scalars(s.limit(1000))]

@router.post("/admin/brands")
def create(x: BrandIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    base = slugify(x.name); slug, n = base, 2
    while db.scalar(select(Brand.id).where(Brand.slug == slug)): slug = f"{base}-{n}"[:60]; n += 1
    b = Brand(slug=slug, by=a.handle); _apply(db, b, x); db.add(b); db.flush()
    audit(db, a.handle, "brand.create", f"{b.id} {b.name} {b.ownership}"); db.commit(); return bj(b)

@router.put("/admin/brands/{bid}")
def edit(bid: str, x: BrandIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    b = _get(db, bid)
    if (b.ownership == "own") != (x.ownership == "own"):
        # "From VibeLoop" vs "Partner"/"Sponsored" labels follow the brand's ownership, so it can't flip under running promotions
        from .promotions import Promotion
        n = db.scalar(select(func.count()).select_from(Promotion).where(Promotion.brand_id == b.id, Promotion.status.in_(("in_review", "approved", "live", "paused", "on_hold")))) or 0
        if n: raise HTTPException(409, f"{n} promotion{'s' if n != 1 else ''} of this brand are running or in review — stop them before changing who owns the brand")
    _apply(db, b, x); audit(db, a.handle, "brand.edit", f"{b.id} {b.name}"); db.commit(); return bj(b)

@router.post("/admin/brands/{bid}/{action}")
def archive(bid: str, action: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    if action not in ("archive", "restore"): raise HTTPException(404, "Unknown action")
    b = _get(db, bid); b.status = "archived" if action == "archive" else "active"; b.updated_at = M.now_ms()
    audit(db, a.handle, f"brand.{action}", b.id); db.commit(); return bj(b)

class AdminsIn(BaseModel): userIds: list[str] = Field(default_factory=list, max_length=50)

@router.put("/admin/brands/{bid}/admins")
def set_admins(bid: str, x: AdminsIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    b = _get(db, bid)
    for uid in x.userIds:
        u = db.get(M.User, uid)
        if not u or (u.role not in STAFF_ROLES and u.role != "owner"): raise HTTPException(400, f"{uid} isn't a staff account")
    b.admins = sorted(set(x.userIds)); b.updated_at = M.now_ms(); audit(db, a.handle, "brand.admins", f"{b.id} {b.admins}"); db.commit(); return bj(b)

@router.get("/brands/{bid}")
def public_card(bid: str, db: Session = Depends(get_db)):
    b = db.get(Brand, bid)
    if not b or b.status != "active": raise HTTPException(404, "Brand not found")
    return {"id": b.id, "name": b.name, "logoUrl": b.logo_url, "verified": b.verified, "ownership": b.ownership}
