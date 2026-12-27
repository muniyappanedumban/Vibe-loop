"""A store as a place: four gaps of the booking list of 27 Dec (section 4), five switches, all OFF. It only adds to what the shop has.

shopDineKinds     a store can open as a restaurant or a cafe with tables (shop_kinds_start.STORES; food licence as for a kitchen). Tables are booked with shopBookings and dineIn, as before.
shopGallery       pictures of the store beside its logo and wide picture. The most is the admin's number galleryMost; staff can take pictures away on the Sellers desk.
shopStoreStars    the store's own stars on its page and for its owner, from the reviews of its products (shop_view.Look.store_stars; needs shopReviews).
shopHomeBookings  the store's first page says how many bookings wait for an answer, how many come today, and which is next. No name of the customer: that is on the page of bookings.
shopStoreArea     staff set how far Quick goes for one store, in km and PIN codes. It counts instead of the store's own area (shop_zones.area); the admin's widest area stays the limit."""
import re
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_zones as Z
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop"]); BK = S.ShopBooking; LIVE = ("asked", "yes"); MAX = 30
for _k, _v in {"shopDineKinds": ("Restaurants and cafes", "A store can open as a restaurant or a cafe with tables. It needs a food licence.", "Who sells"),
               "shopGallery": ("Pictures of the store", "A store shows more pictures of itself on its page. You choose how many, and staff can take them away.", "Who sells"),
               "shopStoreStars": ("Stars of a store", "People see the stars of a store on its page, made from the reviews of its products.", "Who sells"),
               "shopHomeBookings": ("Bookings on the first page", "A store sees on its first page which bookings wait, how many come today and which is next.", "Who sells"),
               "shopStoreArea": ("Delivery area set by staff", "Staff set the km and PIN codes for the quick orders of one store. The store sees it and cannot change it.", "Ways to deliver")}.items():
    SA.PARTS.setdefault(_k, _v); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop14", "normal", [SA.MASTER]))
B.NUMBERS["galleryMost"] = (10, 1, MAX, "Pictures of a store on its page, at most")


# ---------------------------------------------------------------- pictures
def pictures(s: S.ShopStore) -> list[str]: return [x for x in B.choices(s).get("gallery") or [] if isinstance(x, str)]
def _most(db: Session, s: S.ShopStore) -> int: return B.rule(db, "galleryMost", store=s) or 10

@router.get("/shop/stores/{sid}/place")
def get_place(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the store's people see beside its details: its pictures, and the area staff set. A part that is off is not there."""
    s = B.store_of(db, u, sid, "manager"); a = Z.area(db, s)
    return {"gallery": {"items": pictures(s), "most": _most(db, s)} if B.on(db, u, "shopGallery", s) else None, "area": {"km": a["km"], "pins": a["pins"]} if a["staff"] else None}

class GalleryIn(BaseModel): urls: list[str] = Field(max_length=MAX)
@router.put("/shop/stores/{sid}/gallery")
def put_gallery(sid: str, b: GalleryIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "manager", lock=True); B.need(db, u, "shopGallery", s); had = pictures(s); urls = list(dict.fromkeys(b.urls)); most = _most(db, s)
    if s.state in ("blocked", "closed"): raise HTTPException(409, "This store can't be changed now")
    if len(urls) > most and not set(urls) <= set(had): raise HTTPException(400, f"At most {most} pictures")      # a smaller number later takes nothing away, and fewer can always be kept
    if any(re.search(r"\.(mp4|mov|webm|m4v|m3u8)($|\?)", x, re.I) for x in urls if x not in had): raise HTTPException(422, "Only pictures")
    B.files(db, u, urls, MAX, had); s.settings = {**(s.settings or {}), "gallery": urls}; audit(db, u.handle, "shop.store.gallery", sid); db.commit(); return {"gallery": {"items": urls, "most": most}}

def shown(db: Session, u: M.User, s: S.ShopStore, look) -> dict:
    """For the public page of a store (routes_shop.store)."""
    p = pictures(s) if B.on(db, u, "shopGallery", s) else []; st = look.store_stars(s) if B.on(db, u, "shopStoreStars", s) else None
    return {**({"gallery": p[:_most(db, s)]} if p else {}), **({"stars": st} if st else {})}


# ---------------------------------------------------------------- the store's first page
def today(db: Session, u: M.User, s: S.ShopStore, role: str) -> dict:
    out: dict = {}
    if B.on(db, u, "shopStoreStars", s):
        from .shop_view import Look
        if st := Look(db, u).store_stars(s): out["stars"] = st
    if role in ("owner", "manager", "orders") and B.on(db, u, "shopHomeBookings", s) and B.on(db, u, "shopBookings", s):
        now = M.now_ms(); start = int(datetime.fromtimestamp(now / 1000, B.IST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000); mine = (BK.store_id == s.id,)
        count = lambda *w: db.scalar(select(func.count()).select_from(BK).where(*mine, *w)) or 0  # noqa: E731
        n = db.scalar(select(BK).where(*mine, BK.state == "yes", BK.from_at >= now).order_by(BK.from_at, BK.id).limit(1))
        out["bookings"] = {"asked": count(BK.state == "asked", BK.from_at >= now), "today": count(BK.state.in_(LIVE), BK.from_at >= start, BK.from_at < start + B.DAY), "next": {"id": n.id, "what": n.what, "at": n.from_at, "people": n.people} if n else None}
    return out


# ---------------------------------------------------------------- staff, on the Sellers desk
def facts(db: Session, s: S.ShopStore) -> list[list]:
    a = Z.area(db, s); return [["Area for quick orders, set by staff", "It counts instead of the store's own", f"{a['km']} km" + (f", and {', '.join(a['pins'])}" if a["pins"] else "")]] if a["staff"] else []

def gallery(db: Session, s: S.ShopStore) -> list[str]: return pictures(s) if SA.live(db, "shopGallery") else []

def buttons(db: Session, s: S.ShopStore) -> list[dict]:
    from .shop_paper_rules import _f
    if s.state == "closed": return []
    out = []; a = Z.area(db, s)
    if Z.staff_on(db, s):
        out.append({"key": "area", "name": "Change the area for quick orders" if a["staff"] else "Set the area for quick orders", "fields": [_f("km", "How many km", "number", True, "1 to 100. The widest area of the place stays the limit", a["km"]), _f("pins", "Also these PIN codes", note=f"With commas, at most {Z.PINS}", value=", ".join(a["pins"]) or None)]})
        if a["staff"]: out.append({"key": "area_out", "name": "Let the store set its own area"})
    if p := gallery(db, s): out.append({"key": "pictures_out", "name": "Take pictures away", "fields": [_f("which", "Which pictures", must=True, note=f"Numbers with commas, 1 to {len(p)}, or all")]})
    return out

ACTS = ("area", "area_out", "pictures_out")
def act(db: Session, s: S.ShopStore, action: str, reason: str, v: dict) -> dict:
    """The row is held FOR UPDATE by shop_desks.seller_do; the desk writes the audit and keeps the reason."""
    if not any(b["key"] == action for b in buttons(db, s)): raise HTTPException(409, "This isn't there any more. Open the store again")
    own = dict(s.settings or {})
    if action == "pictures_out":
        p, said = pictures(s), str(v.get("which") or "").strip().lower(); got = set(range(1, len(p) + 1)) if said == "all" else {int(x) for x in re.split(r"[\s,]+", said) if re.fullmatch(r"\d{1,3}", x)}
        if not got or max(got) > len(p) or min(got) < 1 or (said != "all" and re.sub(r"[\d\s,]", "", said)): raise HTTPException(422, f"Write numbers from 1 to {len(p)}, or all")
        s.settings = {**own, "gallery": [x for i, x in enumerate(p, 1) if i not in got]}; B.tell(db, s.owner_id, "Pictures of your store were taken away", f"{s.name}: {reason}", "ShopStoreSettings", s.id); return {"said": f"Taken away: {len(got)}"}
    if action == "area_out": own.pop("staffArea", None); s.settings = own; B.tell(db, s.owner_id, "You set your own area again", s.name, "ShopStoreSettings", s.id); return {"said": "The store's own area counts again"}
    km, pins = v.get("km"), list(dict.fromkeys(x for x in re.split(r"[\s,]+", str(v.get("pins") or "")) if x))
    if isinstance(km, bool) or not isinstance(km, int) or not 1 <= km <= 100: raise HTTPException(422, "Km: 1 to 100")
    Z.check({"quickPins": pins}); s.settings = {**own, "staffArea": {"km": km, "pins": pins}}
    B.tell(db, s.owner_id, "The area for your quick orders was set", f"{s.name}: {km} km" + (f" and {len(pins)} PIN codes" if pins else ""), "ShopStoreSettings", s.id); return {"said": "The area counts from now"}
