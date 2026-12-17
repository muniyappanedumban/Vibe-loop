"""LoopVib Business: the one master switch and the one way in (owner 14 Dec: "admin off = completely off in the app; admin on = shown to
users; then each user on or off"). features.loopvibBusiness, OFF.
The master is a dependency of every business part, so the switch system itself turns them all off while it is off: their routes refuse and
the app, which reads the same resolved switches, shows none of them. Nothing is copied here: GET /business/home only lists the parts that
exist, each with its own switch's answer and the screen that already serves it.
A person's own choice: PUT /business/me {on}. Off hides the Business entry for them and this hub answers "off"; it never switches anything
on that the admin has off."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import current_user
from . import hush_business, glow_business, biz_tools, biz_inbox, biz_shop, rji_biz      # noqa: F401  their switches must be registered before the master is added to them

MASTER = "loopvibBusiness"
BASE["features"].setdefault(MASTER, False); META[MASTER] = ("business", "vibeloop10", "medium", [])
# id -> (name, what it is, its switch, the screen that serves it)
PARTS = {
    "page": ("Business profile", "Your public page, hours and contact", "businessPage", "BusinessHome"),
    "glow": ("Glow Business", "Public settings, community and plan", "glowBusiness", "GlowBusiness"),
    "hush": ("Hush Business", "Private business card, offers and groups", "hushBusiness", "HushBusiness"),
    "chatTools": ("Business chat tools", "Greeting, away message, quick replies, labels", "bizCatalog", "BizChatTools"),
    "inbox": ("Shared inbox", "Your team answers customer chats", "bizInbox", "BizInbox"),
    "raji": ("RAJI for business", "Descriptions, reply drafts, brief and makers", "rajiBusiness", "RajiBusiness"),
    "customers": ("Customers", "People who wrote to you, and who is still waiting", "bizCustomers", "BusinessCustomers"),      # step 4 (business_more.py)
    "requests": ("One Tap requests", "What customers ask your shop for, and what your shop takes", "oneTap", "OneTapShop"),      # onetap_requests.py: shown while one of its kinds is on
    "reviews": ("Reviews", "What people say about your business, and your answers", "bizReviews", "BusinessReviews"),
    "vehicles": ("Vehicles for rent", "Add bikes, autos and cars people can rent from you", "shopVehicles", "ShopVehicles"),      # shop_vehicles.py
    "numbers": ("Numbers", "Profile visits and button taps, as counts", "bizNumbers", "BusinessNumbers"),
    "visits": ("Shop visits", "A code at the counter shows which ad brought people in, as counts", "bizQrVisits", "ShopVisits"),      # biz_visits.py
    "winback": ("Come back offer", "An offer for old customers who agreed to hear from you", "bizWinBack", "WinBack"),      # biz_winback.py
    "week": ("My week", "Posts, ads, messages and banners of one week, and who must still say yes", "bizWeek", "BusinessWeek"),      # biz_week.py
    "plans": ("Message plan", "One message for customers who agreed, at a time, after a second person's yes", "bizMessagePlan", "MessagePlans"),      # biz_plan.py
    "suppliers": ("Suppliers", "Who you buy from, and what they bring", "bizSuppliers", "BusinessSuppliers"),      # biz_extra.py
    "places": ("Places", "Branches, warehouses and offices, with what is kept there", "bizPlaces", "BusinessPlaces"),      # biz_extra.py
    "stamps": ("Stamp card", "A card your regular customers fill, for a reward you choose", "bizStampCard", "BusinessStampCard"),      # row 15 (biz_stamps.py)
}
UNDER = ("businessPage", "glowBusiness", "hushBusiness", "bizCatalog", "bizInbox", "bizBroadcast", "bizPay", "bizWebhooks", "bizBooking", "businessPlans", "businessAppeals", "rajiBusiness")
for _k in UNDER:
    _m = META.get(_k)
    if _m and MASTER not in _m[3]: META[_k] = (_m[0], _m[1], _m[2], [*_m[3], MASTER])

router = APIRouter(tags=["business"])


def mine(db: Session, uid: str) -> bool:
    r = db.get(M.KV, ("rji", f"settings:{uid}")); v = (r.value if r else None) or {}
    return v.get("business") is not False

@router.get("/business/home")
def home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, MASTER) is not True: raise HTTPException(404, "Not available")
    from .onetap_requests import kinds_on
    own = mine(db, u.id); asks = own and bool(kinds_on(db, u))
    return {"on": own, "parts": [{"id": i, "name": n, "sub": s, "open": screen, "on": own and feature(db, u, sw) is True and (i != "requests" or asks)} for i, (n, s, sw, screen) in PARTS.items()] if own else [],
            "note": None if own else "You switched Business off. Switch it on to see your business tools."}

class MeIn(BaseModel):
    on: bool

@router.put("/business/me")
def put_me(b: MeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, MASTER) is not True: raise HTTPException(404, "Not available")
    r = kv_lock(db, "rji", f"settings:{u.id}", {}); v = dict(r.value or {}); v["business"] = b.on; r.value = v; db.commit()
    return {"on": b.on}
