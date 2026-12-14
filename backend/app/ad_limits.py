"""Owner 12 Dec (vl4-adsprice, vibeloop1's defaults): two checks before a campaign is sent for review or resumed.
1. Per person: features.adsPerson (ON by default, so nothing changes). Staff switch it OFF for one person, a region or a role
   with the existing per-person feature overrides; that person then cannot send or resume campaigns.
2. KYC spend limit: ads policy kycFreeMonthly {region: paise}; default India ₹10,000 a calendar month (India time). Above it the
   owner's PAN must be verified in KYC (payouts.CreatorKyc) before ads run. Drafts and the quote are never blocked by this."""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M

KYC_FREE_DEFAULT = {"IN": 1_000_000}
COUNTED = ("pending", "approved", "active", "completed", "paused")


def person_open(db: Session, u: M.User) -> None:
    from .realtime import feature
    if feature(db, u, "adsPerson") is False: raise HTTPException(403, "Advertising is switched off for your account. Contact support.")


def check_kyc_limits(v) -> dict:
    if not isinstance(v, dict) or len(v) > 50: raise HTTPException(400, "kycFreeMonthly: a map of region code to paise")
    for k, x in v.items():
        if not isinstance(k, str) or not (len(k) == 2 and k.isupper()): raise HTTPException(400, "kycFreeMonthly: region codes like IN")
        if not isinstance(x, int) or isinstance(x, bool) or not 0 <= x <= 10_000_000_000: raise HTTPException(400, "kycFreeMonthly: paise, 0 or more")
    return v


def monthly_free(pol: dict, region: str = "IN") -> int:
    return int({**KYC_FREE_DEFAULT, **(pol.get("kycFreeMonthly") or {})}.get(region, KYC_FREE_DEFAULT["IN"]))


def kyc_open(db: Session, adv, c, pol: dict) -> None:
    from . import models_ads as A
    from .payouts import CreatorKyc
    from .routes_advertisers import month_range
    lo, hi, _ = month_range(None)
    other = db.scalar(select(func.coalesce(func.sum(A.Campaign.budget), 0)).where(A.Campaign.advertiser_id == adv.id, A.Campaign.id != c.id,
                                                                              A.Campaign.status.in_(COUNTED), A.Campaign.start_at >= lo, A.Campaign.start_at < hi)) or 0
    free = monthly_free(pol)
    if int(other) + int(c.budget) <= free: return
    k = db.get(CreatorKyc, adv.owner_id)
    if k and k.status == "verified": return
    raise HTTPException(403, f"This ad takes your ads this month above ₹{free / 100:,.0f}. Add your PAN first. Your ad is saved as a draft.")
