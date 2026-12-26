"""Commission rules + creator ledger APIs.

Finance staff (permission `finance`): commission rules (create, end, history, preview, brief defaults), ledger browser,
payout holds, manual adjustments. Creators: their own balances and ledger (LoopVib Earn)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import ledger as L
from .security import current_user, audit
from .perms import perm
from . import makerchecker as MC

router = APIRouter()
FIN = perm("finance")


def rule_json(r: L.CommissionRule) -> dict:
    now = M.now_ms()
    return {"id": r.id, "scope": r.scope, "product": r.product, "subjectId": r.subject_id, "creatorSharePct": r.creator_share_bps / 100,
            "platformSharePct": (10000 - r.creator_share_bps) / 100, "effectiveFrom": r.effective_from, "effectiveTo": r.effective_to,
            "active": r.effective_from <= now and (r.effective_to is None or r.effective_to > now), "supersedes": r.supersedes,
            "note": r.note, "createdBy": r.created_by, "at": r.at}

def entry_json(e: L.LedgerEntry) -> dict:
    return {"id": e.id, "account": e.account, "creatorId": e.creator_id, "kind": e.kind, "orderId": e.order_id, "gross": e.gross,
            "commission": e.commission, "tax": e.tax, "net": e.net, "currency": e.currency, "status": e.status, "ruleId": e.rule_id,
            "availableAt": e.available_at, "payoutId": e.payout_id, "settlementId": e.settlement_id, "note": e.note, "at": e.at}


# ---------- commission rules ----------
class RuleIn(BaseModel):
    scope: Literal["global", "product", "creator", "campaign"]
    product: Literal["tip", "membership", "gift", "digital", "subscription", "campaign", "any"] = "any"
    subjectId: str | None = Field(default=None, max_length=40)
    creatorSharePct: float = Field(ge=0, le=100)
    effectiveFrom: int | None = None  # default now; future dates schedule a change
    effectiveTo: int | None = None    # set for a temporary rate
    note: str = Field(default="", max_length=200)

def _same_slot(db: Session, b: RuleIn):
    q = select(L.CommissionRule).where(L.CommissionRule.scope == b.scope, L.CommissionRule.product == b.product, L.CommissionRule.effective_to.is_(None))
    q = q.where(L.CommissionRule.subject_id == b.subjectId) if b.subjectId else q.where(L.CommissionRule.subject_id.is_(None))
    return db.scalars(q).all()

@router.post("/admin/commission/rules")
def create_rule(b: RuleIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if (g := MC.gate(db, a, "commission", "commission.create", b.model_dump(), 0, f"{b.scope}/{b.product}/{b.subjectId or '-'} → creator {b.creatorSharePct}%")): return g
    if b.scope in ("creator", "campaign") and not b.subjectId: raise HTTPException(400, f"A {b.scope} rule needs subjectId")
    if b.scope in ("global", "product") and b.subjectId: raise HTTPException(400, f"A {b.scope} rule has no subjectId")
    if b.scope == "product" and b.product == "any": raise HTTPException(400, "Pick a product for a product rule")
    if b.scope == "creator" and not db.get(M.User, b.subjectId): raise HTTPException(404, "Creator not found")
    now = M.now_ms(); start = b.effectiveFrom or now
    if start < now - 60_000: raise HTTPException(400, "Rules can't start in the past — past transactions keep the rule that priced them")
    if b.effectiveTo is not None and b.effectiveTo <= start: raise HTTPException(400, "effectiveTo must be after effectiveFrom")
    prev = None
    if b.effectiveTo is None:  # a permanent rate replaces the open rule for the same slot from its start time
        for old in _same_slot(db, b):
            old.effective_to = start; prev = old.id
    r = L.CommissionRule(scope=b.scope, product=b.product, subject_id=b.subjectId, creator_share_bps=round(b.creatorSharePct * 100),
                         effective_from=start, effective_to=b.effectiveTo, supersedes=prev, note=b.note.strip(), created_by=a.handle)
    db.add(r); audit(db, a.handle, "commission.rule", f"{b.scope}/{b.product}/{b.subjectId or '-'} creator {b.creatorSharePct}% from {start}" + (f" to {b.effectiveTo}" if b.effectiveTo else ""))
    db.commit(); return rule_json(r)

@router.post("/admin/commission/rules/{rid}/end")
def end_rule(rid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if (g := MC.gate(db, a, "commission", "commission.end", {"rid": rid}, 0, f"end rule {rid}")): return g
    r = db.get(L.CommissionRule, rid)
    if not r: raise HTTPException(404, "Rule not found")
    now = M.now_ms()
    if r.effective_to is not None and r.effective_to <= now: raise HTTPException(409, "Rule already ended")
    if r.effective_from > now and r.supersedes:      # a planned change is cancelled: the rule it would have replaced goes on, so no day is without a rule
        old = db.get(L.CommissionRule, r.supersedes)
        if old and old.effective_to == r.effective_from: old.effective_to = r.effective_to
        for later in db.scalars(select(L.CommissionRule).where(L.CommissionRule.supersedes == r.id)): later.supersedes = r.supersedes
    r.effective_to = max(now, r.effective_from); audit(db, a.handle, "commission.end", rid); db.commit()
    return rule_json(r)

@router.get("/admin/commission/rules")
def list_rules(active: bool = False, scope: str | None = None, subjectId: str | None = None, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = L.active_rules(db) if active else select(L.CommissionRule)
    if scope: q = q.where(L.CommissionRule.scope == scope)
    if subjectId: q = q.where(L.CommissionRule.subject_id == subjectId)
    return [rule_json(r) for r in db.scalars(q.order_by(L.CommissionRule.at.desc()).limit(500))]

@router.get("/admin/commission/preview")
def preview(amount: int = Query(ge=1, le=100_000_000), product: str = "tip", creatorId: str | None = None, campaignId: str | None = None,
            a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if product not in L.PRODUCTS: raise HTTPException(400, "Unknown product")
    return L.split(db, amount, product, creatorId, campaignId)

@router.post("/admin/commission/defaults")
def apply_defaults(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Create the proposed launch rates (tips 90/10, memberships 85/15, gifts 80/20, digital goods 90/10) for products
    that have no active product rule. Existing rules are left alone."""
    if (g := MC.gate(db, a, "commission", "commission.defaults", {}, 0, "apply launch commission defaults")): return g
    made = []
    for product, bps in L.BRIEF_DEFAULTS.items():
        exists = db.scalar(L.active_rules(db).where(L.CommissionRule.scope == "product", L.CommissionRule.product == product))
        if exists: continue
        r = L.CommissionRule(scope="product", product=product, creator_share_bps=bps, effective_from=M.now_ms(), note="launch default", created_by=a.handle)
        db.add(r); made.append(r)
    audit(db, a.handle, "commission.defaults", ",".join(r.product for r in made) or "none"); db.commit()
    return [rule_json(r) for r in made]


# ---------- ledger (staff) ----------
@router.get("/admin/ledger")
def admin_ledger(creatorId: str | None = None, account: Literal["creator", "platform"] | None = None, status: str | None = None, kind: str | None = None,
                 before: int | None = None, limit: int = Query(50, ge=1, le=200), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(L.LedgerEntry).order_by(L.LedgerEntry.at.desc(), L.LedgerEntry.id.desc()).limit(limit + 1)
    for col, v in ((L.LedgerEntry.creator_id, creatorId), (L.LedgerEntry.account, account), (L.LedgerEntry.status, status), (L.LedgerEntry.kind, kind)):
        if v: q = q.where(col == v)
    if before: q = q.where(L.LedgerEntry.at < before)
    rows = db.scalars(q).all()
    return {"items": [entry_json(e) for e in rows[:limit]], "next": rows[limit - 1].at if len(rows) > limit else None}

@router.get("/admin/ledger/summary")
def ledger_summary(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Platform revenue and creator liabilities straight from the ledger (live entries only; test-mode noted separately)."""
    L.release_due(db); db.commit()
    live = L.LedgerEntry.note != "test mode"
    plat = db.execute(select(L.LedgerEntry.kind, func.coalesce(func.sum(L.LedgerEntry.net), 0)).where(L.LedgerEntry.account == "platform", live).group_by(L.LedgerEntry.kind)).all()
    cre = db.execute(select(L.LedgerEntry.status, func.coalesce(func.sum(L.LedgerEntry.net), 0)).where(L.LedgerEntry.account == "creator", live, L.LedgerEntry.kind != "payout").group_by(L.LedgerEntry.status)).all()
    po = dict(db.execute(select(L.LedgerEntry.status, func.coalesce(func.sum(L.LedgerEntry.net), 0)).where(L.LedgerEntry.account == "creator", L.LedgerEntry.kind == "payout").group_by(L.LedgerEntry.status)).all())
    c = {k: int(v) for k, v in cre}; requested, paid = -int(po.get("requested", 0)), -int(po.get("paid", 0))
    avail = c.get("available", 0) - requested - paid
    return {"currency": "INR", "platformRevenue": {k: int(v) for k, v in plat}, "platformRevenueTotal": sum(int(v) for _, v in plat),
            "creatorLiabilities": {"pending": c.get("pending", 0), "available": avail, "held": c.get("held", 0), "payoutRequested": requested},
            "creatorLiabilitiesTotal": c.get("pending", 0) + avail + c.get("held", 0) + requested, "creatorPaid": paid,
            "holds": db.scalar(select(func.count()).select_from(L.PayoutHold)) or 0}

class HoldIn(BaseModel):
    creatorId: str = Field(max_length=40)
    hold: bool
    reason: str = Field(default="", max_length=200)

@router.post("/admin/ledger/holds")
def hold(b: HoldIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if not db.get(M.User, b.creatorId): raise HTTPException(404, "Creator not found")
    if b.hold and not b.reason.strip(): raise HTTPException(400, "Give a reason for the payout hold")
    if b.hold: L.set_hold(db, b.creatorId, True, b.reason, a.handle)
    else:
        L.creator_lock(db, b.creatorId); h = db.get(L.PayoutHold, b.creatorId, populate_existing=True)
        if h and h.reason.startswith("chargeback "):   # owner decision 44: a reason and a second person, always
            from . import disputes as D
            if len(b.reason.strip()) < 3: raise HTTPException(400, "Say why the dispute's hold ends before the dispute does")
            ids = [d["id"] for d in D.holding(db, b.creatorId)]
            if (g := MC.gate(db, a, "hold_end", "ledger.unhold", {"creatorId": b.creatorId, "reason": b.reason.strip(), "disputes": ids}, 0, f"end the dispute hold of {b.creatorId} — {b.reason.strip()}", always=True)): return g
        L.end_hold(db, b.creatorId, a.handle)
    audit(db, a.handle, "ledger.hold" if b.hold else "ledger.unhold", f"{b.creatorId} {b.reason}")
    db.commit(); return L.balances(db, b.creatorId)

def unhold_dispute(p: dict, ap: M.User, db: Session):
    """Carried out by the second person: only for the disputes the first one saw. They stay open; only their hold ends."""
    from . import disputes as D
    cid = p["creatorId"]; L.creator_lock(db, cid); h = db.get(L.PayoutHold, cid, populate_existing=True)
    if not h or not h.reason.startswith("chargeback ") or [d["id"] for d in D.holding(db, cid)] != p["disputes"]: raise HTTPException(409, "The hold or its disputes changed meanwhile. Nothing was changed; look again and ask anew")
    for i in p["disputes"]: db.merge(M.KV(ns=D.ENDED, key=i, value={"by": ap.handle, "reason": p["reason"], "at": M.now_ms()}))
    L.end_hold(db, cid, ap.handle); audit(db, ap.handle, "ledger.unhold_dispute", f"{cid} {', '.join(p['disputes'])} {p['reason']}"[:400])
    db.commit(); return L.balances(db, cid)

class AdjustIn(BaseModel):
    creatorId: str = Field(max_length=40)
    amount: int = Field(ge=-100_000_000, le=100_000_000)
    reason: str = Field(min_length=3, max_length=150)
    idempotencyKey: str = Field(min_length=8, max_length=80)

@router.post("/admin/ledger/adjustments")
def adjustment(b: AdjustIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    # LEDGER-10: several small ones to one creator in a day count together, so a large one can't be split to skip the second person
    L.creator_lock(db, b.creatorId)
    day = db.scalar(select(func.coalesce(func.sum(func.abs(L.LedgerEntry.net)), 0)).where(L.LedgerEntry.creator_id == b.creatorId, L.LedgerEntry.kind == "adjustment",
                    L.LedgerEntry.at >= M.now_ms() - 86_400_000, L.LedgerEntry.idem != f"adjust:{b.idempotencyKey}"))
    if (g := MC.gate(db, a, "adjustment", "ledger.adjustment", b.model_dump(), abs(b.amount), f"{b.creatorId} {b.amount} — {b.reason}", earlier=int(day))): return g
    if b.amount == 0: raise HTTPException(400, "Amount can't be 0")
    if not db.get(M.User, b.creatorId): raise HTTPException(404, "Creator not found")
    e = L.adjust(db, b.creatorId, b.amount, b.reason, b.idempotencyKey, a.handle)
    if e is None:
        db.rollback(); ex = db.scalar(select(L.LedgerEntry).where(L.LedgerEntry.idem == f"adjust:{b.idempotencyKey}"))
        return {**entry_json(ex), "duplicate": True}
    audit(db, a.handle, "ledger.adjust", f"{b.creatorId} {b.amount} {b.reason}"); db.commit()
    return entry_json(e)

@router.get("/admin/ledger/creators/{cid}")
def creator_balance(cid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if not db.get(M.User, cid): raise HTTPException(404, "Creator not found")
    b = L.balances(db, cid); db.commit(); return b


# ---------- creator (LoopVib Earn) ----------
@router.get("/me/earnings")
def my_earnings(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b = L.balances(db, u.id); db.commit()
    from .routes_money import settings
    s = settings(db)
    return {**b, "minPayout": s["minPayout"], "holdDays": s.get("holdDays", 7), "canRequestPayout": b["available"] >= s["minPayout"] and not b["onHold"],
            "payoutTax": __import__("app.payout_tax", fromlist=["rule"]).rule(db) is not None}      # tax is held back from payouts: the app shows how much before they sign

@router.get("/me/earnings/ledger")
def my_ledger(before: int | None = None, kind: str | None = None, limit: int = Query(30, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(L.LedgerEntry).where(L.LedgerEntry.account == "creator", L.LedgerEntry.creator_id == u.id).order_by(L.LedgerEntry.at.desc(), L.LedgerEntry.id.desc()).limit(limit + 1)
    if kind: q = q.where(L.LedgerEntry.kind == kind)
    if before: q = q.where(L.LedgerEntry.at < before)
    rows = db.scalars(q).all()
    return {"items": [{k: v for k, v in entry_json(e).items() if k not in ("account", "ruleId", "settlementId")} for e in rows[:limit]],
            "next": rows[limit - 1].at if len(rows) > limit else None}


MC.register("commission.create")(lambda db, p, ap: create_rule(RuleIn(**p), ap, db))
MC.register("commission.end")(lambda db, p, ap: end_rule(p["rid"], ap, db))
MC.register("commission.defaults")(lambda db, p, ap: {"created": apply_defaults(ap, db)})
MC.register("ledger.unhold")(lambda db, p, ap: unhold_dispute(p, ap, db))
MC.register("ledger.adjustment")(lambda db, p, ap: adjustment(AdjustIn(**p), ap, db))
