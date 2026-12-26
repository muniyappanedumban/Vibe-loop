"""HGV2-27 (vlq #178) · App-install campaigns: objective, store links, store visit vs install vs first open, install
referrer, fraud checks. Targets are "target, not guaranteed" (owner decision 3).

Campaign: objective "app_installs" with creative.androidUrl (https://play.google.com/store/apps/details?id=…) and/or
creative.iosUrl (https://apps.apple.com/…). Hush never shows ads, so these never appear there either.
  GET /ads/campaigns/{cid}/store?platform=android|ios
      needs a counted impression; records a "store" visit (once per viewer per day) and returns the store link.
      Android: the signed click id rides in the Play install referrer (referrer=vlclid%3D…) so the advertiser's app can
      send it back with the install; iOS has no referrer, so iOS installs match by hashed email/phone only.
Measured funnel: impressions → store visits (server) → installs (`app_install`) → first opens (`first_open`), the
last two reported by the advertiser (server API / app SDK) like any conversion.
Fraud checks on install events (rejected, never attributed):
  too_fast      install reported < MIN_CTIT seconds after the click (click-injection pattern)
  repeat        the same person already installed this advertiser's app (reinstalls aren't new installs)
  no_store      an attributed install with no store visit by that person for that campaign"""
from typing import Literal
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_ads as A
from .security import current_user

router = APIRouter()
INSTALL_EVENTS = ("app_install", "first_open")
MIN_CTIT = 10  # seconds between click and install below which it can't be a real download
STORES = {"androidUrl": r"^https://play\.google\.com/store/apps/details\?id=[A-Za-z0-9_.]+(&\S*)?$", "iosUrl": r"^https://apps\.apple\.com/\S+$"}
LABEL = "Target, not guaranteed: installs depend on people choosing to install."


def validate(objective: str, creative: dict):
    import re
    links = {k: creative.get(k) for k in STORES if creative.get(k)}
    for k, v in links.items():
        if not re.match(STORES[k], str(v)): raise HTTPException(400, f"{k} must be a link to the app's page in the phone's app store")
    if objective == "app_installs" and not links: raise HTTPException(400, "Add the link to your app's store page for Android, iPhone or both")

def fraud(db: Session, adv_id: str, ev: dict, user: M.User | None, cid: str | None, how: str, click_at: int | None, at: int) -> str | None:
    """Reason to reject an install / first-open event, or None."""
    if ev.get("event") not in INSTALL_EVENTS or not user: return None
    from .routes_ad_measure import AdConversion
    if ev["event"] == "app_install":
        if click_at is not None and 0 <= at - click_at < MIN_CTIT * 1000: return "too_fast"
        if db.scalar(select(AdConversion.id).where(AdConversion.advertiser_id == adv_id, AdConversion.user_id == user.id, AdConversion.event == "app_install").limit(1)): return "repeat"
        if cid and how == "click" and not db.scalar(select(A.AdEvent.id).where(A.AdEvent.campaign_id == cid, A.AdEvent.user_id == user.id, A.AdEvent.kind == "store").limit(1)):
            return "no_store"
    return None

@router.get("/ads/campaigns/{cid}/store")
def store(cid: str, platform: Literal["android", "ios"], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import day
    from .routes_ad_measure import click_id
    c = db.get(A.Campaign, cid)
    if not c or c.status != "active": raise HTTPException(404, "Campaign not active")
    url = (c.creative or {}).get("androidUrl" if platform == "android" else "iosUrl")
    if not url: raise HTTPException(404, f"No {platform} store link for this app")
    if not db.scalar(select(A.AdEvent.id).where(A.AdEvent.campaign_id == cid, A.AdEvent.user_id == u.id, A.AdEvent.kind == "impression").limit(1)):
        raise HTTPException(409, "Open the ad first")
    now = M.now_ms(); key = f"s:{cid}:{u.id}:{day(now)}"
    if not db.scalar(select(A.AdEvent.id).where(A.AdEvent.dedupe == key)):
        db.add(A.AdEvent(campaign_id=cid, user_id=u.id, kind="store", session=platform, dedupe=key, cost=0, day=day(now))); db.commit()
    from .ads_auction import trackable
    if platform == "android" and trackable(u, db):   # known adult + stored personalised-ads consent; everyone else gets the plain store link
        url += "&referrer=" + quote("vlclid=" + click_id(u.id, cid, now, c.advertiser_id), safe="")
    return {"url": url, "platform": platform, "label": LABEL}

def funnel(db: Session, c: A.Campaign) -> dict:
    from .routes_ad_measure import AdConversion
    k = dict(db.execute(select(A.AdEvent.kind, func.count()).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind.in_(("impression", "store"))).group_by(A.AdEvent.kind)).all())
    by_pf = dict(db.execute(select(A.AdEvent.session, func.count()).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "store").group_by(A.AdEvent.session)).all())
    cv = dict(db.execute(select(AdConversion.event, func.count()).where(AdConversion.campaign_id == c.id, AdConversion.event.in_(INSTALL_EVENTS)).group_by(AdConversion.event)).all())
    imp, sv, ins = k.get("impression", 0), k.get("store", 0), cv.get("app_install", 0)
    return {"impressions": imp, "storeVisits": sv, "storeVisitsByPlatform": by_pf, "installs": ins, "firstOpens": cv.get("first_open", 0),
            "storeVisitRate": round(sv / imp, 4) if imp else None, "installRate": round(ins / sv, 4) if sv else None,
            "costPerInstall": c.spent // ins if ins else None, "label": LABEL,
            "note": "Installs and first opens are reported by the advertiser's app and checked for fraud (too fast after the click, repeat installs, no store visit)."}
