"""R186 Learn Route ads: a campaign that promotes one checked Learn Route listing (OFF: learnRouteAds and, where it is made, learnRouteAdsWeb or learnRouteAdsMobile).

  GET /business/learn-route/listings     the checked listings of this business, for the campaign form

Rules, all on the server:
- A business can only advertise a listing that staff named it for (listing.business, set on the Learn Route desk). Nobody promotes somebody else's place.
- It is an ordinary campaign: the same review, wallet, limits, targeting and "Sponsored" label. Only creative.learnRouteId is added, and the ad opens the listing.
- It is shown only to people who may open that listing right now: off, taken away, changed and not checked again, or not for their area means no ad and no charge.
- Glow places only; never in Hush."""
from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from . import models as M, routes_learn_route as LR
from .db import get_db
from .security import current_user

router = APIRouter(tags=["learn-route"])
MADE_IN = {"web": "learnRouteAdsWeb", "android": "learnRouteAdsMobile", "ios": "learnRouteAdsMobile"}


def _ads_on(db: Session, u: M.User | None) -> bool: return LR._on(db, u, "learnRoute") and LR._on(db, u, "learnRouteAds")


def live(db: Session, lid: str, adv_id: str) -> dict | None:
    """The listing, while staff have it checked and shown and named this business for it."""
    r = db.get(M.KV, (LR.NS, f"l:{str(lid)[:40]}")); l = (r.value or {}) if r else {}
    return l if l and l.get("business") == adv_id and l.get("status") == "verified" and l.get("published") else None


def check(db: Session, a, cr: dict, ctype: str, places: list) -> None:
    """Called for every new or changed campaign (routes_advertisers.validate_campaign)."""
    lid = cr.get("learnRouteId")
    if lid is None: return
    u = db.get(M.User, a.owner_id)
    if not (_ads_on(db, u) and (LR._on(db, u, "learnRouteAdsWeb") or LR._on(db, u, "learnRouteAdsMobile"))): raise HTTPException(400, "Learn Route ads aren't available yet")
    if not isinstance(lid, str) or not live(db, lid, a.id): raise HTTPException(400, "Pick one of your own checked Learn Route listings")
    if ctype != "profile_promotion": raise HTTPException(400, "Pick a post or a Learn Route listing, not both")
    if any(str(p).startswith("hush") for p in places): raise HTTPException(400, "A Learn Route ad runs in Glow only")


def for_viewer(db: Session, u: M.User, c, place: str) -> dict | None:
    """{id, name} of the promoted listing if this person may open it now; None: the ad is not for them."""
    if place.startswith("hush") or not (_ads_on(db, u) and LR._on(db, u, "learnRouteMobile")): return None
    l = live(db, (c.creative or {})["learnRouteId"], c.advertiser_id)
    return {"id": l["id"], "name": l["name"]} if l and LR._shown(db, u, l, {x["id"]: x for x in LR._cats(db)}) else None


@router.get("/business/learn-route/listings")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db), x_platform: str = Header(default="")):
    key = MADE_IN.get(x_platform.lower())
    if not key or not (_ads_on(db, u) and LR._on(db, u, key)): raise HTTPException(404, "Not found")
    from .routes_advertisers import my_adv
    a = my_adv(db, u); got = [l for r in LR._listing_rows(db) if (l := live(db, (r.value or {}).get("id") or "", a.id))]
    return {"items": [{"id": l["id"], "name": l["name"], "kind": l["kind"], "address": l.get("address", "")} for l in sorted(got, key=lambda x: x["name"].lower())]}
