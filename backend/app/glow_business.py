"""R169 section 5.2: a business's own Glow Business settings (the owner's 20), kept apart from Hush Business settings: changing one never changes
the other, nothing private becomes public and nothing public becomes private customer data by itself. features.glowBusiness (OFF): while OFF the
settings can't be read or changed, and nothing below narrows anything. A setting the business turns off is asked by the server where that part lives:
  publicVisibility      business_page.visible: the public page shows to nobody but the business's own people
  customerEnquiries     routes_company_enquiry.send refuses new enquiries
  creatorPartnerships   marketplace.create refuses new briefs
  businessDiscovery, searchEligibility  /companies lists leave it out
The rest are stored here for their screens (the app shows each part only while it is on). All start ON for the business itself (its own choice),
so switching the admin feature on changes nothing until a business decides. GET/PUT /business/glow-settings (owner or business admin), audited."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import audit, current_user

router = APIRouter(tags=["glow-business"])
BASE["features"].setdefault("glowBusiness", False); META["glowBusiness"] = ("reach", "vibeloop3", "normal", [])
NS = "glowbiz"
KEYS = ("publicIdentity", "publicProfile", "businessVerification", "publicVisibility", "businessDiscovery", "searchEligibility", "productCatalogue",
        "serviceCatalogue", "publicPromotions", "sponsoredContent", "creatorPartnerships", "businessCommunities", "businessReviews", "businessLocation",
        "businessAnalytics", "customerEnquiries", "businessNotifications", "advertisingEligibility", "businessSubscription", "publicContentManagement")
LABELS = dict(zip(KEYS, ("Public Business Identity", "Public Business Profile", "Business Verification", "Public Visibility", "Business Discovery", "Search Eligibility",
              "Product Catalogue", "Service Catalogue", "Public Promotions", "Sponsored Content", "Creator Partnerships", "Business Communities", "Business Reviews",
              "Business Location", "Business Analytics", "Customer Enquiries", "Business Notifications", "Advertising Eligibility", "Business Subscription", "Public Content Management")))


def on(db: Session) -> bool:
    from .config_resolver import resolve
    return resolve(db, None)["features"].get("glowBusiness") is True

def settings_of(db: Session, adv_id: str) -> dict:
    r = db.get(M.KV, (NS, adv_id)); v = (r.value if r else None) or {}
    return {k: v.get(k, True) is not False for k in KEYS}

def allows(db: Session, adv_id: str, key: str) -> bool:
    """For the other modules: False only when the admin feature is on and this business turned the part off."""
    return not on(db) or settings_of(db, adv_id)[key]

def _mine(db: Session, u: M.User):
    from .biz_access import role_in
    if not on(db): raise HTTPException(404, "Not available")
    a, role = role_in(db, u)
    if not a: raise HTTPException(404, "No business account — create one first")
    if role not in ("owner", "admin"): raise HTTPException(403, "Only the owner or a business administrator changes these")
    return a

@router.get("/business/glow-settings")
def get_settings(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = _mine(db, u); s = settings_of(db, a.id)
    return {"settings": [{"key": k, "label": LABELS[k], "on": s[k]} for k in KEYS], "note": "Glow only. Your Hush Business settings are separate and don't change with these."}

@router.put("/business/glow-settings")
def put_settings(b: dict, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    a = _mine(db, u)
    if not isinstance(b, dict) or not b or any(k not in KEYS or not isinstance(v, bool) for k, v in b.items()): raise HTTPException(400, f"Settings are true/false for: {', '.join(KEYS)}")
    r = kv_lock(db, NS, a.id); before = settings_of(db, a.id); r.value = {**(r.value or {}), **b}
    audit(db, u.handle, "glow_business.settings", ", ".join(f"{k} {before[k]}->{v}" for k, v in b.items() if before[k] != v)[:300]); db.commit()
    return get_settings(u, db)


@router.get("/business/plan-tiers")
def plan_tiers(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R169 §7: Business Starter, Growth, Pro, Enterprise and the Advertiser Plan, each with the plan staff put there or none. features.businessPlans (OFF)."""
    from . import business_plans as BP
    if not BP.on(db, u): raise HTTPException(404, "Not available")
    return {"tiers": BP.tiers(db, u), "note": "Prices, trials, renewals and what each includes are set by VibeLoop staff. Nothing starts or is charged by itself."}
