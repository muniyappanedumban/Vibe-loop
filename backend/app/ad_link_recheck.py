"""Gap L1525: an approved ad's links are checked again after review, every hour (features.adworks.linkRecheck, OFF).

At review a creative's links had to be https and off the blocked domains (routes_ad_creatives.check). Lists change and a site can turn bad later,
so while the switch is on every approved creative of a running campaign is looked at again: the same https rule and plain-domain rule as staff links
(safe_links.problem), against today's lists (link_safety blocklist + brand-safety blockedDomains), plus `lookup`, the place for a phishing/malware
look-up. No outside service is called: `lookup` answers None until the owner picks and pays for one (an owner decision), so nothing leaves the server.
A link that fails goes back to review: the creative is "pending" again with the reason in its review note, so it stops serving at once (only approved
creatives serve), the business sees why, and staff see it in the review queue. Audited as creative.recheck."""
from urllib.parse import urlsplit
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models_ads as A

BATCH = 500


def lookup(url: str) -> str | None:
    """A phishing/malware look-up service (none chosen: owner decision). None = nothing known against it."""
    return None


def links_of(cr) -> list[str]:
    return [u for u in [cr.url, *[(m or {}).get("url") or "" for m in cr.media or []], (cr.lead_form or {}).get("privacyUrl") or ""] if u and not u.startswith("/media/")]


def problem_of(url: str, blocked: list[str]) -> str | None:
    from .safe_links import problem
    if (p := problem(url, blocked)): return p
    return lookup(url)


def recheck(db: Session) -> int:
    from .realtime import feature
    if feature(db, None, "adworks.linkRecheck") is not True: return 0
    from .link_safety import blocklist
    from .routes_ad_creatives import AdCreative, safety_settings
    from .security import audit
    blocked = sorted({d.lower() for d in [*blocklist(db)["blockedDomains"], *safety_settings(db)["blockedDomains"]]})
    running = select(A.Campaign.id).where(A.Campaign.status.in_(("approved", "active")))
    n = 0
    for cr in db.scalars(select(AdCreative).where(AdCreative.status == "approved", AdCreative.campaign_id.in_(running)).order_by(AdCreative.at).limit(BATCH)):
        bad = next(((u, p) for u in links_of(cr) if (p := problem_of(u, blocked))), None)
        if not bad: continue
        host = (urlsplit(bad[0]).hostname or bad[0])[:80]
        cr.status = "pending"; cr.review_note = f"Link check again: {host}: {bad[1]}"[:300]      # the review queue shows this note: not a new ad
        from .ads_notices import _send      # vibeloop4: the business is told why its ad stopped
        c = db.get(A.Campaign, cr.campaign_id)
        if c: _send(db, c.advertiser_id, "Your ad is paused while its link is checked again", f"{host}: {bad[1]}. Our team looks at it again; change the link to speed it up.")
        audit(db, "system", "creative.recheck", f"{cr.id} {host}: {bad[1]}"[:500]); n += 1
    db.commit(); return n


def recheck_loop(stop):
    from .db import SessionLocal
    from . import jobs
    while not stop.is_set():
        db = SessionLocal()
        try: jobs.each(db, recheck); from .ads_money import spend_jumps; jobs.each(db, spend_jumps); from .income import due; jobs.each(db, due); from .promo_link_check import check_all; jobs.each(db, check_all)      # the same hour: ad spending that jumps (adsSpendAlert, OFF)
        finally: db.close()
        jobs.beat("adlinks", 3600)
        stop.wait(3600)
