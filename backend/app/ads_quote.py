"""R67: POST /business/campaigns/quote: what a campaign would cost before it is created, from the same numbers the server
charges with (policy(): admin CPM rate / minimum budget, or the price book when the admin links it). Nothing is stored or charged.
  in : {pricing: cpm|fixed, budget (paise), dailyCap?, startAt, endAt, placements[]}
  out: {pricing, budget, rate:{cpm}, days, perDay, estImpressions{min,max}?, gst{applied, rateBps, taxable, tax}, lines[], notes[], ok, problems[]}
Honest: an estimate. The CPM rate is locked only when staff approve the campaign; impressions depend on who is around and on the auction.
GST is inside the wallet amount (inclusive), the same split the invoice uses. Behind the Ads Manager master like every /business route."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["ads-quote"])
DAY = 86_400_000


class QuoteIn(BaseModel):
    pricing: Literal["cpm", "fixed"] = "cpm"
    budget: int = Field(ge=100, le=1_000_000_000)
    dailyCap: int | None = Field(default=None, ge=100, le=1_000_000_000)
    startAt: int = Field(ge=0); endAt: int = Field(ge=0)
    placements: list[str] = Field(default_factory=lambda: ["feed"], min_length=1, max_length=8)
    targeting: dict = Field(default_factory=dict)       # R82: {zone:{states:[…]}} picks the place rate
    bid: dict | None = None      # vl5 #44 (adsMoreBids): {"type": cpa|cpe|day|dur, "amount": paise} — what that way of paying costs, with GST


def _rs(p: int) -> str: return f"₹{p / 100:,.2f}".replace(".00", "")


@router.post("/business/campaigns/quote")
def quote(b: QuoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import policy
    from .price_book import _gst
    pol = policy(db); problems: list[str] = []
    if b.budget < int(pol["minBudget"]): problems.append(f"The minimum budget is {_rs(int(pol['minBudget']))}")
    if b.endAt <= b.startAt: problems.append("The end must be after the start")
    bad = [p for p in b.placements if p not in (pol.get("placements") or [])]
    if bad: problems.append("Not offered right now: " + ", ".join(sorted(set(bad))))
    days = _dates(b.startAt, b.endAt) if b.endAt > b.startAt else 0
    # R82: the same price() the approval locks in (place rate for the targeted states + platform fees), so quote == charge.
    from .ad_pricing import price
    from .ad_zones import clean
    from .ad_pricing import account_types
    from . import shop_ads as SHOP
    t = dict(b.targeting)
    try: SHOP.clean_slots(db, u, t); SHOP.check_days(t, b.startAt, b.endAt)
    except HTTPException as e: problems.append(str(e.detail)); t.pop("slots", None)
    from . import ad_people as PPL
    if PPL.has_place(t) and not PPL.pins_of(db, t): problems.append("LoopVib doesn't know the PIN codes near this place yet, so this ad may reach nobody. Choose PIN codes instead")
    pr = price(pol, clean(t), db, b.placements, account_types(db, u)); problems += pr["closed"]
    out = {"surface": pr["surface"], "adjust": pr["adjust"], "pricing": b.pricing, "budget": b.budget, "days": days, "gst": _gst(db, b.budget, "ad_spend"), "slab": pr["slab"], "fees": pr["fees"] if b.pricing == "cpm" else [],
           "notes": [], "lines": []}
    cpm = pr["cpm"]
    if b.pricing == "cpm" and cpm <= 0:
        problems.append("Ads aren't priced right now"); out |= {"rate": None, "perDay": None}
    elif b.pricing == "cpm":
        spend = min(b.budget, b.dailyCap * days) if (b.dailyCap and days) else b.budget
        if spend < b.budget: problems.append(f"With a daily cap of {_rs(b.dailyCap)} over {days} days it can spend at most {_rs(spend)}")
        sp = SHOP.slot_prices(db, u, pol); lo, hi = SHOP.range_of(t, sp, cpm) if sp else (cpm, cpm)      # the price of the times it runs in
        imp = spend * 1000 // max(1, lo)
        out |= {"rate": {"cpm": cpm}, "perDay": (spend // days) if days else None, "estImpressions": {"min": spend * 1000 // max(1, hi) * 6 // 10, "max": imp, "kind": "estimated"}}
        out["rate"]["base"] = pr["base"]
        out["lines"] = [{"label": f"Price per 1,000 people shown{' · ' + pr['slab']['name'] if pr['slab'] else ''}", "amount": pr["base"]},
                        *[{"label": f"{'Discount' if a['bps'] < 10000 else 'Adjustment'}: {a['key']} ({(a['bps'] - 10000) / 100:+g}%)", "amount": None} for a in pr["adjust"]],
                        *[{"label": f"{f['name']} ({f['bps'] / 100:g}%)", "amount": f["amount"]} for f in pr["fees"]],
                        {"label": "Total per 1,000", "amount": cpm}, {"label": "Most it can spend", "amount": spend}]
        if lo != hi or hi != cpm:
            out["rate"] |= {"min": lo, "max": hi}; out["lines"][-2]["label"] = "Normal price per 1,000, before the time of day"
            if cpm == pr["base"] and len(out["lines"]) == 3: out["lines"].pop(0)      # one normal price, not the same one twice
            n = len(out["lines"]) - 1
            out["lines"][n:n] = [{"label": "You pay at the times you chose, per 1,000" if lo == hi else "You pay at the cheapest time, per 1,000", "amount": lo}, *([] if lo == hi else [{"label": "You pay at the dearest time, per 1,000", "amount": hi}])]
        if sp and t.get("slots"): out["slots"] = [{"id": x["id"], "name": x["name"], "cpm": cpm * x["bps"] // 10000} for x in sp if x["id"] in t["slots"]["ids"]]
        out["notes"] = ["The rate is fixed when LoopVib staff approve the campaign; until then it can change.",
                        "Shown counts are an estimate: they depend on who is around and on other ads."]
    else:
        out |= {"rate": None, "perDay": None}
        out["lines"] = [{"label": "Fixed price, taken from your wallet when it starts", "amount": b.budget}]
        out["notes"] = ["The whole amount is taken from your wallet at the start time, after approval."]
    out["lines"].append({"label": "GST included" if out["gst"]["applied"] else "GST", "amount": out["gst"]["tax"]})
    if b.bid:
        from . import ad_outcomes as AO
        t, amt = str(b.bid.get("type") or ""), int(b.bid.get("amount") or 0)
        UNITS = {"cpa": "Price per action (an accepted conversion)", "cpe": "Price per engagement (first tap or view a day)", "day": "Flat price per day", "dur": "Flat price for the whole run"}
        if t not in UNITS or not AO.more_on(db): problems.append("This way of paying isn't available")
        elif amt <= 0: problems.append("Enter a price")
        else:
            total = amt * days if t == "day" else amt if t == "dur" else None
            if total is not None and total > b.budget: problems.append(f"{UNITS[t]} over {days} days comes to {_rs(total)}, more than the budget")
            out["bid"] = {"type": t, "amount": amt, "label": UNITS[t], "total": total, "gst": _gst(db, total if total is not None else amt, "ad_spend")}
            out["lines"].append({"label": UNITS[t], "amount": amt})
            if total is not None: out["lines"].append({"label": "Total for the run", "amount": total})
    out |= {"ok": not problems, "problems": problems}
    return out


# R136 item 4 (features.billPreview, OFF): what one saved campaign can cost, at every status (a draft too). Amounts are paise; nothing is stored or charged.
UNIT = {"cpm": ("1,000 people shown", "Price per 1,000 people shown"), "cpc": ("click", "Highest price per click"), "cpv": ("view", "Highest price per view"),
        "cpl": ("lead", "Price per lead"), "cpi": ("verified install", "Price per verified install"), "cpd": ("download", "Price per download")}

def _dates(start: int, end: int) -> int:
    """India dates a campaign touches: the daily cap starts again at midnight in India, so 6 pm to 6 pm can spend two of them."""
    n = lambda ms: (ms + 19_800_000) // DAY
    return max(1, n(end - 1) - n(start) + 1)

@router.get("/business/campaigns/{cid}/bill-preview")
def bill_preview(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import ads_auction as AU
    from .ad_pricing import price
    from .price_book import _gst
    from .realtime import feature
    from .routes_advertisers import owned_campaign, policy, wallet
    if not feature(db, u, "billPreview"): raise HTTPException(404, "Not found")
    adv, c = owned_campaign(db, u, cid); days = _dates(c.start_at, c.end_at); bid = db.get(AU.AdBid, c.id)
    kind = "fixed" if c.pricing == "fixed" else (bid.bid_type if bid else "cpm")
    if kind == "fixed": lines = [{"code": "ads.fixed", "label": "Fixed price", "amount": c.budget, "unit": "campaign"}]
    elif bid: lines = [{"code": f"ads.{kind}", "label": UNIT[kind][1], "amount": bid.max_bid, "unit": UNIT[kind][0]}]
    elif c.cpm_rate and (c.targeting or {}).get("slotPrices"):      # its price depends on the time of day
        from .shop_ads import range_of
        lines = [{"code": "ads.cpm", "label": "Highest price per 1,000 people shown", "amount": range_of(c.targeting, c.targeting["slotPrices"], c.cpm_rate)[1], "unit": UNIT["cpm"][0]}]
    elif c.cpm_rate: lines = [{"code": "ads.cpm", "label": UNIT["cpm"][1], "amount": c.cpm_rate, "unit": UNIT["cpm"][0]}]      # locked when staff approved it
    else:
        from .ad_pricing import account_types
        pr = price(policy(db), c.targeting, db, c.placements, account_types(db, u))
        lines = [{"code": "ads.cpm", "label": UNIT["cpm"][1], "amount": pr["base"], "unit": UNIT["cpm"][0]}, *({"code": f"ads.fee.{f['id']}", "label": f["name"], "amount": f["amount"], "unit": UNIT["cpm"][0]} for f in pr["fees"])]
    most = c.budget if kind == "fixed" or not c.daily_cap else min(c.budget, c.daily_cap * days); g = _gst(db, most, "ad_spend")
    left = max(0, most - c.spent); out = {"type": kind, "targeting": c.targeting, "days": days, "lines": lines, "taxPct": g["rateBps"] / 100, "tax": g["tax"], "taxIncluded": True, "totalMax": most,
           "paymentNeeded": max(0, left - wallet(db, adv.id)) if c.status not in ("completed", "cancelled") else 0,
           "refundTerms": "The whole price is taken from your ad wallet when the campaign starts. Staff decide about refunds after that." if kind == "fixed" else "Only what was delivered is taken from your ad wallet. The rest stays there."}
    if c.objective == "app_installs" or kind in ("cpi", "cpd"):
        from sqlalchemy import func, select
        from .routes_ad_measure import AdConversion as V
        n = dict(db.execute(select(V.event, func.count()).where(V.campaign_id == c.id, V.attribution != "none").group_by(V.event)).all())
        out["counts"] = {"clicks": c.clicks, "downloads": n.get("download", 0), "verifiedInstalls": n.get("app_install", 0), "billedOn": {"cpi": "verifiedInstalls", "cpd": "downloads", "cpc": "clicks"}.get(kind)}
        from . import ad_numbers as NUM, ad_outcomes as AO
        if NUM.on(db):      # few people must not be told apart: only what was charged stays (None = hidden)
            paid = AO.outcomes(db, c.id); k = out["counts"]["billedOn"]; real = {"clicks": c.clicks, "downloads": paid["downloads"], "verifiedInstalls": paid["installs"]}
            out["counts"] = {**{x: real[x] if x == k else None for x in real}, "billedOn": k}
    return out

