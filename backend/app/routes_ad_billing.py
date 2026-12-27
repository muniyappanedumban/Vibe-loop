"""ADS-4 Ads billing (India) and LS-3 GST admin.

Advertiser side (Business → Billing):
  GET/PUT /business/billing           GSTIN + state (place of supply), monthly account spend limit, low-balance recharge alert
  POST    /business/billing/recharge  a top-up payment link for the saved recharge amount (sandbox link on staging)
  GET     /business/invoices[/{id}]   monthly tax invoices / credit notes
Finance side:
  PUT  /admin/advertisers/{aid}/credit   post-paid credit line for agencies (limit + terms; raising it goes through maker-checker)
  POST /admin/ads/invoices/run?month=    issue the month's invoices (idempotent per advertiser + month)
  GET  /admin/ads/invoices               list
  GET/PUT /admin/gst/settings            platform GSTIN, state, rate (maker-checker 'tax' when on)
  GET  /admin/gst/report[.csv]           GSTR-style summary for a period

Honest limits: no card-on-file, so "auto-recharge" is a low-balance alert with a one-tap payment link, not a silent charge.
Ad spend is recognised GST-inclusive as it happens; the monthly invoice moves the GST part out of revenue into tax_payable.
A month whose net spend is negative (refunds of an earlier month's spend) gets a credit note."""
import csv, io
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, select, func, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, Session
from sqlalchemy.exc import IntegrityError
from .db import Base, get_db
from . import money_limits
from . import models as M
from . import models_ads as A
from . import gst
from .security import current_user, audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
DAY = 86_400_000
ALERT_EVERY = DAY


class AdBilling(Base):
    """Per-advertiser billing profile."""
    __tablename__ = "ad_billing"
    advertiser_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    gstin: Mapped[str] = mapped_column(String(15), default="")
    state_code: Mapped[str] = mapped_column(String(2), default="")
    spend_limit_month: Mapped[int | None] = mapped_column(Integer, nullable=True)   # paise; None = no limit
    credit_limit: Mapped[int] = mapped_column(Integer, default=0)                   # paise; wallet may go this far below zero
    credit_terms_days: Mapped[int] = mapped_column(Integer, default=0)
    recharge_on: Mapped[bool] = mapped_column(Boolean, default=False)
    recharge_below: Mapped[int] = mapped_column(Integer, default=0)
    recharge_amount: Mapped[int] = mapped_column(Integer, default=0)
    alerted_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class AdInvoice(Base):
    __tablename__ = "ad_invoices"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("inv"))
    number: Mapped[str] = mapped_column(String(32), unique=True)      # VL/2026-27/A/000001 (credit notes: /C/)
    fy: Mapped[str] = mapped_column(String(7), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(12))                     # invoice | credit_note
    advertiser_id: Mapped[str] = mapped_column(String(40), index=True)
    month: Mapped[str] = mapped_column(String(7))
    gross: Mapped[int] = mapped_column(Integer)                       # net spend, GST-inclusive (absolute for credit notes)
    taxable: Mapped[int] = mapped_column(Integer)
    cgst: Mapped[int] = mapped_column(Integer, default=0); sgst: Mapped[int] = mapped_column(Integer, default=0); igst: Mapped[int] = mapped_column(Integer, default=0)
    buyer_gstin: Mapped[str] = mapped_column(String(15), default="")
    place_of_supply: Mapped[str] = mapped_column(String(2), default="")
    tax_invoice: Mapped[bool] = mapped_column(Boolean, default=False)  # False when GST is off (plain statement invoice)
    due_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    by: Mapped[str] = mapped_column(String(120), default="system")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("advertiser_id", "month", name="uq_ad_invoices_adv_month"),)


# ---------------- helpers used by Adworks delivery ----------------
def profile(db: Session, adv_id: str) -> AdBilling:
    return db.get(AdBilling, adv_id) or AdBilling(advertiser_id=adv_id, credit_limit=0)

def spendable(db: Session, adv_id: str) -> int:
    """Wallet balance plus any credit line (agencies on post-paid terms)."""
    from .routes_advertisers import wallet
    from .ads_money import stopped
    if stopped(db, adv_id, "wallet"): return 0      # staff put the wallet on hold: nothing is shown or charged
    return wallet(db, adv_id) + (profile(db, adv_id).credit_limit or 0)

IST_MS = 19_800_000
def month_spend(db: Session, adv_id: str, now: int) -> int:
    from .routes_advertisers import month_range
    import datetime as dt
    start, end, _ = month_range(dt.datetime.fromtimestamp((now + IST_MS) / 1000, dt.timezone.utc).strftime("%Y-%m"))
    return -int(db.scalar(select(func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(
        A.AdWalletEntry.advertiser_id == adv_id, A.AdWalletEntry.kind == "spend", A.AdWalletEntry.at >= start, A.AdWalletEntry.at < end)) or 0)

def limit_left(db: Session, adv_id: str, now: int) -> int | None:
    """Remaining monthly account spend limit (None = unlimited)."""
    lim = profile(db, adv_id).spend_limit_month
    return None if lim is None else max(0, lim - month_spend(db, adv_id, now))

def can_spend(db: Session, adv_id: str, amount: int, now: int, campaign_id: str | None = None) -> int:
    """How much of `amount` may be charged now: capped by wallet + credit and the monthly spend limit, and for a company by its budgets (0 while staff froze it)."""
    from .enterprise_budgets import room
    if amount > 0: amount = room(db, adv_id, amount, now, campaign_id)
    left = limit_left(db, adv_id, now)
    return max(0, min(amount, spendable(db, adv_id), amount if left is None else left))

def after_spend(db: Session, adv_id: str):
    """Low-balance alert (at most once a day) with a recharge prompt when the advertiser turned it on."""
    b = db.get(AdBilling, adv_id)
    if not b or not b.recharge_on or not b.recharge_amount: return
    now = M.now_ms()
    if spendable(db, adv_id) >= b.recharge_below or (b.alerted_at and now - b.alerted_at < ALERT_EVERY): return
    adv = db.get(A.Advertiser, adv_id)
    if not adv: return
    b.alerted_at = now
    from .notice_words import lang_of, say
    db.add(M.Notice(user_id=adv.owner_id, kind="business", title=(w := say(db, "ads.low", lang_of(db, adv.owner_id), limit=f"₹{b.recharge_below / 100:g}", add=f"₹{b.recharge_amount / 100:g}"))[0], body=w[1], route="BusinessBilling"))


# ---------------- advertiser ----------------
def billing_json(db: Session, adv_id: str) -> dict:
    from .routes_advertisers import wallet
    from .campaign_budget import aside_on, set_aside
    b = profile(db, adv_id); now = M.now_ms(); held = set_aside(db, adv_id) if aside_on(db) else None
    return {**({} if held is None else {"setAside": held, "freeForNew": max(0, spendable(db, adv_id) - held)}), "gstin": b.gstin, "stateCode": b.state_code, "spendLimitMonth": b.spend_limit_month, "spentThisMonth": month_spend(db, adv_id, now),
            "limitLeft": limit_left(db, adv_id, now), "wallet": wallet(db, adv_id), "creditLimit": b.credit_limit, "creditTermsDays": b.credit_terms_days,
            "spendable": spendable(db, adv_id), "recharge": {"on": b.recharge_on, "below": b.recharge_below, "amount": b.recharge_amount},
            "gstOn": gst.on(db)}

class BillingIn(BaseModel):
    gstin: str = Field(default="", max_length=15)
    stateCode: str = Field(default="", max_length=2, pattern=r"^([0-9]{2})?$")
    spendLimitMonth: int | None = Field(default=None, ge=0, le=2_000_000_000)      # what the column can hold; more answered with an error of the server
    rechargeOn: bool = False
    rechargeBelow: int = Field(default=0, ge=0, le=100_000_000)
    rechargeAmount: int = Field(default=0, ge=0, le=100_000_000)

@router.get("/business/billing")
def get_billing(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    return billing_json(db, my_adv(db, u).id)

@router.put("/business/billing")
def put_billing(b: BillingIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv, policy
    a = my_adv(db, u)
    g = b.gstin.strip().upper()
    if g and not gst.valid_gstin(g): raise HTTPException(400, "That GSTIN doesn't look right (15 characters, e.g. 33ABCDE1234F1Z5)")
    if b.rechargeOn and b.rechargeAmount < policy(db)["minTopup"]: raise HTTPException(400, f"Recharge amount must be at least ₹{policy(db)['minTopup'] / 100:g}")
    x = db.get(AdBilling, a.id) or AdBilling(advertiser_id=a.id)
    x.gstin = g; x.state_code = (g[:2] if g else b.stateCode); x.spend_limit_month = b.spendLimitMonth
    x.recharge_on, x.recharge_below, x.recharge_amount = b.rechargeOn, b.rechargeBelow, b.rechargeAmount
    db.merge(x); audit(db, u.handle, "business.billing", f"{a.id} limit={b.spendLimitMonth} gstin={'set' if g else '-'}"); db.commit()
    return billing_json(db, a.id)

@router.post("/business/billing/recharge")
def recharge(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv, topup, TopupIn
    a = my_adv(db, u); b = db.get(AdBilling, a.id)
    if not b or not b.recharge_amount: raise HTTPException(400, "Set a recharge amount in Billing first")
    return topup(TopupIn(amount=b.recharge_amount), u, db)

def inv_json(i: AdInvoice, db: Session, full: bool = False) -> dict:
    d = {"id": i.id, "number": i.number, "kind": i.kind, "month": i.month, "fy": i.fy, "gross": i.gross, "taxable": i.taxable, "cgst": i.cgst, "sgst": i.sgst,
         "igst": i.igst, "tax": i.cgst + i.sgst + i.igst, "taxInvoice": i.tax_invoice, "buyerGstin": i.buyer_gstin, "placeOfSupply": i.place_of_supply,
         "dueAt": i.due_at, "at": i.at, "advertiserId": i.advertiser_id}
    if full:
        adv = db.get(A.Advertiser, i.advertiser_id)
        d["seller"] = gst.seller_for(db, f"adinv:{i.advertiser_id}:{i.month}")      # R111: as when the invoice was made
        d["buyer"] = {"name": (adv.legal_name or adv.business_name) if adv else "", "address": adv.address if adv else "", "gstin": i.buyer_gstin}
        d["sac"] = "998365"  # SAC: sale of internet advertising space
        d["lines"] = [{"description": f"Online advertising services, {i.month}", "taxable": i.taxable, "rateBps": snap.rate_bps if (snap := db.scalar(select(gst.TaxSnapshot).where(gst.TaxSnapshot.ref == f"adinv:{i.advertiser_id}:{i.month}"))) and i.tax_invoice else 0}]
    pu = db.get(M.KV, (PROMO_NS, f"adPromoUsed:{i.advertiser_id}:{i.month}"))
    if pu and (pu.value or {}).get("used"): d["promoDiscount"] = int(pu.value["used"])      # spend paid by promo credit: not billed, no GST (L1485)
    return d

@router.get("/business/invoices")
def my_invoices(resp: Response, limit: int = Query(200, ge=1, le=200), before: str | None = Query(None, max_length=80),
                u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    from .paging import page
    a = my_adv(db, u)
    rows = page(db, select(AdInvoice).where(AdInvoice.advertiser_id == a.id), AdInvoice.at, AdInvoice.id, limit, before, resp)
    return {"invoices": [inv_json(i, db) for i in rows]}

@router.get("/business/invoices/{iid}")
def my_invoice(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_advertisers import my_adv
    a = my_adv(db, u); i = db.get(AdInvoice, iid)
    if not i or i.advertiser_id != a.id: raise HTTPException(404, "Invoice not found")
    from . import money_pauses; money_pauses.check(db, "receipts")
    return inv_json(i, db, full=True)

@router.get("/business/invoices/{iid}/pdf")
def my_invoice_pdf(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R193: the advertiser's own ad invoice as an A4 PDF (features.invoicePdf, OFF: 404)."""
    from .realtime import feature
    if feature(db, None, "invoicePdf") is not True: raise HTTPException(404, "Not available")
    d = my_invoice(iid, u, db)
    from fastapi.responses import Response as R
    from . import invoice_pdf
    return R(invoice_pdf.render_ad(d), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{d.get("number") or d["id"]}.pdf"'.replace("/", "-"), "Cache-Control": "private, no-store"})


# ---------------- finance ----------------
class CreditIn(BaseModel):
    creditLimit: int = Field(ge=0, le=2_000_000_000); termsDays: int = Field(default=30, ge=0, le=90); reason: str = Field(min_length=3, max_length=200)

@router.put("/admin/advertisers/{aid}/credit")
def set_credit(aid: str, b: CreditIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    adv = db.get(A.Advertiser, aid)
    if not adv: raise HTTPException(404, "Advertiser not found")
    if adv.status != "verified": raise HTTPException(400, "Only verified businesses can get a credit line")
    cur = profile(db, aid).credit_limit or 0
    if (g := MC.gate(db, a, "credit_line", "ads.credit", {"aid": aid, **b.model_dump()}, max(0, b.creditLimit - cur),
                     f"{adv.business_name}: credit ₹{cur / 100:g} → ₹{b.creditLimit / 100:g} — {b.reason}")): return g
    x = db.get(AdBilling, aid) or AdBilling(advertiser_id=aid)
    x.credit_limit, x.credit_terms_days = b.creditLimit, b.termsDays
    db.merge(x); audit(db, a.handle, "ads.credit", f"{aid} {cur}→{b.creditLimit} {b.termsDays}d {b.reason}"); db.commit()
    return billing_json(db, aid)

def _exec_credit(db, payload, approver):
    p = dict(payload); aid = p.pop("aid")
    return set_credit(aid, CreditIn(**p), approver, db)

def _next_number(db: Session, fy: str, kind: str) -> tuple[int, str]:
    seq = int(db.scalar(select(func.coalesce(func.max(AdInvoice.seq), 0)).where(AdInvoice.fy == fy, AdInvoice.kind == kind)) or 0) + 1
    return seq, f"VL/{fy}/{'A' if kind == 'invoice' else 'C'}/{seq:06d}"

def _span(db: Session, month: str) -> tuple[int, int]:
    """The spend an invoice covers: a month in India. Invoices made before 3 Dec 2026 cover UTC months, which end 5:30 hours later: up to the newest of those months
    the old limits stay, and the month after it starts where they stop, so no hour is billed twice or never."""
    from .kvutil import kv_lock
    from .routes_advertisers import month_range
    r = db.get(M.KV, ("money", "adUtcMonths")) or kv_lock(db, "money", "adUtcMonths", {"last": db.scalar(select(func.max(AdInvoice.month))) or ""})
    start, end, _ = month_range(month); last = r.value["last"]
    if last and month <= last: return start + IST_MS, end + IST_MS
    return (start + IST_MS if last and month_range(last)[1] == start else start), end

PROMO_NS = "money"


def promo_used(db: Session, adv_id: str, month: str, start: int, end: int, net: int) -> int:
    """How much of this month's net spend promo ad credit paid for. Promo is used first: unused promo at the start of the month plus promo
    granted in it, up to the spend. The remainder carries over (KV money/adPromoLeft:<adv>); the month's figure is kept once
    (money/adPromoUsed:<adv>:<month>), so a rerun takes nothing twice. A credit-note month uses none.
    Months must be run in order (the monthly run does): a month never run adds its granted promo to nothing (tab vibeloop3 nit)."""
    from .kvutil import kv_lock
    done = db.get(M.KV, (PROMO_NS, f"adPromoUsed:{adv_id}:{month}"))
    if done: return int((done.value or {}).get("used", 0))
    granted = int(db.scalar(select(func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(A.AdWalletEntry.advertiser_id == adv_id, A.AdWalletEntry.kind == "promo",
                                                                                     A.AdWalletEntry.at >= start, A.AdWalletEntry.at < end)) or 0)
    left = kv_lock(db, PROMO_NS, f"adPromoLeft:{adv_id}", {"n": 0}); have = int((left.value or {}).get("n", 0)) + granted
    if not have: return 0
    used = min(have, max(0, net))
    left.value = {"n": have - used}; db.add(M.KV(ns=PROMO_NS, key=f"adPromoUsed:{adv_id}:{month}", value={"used": used, "granted": granted})); db.flush()
    return used


def issue(db: Session, adv: A.Advertiser, month: str, by: str) -> AdInvoice | None:
    """One invoice (or credit note) per advertiser per month from net spend (spend − refunds booked that month)."""
    from .routes_advertisers import month_range
    if db.scalar(select(AdInvoice.id).where(AdInvoice.advertiser_id == adv.id, AdInvoice.month == month)): return None
    start, end = _span(db, month)
    rows = db.execute(select(A.AdWalletEntry.kind, func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).where(
        A.AdWalletEntry.advertiser_id == adv.id, A.AdWalletEntry.kind.in_(("spend", "refund", "bizapi")), A.AdWalletEntry.at >= start, A.AdWalletEntry.at < end
    ).group_by(A.AdWalletEntry.kind)).all()
    k = {r[0]: int(r[1]) for r in rows}
    net = -k.get("spend", 0) - k.get("bizapi", 0) - k.get("refund", 0)      # Business API messages are billed with the month's ads
    net -= promo_used(db, adv.id, month, start, end, net)      # L1485 (tab vibeloop3): promo credit is a discount; GST only on what was paid
    if net == 0: return None
    s = gst.settings(db); bp = profile(db, adv.id)
    buyer_gstin = bp.gstin or (adv.tax_id.strip().upper() if gst.valid_gstin(adv.tax_id.strip().upper()) else "")
    kind = "invoice" if net > 0 else "credit_note"
    fy = gst.fy_of(month_range(month)[0])
    taxable, cgst, sgst, igst, pos, taxed = abs(net), 0, 0, 0, bp.state_code or s["stateCode"], False
    if gst.on(db):
        snap = gst.snapshot(db, "ad_spend", f"adinv:{adv.id}:{month}", net, adv.id, buyer_gstin=buyer_gstin or None, buyer_state=bp.state_code or None, category="ad_spend")
        if snap:
            taxable, cgst, sgst, igst, pos, taxed = abs(snap.taxable), abs(snap.cgst), abs(snap.sgst), abs(snap.igst), snap.place_of_supply, True
    for _ in range(3):  # numbering race with a parallel run → retry with the next number
        seq, number = _next_number(db, fy, kind)
        inv = AdInvoice(number=number, fy=fy, seq=seq, kind=kind, advertiser_id=adv.id, month=month, gross=abs(net), taxable=taxable, cgst=cgst, sgst=sgst,
                        igst=igst, buyer_gstin=buyer_gstin, place_of_supply=pos, tax_invoice=taxed, by=by,
                        due_at=(M.now_ms() + bp.credit_terms_days * DAY) if bp.credit_limit else None)
        try:
            with db.begin_nested(): db.add(inv); db.flush()
            gst.keep_seller(db, f"adinv:{adv.id}:{month}")      # R111: the seller as of issue, also for invoices without GST
        except IntegrityError:
            if db.scalar(select(AdInvoice.id).where(AdInvoice.advertiser_id == adv.id, AdInvoice.month == month)): return None
            continue
        if taxed:
            from . import journal
            journal.on_ad_tax(db, inv.id, (cgst + sgst + igst) * (1 if kind == "invoice" else -1))
        return inv
    raise HTTPException(409, "Couldn't number the invoice — try again")

@router.post("/admin/ads/invoices/run")
def run_invoices(month: str = Query(..., pattern=r"^\d{4}-\d{2}$"), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Issue the month's invoices for every advertiser with net spend. Only for months that have ended. Idempotent."""
    from .routes_advertisers import month_range
    _, end, _ = month_range(month)
    if end > M.now_ms(): raise HTTPException(400, "That month hasn't ended yet")
    issued = [inv_json(i, db) for adv in db.scalars(select(A.Advertiser).order_by(A.Advertiser.at)) if (i := issue(db, adv, month, a.handle))]
    audit(db, a.handle, "ads.invoices", f"{month} issued={len(issued)}"); db.commit()
    return {"month": month, "issued": issued}

@router.get("/admin/ads/invoices")
def list_invoices(month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"), advertiserId: str | None = None, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(AdInvoice)
    if month: q = q.where(AdInvoice.month == month)
    if advertiserId: q = q.where(AdInvoice.advertiser_id == advertiserId)
    return {"invoices": [inv_json(i, db) for i in db.scalars(q.order_by(AdInvoice.at.desc()).limit(500))]}

@router.get("/admin/ads/invoices/{iid}")
def get_invoice(iid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    i = db.get(AdInvoice, iid)
    if not i: raise HTTPException(404, "Invoice not found")
    return inv_json(i, db, full=True)


# ---------------- GST settings + report ----------------
class GstIn(BaseModel):
    enabled: bool
    gstin: str = Field(default="", max_length=15)
    stateCode: str = Field(default="33", pattern=r"^[0-9]{2}$")
    rateBps: int | None = Field(default=None, ge=0, le=4000)      # left out: the stored one stays. Nobody ever set one: no GST line, and the page says so
    legalName: str = Field(default="LoopVib", max_length=160)
    gstLegalName: str | None = Field(default=None, min_length=2, max_length=160)   # owner R111b: the GST-registered seller name printed on invoices; left out = kept
    address: __import__("app.india_types", fromlist=["INAddress"]).INAddress = ""
    caReference: str = Field(default="", max_length=200)      # taxCare: who said this rate. Kept in the audit line

@router.get("/admin/gst/settings")
def get_gst(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return _gst_shown(db)

def _gst_shown(db: Session) -> dict:
    from .tax_rules import careful, no_rate
    return {**gst.settings(db), "on": gst.on(db), "noRate": no_rate(db), "careful": careful(db)}      # noRate: kinds of payment sold without a GST line, because nobody set their rate

@router.put("/admin/gst/settings")
def put_gst(b: GstIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    g = b.gstin.strip().upper()
    if b.enabled and not gst.valid_gstin(g): raise HTTPException(400, "Turning GST on needs a valid platform GSTIN")
    if g and g[:2] != b.stateCode: raise HTTPException(400, "GSTIN's first two digits must match the state code")
    if "rateBps" not in b.model_fields_set: b.rateBps = gst.settings(db)["rateBps"]
    from .tax_rules import need_reference
    need_reference(db, {"rate": gst.settings(db)["rateBps"]}, {"rate": b.rateBps}, b.caReference)
    rate = "no rate" if b.rateBps is None else f"{b.rateBps / 100:g}%"
    if (r := MC.gate(db, a, "tax", "gst.settings", b.model_dump(), 0, f"GST {'on' if b.enabled else 'off'} {g or '-'} {rate}")): return r
    kv = db.get(M.KV, ("money", "gst")); cur = gst.settings(db)
    name = b.gstLegalName.strip() if b.gstLegalName else cur.get("gstLegalName") or gst.DEFAULTS["gstLegalName"]   # gstLegalName left out: the stored one stays
    val = {**b.model_dump(exclude={"caReference"}), "gstin": g, "gstLegalName": name}
    if (name, g, b.stateCode, b.address) != (cur.get("gstLegalName"), cur.get("gstin"), cur.get("stateCode"), cur.get("address")):
        gst.freeze_sellers(db)      # older documents keep the seller they were made with
    if kv: kv.value = val
    else: db.add(M.KV(ns="money", key="gst", value=val))
    audit(db, a.handle, "gst.settings", f"enabled={b.enabled} gstin={g or '-'} rate={b.rateBps} gstLegalName={name}"); db.commit()
    return _gst_shown(db)

def _period(frm: str, to: str) -> tuple[int, int]:
    from .routes_advertisers import month_range
    s, _, _ = month_range(frm); _, e, _ = month_range(to)
    if e <= s: raise HTTPException(400, "'to' must not be before 'from'")
    return s, e

@router.get("/admin/gst/report")
def gst_report(frm: str = Query(..., alias="from", pattern=r"^\d{4}-\d{2}$"), to: str = Query(..., pattern=r"^\d{4}-\d{2}$"), includeTest: bool = False,
               a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    s, e = _period(frm, to)
    r = gst.report(db, s, e, includeTest); r.pop("rows")
    return {"from": frm, "to": to, "settings": gst.settings(db), "shopTax": gst.shop_booked(db, s, e, includeTest), "platformPays": gst.platform_pays(db, s, e, includeTest), **r}

SAC = {"ad_spend": "998365"}      # internet advertising space; other sources stay blank until the CA confirms their code

def csv_safe(v: str) -> str:
    """A text cell a spreadsheet would run as a formula (= + - @, tab, CR) gets a leading quote. Only text cells: amounts stay numbers."""
    v = str(v); return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v

@router.get("/admin/gst/report.csv")
def gst_report_csv(frm: str = Query(..., alias="from", pattern=r"^\d{4}-\d{2}$"), to: str = Query(..., pattern=r"^\d{4}-\d{2}$"), includeTest: bool = False,
                   a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    s, e = _period(frm, to)
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["date", "invoice_no", "source", "sac", "ref", "party", "buyer_gstin", "place_of_supply", "gross", "taxable", "rate_pct", "cgst", "sgst", "igst", "test_mode", "doc_type"])
    import datetime as dt
    from .gst_series import number_for
    from .tax_rules import sac_for      # only a code finance typed, never a guess
    for x in gst.report(db, s, e, includeTest)["rows"]:
        w.writerow([dt.datetime.fromtimestamp((x.at + IST_MS) / 1000, dt.timezone.utc).strftime("%Y-%m-%d"), csv_safe(number_for(db, x.ref) or ""), csv_safe(x.source),
                    SAC.get(x.source) or sac_for(db, x.source) or "", *(csv_safe(v) for v in (x.ref, x.party_id or "", x.buyer_gstin or "", x.place_of_supply)), *(f"{v / 100:.2f}" for v in (x.gross, x.taxable)), f"{x.rate_bps / 100:g}",
                    *(f"{v / 100:.2f}" for v in (x.cgst, x.sgst, x.igst)), "yes" if x.test_mode else "no", "credit note" if x.gross < 0 else "debit note" if x.source == "debit" else "invoice"])
    audit(db, a.handle, "gst.export", f"{frm}..{to}"); db.commit()
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="gst-{frm}-{to}.csv"'})



@router.get("/admin/gst/gstr1")
def gstr1(month: str = Query(..., pattern=r"^\d{4}-\d{2}$"), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """L1440: one month's sales in the shape of GSTR-1 (a draft for the CA to file, never filed from here). Live sales only (test mode left out).
      b2b   one row per document to a registered buyer (GSTIN): its reference, date, place of supply, rate, taxable value and tax
      cdnr  credit notes (refunds) to registered buyers, as b2b, amounts positive with noteType "C" (as GSTR-1 wants them)
      b2cl  inter-state sales to unregistered buyers above the admin b2clLimit (₹1 lakh by default), one row per invoice
      b2cs  everyone else, added up by place of supply and rate, credit notes netted in (as GSTR-1 asks for small B2C)
    The HSN/SAC summary needs the SAC code the CA confirms: not guessed here."""
    import datetime as dt
    s, e = _period(month, month); rows = [x for x in gst.report(db, s, e, False)["rows"] if not x.test_mode]
    day = lambda x: dt.datetime.fromtimestamp((x.at + IST_MS) / 1000, dt.timezone.utc).strftime("%d-%m-%Y")      # noqa: E731
    doc = lambda x: {"ref": x.ref, "date": day(x), "gstin": x.buyer_gstin, "placeOfSupply": x.place_of_supply, "ratePct": x.rate_bps / 100, "value": x.gross,
                     "taxable": x.taxable, "igst": x.igst, "cgst": x.cgst, "sgst": x.sgst}
    b2b = [doc(x) for x in rows if x.buyer_gstin and x.gross >= 0 and x.source != "debit"]
    cdnr = [{**{k: (abs(v) if k in ("value", "taxable", "igst", "cgst", "sgst") else v) for k, v in doc(x).items()}, "noteType": "D" if x.source == "debit" else "C"} for x in rows if x.buyer_gstin and (x.gross < 0 or x.source == "debit")]
    b2cl_limit = money_limits.get(db, "b2clLimit")   # paise, ₹1 lakh by default (GSTR-1 B2CL from Aug 2024)
    large = lambda x: not x.buyer_gstin and x.igst and x.gross > b2cl_limit      # noqa: E731  inter-state (IGST) and above the limit
    b2cl = [doc(x) for x in rows if large(x)]
    sums: dict = {}
    for x in rows:
        if x.buyer_gstin or large(x): continue
        k = (x.place_of_supply, x.rate_bps); v = sums.setdefault(k, {"placeOfSupply": k[0], "ratePct": k[1] / 100, "taxable": 0, "igst": 0, "cgst": 0, "sgst": 0})
        for f in ("taxable", "igst", "cgst", "sgst"): v[f] += getattr(x, f)
    audit(db, a.handle, "gst.gstr1", month); db.commit()
    return {"month": month, "gstin": gst.settings(db).get("gstin"), "b2b": b2b, "cdnr": cdnr, "b2cl": b2cl, "b2cs": sorted(sums.values(), key=lambda v: (v["placeOfSupply"], v["ratePct"])),
            "note": "A draft in GSTR-1's sections for your CA to check and file. Amounts in paise. Test-mode sales are left out; the HSN/SAC summary is not made here." + (f" NOT in this draft: ₹{t / 100:,.2f} of tax booked for the shop (its fees, fees from wallets, TCS and TDS). See Shop, Reports, GST." if (t := gst.shop_booked(db, s, e)) else "") + (f" Of it, GST that LoopVib pays itself: food ₹{own['food'] / 100:,.2f}, delivery ₹{own['delivery'] / 100:,.2f}." if any((own := gst.platform_pays(db, s, e)).values()) else "")}


def _register():
    from . import makerchecker as MC
    MC.register("ads.credit")(_exec_credit)
    MC.register("gst.settings")(lambda db, payload, approver: put_gst(GstIn(**payload), approver, db))
_register()
