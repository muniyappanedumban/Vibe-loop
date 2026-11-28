"""Vibe Reach overview (EM-16-001 unified centre, EM-16-049 unique reach, EM-16-054 CTR, EM-16-061 campaign revenue).

One read-only view over the three systems that already exist — nothing is copied or re-modelled:
  • Adworks paid campaigns (models_ads.Campaign / AdEvent): spend recognised from valid delivery = platform ad revenue
    (GST-inclusive; invoices move GST to tax_payable — routes_ad_billing), impressions, clicks, unique reach.
  • Promotion Centre (promotions.Promotion / PromotionEvent): owned + partner brand items; serves, renders, clicks,
    dismissals, skips, distinct accounts. No revenue (own brands) — shown as null, never as 0 income.
  • Notification campaigns (campaigns.Campaign): targeted accounts and status.
Metric definitions are returned with the data. Counts are measured events, not estimates. Hush never carries ads.
Emergency stop is a separate control (PR #412 / Promotion Centre kill switch); this endpoint only reads.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models as M, models_ads as A
from .campaigns import Campaign as Notify
from .db import get_db
from .perms import perm
from .promotions import Promotion, PromotionEvent

router = APIRouter()
DAY = 86_400_000

DEFINITIONS = {
    "impressions": "Adworks: valid impressions, counted once per viewer per campaign per hour. Promotions: server-recorded serves.",
    "uniqueReach": "Distinct signed-in accounts with at least one impression (Adworks) or render (promotions) in the window.",
    "clicks": "Adworks: once per viewer per campaign per day. Promotions: click events from a device the item was served to.",
    "ctr": "clicks ÷ impressions in the same window (null when there were no impressions).",
    "revenue": "Adworks spend recognised from valid delivery in paise, GST-inclusive, before refunds; promotions and notifications earn nothing (null).",
    "watchSec": "Video promotions: seconds watched, counted in 5-second steps while the video is on screen (lower bound; capped per person per day).",
    "window": "Event times in the chosen window; campaign status is the current status.",
}


def _ctr(c: int, i: int): return round(c / i, 4) if i else None


@router.get("/admin/reach/overview")
def overview(days: int = Query(default=30, ge=1, le=366), a: M.User = Depends(perm("marketing")), db: Session = Depends(get_db)):
    since = M.now_ms() - days * DAY
    # ---- Adworks ----
    ev = {(cid, k): (n, u, cost) for cid, k, n, u, cost in db.execute(
        select(A.AdEvent.campaign_id, A.AdEvent.kind, func.count(), func.count(func.distinct(A.AdEvent.user_id)), func.coalesce(func.sum(A.AdEvent.cost), 0))
        .where(A.AdEvent.at >= since).group_by(A.AdEvent.campaign_id, A.AdEvent.kind)).all()}
    advs = {x.id: x.business_name for x in db.scalars(select(A.Advertiser))}
    ads = []
    for c in db.scalars(select(A.Campaign).order_by(A.Campaign.at.desc()).limit(500)):
        imp, reach, cost_i = ev.get((c.id, "impression"), (0, 0, 0)); clk, _, cost_c = ev.get((c.id, "click"), (0, 0, 0))
        ads.append({"system": "adworks", "id": c.id, "name": c.name, "brand": advs.get(c.advertiser_id, ""), "status": c.status,
                    "impressions": imp, "uniqueReach": reach, "clicks": clk, "ctr": _ctr(clk, imp), "revenue": int(cost_i) + int(cost_c),
                    "budget": c.budget, "spentLifetime": c.spent, "startAt": c.start_at, "endAt": c.end_at})
    # ---- Promotion Centre ----
    pe = {(pid, t): (n, u) for pid, t, n, u in db.execute(
        select(PromotionEvent.promotion_id, PromotionEvent.type, func.count(), func.count(func.distinct(PromotionEvent.user_id)))
        .where(PromotionEvent.at >= since).group_by(PromotionEvent.promotion_id, PromotionEvent.type)).all()}
    from .brands import Brand
    brands = {b.id: b.name for b in db.scalars(select(Brand))}
    promos = []
    for p in db.scalars(select(Promotion).order_by(Promotion.at.desc()).limit(500)):
        serve = pe.get((p.id, "serve"), (0, 0))[0]; render, reach = pe.get((p.id, "render"), (0, 0)); clk = pe.get((p.id, "click"), (0, 0))[0]
        shown = render or serve
        promos.append({"system": "promotion", "id": p.id, "name": p.title, "brand": brands.get(p.brand_id, ""), "status": p.status, "channel": p.channel,
                       "label": p.klass, "impressions": shown, "uniqueReach": reach or pe.get((p.id, "serve"), (0, 0))[1], "clicks": clk, "ctr": _ctr(clk, shown),
                       "dismissals": pe.get((p.id, "dismiss"), (0, 0))[0], "watchSec": pe.get((p.id, "w5"), (0, 0))[0] * 5, "skips": pe.get((p.id, "skip"), (0, 0))[0], "revenue": None})
    # ---- notification campaigns ----
    notes = [{"system": "notify", "id": n.id, "name": n.title, "brand": "VibeLoop", "status": n.status, "targeted": n.targeted, "push": n.push,
              "sentAt": n.sent_at, "revenue": None} for n in db.scalars(select(Notify).order_by(Notify.at.desc()).limit(200))]
    tot = lambda rows, k: sum((r.get(k) or 0) for r in rows)  # noqa: E731
    live_states = {"adworks": ("approved", "active"), "promotion": ("live", "scheduled"), "notify": ("scheduled", "sending")}
    return {"days": days, "definitions": DEFINITIONS,
            "totals": {"adRevenue": tot(ads, "revenue"), "adImpressions": tot(ads, "impressions"), "adClicks": tot(ads, "clicks"),
                       "adCtr": _ctr(tot(ads, "clicks"), tot(ads, "impressions")), "promoImpressions": tot(promos, "impressions"), "promoClicks": tot(promos, "clicks"),
                       "running": sum(1 for r in ads + promos + notes if r["status"] in live_states[r["system"]]),
                       "awaitingReview": sum(1 for r in ads if r["status"] == "pending") + sum(1 for r in promos if r["status"] == "in_review")},
            "adworks": ads, "promotions": promos, "notifications": notes}
