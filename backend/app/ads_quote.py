"""R67: POST /business/campaigns/quote: what a campaign would cost before it is created, from the same numbers the server
charges with (policy(): admin CPM rate / minimum budget, or the price book when the admin links it). Nothing is stored or charged.
  in : {pricing: cpm|fixed, budget (paise), dailyCap?, startAt, endAt, placements[]}
  out: {pricing, budget, rate:{cpm}, days, perDay, estImpressions{min,max}?, gst{applied, rateBps, taxable, tax}, lines[], notes[], ok, problems[]}
Honest: an estimate. The CPM rate is locked only when staff approve the campaign; impressions depend on who is around and on the auction.
GST is inside the wallet amount (inclusive), the same split the invoice uses. Behind the Ads Manager master like every /business route."""
from typing import Literal
from fastapi import APIRouter, Depends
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
    days = max(1, -(-(b.endAt - b.startAt) // DAY)) if b.endAt > b.startAt else 0
    # R82: the same price() the approval locks in (place rate for the targeted states + platform fees), so quote == charge.
    from .ad_pricing import price
    pr = price(pol, b.targeting)
    out = {"pricing": b.pricing, "budget": b.budget, "days": days, "gst": _gst(db, b.budget), "slab": pr["slab"], "fees": pr["fees"] if b.pricing == "cpm" else [],
           "notes": [], "lines": []}
    cpm = pr["cpm"]
    if b.pricing == "cpm" and cpm <= 0:
        problems.append("Ads aren't priced right now"); out |= {"rate": None, "perDay": None}
    elif b.pricing == "cpm":
        spend = min(b.budget, b.dailyCap * days) if (b.dailyCap and days) else b.budget
        if spend < b.budget: problems.append(f"With a daily cap of {_rs(b.dailyCap)} over {days} days it can spend at most {_rs(spend)}")
        imp = spend * 1000 // cpm
        out |= {"rate": {"cpm": cpm}, "perDay": (spend // days) if days else None, "estImpressions": {"min": imp * 6 // 10, "max": imp}}
        out["rate"]["base"] = pr["base"]
        out["lines"] = [{"label": f"Price per 1,000 people shown{' · ' + pr['slab']['name'] if pr['slab'] else ''}", "amount": pr["base"]},
                        *[{"label": f"{f['name']} ({f['bps'] / 100:g}%)", "amount": f["amount"]} for f in pr["fees"]],
                        {"label": "Total per 1,000", "amount": cpm}, {"label": "Most it can spend", "amount": spend}]
        out["notes"] = ["The rate is fixed when VibeLoop staff approve the campaign; until then it can change.",
                        "Shown counts are an estimate: they depend on who is around and on other ads."]
    else:
        out |= {"rate": None, "perDay": None}
        out["lines"] = [{"label": "Fixed price, taken from your wallet when it starts", "amount": b.budget}]
        out["notes"] = ["The whole amount is taken from your wallet at the start time, after approval."]
    out["lines"].append({"label": "GST included" if out["gst"]["applied"] else "GST", "amount": out["gst"]["tax"]})
    out |= {"ok": not problems, "problems": problems}
    return out
