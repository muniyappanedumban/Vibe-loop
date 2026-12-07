"""R71 (owner confirmed 2 Dec): the Ads Manager's suggestions section, OFF until features["adworks.ai"] is on. Shape agreed with vibeloop3
(web 48d63658): GET /business/campaigns/{cid}/suggestions → {enabled, items:[{kind, title, explain, value?, confidence?, model:{name, version}}]}.
Honest by design: today every item comes from plain rules over the campaign's own figures (model {"name": "rules", "version": "1"}); a
trained model from vibeloop2's platform (app/ai.py) can replace a kind later without changing the shape. Nothing is ever applied for the
advertiser; nothing uses anything about the people who saw the ad beyond the campaign's own coarse totals; Hush content is never read."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["ads-suggestions"])
RULES = {"name": "rules", "version": "1"}
from .config_resolver import BASE
BASE["features"].setdefault("adworks.ai", False)


def _rs(p: int) -> str: return f"₹{p / 100:,.0f}"


def suggestions(db: Session, c, now: int | None = None) -> list[dict]:
    from .routes_advertisers import policy
    now = now or M.now_ms(); pol = policy(db); out = []
    add = lambda kind, title, explain, **k: out.append({"kind": kind, "title": title, "explain": explain, **k, "model": RULES})  # noqa: E731
    # health: is it running, and why not
    if c.status in ("draft", "pending"):
        add("health", "Not running yet", "VibeLoop staff review every campaign before it starts. It runs once it is approved and its start time comes.")
    elif c.status in ("changes", "rejected"):
        add("health", "Sent back by review", "Read the reviewer's note, change the campaign and submit it again.")
    elif c.status in ("approved", "active") and c.start_at and c.start_at > now:
        add("health", "Approved, starts later", "It will start delivering at its start time.")
    # precheck: what is missing before review
    if not (c.creative or c.post_id): add("precheck", "Add the ad itself", "A campaign needs a post of yours or a creative before it can be reviewed.")
    if c.budget < int(pol.get("minBudget") or 0): add("precheck", "Budget below the minimum", f"The minimum budget is {_rs(int(pol['minBudget']))}.")
    if c.end_at and c.start_at and c.end_at - c.start_at < 86_400_000: add("precheck", "Very short run", "Campaigns shorter than a day often finish before they find their audience.")
    # budget pacing: spend so far against time so far (only once it has run a while)
    if c.status == "active" and c.start_at and c.end_at and c.end_at > c.start_at and now > c.start_at + 6 * 3600_000:
        done = min(1.0, (now - c.start_at) / (c.end_at - c.start_at)); used = (c.spent or 0) / c.budget if c.budget else 0
        if done > 0.2 and used < done * 0.5:
            add("budget", "Spending slower than planned", "Less than half of the expected budget is used. A wider area or more placements can help it reach people.", confidence=0.6)
        elif used > done * 1.5 and used > 0.3:
            add("budget", "Spending faster than planned", "It may finish its budget early. A daily cap spreads it over the whole run.", confidence=0.6)
    # quality: clicks per impression, only with enough impressions to mean anything
    from .ad_numbers import of
    few = of(c); imp, clk = int(few.get("impressions", c.impressions) or 0), int(few.get("clicks", c.clicks) or 0)
    if imp >= 1000:
        ctr = clk / imp
        if ctr < 0.002: add("quality", "Few people tap it", "Under 2 in 1,000 people who see it tap it. A clearer first line or picture often helps.", confidence=0.5)
    if few and not imp and (c.spent or 0) > 0: add("summary", "So far", f"{_rs(int(c.spent))} spent. Too few people saw it to show more.")
    elif imp >= 1000 or (c.spent or 0) > 0:
        add("summary", "So far", f"{imp:,} times shown, {clk:,} taps, {_rs(int(c.spent or 0))} spent.")
    return out


@router.get("/business/campaigns/{cid}/suggestions")
def get_suggestions(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_advertisers import owned_campaign
    _, c = owned_campaign(db, u, cid)                                  # only the advertiser's own campaign (404 otherwise)
    if feature(db, u, "adworks.ai") is not True: return {"enabled": False, "items": []}
    return {"enabled": True, "items": suggestions(db, c)}
