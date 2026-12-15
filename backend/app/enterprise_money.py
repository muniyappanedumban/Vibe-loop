"""LoopVib for Enterprise, part 4: agreed prices (entSlabs), one payment for all brands (entPayments, test mode only), the month's bill split by brand, and deals (entDeals).

Prices are set by finance staff and always take a second person. "view" replaces LoopVib's rate per 1,000 views when a company's campaign is approved; the other charges are quoted, and
charge nothing by themselves (the answer says which). A payment is an ordinary ad wallet top-up (routes_money.create_order) with a split by brand kept beside it: the wallet is credited only
by the verified webhook, and a live gateway is refused here. The split says whose money it was; it moves no budget."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import makerchecker as MC, models as M, models_ads as A, slabs
from .brands import Brand
from .db import get_db
from .enterprise import Ctx, company, my_brands, names, note_act, on, rs
from .enterprise_budgets import EXEC, ask
from .enterprise_campaigns import ScopeIn, within
from .enterprise_models import EntApproval, EntBranch, EntCampaignItem, EntCompany, EntDeal, EntPayment, EntPrice
from .perms import perm
from .security import audit, current_user

router = APIRouter(); FIN = perm("finance"); MAX = 1_000_000_000
CHARGES = ("view", "click", "lead", "join", "branch", "package"); APPLIED = ("view",); P = EntPrice

# ---------------- agreed prices ----------------
class PriceIn(BaseModel):
    """One price. companyId empty = every company. qty of "view" is in thousands of views."""
    model_config = ConfigDict(extra="forbid")
    companyId: str | None = Field(None, max_length=40); brandId: str = Field("", max_length=40); module: str = Field("", pattern="^(glow|hush)?$"); zone: str = Field("", max_length=60)
    charge: str = Field(pattern="^(view|click|lead|join|branch|package)$"); model: dict; on: bool = False; startAt: int | None = None; endAt: int | None = None; reason: str = Field(min_length=3, max_length=300)

def staff(a: M.User = Depends(FIN), db: Session = Depends(get_db)) -> M.User:
    if not on(db, None, "entSlabs"): raise HTTPException(404, "Not found")
    return a

def pj(p: EntPrice) -> dict:
    return {"id": p.id, "companyId": p.company_id, "brandId": p.brand_id, "module": p.module, "zone": p.zone, "charge": p.charge, "model": p.model, "on": p.on, "startAt": p.start_at, "endAt": p.end_at, "by": p.by, "approvedBy": p.approved_by, "at": p.at, "applied": p.charge in APPLIED}

def _price_ok(db: Session, b: PriceIn) -> dict:
    try: m = slabs.validate(b.model)
    except (slabs.SlabError, KeyError, TypeError) as e: raise HTTPException(400, f"Price: {e}")
    if b.charge == "view" and (m["type"] not in ("per_unit", "volume") or not all(100 <= n <= 10_000_000 for n in slabs.unit_amounts(m))): raise HTTPException(400, "Views: one rate or volume steps, ₹1 to ₹1,00,000 per 1,000 views")
    if b.companyId and not db.get(EntCompany, b.companyId): raise HTTPException(404, "Company not found")
    if b.brandId:
        r = db.get(Brand, b.brandId)
        if not b.companyId or not r or r.advertiser_id != b.companyId: raise HTTPException(400, "Choose a brand of this company")
    if b.startAt and b.endAt and b.endAt <= b.startAt: raise HTTPException(400, "The end must be after the start")
    return m

@router.get("/admin/ent/prices")
def prices(companyId: str | None = Query(None, max_length=40), a: M.User = Depends(staff), db: Session = Depends(get_db)):
    q = select(P).order_by(P.at.desc()).limit(500); return {"items": [pj(p) for p in db.scalars(q.where(or_(P.company_id == companyId, P.company_id.is_(None))) if companyId else q)], "charges": CHARGES, "applied": APPLIED}

def _save(db: Session, a: M.User, pid: str | None, b: PriceIn | None, reason: str, asked: str = ""):
    p = db.get(P, pid, with_for_update=True) if pid else None
    if pid and not p: raise HTTPException(404, "Price not found")
    m = _price_ok(db, b) if b else None
    if (g := MC.gate(db, a, "fee", "ent.price", {"id": pid, "body": b.model_dump() if b else None, "reason": reason, "by": a.handle}, 0, f"Enterprise price {'removed' if not b else 'changed' if pid else 'added'}: {reason}", always=True)): return g
    cid = b.companyId if b else p.company_id
    if not b: out = {"deleted": p.id}; db.delete(p)
    else:
        if not p: p = EntPrice(); db.add(p)
        p.company_id, p.brand_id, p.module, p.zone, p.charge, p.model, p.on, p.start_at, p.end_at = b.companyId, b.brandId, b.module, b.zone.strip(), b.charge, m, b.on, b.startAt, b.endAt; p.by, p.approved_by, p.at = asked or a.handle, a.handle if asked else "", M.now_ms(); db.flush(); out = pj(p)
    audit(db, a.handle, "ent.price", f"{pid or out.get('id')} {reason}"[:500])
    if cid: note_act(db, cid, a, "price.change", pid or out.get("id") or "", reason)
    db.commit(); return out

@MC.register("ent.price")
def _exec_price(db, p, approver): return _save(db, approver, p["id"], PriceIn(**p["body"]) if p["body"] else None, p["reason"], p["by"])

@router.post("/admin/ent/prices")
def add_price(b: PriceIn, a: M.User = Depends(staff), db: Session = Depends(get_db)): return _save(db, a, None, b, b.reason)
@router.put("/admin/ent/prices/{pid}")
def put_price(pid: str, b: PriceIn, a: M.User = Depends(staff), db: Session = Depends(get_db)): return _save(db, a, pid, b, b.reason)
@router.delete("/admin/ent/prices/{pid}")
def del_price(pid: str, reason: str = Query(min_length=3, max_length=300), a: M.User = Depends(staff), db: Session = Depends(get_db)): return _save(db, a, pid, None, reason)

def pick(db: Session, cid: str, charge: str, brand: str = "", module: str = "", zone: str = "", now: int | None = None) -> EntPrice | None:
    """The one price that holds: the company's own before the general one, then the closest (brand, zone, module), then the newest."""
    now = now or M.now_ms(); rows = db.scalars(select(P).where(P.on.is_(True), P.charge == charge, or_(P.company_id == cid, P.company_id.is_(None)), P.brand_id.in_(("", brand)), P.module.in_(("", module)), P.zone.in_(("", zone)),
                                               or_(P.start_at.is_(None), P.start_at <= now), or_(P.end_at.is_(None), P.end_at > now)))
    return max(rows, key=lambda p: (p.company_id is not None, bool(p.brand_id), bool(p.zone), bool(p.module), p.at, p.id), default=None)

class QuoteIn(BaseModel): companyId: str = Field(max_length=40); charge: str = Field(pattern="^(view|click|lead|join|branch|package)$"); qty: int = Field(ge=1, le=100_000_000); brandId: str = Field("", max_length=40); module: str = Field("", pattern="^(glow|hush)?$"); zone: str = Field("", max_length=60)

def _quote(db: Session, cid: str, b) -> dict:
    p = pick(db, cid, b.charge, b.brandId, b.module, b.zone)
    if not p: return {"price": None, "total": None, "lines": []}
    try: q = slabs.compute(p.model, b.qty)
    except slabs.SlabError as e: raise HTTPException(400, str(e))
    return {"price": pj(p), "total": q["total"], "lines": q["lines"]}

@router.post("/admin/ent/prices/quote")
def quote(b: QuoteIn, a: M.User = Depends(staff), db: Session = Depends(get_db)): return _quote(db, b.companyId, b)

@router.get("/ent/prices")
def my_prices(x: Ctx = Depends(company("entSlabs", "billing.read"))):
    if x.scope: raise HTTPException(403, "Prices are for people who see the whole company")
    now = M.now_ms(); return {"items": [{k: v for k, v in pj(p).items() if k not in ("by", "approvedBy", "companyId")} for p in x.db.scalars(select(P).where(P.on.is_(True), or_(P.company_id == x.id, P.company_id.is_(None)), or_(P.end_at.is_(None), P.end_at > now)).order_by(P.charge, P.at))]}

def cpm(db: Session, c: A.Campaign) -> int | None:
    """Paise per 1,000 views agreed with this campaign's company; None = LoopVib's usual price. Volume: the best step this budget reaches."""
    if not on(db, None, "entSlabs") or not db.get(EntCompany, c.advertiser_id): return None
    from .ads_auction import HUSH_PLACEMENTS
    it = db.get(EntCampaignItem, c.id); at = {p in HUSH_PLACEMENTS for p in c.placements or []}; mod = ("hush" if True in at else "glow") if len(at) == 1 else ""
    p = pick(db, c.advertiser_id, "view", (c.creative or {}).get("brandId") or "", mod, it.zone if it else "")
    if not p: return None
    if p.model["type"] == "per_unit": return int(p.model["unit"])
    t = p.model["tiers"]; return int(next((s["unit"] for s in reversed(t) if s["unit"] and c.budget // s["unit"] >= s["from"]), t[0]["unit"]))

def lapsed(db: Session, c: A.Campaign) -> bool:
    """A company with a price per views on file that no longer holds (ended or switched off). Asked only when cpm() found none."""
    return bool(db.get(EntCompany, c.advertiser_id)) and db.scalar(select(P.id).where(P.charge == "view", or_(P.company_id == c.advertiser_id, P.company_id.is_(None)), P.start_at.is_(None) | (P.start_at <= M.now_ms())).limit(1)) is not None

# ---------------- one payment for all brands ----------------
class PayIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    split: dict[str, int] = Field(min_length=1, max_length=200); po: str = Field("", max_length=40); idem: str = Field(min_length=8, max_length=60)

def _whole(x: Ctx):
    if x.scope: raise HTTPException(403, "Payments are for people who see the whole company")

def test_only(db: Session):
    from .routes_money import get_config
    if any((get_config(db, p) or {}).get("mode") == "live" for p in ("razorpay", "cashfree", "phonepe", "paytm", "payu")): raise HTTPException(403, "Company payments run in test mode only for now")

def payj(x: Ctx, p: EntPayment, n: dict) -> dict:
    o = x.db.get(M.Order, p.order_id) if p.order_id else None; w = x.db.scalar(select(EntApproval.status).where(EntApproval.company_id == x.id, EntApproval.kind == "payment", EntApproval.ref == p.id).order_by(EntApproval.at.desc()).limit(1))
    s = {"paid": "paid", "refunded": "refunded", "failed": "failed", "expired": "failed"}.get(o.status, "paying") if o else {"waiting": "waiting", "approved": "ready", "auto": "ready"}.get(w, "refused")
    return {"id": p.id, "total": p.total, "split": [{"brandId": k, "brand": n.get(k, ""), "amount": v} for k, v in p.split.items()], "po": p.po, "status": s, "orderId": p.order_id, "payUrl": o.pay_url if o and s == "paying" else None, "testMode": True, "at": p.at}

@router.get("/ent/payments")
def payments(x: Ctx = Depends(company("entPayments", "billing.read"))):
    _whole(x); n = names(x); return {"items": [payj(x, p, n) for p in x.db.scalars(select(EntPayment).where(EntPayment.company_id == x.id).order_by(EntPayment.at.desc()).limit(100))]}

@router.post("/ent/payments")
def pay_new(b: PayIn, x: Ctx = Depends(company("entPayments", "billing.write"))):
    """Writes down what is to be paid. Over the company's limit for one person it waits for another; paying is the next step."""
    from .routes_advertisers import policy
    _whole(x); x.lock(); old = x.db.scalar(select(EntPayment).where(EntPayment.company_id == x.id, EntPayment.idem == b.idem)); n = names(x)
    if old:
        if old.split != b.split or old.po != b.po.strip(): raise HTTPException(409, "This was already sent with other amounts")
        return payj(x, old, n)
    if set(b.split) - {r.id for r in my_brands(x)}: raise HTTPException(404, "Brand not found")
    if any(v < 100 for v in b.split.values()): raise HTTPException(400, "Each brand's part is at least ₹1")
    t = sum(b.split.values()); lo = int(policy(x.db)["minTopup"])
    if not lo <= t <= 100_000_000: raise HTTPException(400, f"One payment is {rs(lo)} to {rs(100_000_000)}")
    p = EntPayment(company_id=x.id, total=t, split=b.split, po=b.po.strip(), idem=b.idem, user_id=x.u.id); x.db.add(p); x.db.flush()
    ask(x, "payment", t, {"id": p.id, "total": t, "split": b.split, "po": p.po}, ref=p.id); x.act("payment.new", p.id, rs(t)); x.db.commit(); return payj(x, p, n)

EXEC["payment"] = (lambda x, d: None, lambda x, d: not x.scope)      # approved = may be paid; nothing is charged by the approval itself

@router.post("/ent/payments/{pid}/pay")
def pay(pid: str, x: Ctx = Depends(company("entPayments", "billing.write"))):
    """Opens the test payment page. The wallet is credited by the verified webhook only, once per order."""
    from .routes_advertisers import policy
    from .routes_money import create_order, gate
    _whole(x); gate(x.db, x.u, "money"); gate(x.db, x.u, "ads"); test_only(x.db)
    if x.adv.status != "verified" and policy(x.db)["requireVerified"] is not False: raise HTTPException(403, "Your business needs verification before adding funds")
    p = x.db.scalar(select(EntPayment).where(EntPayment.id == pid, EntPayment.company_id == x.id).with_for_update().execution_options(populate_existing=True))
    if not p: raise HTTPException(404, "Payment not found")
    s = payj(x, p, names(x))
    if s["status"] == "paying" and s["payUrl"]: return s
    if s["status"] not in ("ready", "failed"): raise HTTPException(409, {"waiting": "Somebody else has to approve this payment first", "refused": "This payment was refused", "paid": "This is already paid"}.get(s["status"], "This payment is still being checked"))
    def link(o: M.Order): p.order_id = o.id
    create_order(x.db, x.u, kind="ad_topup", ref_id=x.id, creator_id=None, amount=p.total, currency="INR", provider=None, description=f"Ad wallet, all brands · {x.adv.business_name}", note=f"ent:{p.id}", on_created=link)
    x.db.refresh(p); x.act("payment.open", p.id, p.order_id or ""); x.db.commit(); return payj(x, p, names(x))

@router.get("/ent/invoices/{month}")
def bill(month: str, x: Ctx = Depends(company("entPayments", "billing.read"))):
    """The month's one invoice, and whose spend it is. The invoice is LoopVib's ordinary one (one per business per month)."""
    import re
    from .routes_ad_billing import AdInvoice, _span, inv_json
    _whole(x)
    if not re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", month): raise HTTPException(400, "Month as 2026-12")
    a, z = _span(x.db, month); W = A.AdWalletEntry; n = names(x); g: dict = {}
    for cr, amt in x.db.execute(select(A.Campaign.creative, func.sum(W.amount)).select_from(W).outerjoin(A.Campaign, A.Campaign.id == W.campaign_id).where(W.advertiser_id == x.id, W.kind.in_(("spend", "refund")), W.at >= a, W.at < z).group_by(W.campaign_id, A.Campaign.id)):
        k = (cr or {}).get("brandId") or ""; g[k] = g.get(k, 0) - int(amt)
    inv = x.db.scalar(select(AdInvoice).where(AdInvoice.advertiser_id == x.id, AdInvoice.month == month))
    return {"month": month, "invoice": inv_json(inv, x.db, full=True) if inv else None, "spend": sum(g.values()), "byBrand": [{"brandId": k, "brand": n.get(k) or "No brand", "spend": v} for k, v in sorted(g.items(), key=lambda t: -t[1])]}

# ---------------- deals ----------------
class DealIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=120); text: str = Field("", max_length=500); scope: ScopeIn; startAt: int; endAt: int; cap: int = Field(0, ge=0, le=100_000_000)      # cap: how many times in all; 0 = no limit

def dj(d: EntDeal, w: str | None = None) -> dict:
    now = M.now_ms(); s = "draft" if d.status == "waiting" and not w else "ended" if d.status == "on" and now >= d.end_at else "used up" if d.status == "on" and d.cap and d.used >= d.cap else d.status
    return {"id": d.id, "title": d.title, "text": d.text, "scope": d.scope, "startAt": d.start_at, "endAt": d.end_at, "cap": d.cap, "used": d.used, "status": s, "approvalId": w, "at": d.at}

def _wait(x: Ctx, ids: list) -> dict: return dict(x.db.execute(select(EntApproval.ref, EntApproval.id).where(EntApproval.company_id == x.id, EntApproval.kind == "deal", EntApproval.status == "waiting", EntApproval.ref.in_(ids))).all())
def _deal(x: Ctx, i: str) -> EntDeal:
    d = x.db.scalar(select(EntDeal).where(EntDeal.id == i, EntDeal.company_id == x.id).with_for_update().execution_options(populate_existing=True))
    if not d or not within(x, d.scope): raise HTTPException(404, "Deal not found")
    return d
RD, WR = company("entDeals", "campaigns.read"), company("entDeals", "campaigns.write")

@router.get("/ent/deals")
def deals(x: Ctx = Depends(RD)):
    rows = [d for d in x.db.scalars(select(EntDeal).where(EntDeal.company_id == x.id).order_by(EntDeal.at.desc()).limit(200)) if within(x, d.scope)]; w = _wait(x, [d.id for d in rows]); return {"items": [dj(d, w.get(d.id)) for d in rows]}

@router.post("/ent/deals")
def deal_new(b: DealIn, x: Ctx = Depends(WR)):
    """Saved, and sent to somebody else in the company: a deal is a promise to customers, so it always takes two people."""
    from .enterprise_campaigns import parts
    s = b.scope.model_dump(); parts(x, s, "branch" if s["branchIds"] or s["zones"] else "brand")
    if not within(x, s): raise HTTPException(403, "Part of this is outside your part of the company")
    if b.endAt <= b.startAt or b.endAt <= M.now_ms() or b.endAt - b.startAt > 366 * 86_400_000: raise HTTPException(400, "Choose an end after the start, within a year")
    x.lock(); d = EntDeal(company_id=x.id, scope=s, title=b.title.strip(), text=b.text.strip(), start_at=b.startAt, end_at=b.endAt, cap=b.cap, status="waiting", user_id=x.u.id); x.db.add(d); x.db.flush()
    r = ask(x, "deal", 0, {"id": d.id, "title": d.title, "text": d.text, "scope": s, "startAt": d.start_at, "endAt": d.end_at, "cap": d.cap}, ref=d.id, force=True); x.db.commit(); return dj(d, r.id)

def _start(x: Ctx, d: dict) -> str | None:
    r = x.db.scalar(select(EntDeal).where(EntDeal.id == d["id"], EntDeal.company_id == x.id).with_for_update())
    if not r or r.status != "waiting" or r.end_at <= M.now_ms(): return "This deal was stopped, or its time is over"
    r.status = "on"; return None
EXEC["deal"] = (_start, lambda x, d: "campaigns.write" in x.can and within(x, d["scope"]))

@router.post("/ent/deals/{i}/{what}")
def deal_do(i: str, what: str, x: Ctx = Depends(WR)):
    """stop: at once, by one person. use: one customer got it; counted under a lock, never past the limit."""
    d = _deal(x, i); now = M.now_ms()
    if what == "stop":
        if d.status == "stopped": return dj(d)
        d.status = "stopped"; x.act("deal.stop", d.id, d.title)
    elif what == "use":
        if d.status != "on" or not d.start_at <= now < d.end_at: raise HTTPException(409, "This deal isn't running")
        if d.cap and d.used >= d.cap: raise HTTPException(409, "This deal is used up")
        d.used += 1
    else: raise HTTPException(404, "Not found")
    x.db.commit(); return dj(d)

@router.get("/brands/{bid}/deals")
def brand_deals(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What people see on the brand's page: running deals of that brand, with the towns they are for."""
    b = db.get(Brand, bid); c = db.get(EntCompany, b.advertiser_id) if b and b.advertiser_id and b.status == "active" else None; now = M.now_ms()
    if not c or c.status != "on" or not (c.features or {}).get("deals") or not on(db, u, "entDeals"): return {"items": []}
    out = []
    for d in db.scalars(select(EntDeal).where(EntDeal.company_id == c.id, EntDeal.status == "on", EntDeal.start_at <= now, EntDeal.end_at > now, or_(EntDeal.cap == 0, EntDeal.used < EntDeal.cap)).order_by(EntDeal.end_at).limit(200)):
        s = d.scope; at: list = []
        if s["brandIds"] and bid not in s["brandIds"]: continue
        if s["branchIds"] or s["zones"]:
            w = [EntBranch.company_id == c.id, EntBranch.brand_id == bid, EntBranch.status == "open"]
            if s["branchIds"]: w.append(EntBranch.id.in_(s["branchIds"]))
            if s["zones"]: w.append(EntBranch.zone.in_(s["zones"]))
            at = [{"name": n_, "city": t} for n_, t in db.execute(select(EntBranch.name, EntBranch.city).where(*w).order_by(EntBranch.name).limit(50))]
            if not at: continue
        out.append({"id": d.id, "title": d.title, "text": d.text, "endAt": d.end_at, "branches": at})
    return {"items": out[:20]}
