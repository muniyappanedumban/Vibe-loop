"""R177 (owner, 7 Dec: "GO YOUR RECCOMMAND"): change a running campaign's budget. Behind adsBudgetChange (OFF).

  PUT /business/campaigns/{cid}/budget   {budget, reason}
  - Lowering (never below what is already spent): campaigns.write (owner, admin, campaign manager).
  - Raising: the owner only. A paused campaign passes the same gates as resume (spending_open, may_begin); the wallet and
    credit check is the one submit uses (BILL.spendable against the pricing rule); the monthly spend limit (BILL.can_spend).
  - A raise above the admin's policy budgetSecondPersonAbove (default ₹50,000) needs a second person (makerchecker, always).
  - Every change is audited, recorded in the campaign's version history and sent to the business as a notice.
  The row is locked for the whole check and write, so two requests cannot both pass the wallet check."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from . import models_ads as A
from .db import get_db
from .security import audit, current_user

router = APIRouter(tags=["ads-budget"])
DEFAULT_SECOND_PERSON_ABOVE = 5_000_000      # paise (₹50,000); the admin sets policy budgetSecondPersonAbove
STATES = ("approved", "active", "paused")


class BudgetIn(BaseModel):
    budget: int = Field(ge=100, le=100_000_000)
    reason: str = Field(min_length=5, max_length=300)


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "adsBudgetChange") is True


def pricing_need(c, budget: int) -> int:
    """The amount a campaign commits: the whole budget when fixed; the smaller of budget and daily cap otherwise (as submit)."""
    return budget if c.pricing == "fixed" else min(budget, c.daily_cap or budget)


def set_aside(db: Session, adv_id: str, but: str | None = None) -> int:
    """What the business's campaigns may still spend (but = leave this one out). Pending counts too: approval does not re-check the wallet,
    so a campaign sent for review is a commitment now. Counted from the campaigns each time; no money is moved and nothing is stored."""
    rows = db.scalars(select(A.Campaign).where(A.Campaign.advertiser_id == adv_id, A.Campaign.id != (but or ""), A.Campaign.status.in_(("pending", "approved", "active", "paused"))))
    return sum(max(0, pricing_need(o, o.budget) - (o.spent or 0)) for o in rows)


def aside_on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "adsSetAside") is True


def check_aside(db: Session, c: A.Campaign, need: int) -> None:
    """features.adsSetAside (OFF): a campaign is sent for review only when the wallet and credit also cover what the others may still spend.
    The wallet row is locked after the campaign's, as everywhere here, so two campaigns sent at once cannot share the same money."""
    if not aside_on(db): return
    from . import routes_ad_billing as BILL
    db.get(A.Advertiser, c.advertiser_id, with_for_update=True); held = set_aside(db, c.advertiser_id, c.id); left = BILL.spendable(db, c.advertiser_id)
    if held and held + need > left:
        raise HTTPException(402, f"₹{held / 100:g} of your ad money is set aside for your other campaigns. Add at least ₹{(held + need - left) / 100:g}, or pause and cancel one you don't need")


def check_raise(db: Session, c: A.Campaign, adv: A.Advertiser, actor: M.User, budget: int) -> None:
    """The checks a raise must pass, before anything is queued or written: owner only, the resume gates on a paused campaign,
    the wallet and credit check (the submit rule), and the monthly spend limit. Used first, so a raise the wallet cannot cover
    is refused rather than sent for a second person."""
    import time
    from . import routes_ad_billing as BILL
    if actor.id != adv.owner_id: raise HTTPException(403, "Only the business owner can raise a campaign's budget")
    if c.status == "paused":      # the same gates as resume, so a raise can't get round them
        from .routes_advertisers import spending_open
        from .money_settled import may_begin
        spending_open(db, actor); may_begin(db, adv.owner_id, adv.owner_id)
    now = int(time.time() * 1000)
    extra = pricing_need(c, budget) - pricing_need(c, c.budget)
    if extra > 0:
        # What the business's OTHER live campaigns still commit, plus this campaign after the raise, must fit the wallet and credit
        # (a raise spends nothing by itself, so counting only the wallet would let two raises share the same spare money).
        committed = set_aside(db, adv.id, c.id)
        remaining_after = max(0, pricing_need(c, budget) - (c.spent or 0))
        if committed + remaining_after > BILL.spendable(db, adv.id):
            raise HTTPException(402, f"Your wallet and credit line don't cover this raise with your other campaigns. Add at least ₹{(committed + remaining_after) / 100:g} first")
        if BILL.can_spend(db, adv.id, extra, now, c.id) < extra: raise HTTPException(402, "This raise is over your monthly spend limit")


def usual_cpm(db: Session, c: A.Campaign, adv: A.Advertiser) -> int:
    """LoopVib's own price for this campaign, the one approval locks in."""
    from . import ad_pricing as AP
    from .routes_advertisers import policy
    return AP.price(policy(db), c.targeting, db, c.placements, AP.account_types(db, db.get(M.User, adv.owner_id)))["cpm"]


def apply_change(db: Session, c: A.Campaign, adv: A.Advertiser, budget: int, actor: M.User, reason: str) -> None:
    """Checks and writes one budget change. Called with the campaign row locked. Raises HTTPException on any refusal."""
    from . import campaign_wizard as WZ
    if c.pricing == "free": raise HTTPException(409, "A free ad has no budget")
    if c.status not in STATES: raise HTTPException(409, f"A {c.status} campaign's budget can't be changed")
    if budget < (c.spent or 0): raise HTTPException(409, "The budget can't be lower than what is already spent")
    old = c.budget
    if budget == old: raise HTTPException(409, "That is already the budget")
    if budget > old: check_raise(db, c, adv, actor, budget)
    c.budget = budget
    from .enterprise_money import cpm as _agreed, lapsed
    if (r := _agreed(db, c)): c.cpm_rate = r      # a company's price by volume follows the budget, up and down
    elif budget < old and lapsed(db, c): c.cpm_rate = max(c.cpm_rate or 0, usual_cpm(db, c, adv))      # the agreed price is over: a smaller budget can't keep its volume rate
    WZ.record(db, c, "budget", actor.handle, note=f"{old} -> {budget}: {reason}"[:300])
    audit(db, actor.handle, "campaign.budget", f"{c.id} {old} -> {budget}: {reason}"[:500])
    db.add(M.Notice(user_id=adv.owner_id, kind="business", title=f"Budget changed: {c.name}"[:200], body=f"₹{old / 100:g} → ₹{budget / 100:g}. {reason}"[:1000], route="Business"))


def _policy_threshold(db: Session) -> int:
    from .routes_advertisers import policy
    v = policy(db).get("budgetSecondPersonAbove")
    return v if isinstance(v, int) and not isinstance(v, bool) else DEFAULT_SECOND_PERSON_ABOVE


@router.put("/business/campaigns/{cid}/budget")
def change_budget(cid: str, b: BudgetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    from .routes_advertisers import owned_campaign, cmp_json
    from . import ad_hold as HOLD
    from . import makerchecker as MC
    adv, c = owned_campaign(db, u, cid)
    from .enterprise_budgets import alone, lock_company; lock_company(db, adv.id)
    c = HOLD.locked(db, cid)      # the campaign row is locked for the whole check and write; before the wallet, as a view's charge takes them (the other way round can deadlock)
    if c is None: raise HTTPException(404, "Campaign not found")
    adv = db.get(A.Advertiser, adv.id, with_for_update=True, populate_existing=True)      # the business's wallet: one raise at a time (bg vibeloop8)
    if b.budget > c.budget:
        check_raise(db, c, adv, u, b.budget)      # refused here if it can't be paid for, before any second person is asked
        alone(db, u, adv.id, b.budget, c.id, c.id, had=c.budget)      # a company's own limit for one person; the admin's limit below still applies
        extra = b.budget - c.budget
        if extra > _policy_threshold(db):
            payload = {"cid": cid, "budget": b.budget, "reason": b.reason, "by": u.id}
            g = MC.gate(db, u, "policy", "campaign.budget", payload, extra, f"Raise {c.name} by ₹{extra / 100:g} to ₹{b.budget / 100:g}: {b.reason}"[:300], always=True)
            if g: return g      # 202: a second person approves, and the same checks run again then
    apply_change(db, c, adv, b.budget, u, b.reason)
    db.commit()
    return cmp_json(c)


def _do_change(db: Session, p: dict, ap: M.User):
    """Executor for an approved raise (makerchecker): the same checks run again, as the owner who asked for it."""
    from .routes_advertisers import cmp_json
    from . import ad_hold as HOLD
    from .enterprise_budgets import lock_company
    # same lock order as change_budget and a view's charge: company, campaign, then the advertiser (the wallet)
    cid_row = db.get(A.Campaign, p["cid"])
    if cid_row is None: raise HTTPException(404, "Campaign not found")
    lock_company(db, cid_row.advertiser_id); c = HOLD.locked(db, p["cid"])
    if c is None: raise HTTPException(404, "Campaign not found")
    adv = db.get(A.Advertiser, c.advertiser_id, with_for_update=True, populate_existing=True)
    asker = db.get(M.User, p["by"])
    if adv is None or asker is None: raise HTTPException(404, "Campaign not found")
    apply_change(db, c, adv, p["budget"], asker, p["reason"])
    return cmp_json(c)


def _register() -> None:
    from . import makerchecker as MC
    MC.register("campaign.budget")(_do_change)


_register()
