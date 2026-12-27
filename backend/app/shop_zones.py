"""A store's own area for Quick (owner 16 Dec, "Where I sell Quick"; part of shopQuick, OFF): around the store up to its km, the PIN codes it adds, and its Quick hours.
The admin's widest area for a city, a state or everyone is quickMostKm ("All times in one place"); nobody goes past it, also not with a PIN code. settings of the store: quickPins, quickHours."""
from sqlalchemy.orm import Session
from fastapi import HTTPException
from datetime import datetime
import re
from . import models as M, models_shop as S, shop_base as B

TOO_FAR = "Your address is too far for Quick"      # one sentence: shop_cart.reach_of knows the address, not the hour, is the reason
PINS = 50; B.NUMBERS.update({"quickMostKm": (30, 1, 100, "Quick: the widest area of a store, in km")})
def check(v: dict) -> None:
    p, h = v.get("quickPins"), v.get("quickHours")
    if p is not None and (not isinstance(p, list) or len(p) > PINS or any(not isinstance(x, str) or not re.fullmatch(r"[1-9]\d{5}", x) for x in p)): raise HTTPException(422, f"PIN codes: 6 digits each, at most {PINS}")
    if h is not None and (not isinstance(h, list) or len(h) not in (0, 2) or any(B._minute(x) is None for x in h) or (len(h) == 2 and h[0] == h[1])): raise HTTPException(422, "Quick hours: a start and an end, like 09:00 and 21:00")
def staff_on(db: Session, s: S.ShopStore) -> bool:
    from . import shop_admin as SA
    return SA.live(db, "shopStoreArea") and SA.open_at(db, "shopStoreArea", s.state_code or None, s.district or None, s.id)
def area(db: Session, s: S.ShopStore) -> dict:
    """How far this store's Quick goes: what staff set for it (shopStoreArea, OFF; shop_place), else what the store says itself."""
    own = s.settings or {}; v = own.get("staffArea")
    if isinstance(v, dict) and v.get("km") and staff_on(db, s): return {"km": v["km"], "pins": v.get("pins") or [], "staff": True}
    return {"km": s.quick_km or 3, "pins": own.get("quickPins") or [], "staff": False}
def why_not(db: Session, s: S.ShopStore, at: dict, at_ms: int | None = None) -> str | None:
    """None: Quick reaches this address now."""
    own = s.settings or {}; zone = area(db, s); far = B.km(at.get("lat"), at.get("lng"), s.lat, s.lng); pin = str(at.get("pin") or ""); listed = bool(pin) and pin in zone["pins"]
    if far is None and not listed: return "Add your address first"
    if far is not None and far > B.rule(db, "quickMostKm", store=s) or not listed and far > zone["km"]: return TOO_FAR
    if len(h := own.get("quickHours") or []) == 2:
        t = datetime.fromtimestamp((at_ms or M.now_ms()) / 1000, B.IST); n = t.hour * 60 + t.minute; a, b = B._minute(h[0]), B._minute(h[1])
        if not (a <= n < b if a < b else n >= a or n < b): return f"Quick is open from {h[0]} to {h[1]}"
    return None
