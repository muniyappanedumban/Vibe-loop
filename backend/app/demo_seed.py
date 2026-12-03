"""Staging demo data — one click, clearly labelled, sandbox money only.

POST /admin/demo/seed (owner, only when the money sandbox is on — never in prod) switches the money features on and
fills staging so every Ledger screen has something real to show, created through the same code paths as live use:
  • commission launch defaults, the starter gift catalog, monetization approved for two demo creators
  • verified payout details (test PAN / UPI) for those creators
  • sandbox-paid tips, gifts, a membership and a VibeLoop plan subscription (all test mode)
  • a verified demo advertiser with a sandbox-funded wallet and an approved campaign on its own post
  • one requested payout, so the payout queue isn't empty
Running it twice adds nothing (every object has a fixed demo id). Real provider keys can be added later; sandbox rows
stay flagged test mode and never count in live finance totals."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
OWNER = perm("finance.write")
CREATORS = ("usr_riya", "u1")
FANS = ("u4", "u5", "u6")


def _owner(a: M.User):
    from .config import IS_PROD
    if IS_PROD: raise HTTPException(403, "Demo data is never allowed in production")
    if a.role != "owner": raise HTTPException(403, "Only the owner can seed or clear demo data")

def _paid(db: Session, oid: str, payer: str, kind: str, ref: str, creator: str | None, amount: int, note: str = "staging demo"):
    from .routes_money import mark_paid
    if db.get(M.Order, oid): return 0
    db.add(M.Order(id=oid, user_id=payer, kind=kind, ref_id=ref, creator_id=creator, amount=amount, currency="INR", provider="razorpay",
                   provider_ref=f"sbx_{oid}", test_mode=True, note=note)); db.flush()
    mark_paid(db, oid, "razorpay"); return 1

@router.get("/admin/demo/status")
def status(a: M.User = Depends(OWNER), db: Session = Depends(get_db)):
    from . import sandbox
    n = db.scalar(select(M.Order.id).where(M.Order.id.like("dm_%")).limit(1))
    cleared = db.scalar(select(M.Order.id).where(M.Order.id.like("dm_%"), M.Order.status == "voided").limit(1))
    return {"sandbox": sandbox.enabled(), "seeded": bool(n) and not cleared, "cleared": bool(cleared),
            "note": "Sandbox money is test mode: visible on Ledger screens with test data included, never in live totals."}

@router.post("/admin/demo/seed")
def seed(a: M.User = Depends(OWNER), db: Session = Depends(get_db)):
    from . import sandbox
    _owner(a)
    if not sandbox.enabled(): raise HTTPException(409, "Demo data needs the money sandbox (staging/dev only)")
    from . import ledger as L, crypto_store as C
    from .payouts import CreatorKyc
    made = {}
    # switches
    from .routes_money import put_settings  # same path as Admin → Money (also mirrors the feature switches into app config)
    put_settings({**{k: True for k in ("money", "subscriptions", "store", "tips", "ads", "platformFees")}, "holdDays": 0, "reason": "demo sandbox seed (owner)"}, a, db)
    # commission defaults
    for product, bps in L.BRIEF_DEFAULTS.items():
        if not db.scalar(L.active_rules(db).where(L.CommissionRule.scope == "product", L.CommissionRule.product == product)):
            db.add(L.CommissionRule(id=f"dm_cr_{product}", scope="product", product=product, creator_share_bps=bps, effective_from=M.now_ms(), note="staging demo", created_by=a.handle))
    # Earn: gifts + approvals + tiers
    try:
        from . import models_earn as E
        if not db.scalar(select(E.GiftItem.id).limit(1)):
            for i, (n, ic, p, an) in enumerate([("Chai", "7", 1000, "pop"), ("Spark", "42", 2500, "burst"), ("Glow Heart", "118", 5000, "glow"), ("Rocket", "203", 10000, "spin"), ("Star Shower", "311", 50000, "rain")]):
                db.add(E.GiftItem(id=f"dm_gift_{i}", name=n, icon=ic, price=p, animation=an, sort=i))
        for c in CREATORS:
            db.merge(E.CreatorMonetization(creator_id=c, status="approved", features={"tips": True, "gifts": True, "memberships": True}, note="staging demo", reviewed_by=a.handle))
        if not db.get(E.MembershipTier, "dm_tier_riya"):
            db.add(E.MembershipTier(id="dm_tier_riya", creator_id="usr_riya", name="Inner Circle (demo)", price=9900, perks=["Early Loops", "Monthly live Q&A"]))
        db.flush()
    except ImportError:
        E = None
    # KYC
    for c in CREATORS:
        if not db.get(CreatorKyc, c):
            db.add(CreatorKyc(creator_id=c, legal_name=f"Demo Creator {c}", pan_enc=C.encrypt("ABCDE1234F"), vpa_enc=C.encrypt(f"{c}.demo@upi"), status="verified",
                              note="staging demo — test PAN", reviewed_by=a.handle, reviewed_at=M.now_ms()))
    db.flush()
    # sandbox-paid money
    n = 0
    for i, (fan, amt) in enumerate([("u4", 5000), ("u5", 20000), ("u6", 10000)]): n += _paid(db, f"dm_tip_{i}", fan, "tip", "usr_riya", "usr_riya", amt)
    if E:
        import json
        for i, (fan, gid) in enumerate([("u4", "dm_gift_3"), ("u5", "dm_gift_4")]):
            g = db.get(E.GiftItem, gid)
            if g: n += _paid(db, f"dm_gift_o{i}", fan, "gift", g.id, "usr_riya", g.price, json.dumps({"gift": g.id, "msg": "demo gift"}))
        n += _paid(db, "dm_mem_0", "u6", "membership", "dm_tier_riya", "usr_riya", 9900)
    plan = db.scalar(select(M.Plan).where(M.Plan.active == True).limit(1))  # noqa: E712
    if plan: n += _paid(db, "dm_sub_0", "u4", "subscription", plan.id, None, int((plan.prices or {}).get("IN") or 9900))
    made["paidOrders"] = n
    # advertiser + campaign
    try:
        from . import models_ads as A
        from .routes_advertisers import policy as ad_policy
        if not db.get(A.Advertiser, "dm_adv"):
            db.add(A.Advertiser(id="dm_adv", owner_id="u2", business_name="Demo Chai Co (staging)", email="ads@demo.vibeloop.app", category="food", status="verified",
                                review_note="staging demo", reviewed_by=a.handle)); db.flush()
        made["adTopup"] = _paid(db, "dm_adtop_0", "u2", "ad_topup", "dm_adv", None, 200000)
        if not db.get(A.Campaign, "dm_cmp"):
            post = M.Post(id="dm_post_ad", author_id="u2", kind="thought", text="Masala chai, made fresh every morning ☕ (demo sponsored post)", audience="public")
            db.merge(post); now = M.now_ms()
            db.add(A.Campaign(id="dm_cmp", advertiser_id="dm_adv", name="Chai week (demo)", post_id="dm_post_ad", pricing="cpm", budget=100000, daily_cap=20000,
                              start_at=now - 60_000, end_at=now + 14 * 86_400_000, targeting={"countries": ["IN"]}, placements=["feed", "explore"],
                              status="approved", cpm_rate=ad_policy(db)["cpmRate"], reviewed_by=a.handle, review_note="staging demo"))
    except ImportError:
        pass
    # a requested payout for the queue
    if not db.get(M.Payout, "dm_payout_0"):
        n += _paid(db, "dm_tip_u1", "u5", "tip", "u1", "u1", 70000)  # funds the demo payout with test-mode money (no live adjustment)
        made["paidOrders"] = n
        db.add(M.Payout(id="dm_payout_0", creator_id="u1", amount=500, token_id="demo")); db.flush()
        L.reserve_payout(db, "u1", "dm_payout_0", 50000)
    audit(db, a.handle, "demo.seed", str(made)); db.commit()
    return {"ok": True, **made, "next": ["Open Admin → Finance with 'include test data' to see the demo money",
                                         "Open the app as @riya.makes → Earnings / Gifts / Memberships",
                                         "Use the sandbox checkout (any Tip/Gift/Plan) to add more test payments"]}


@router.post("/admin/demo/clear")
def clear(a: M.User = Depends(OWNER), db: Session = Depends(get_db)):
    """Remove the demo data in one action. Money can't be deleted from an immutable book, so demo money is *reversed*:
    sub-ledger rows get offsetting 'void' rows, journal entries get reversal entries, demo payouts are cancelled, and the
    demo catalog/campaign/tier/advertiser/KYC/approvals are removed or switched off. Safe to run more than once."""
    _owner(a)
    from . import ledger as L, journal as J
    out = {"ordersVoided": 0, "journalReversed": 0}
    for o in db.scalars(select(M.Order).where(M.Order.id.like("dm_%"))).all():
        for e in db.scalars(select(L.LedgerEntry).where(L.LedgerEntry.order_id == o.id, ~L.LedgerEntry.idem.like("void:%"))).all():
            L._add(db, account=e.account, creator_id=e.creator_id, kind="adjustment", order_id=o.id, gross=-e.gross, commission=-e.commission, net=-e.net,
                   currency=e.currency, status="available" if e.account == "creator" else "booked", idem=f"void:{e.idem}", note="demo data cleared")
        for je in db.scalars(select(J.JournalEntry).where(J.JournalEntry.ref == o.id, J.JournalEntry.reverses_id.is_(None))).all():
            if not db.scalar(select(J.JournalEntry.id).where(J.JournalEntry.reverses_id == je.id)) and J.reverse(db, je.id, a.handle, "demo data cleared"): out["journalReversed"] += 1
        if o.status != "voided": o.status = "voided"; out["ordersVoided"] += 1
    p = db.get(M.Payout, "dm_payout_0")
    if p and p.status not in ("paid", "cancelled"):
        L.settle_payout(db, p.id, "reversed"); p.status = "cancelled"
    try:
        from . import models_earn as E
        for g in db.scalars(select(E.GiftItem).where(E.GiftItem.id.like("dm_gift_%"))): g.active = False
        t = db.get(E.MembershipTier, "dm_tier_riya")
        if t: t.active = False
        for m in db.scalars(select(E.Membership).where(E.Membership.order_id.like("dm_%"))): m.status = "expired"
        for c in CREATORS:
            r = db.get(E.CreatorMonetization, c)
            if r and r.note == "staging demo": db.delete(r)
    except ImportError: pass
    try:
        from . import models_ads as A
        c = db.get(A.Campaign, "dm_cmp")
        if c and c.status not in ("cancelled", "completed"): c.status = "cancelled"
        adv = db.get(A.Advertiser, "dm_adv")
        if adv: adv.status = "suspended"; adv.review_note = "demo data cleared"
    except ImportError: pass
    from .payouts import CreatorKyc
    for c in CREATORS:
        k = db.get(CreatorKyc, c)
        if k and k.note.startswith("staging demo"): db.delete(k)
    for r in db.scalars(select(L.CommissionRule).where(L.CommissionRule.id.like("dm_cr_%"), L.CommissionRule.effective_to.is_(None))): r.effective_to = M.now_ms()
    for s_ in db.scalars(select(M.Subscription).where(M.Subscription.order_id.like("dm_%"))): s_.status = "cancelled"
    post = db.get(M.Post, "dm_post_ad")
    if post: post.hidden = True
    audit(db, a.handle, "demo.clear", str(out)); db.commit()
    return {"ok": True, **out}
