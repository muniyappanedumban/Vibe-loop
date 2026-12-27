"""R153 business plans (features.businessPlans, OFF): nothing new to buy from. A business plan is an ordinary plan (Money > Plans) that staff marked "for
businesses" (plan_extras meta type "business"); its price is whatever staff set, none until then. It belongs to the business's owner and raises two limits:
  business_team      people in the business's workspace      limits.businessPlanSeats
  business_updates   updates the business may post a day     limits.businessPlanUpdates
Both limits start at what every business has for free, so a plan gives nothing until staff raise them. Without a plan nothing is taken away, and when one
ends nobody is removed: there are just no new ones above the free limit."""
from sqlalchemy.orm import Session
from . import models as M

KEYS = {"business_team": "businessPlanSeats", "business_updates": "businessPlanUpdates"}


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u and feature(db, u, "businessPlans"))

def limit(db: Session, adv, key: str, free: int) -> int:
    """What this business may have: its free limit, or the plan's when its owner has one and the plan's is higher."""
    owner = db.get(M.User, adv.owner_id)
    if not on(db, owner): return free
    from .entitlements import has
    from .user_app import setting
    return max(free, int(setting(db, f"limits.{KEYS[key]}", owner) or 0)) if has(db, owner, key) else free

def listed(db: Session, u: M.User, kind: str | None, plan: dict, mine: str | None) -> bool:
    """The plan list: business plans are shown where businesses look, and to whoever has one; not among the ordinary ones."""
    if not on(db, u): return kind is None and (plan["type"] != "business" or plan["id"] == mine)
    return plan["type"] == kind if kind else plan["type"] != "business" or plan["id"] == mine


# ---------- R169 §7: the five named slots. Nothing here has a price or turns anything on: staff put a plan of type "business" into a slot ----------
TIER_NAMES = {"starter": "Business Starter", "growth": "Business Growth", "pro": "Business Pro", "enterprise": "Business Enterprise", "advertiser": "Advertiser Plan"}
SAYS = {"starter": "Basic business identity, business profile, basic discovery, basic customer enquiries",
        "growth": "Expanded discovery, business analytics, product catalogue, more business features",
        "pro": "Advanced campaign tools, team management, advanced analytics, lead management, more permissions",
        "enterprise": "Several business teams, advanced administration, expanded reporting, custom roles, enterprise controls",
        "advertiser": "Ads Manager, campaign management, advanced reporting, campaign tools, advertising account management"}

def tiers(db: Session, u: M.User) -> list[dict]:
    """Each slot with the plan staff put in it (active and offered to this person), or none: then it shows as not offered yet."""
    from sqlalchemy import select
    from .plan_extras import meta, offered
    from .routes_money import country_of, plan_json
    plans = [p for p in db.scalars(select(M.Plan).where(M.Plan.active.is_(True), M.Plan.id.not_like("%--%")))]
    out = []
    for k in TIER_NAMES:
        p = next((p for p in plans if (m := meta(db, p.id))["type"] == "business" and m.get("tier") == k and offered(db, u, p.id, m)), None)
        out.append({"tier": k, "name": TIER_NAMES[k], "includes": SAYS[k], "plan": plan_json(db, p, country_of(u), u) if p else None})
    return out
