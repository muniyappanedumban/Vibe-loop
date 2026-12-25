"""R90 (owner docs ADV §07/§14, ENT §05/§12): Ads Manager goals, results per goal, admin-set packages and the campaign archive.
Goals (CampaignIn.objective): reach · engagement · profile_visits · clicks · video_views · leads · followers · app_installs · events.
Results are counted only from what LoopVib actually measures; a goal we cannot measure yet says so ("measured": false) instead
of showing a number:
  reach / impressions / clicks / video_views ← AdEvent (impression, click, view)
  leads        ← lead conversions attributed to this campaign (routes_ad_measure, privacy-safe matching; teens never matched)
  app_installs ← "app_install" conversions attributed to this campaign (needs the advertiser's measurement key / pixel)
  followers    ← new follows of the advertiser's own account by people who saw this campaign, after they first saw it
  events       ← not measured yet (no event-RSVP ad format): measured false
Packages: the admin sets them in ads policy "packages" [{id, name, price (paise), days, objective, impressions?}] — nothing is
invented here; with none set the list is empty. Choosing one makes an ordinary fixed-price DRAFT campaign (the usual review,
wallet and approval rules apply).
Archive: completed / cancelled / rejected campaigns can be archived (hidden from the main list, kept for reports and invoices) and
brought back. Pay-per-install / per-action billing (CPI/CPA) is NOT built: it needs conversion trust and fraud review first."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .db import get_db
from .security import audit, current_user

router = APIRouter(tags=["ads-goals"])
OBJECTIVES = ("reach", "engagement", "profile_visits", "clicks", "video_views", "leads", "followers", "app_installs", "events", "discovery", "enquiries", "creator_promo", "subscriptions",
              "sales", "conversions", "products", "app_engagement", "store_visits", "local", "word_link")      # R191: OFF until the admin offers each (NEW_GOALS)
NEW_GOALS = OBJECTIVES[9:]      # R169 owner's list: OFF until the admin offers each (policy goalsOn). word_link also needs its switch, commentLinkAds (routes_advertisers._goals_off)
ARCHIVABLE = ("completed", "cancelled", "rejected")
LABEL = {"reach": "People reached", "engagement": "Taps", "profile_visits": "Taps", "clicks": "Taps", "video_views": "Video views",
         "leads": "Leads", "followers": "New followers", "app_installs": "App installs", "events": "Event sign-ups",
         "discovery": "Item views", "enquiries": "Enquiries", "creator_promo": "New followers", "subscriptions": "Subscriptions",
         "sales": "Purchases", "conversions": "Conversions", "products": "Item views", "app_engagement": "App opens", "store_visits": "Store visits", "local": "People reached nearby", "word_link": "Links sent"}


def goals_off(p: dict) -> list:
    """The goals not offered now: what the admin switched off, and every new goal the admin hasn't offered yet."""
    on = set(p.get("goalsOn") or []); off = set(p.get("goalsOff") or []) | {g for g in NEW_GOALS if g not in on}
    return [g for g in OBJECTIVES if g in off]


def check_packages(v) -> list:
    if not isinstance(v, list) or len(v) > 30: raise HTTPException(400, "packages: a list of at most 30")
    seen = set()
    for x in v:
        if not isinstance(x, dict) or set(x) - {"id", "name", "price", "days", "objective", "impressions"}: raise HTTPException(400, "packages: {id, name, price, days, objective, impressions?}")
        if not re.fullmatch(r"[a-z0-9-]{2,30}", str(x.get("id", ""))) or x["id"] in seen: raise HTTPException(400, "packages: unique id (a-z, 0-9, -)")
        seen.add(x["id"])
        if not isinstance(x.get("name"), str) or not 2 <= len(x["name"]) <= 60: raise HTTPException(400, "packages: name 2–60 characters")
        for k, lo, hi in (("price", 100, 100_000_000), ("days", 1, 90)):
            if not isinstance(x.get(k), int) or isinstance(x[k], bool) or not lo <= x[k] <= hi: raise HTTPException(400, f"packages: {k} {lo}–{hi}")
        if x.get("objective") not in OBJECTIVES: raise HTTPException(400, "packages: objective must be one of the goals")
        if "impressions" in x and (not isinstance(x["impressions"], int) or not 0 < x["impressions"] <= 100_000_000): raise HTTPException(400, "packages: impressions must be a positive number")
    return v


def results(db: Session, c) -> dict:
    from .routes_ad_measure import AdConversion
    ev = dict(db.execute(select(A.AdEvent.kind, func.count()).where(A.AdEvent.campaign_id == c.id).group_by(A.AdEvent.kind)).all())
    reach = db.scalar(select(func.count(func.distinct(A.AdEvent.user_id))).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "impression")) or 0
    conv = lambda e: db.scalar(select(func.count()).select_from(AdConversion).where(AdConversion.campaign_id == c.id, AdConversion.event == e, AdConversion.attribution != "none")) or 0  # noqa: E731
    o = c.objective if c.objective in OBJECTIVES else "reach"; measured, n = True, None
    words = __import__("app.word_link", fromlist=["x"]).ad_counts(db, c.id, c.post_id) if o == "word_link" else None      # commentLinkAds: counts only
    if o == "reach": n = reach
    elif words: n = words["sent"]
    elif o in ("engagement", "profile_visits", "clicks"): n = ev.get("click", 0)
    elif o == "video_views": n = ev.get("view", 0)
    elif o == "leads": n = conv("lead")
    elif o == "app_installs": n = conv("app_install")
    elif o == "discovery": n = ev.get("click", 0)        # taps that open the item (product, collection ads) or the link
    elif o == "enquiries": n = ev.get("chat", 0) + conv("lead")      # a chat opened from the ad ("Message us") or a lead form sent
    elif o == "subscriptions": n = conv("subscribe")              # reported with the advertiser's measurement key, as app installs
    elif o == "sales": n = conv("purchase")                       # R191: from the advertiser's measurement (purchase events)
    elif o == "conversions": n = db.scalar(select(func.count()).select_from(AdConversion).where(AdConversion.campaign_id == c.id, AdConversion.attribution != "none", AdConversion.event != "signup_off")) or 0
    elif o == "products": n = ev.get("click", 0)                  # taps that open the item, as discovery
    elif o == "app_engagement": n = conv("first_open")
    elif o == "local": n = reach                                  # location-targeted reach (targeting does the "local")
    elif o == "events" and __import__("app.ads_money", fromlist=["x"]).on(db, "adsEventJoin"): n = conv("signup")      # "I'll be there" on the ad, or sign-ups the business reports
    elif o in ("followers", "creator_promo"):
        adv = db.get(A.Advertiser, c.advertiser_id)
        first = select(A.AdEvent.user_id, func.min(A.AdEvent.at).label("t")).where(A.AdEvent.campaign_id == c.id, A.AdEvent.kind == "impression").group_by(A.AdEvent.user_id).subquery()
        n = db.scalar(select(func.count()).select_from(M.Edge).join(first, first.c.user_id == M.Edge.user_id)
                      .where(M.Edge.kind == "follow", M.Edge.target == adv.owner_id, M.Edge.at >= first.c.t)) or 0 if adv else 0
    else: measured = False
    spent = int(c.spent or 0)
    # Return on ad spend (module 37.3): only what the business itself reported as the value of results linked to this ad; nothing reported = not measured.
    got = int(db.scalar(select(func.coalesce(func.sum(AdConversion.value), 0)).where(AdConversion.campaign_id == c.id, AdConversion.attribution != "none")) or 0)
    return {"valuePaise": got or None, "returnOnSpend": round(got / spent, 2) if got and spent else None, "objective": o, "label": LABEL[o], "measured": measured, "count": n, "costPer": (spent // n) if (measured and n) else None,
            "impressions": ev.get("impression", 0), "reach": reach, "clicks": ev.get("click", 0), "views": ev.get("view", 0), "spent": spent,
            **({"words": words} if words else {}), "note": None if measured else "Not measured yet: LoopVib can't count this result for ads today."}


@router.get("/business/campaigns/{cid}/results")
def get_results(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import owned_campaign
    from .ad_numbers import result
    _, c = owned_campaign(db, u, cid); return result(db, c, results(db, c))


@router.get("/business/packages")
def packages(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import policy
    return {"items": policy(db).get("packages") or []}


class FromPackage(BaseModel):
    key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{8,60}$")
    packageId: str = Field(pattern=r"^[a-z0-9-]{2,30}$")
    name: str = Field(min_length=2, max_length=120)
    postId: str | None = Field(default=None, max_length=40)
    creative: dict = Field(default_factory=dict)
    startAt: int = Field(ge=0)
    targeting: dict = Field(default_factory=dict)
    placements: list[str] = Field(default_factory=lambda: ["feed"], min_length=1, max_length=8)


@router.post("/business/campaigns/from-package")
def from_package(b: FromPackage, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import policy, CampaignIn, create_campaign
    p = next((x for x in (policy(db).get("packages") or []) if x["id"] == b.packageId), None)
    if not p: raise HTTPException(404, "No such package")
    cin = CampaignIn(key=b.key, name=b.name, objective=p["objective"], postId=b.postId, creative=b.creative, pricing="fixed", budget=p["price"],
                     startAt=b.startAt, endAt=b.startAt + p["days"] * 86_400_000, targeting=b.targeting, placements=b.placements)
    out = create_campaign(cin, u, db)
    c = db.get(A.Campaign, out["id"]); c.creative = {**(c.creative or {}), "package": {"id": p["id"], "name": p["name"]}}
    audit(db, u.handle, "campaign.package", f"{c.id} {p['id']} {p['price']}"); db.commit()
    from .routes_advertisers import cmp_json
    return cmp_json(c)


@router.post("/business/campaigns/{cid}/archive")
def archive(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import owned_campaign, cmp_json
    _, c = owned_campaign(db, u, cid)
    if c.status not in ARCHIVABLE: raise HTTPException(409, "Only finished, cancelled or rejected campaigns can be archived")
    db.merge(M.KV(ns="adarch", key=c.id, value={"was": c.status, "at": M.now_ms()})); c.status = "archived"
    audit(db, u.handle, "campaign.archive", c.id); db.commit(); return cmp_json(c)


@router.post("/business/campaigns/{cid}/unarchive")
def unarchive(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import owned_campaign, cmp_json
    _, c = owned_campaign(db, u, cid)
    if c.status != "archived": raise HTTPException(409, "This campaign isn't archived")
    r = db.get(M.KV, ("adarch", c.id)); c.status = ((r.value if r else None) or {}).get("was", "completed")
    if r: db.delete(r)
    audit(db, u.handle, "campaign.unarchive", c.id); db.commit(); return cmp_json(c)
