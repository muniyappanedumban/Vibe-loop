"""Ads Manager by plan (owner, 17 Dec, REST_23 Z). features.adsManagerPlan, OFF (needs adsManager and businessPlans). One plan for the app and the website.

Nothing new to pay with: "ads_manager" is one more thing a plan can give (business_plans, entitlements), so a plan or edition that has it covers both places, and a
one-time order can give it too. What people pay here is for the tools only; the money for the ads stays in the ad wallet and is never touched.
Asked for before a paid tool: making and changing campaigns, pictures and measuring, and putting money in the ad wallet. Never asked for: looking at one's own campaigns,
results, bills and leads, pausing, stopping, deleting, and opening a business account.
Open without a plan: the switch is off; the business was there before the switch went on; the admin made it free (entitlements.free); no plan with a price has it, or plans aren't sold to this person now; payments are closed.
When it ends (after the plan's days of grace) running ads are paused, not deleted; the business starts them again itself.
KV "adsplan"/"state" = {since}: when the switch was first seen on. A business opened while it is off takes the line away, so the next "on" counts from then.
  GET /business/ads-plan"""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("adsManagerPlan", False); META["adsManagerPlan"] = ("money", "vibeloop7", "money", ["adsManager", "businessPlans"])
BASE["features"].setdefault("adsSamePages", False); META["adsSamePages"] = ("ads", "vibeloop7", "normal", ["adsManager"])      # owner 17 Dec: what only the website or only the app had, in both
router = APIRouter(tags=["ads-plan"])
KEY, NS, STATE = "ads_manager", "adsplan", "state"
PAID = {"campaigns.write", "creatives.write", "measure.write"}
STOPS = ("pause", "cancel", "archive")
TOPUP = ("/business/wallet/topup", "/business/billing/recharge")


def on(db: Session, u: M.User | None = None) -> bool:
    from .realtime import feature
    return feature(db, u, "adsManagerPlan") is True

def since(db: Session) -> int:
    r = db.get(M.KV, (NS, STATE))
    if not r:
        from sqlalchemy.dialects.postgresql import insert
        db.execute(insert(M.KV).values(ns=NS, key=STATE, value={"since": M.now_ms()}).on_conflict_do_nothing(index_elements=["ns", "key"])); r = db.get(M.KV, (NS, STATE))
    return int(r.value["since"])

def opening(db: Session, u: M.User) -> None:
    """A business account is being made: on = the line is drawn before it, off = the old line no longer counts."""
    if on(db, u): since(db)
    elif r := db.get(M.KV, (NS, STATE)): db.delete(r); db.flush()

def sold(db: Session, u: M.User) -> bool:
    """May this person see and buy plans at all (REST_23 Z2, money_pauses.shown)? Nobody is asked for what they can't buy. Before that part is joined: as today."""
    from . import money_pauses
    f = getattr(money_pauses, "shown", None); return f(db, u, "subscription") if f else True

def _plans(db: Session, u: M.User) -> list[tuple[int, M.Plan, dict]]:
    """The plans this person can buy that have Ads Manager, the cheapest first. Without a price it is not an offer."""
    from .plan_extras import area_price, meta, offered
    from .routes_money import country_of, price_for
    from .routes_subs import plan_features
    out = []
    if not sold(db, u): return out
    from .plan_terms import may_buy
    for p in db.scalars(select(M.Plan).where(M.Plan.active.is_(True)).order_by(M.Plan.sort, M.Plan.at)):
        if not may_buy(db, p.id): continue
        if KEY not in plan_features(db, p.id): continue
        m = meta(db, p.id)
        if offered(db, u, p.id, m) and (n := (area_price(db, u, p.id, price_for(db, p.prices or {}, country_of(u)), m) or {}).get("amount")): out.append((n, p, m))
    return sorted(out, key=lambda x: x[0])

def offers(db: Session, u: M.User) -> list[dict]:
    from .routes_money import country_of, plan_json
    from .plan_seats import sells
    return [{**plan_json(db, p, country_of(u), u, m), **({"moreSeats": x} if (x := sells(db, u, p.id, m)) else {})} for _, p, m in _plans(db, u)]

def _until(db: Session, u: M.User) -> int | None:
    from .routes_subs import current_sub, entitled, plan_features
    g = ((db.get(M.KV, ("ent", u.id)) or M.KV(value={})).value or {}).get(KEY) or {}
    s = current_sub(db, u.id); ends = [s.renews_at] if s and entitled(s) and KEY in plan_features(db, s.plan_id) else []
    if g and g.get("until") and g["until"] > M.now_ms(): ends.append(g["until"])
    return max(ends) if ends else None

def state(db: Session, a: A.Advertiser) -> dict:
    """{open, why, until}. The plan is the owner's; everybody in the team works under it."""
    from .entitlements import has
    from .first_release import no_payments
    own = db.get(M.User, a.owner_id)
    if not on(db, own): return {"open": True, "why": "off", "until": None}
    if a.at < since(db): return {"open": True, "why": "before", "until": None}
    if own and has(db, own, KEY):
        t = _until(db, own); return {"open": True, "why": "plan" if t else "free", "until": t}
    if no_payments() or not own or not _plans(db, own): return {"open": True, "why": "free", "until": None}
    return {"open": False, "why": "plan", "until": None}

def _other(db: Session, u: M.User) -> str | None:
    from .routes_subs import current_sub, entitled
    s = current_sub(db, u.id); p = db.get(M.Plan, s.plan_id) if s and entitled(s) else None; return p.name if p else None

def asks(perm: str, method: str, path: str) -> bool:
    if path in TOPUP: return True
    return perm in PAID and method != "DELETE" and path.rsplit("/", 1)[-1] not in STOPS

def must(db: Session, a: A.Advertiser, perm: str, method: str, path: str) -> None:
    """Called by biz_access.resolve for every /business request, so a new tool is covered without a line of its own."""
    if asks(perm, method, path) and not state(db, a)["open"]:
        from fastapi import HTTPException
        raise HTTPException(402, {"code": "ads_plan", "message": "This tool needs an Ads Manager plan. Your campaigns and your ad wallet stay as they are."})

def covered(db: Session, u: M.User, plan_id: str) -> str | None:
    """Before a plan is bought: one that gives nothing but Ads Manager isn't sold to somebody who has it already (their own running plan renews by its own way)."""
    from .entitlements import has
    from .routes_subs import current_sub, plan_features
    if not on(db, u) or plan_features(db, plan_id) != [KEY] or not has(db, u, KEY): return None
    s = current_sub(db, u.id)
    return None if s and s.plan_id == plan_id else "You have Ads Manager already, in the app and on the website. Nothing was charged."

def stop_ended(db: Session) -> int:
    """Hourly: the ads of a business whose plan ended are paused. The money stays in the wallet; one notice for a business."""
    from . import ad_hold as HOLD
    if not on(db): return 0
    told, n = set(), 0
    ids = list(db.execute(select(A.Campaign.id, A.Campaign.advertiser_id).where(A.Campaign.status.in_(("approved", "active")), A.Campaign.advertiser_id.in_(select(A.Advertiser.id).where(A.Advertiser.at >= since(db)))).order_by(A.Campaign.id)))
    open_ = {aid: state(db, db.get(A.Advertiser, aid))["open"] for aid in {a for _, a in ids}}
    for cid, aid in ids:
        if open_[aid] or not (c := HOLD.locked(db, cid)) or c.status not in ("approved", "active"): continue
        HOLD.pause(db, c, "plan"); n += 1
        if aid not in told:
            told.add(aid); a = db.get(A.Advertiser, aid)
            db.add(M.Notice(user_id=a.owner_id, kind="business", title="Your ads are paused", body="Your Ads Manager plan has ended. Nothing is deleted and your ad wallet is untouched. Take a plan and start them again.", route="Business"))
    db.commit(); return n


def _waiting(db: Session, u: M.User) -> dict | None:
    """The plan's payment that was begun and has no answer yet, in the payment page's words (pay_words), also one to our own UPI ID, which has no page of its own to go back to.
    One whose page has closed is not in the way of a new one; one the gateway gave no answer about is: create_order refuses a second. canCancel: the person may stop it and choose another plan."""
    from . import pay_words as W
    from .first_release import open_link
    from .pay_orders import OPEN
    o = db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == "subscription", M.Order.status.in_(OPEN), M.Order.ref_id.in_([p["id"] for p in offers(db, u)])).order_by(M.Order.at.desc()).limit(1))
    w = W.of(db, o) if o else None
    if not w or (o.status == "created" and w["phase"] in ("late", "expired")): return None
    return {"orderId": o.id, "payUrl": open_link(o.pay_url) if w["phase"] == "unpaid" else None, "amount": o.amount, "phase": w["phase"], "title": w["title"], "say": w["say"], "canCancel": o.status == "created" and w["phase"] != "utr"}


@router.get("/business/ads-plan")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .biz_access import resolve, role_in
    a = resolve(db, u); s = state(db, a); own = role_in(db, u)[1] == "owner"; db.commit()
    paused = len(db.scalars(select(A.Campaign.id).join(M.KV, (M.KV.ns == "ad_hold") & (M.KV.key == A.Campaign.id)).where(A.Campaign.advertiser_id == a.id, A.Campaign.status == "paused", M.KV.value["by"].as_string() == "plan")).all())
    return {**s, "on": s["why"] != "off", "owner": own, "plans": offers(db, u) if own and not s["open"] else [], "replaces": _other(db, u) if own and not s["open"] else None, "waiting": _waiting(db, u) if own and not s["open"] else None, "pausedAds": paused}
