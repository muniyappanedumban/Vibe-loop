"""One section for every brand (REST_23 W, 51), made from the pages that are there. Switch: features.brandDesk (OFF). No new page and no second list of brands: brands.py keeps them.

Which parts a brand has is KV brand_desk/<brand> = {parts}. A part opens its own page, and that page asks for its own right again.
  GET /admin/brand-desk              the brands this staff member may see, each with the parts they may open
  PUT /admin/brand-desk/{bid}        {parts, reason}: the parts of a brand

A brand's manager (staff_scope.brands, set in Staff access) sees only that brand. This limit always counts, also while the switch is OFF, and it is closed at first:
a page is refused until its owner says which brand its records belong to. For the owner of a page:
  @brand_page("/admin/coupons(/[^/]+)?")      path, whole
  def f(db, params, query, body) -> set       the brands a request is about (empty: refused). None: no brand in it, the lists below are narrowed
  LISTS.append((lambda: Coupon, "brand_id"))  every reading of this table leaves the other brands out
  number("income", f(db, brand_id) -> {"name", "value"})      one number on the brand's card"""
import re
from typing import Callable
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .brands import Brand
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .perms import perm, user_perms
from .security import audit

router = APIRouter(tags=["brand-desk"])
NS = "brand_desk"
BASE["features"].setdefault("brandDesk", False); META["brandDesk"] = ("admin", "vibeloop8", "normal", [])
BASE["features"].setdefault("adminMenu14", False); META["adminMenu14"] = ("admin", "vibeloop8", "normal", [])      # the same admin pages in the owner's 14 parts
# part -> (name, admin page, the right that page asks for)
PARTS = {"people": ("People", "users", "users.read"), "staff": ("Our team", "staffaccess", "security.read"), "money": ("Income and costs", "finance", "finance.read"),
         "campaigns": ("Ads", "adsdesk", "marketing.read"), "promotions": ("Promotions", "promocentre", "marketing.read"), "links": ("Promotion links", "promolinks", "marketing.read"),
         "coupons": ("Coupons", "coupons", "marketing.read"), "plans": ("Plans", "subsdesk", "finance.read"), "shop": ("Shop", "shop", "shop_stores.read"), "travel": ("Travel", "travel", "config.read"),
         "reports": ("Reports", "bi", "analytics.read"), "support": ("Help", "supportdesk", "support.read"), "websites": ("Websites", "websites", "config.read"), "settings": ("Switches", "switchdesk", "config.read")}
NUMBERS: dict[str, Callable] = {}

def number(part: str, f: Callable) -> None: NUMBERS[part] = f


# ---------------------------------------------------------------- a manager sees only their own brand
PAGES: list[tuple[re.Pattern, Callable]] = []
def brand_page(path: str):
    def add(f): PAGES.append((re.compile(path), f)); return f
    return add

def _promotion():
    from .promotions import Promotion
    return Promotion
def _link():
    from .promo_links import PromoLink
    return PromoLink
LISTS: list[tuple[Callable, str]] = [(lambda: Brand, "id"), (_promotion, "brand_id"), (_link, "brand_id")]

@brand_page("/admin/(me/permissions|brand-desk|brands|promotions/settings)")
def _open(db, p, q, body): return None
@brand_page("/admin/(brands|brand-desk)/[^/]+")
def _brand(db, p, q, body): return {p.get("bid")}
@brand_page("/admin/(promotions|promo-links)")
def _made(db, p, q, body): return {body["brandId"]} if body.get("brandId") else None
@brand_page("/admin/promotions/[^/]+(/(versions|reach|rollback|submit|approve|publish|pause|resume|archive|stop|hold|release|seen|seen.csv|publish-own|check-link))?")
def _one_promotion(db, p, q, body): P = _promotion(); return {db.scalar(select(P.brand_id).where(P.id == str(p.get("pid"))))} | ({body["brandId"]} if body.get("brandId") else set())
@brand_page("/admin/promo-links/[^/]+/[^/]+")
def _one_link(db, p, q, body): L = _link(); return {db.scalar(select(L.brand_id).where(L.id == str(p.get("lid"))))}

NO = "Your admin access covers your own brand only"
OWN_WRITES = re.compile("/admin/(promotions|promo-links)(/.*)?")      # who manages a brand and what it is stays with our own team

def only_brands(db: Session, mine: list[str], request: Request, path: str) -> None:
    """Asked for every staff request of somebody limited to some brands (staff_security.enforce_staff)."""
    path = path.rstrip("/"); writes = request.method not in ("GET", "HEAD"); body = getattr(request, "_json", None); body = body if isinstance(body, dict) else {}
    f = next((f for rx, f in PAGES if rx.fullmatch(path)), None)
    if not f or writes and f in (_open, _brand): raise HTTPException(403, NO)
    about = f(db, request.path_params, request.query_params, body); about = about if about is None else {b for b in about if b} | (set() if about else {""})
    if about is None and writes or about is not None and (not about or not about <= set(mine)): raise HTTPException(403, NO)
    if (b := request.query_params.get("brandId")) and b not in mine: raise HTTPException(403, NO)
    from sqlalchemy.orm import with_loader_criteria
    out = []
    for of, col in LISTS: m = of(); out.append(with_loader_criteria(m, getattr(m, col).in_(list(mine)), include_aliases=True))
    db.info["brand_near"] = out


# ---------------------------------------------------------------- the page
def _on(db: Session) -> None:
    from .realtime import feature
    if feature(db, None, "brandDesk") is not True: raise HTTPException(404, "Not found")

def _parts(db: Session, bid: str) -> list[str]:
    r = db.get(M.KV, (NS, bid)); return [p for p in ((r.value if r else None) or {}).get("parts") or [] if p in PARTS]

def _card(db: Session, a: M.User, b: Brand, have: set[str], limited: bool) -> dict:
    mine = [p for p in _parts(db, b.id) if PARTS[p][2] in have]
    if limited: mine = [p for p in mine if any(rx.fullmatch(f"/admin/{API.get(p, '')}") for rx, _ in PAGES)]      # a page that would refuse them isn't shown
    return {"id": b.id, **({} if limited else {"chosen": _parts(db, b.id)}), "name": b.name, "logoUrl": b.logo_url, "ownership": b.ownership, "status": b.status,
            "parts": [{"key": p, "name": PARTS[p][0], "page": PARTS[p][1], "number": NUMBERS[p](db, b.id) if p in NUMBERS else None} for p in mine]}
API = {"promotions": "promotions", "links": "promo-links"}      # part -> the address its page reads; others add theirs with the page

def _running(db: Session, bid: str) -> dict:
    P = _promotion(); return {"name": "Running now", "value": db.scalar(select(func.count()).select_from(P).where(P.brand_id == bid, P.status == "live")) or 0}
number("promotions", _running)

@router.get("/admin/brand-desk")
def desk(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    _on(db); from .staff_security import scope
    have = user_perms(db, a); mine = [] if a.role == "owner" else scope(db, a.id)["brands"]
    q = select(Brand).where(Brand.status == "active").order_by(Brand.name).limit(200)
    if mine: q = q.where(Brand.id.in_(mine))
    elif "marketing.read" not in have: raise HTTPException(403, "Requires permission: marketing.read")
    return {"items": [_card(db, a, b, have, bool(mine)) for b in db.scalars(q)], "all": [{"key": k, "name": v[0]} for k, v in PARTS.items()], "canChange": "config.write" in have and not mine}

class PartsIn(BaseModel): parts: list[str] = Field(max_length=len(PARTS)); reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/brand-desk/{bid}")
def set_parts(bid: str, b: PartsIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    _on(db); x = db.get(Brand, bid)
    if not x: raise HTTPException(404, "Brand not found")
    if bad := [p for p in b.parts if p not in PARTS]: raise HTTPException(422, f"No such part: {bad[0][:30]}")
    now = [p for p in PARTS if p in b.parts]; kv_put(db, NS, bid, {"parts": now})
    audit(db, a.handle, "brand.parts", f"{bid} {','.join(now) or '-'} {b.reason.strip()[:160]}"); db.commit()
    return _card(db, a, x, user_perms(db, a), False)
