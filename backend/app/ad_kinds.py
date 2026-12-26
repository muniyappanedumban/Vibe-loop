"""What an ad may be about: the admin's rule, kept in the ads policy as `about` (admin, Ads, Ad switches).
  closed  the kinds nobody may advertise now. Such an ad isn't sent, approved or resumed, and one that runs stops being shown at once. Nothing is deleted; it goes on when the kind is open again.
  ask     every ad says what it is about before it is sent (OFF).
An ad that names no kind counts as what the business itself is. Money games stay refused whatever stands here (routes_advertisers.PROHIBITED: the law)."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A

WORDS = {"retail": "shops and products", "food": "food", "beauty": "beauty and clothes", "education": "education", "fitness": "fitness", "travel": "travel", "entertainment": "entertainment",
         "tech": "phones and computers", "services": "services", "local": "local events and news", "jobs": "jobs", "property": "houses, land and rent", "loans": "loans and credit",
         "alcohol": "alcohol", "dating": "dating", "finance_risky": "high-risk investments", "other": "other things"}

def rule(pol: dict) -> dict:
    a = pol.get("about") or {}; return {"closed": [k for k in WORDS if k in (a.get("closed") or [])], "ask": a.get("ask") is True}

def check(old: dict | None, v) -> dict:
    if not isinstance(v, dict) or set(v) - {"closed", "ask"}: raise HTTPException(400, "about: {closed, ask}")
    if "ask" in v and not isinstance(v["ask"], bool): raise HTTPException(400, "about.ask must be true/false")
    if "closed" in v and (not isinstance(v["closed"], list) or any(k not in WORDS for k in v["closed"])): raise HTTPException(400, f"about.closed: any of {', '.join(WORDS)}")
    return rule({"about": {**(old or {}), **v}})

def _named(c, category: str | None) -> str:
    from .routes_advertisers import norm_cat
    own = norm_cat((c.targeting or {}).get("category")); return own or ("" if norm_cat(category) == "other" else norm_cat(category))      # a business that is "other" said nothing

def may_run(db: Session, c, sending: bool = False) -> None:
    """Asked when an ad is sent, approved or resumed."""
    from .routes_advertisers import _stored_policy
    r = rule(_stored_policy(db)); a = db.get(A.Advertiser, c.advertiser_id); k = _named(c, a.category if a else None)
    if k in r["closed"]: raise HTTPException(409, f"LoopVib doesn't take ads about {WORDS[k]} at the moment")
    if sending and r["ask"] and not k: raise HTTPException(400, "Say what this ad is about first: choose it in the full form, or set your kind of business in your account")

def shut(db: Session, c) -> bool:
    """Is this ad of a kind that is closed now? Asked for every ad before it is shown, so what is closed is read once for each request."""
    if (x := db.info.get("ads_closed")) is None:
        from .routes_advertisers import _stored_policy
        k = set(rule(_stored_policy(db))["closed"]); x = db.info["ads_closed"] = (k, set(db.scalars(select(A.Advertiser.id).where(A.Advertiser.category.in_(k - {"other"})))) if k else set())
    if not x[0]: return False
    own = _named(c, None); return own in x[0] if own else c.advertiser_id in x[1]

def tell(db: Session, was: dict, now: dict) -> int:
    """The businesses whose running ads stop, or go on, with this change are told."""
    db.info.pop("ads_closed", None); off, back = set(now["closed"]) - set(was["closed"]), set(was["closed"]) - set(now["closed"]); n = 0
    if not off | back: return 0
    for c, a in db.execute(select(A.Campaign, A.Advertiser).join(A.Advertiser, A.Advertiser.id == A.Campaign.advertiser_id).where(A.Campaign.status.in_(("active", "approved")), A.Campaign.end_at > M.now_ms()).limit(5000)).all():
        k = _named(c, a.category)
        if k not in off | back: continue
        title, body = (f"Your ad isn't shown now: {c.name}", f"LoopVib doesn't take ads about {WORDS[k]} at the moment. Nothing is spent. It goes on by itself when they are open again.") if k in off else (f"Your ad is shown again: {c.name}", f"Ads about {WORDS[k]} are open again.")
        db.add(M.Notice(user_id=a.owner_id, kind="business", title=title[:140], body=body, route="BusinessCampaign", params={"id": c.id})); n += 1
    return n
