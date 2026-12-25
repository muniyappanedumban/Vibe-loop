"""R170 "why didn't this ad show" (vibeloop5 bg): for one campaign, one viewer and one placement, the first condition that stops delivery,
in the R170 precedence order (legal/safety > global stops > the campaign and its business > schedule and budget > the viewer's targeting and the
placement > what staff approved > which pool the placement serves > the auction). One "no" is enough; nothing later can lift it.
Read-only: it asks the same functions delivery asks (routes_advertisers.would_run / eligible, ad_seen.same, ad_pools.serves, ads_auction),
charges nothing and writes nothing but an audit line. Staff only (moderation, like the auction preview on StaffTools).

  GET /admin/ads/why?campaignId=&userId=&place=feed  → {shows, stoppedAt: null | {step, why}, steps: [{step, ok, why}]}"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from . import models_ads as A
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["ads"])
MOD = perm("moderation")


def explain(db: Session, c: A.Campaign, u: M.User, place: str, now: int) -> list[dict]:
    from . import routes_advertisers as R, ad_seen as SEEN, ad_pools as AP, ads_auction as AU
    from .reach_stop import stopped
    adv = db.get(A.Advertiser, c.advertiser_id)
    cat = (c.targeting or {}).get("category")
    steps: list[tuple[str, bool, str]] = [
        ("legal", not R.prohibited(cat), f"The category '{cat}' may not be advertised."),
        ("globalStop", not stopped(db), "Vibe Reach is stopped for everybody (emergency stop)."),
        ("campaign", c.status in ("approved", "active"), f"The campaign is '{c.status}', not approved or running."),
        ("business", bool(adv) and adv.status not in R.HOLD.OFF, f"The business is '{adv.status if adv else 'gone'}' and may not advertise now."),
        ("schedule", c.start_at <= now < c.end_at, "Outside the campaign's dates."),
        ("budgetOrWallet", R.would_run(db, c, now), "The budget is used up, or the wallet can't cover a fixed-price campaign."),
        ("placeOpen", place in R.open_places(R.policy(db)), "This place is closed for ads (Reach control, Ad switches)."),
        ("viewerAndPlacement", R.eligible(db, u, c, place, now), "This person or this placement isn't targeted (age, area, language, interests, placement switch, their own ad choices or blocks)."),
        ("approvedVersion", SEEN.same(db, c), "The ad changed after staff approved it; it waits for a new review."),
        ("pool", not AP.on(db) or AP.serves(db, place, AP.is_house(db, c)), f"This placement doesn't serve {'house' if AP.on(db) and AP.is_house(db, c) else 'external'} campaigns."),
    ]
    out = [{"step": s, "ok": ok, "why": None if ok else why} for s, ok, why in steps]
    if not all(x["ok"] for x in out):
        return out
    cfg = R.auction_cfg(db); b, floor, least = AU.at_time(db, c, now, cfg); p_ctr, p_view = AU.rates(db, c.id, cfg); e = AU.ecpm(b, p_ctr, p_view)
    auction = [
        ("bidMinimum", b.max_bid >= least, "The bid is under today's minimum for its kind."),
        ("frequency", not AU.freq_capped(db, c, b, u, cfg, now), "This person has seen it as often as the frequency limit allows today."),
        ("canPay", not AU.cant_pay(db, c, b, now), "There isn't enough money left for one more result."),
        ("pacing", not AU.paced_out(db, c, b, now), "Today's budget is spread across the day; it is ahead of the clock."),
        ("floor", e >= floor, "Its expected value per thousand views is under the floor price."),
    ]
    return out + [{"step": s, "ok": ok, "why": None if ok else why} for s, ok, why in auction]


@router.get("/admin/ads/why")
def why(campaignId: str, userId: str, place: str = "feed", a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    c = db.get(A.Campaign, campaignId); u = db.get(M.User, userId)
    if not c or not u: raise HTTPException(404, "No such campaign or person")
    db.info["gender_untold"] = True
    steps = explain(db, c, u, place, M.now_ms())
    first = next((x for x in steps if not x["ok"]), None)
    audit(db, a.handle, "ads.why", f"{campaignId} for {userId} on {place}"); db.commit()
    return {"campaignId": c.id, "place": place, "shows": first is None, "stoppedAt": first, "steps": steps,
            "note": "Passing every step means it may win the auction; the auction preview shows whether it outranks the others. Whether an ad chose women or men is not checked here."}
