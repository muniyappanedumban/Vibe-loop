"""v3 money: admin-switchable subscriptions, tips, platform fees. Everything is OFF unless the admin turns it on.
No fake payments: orders get a real provider payment link, and only a signature-verified webhook marks them paid."""
import hashlib, json, logging, time
from sqlalchemy.exc import IntegrityError
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Body, Request, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, require, audit
from .ratelimit import write_limit
from . import config_resolver as R
from .routes_integrations import get_config
from .providers import razorpay, cashfree
from .providers.common import ProviderError

log = logging.getLogger("vibeloop.money")
router = APIRouter()
from . import routes_txmon as _TX  # noqa: E402  ADMIN-3 transaction monitor
router.include_router(_TX.router)
from . import pay_methods as _PM  # noqa: E402  ADMIN-4 payment methods
router.include_router(_PM.router)
from .perms import perm
STAFF = perm("finance")
FLAGS = ["money", "subscriptions", "store", "tips", "ads", "platformFees"]
DEFAULT_SETTINGS = {**{k: False for k in FLAGS}, "feePercent": 8.0, "minPayout": 50000, "currency": "INR", "holdDays": 7}
DEFAULT_COUNTRIES = {"IN": {"currency": "INR", "symbol": "₹"}, "US": {"currency": "USD", "symbol": "$"}, "GB": {"currency": "GBP", "symbol": "£"}, "AE": {"currency": "AED", "symbol": "AED "}}
NOT_CONFIGURED = "Payments not configured by admin"
MONTH_MS = 30 * 86_400_000

def kvget(db, ns, key, default):
    r = db.get(M.KV, (ns, key)); return r.value if r else default
def settings(db: Session) -> dict: return {**DEFAULT_SETTINGS, **kvget(db, "money", "settings", {})}
def countries(db: Session) -> dict: return kvget(db, "money", "countries", DEFAULT_COUNTRIES)
def country_of(u: M.User) -> str: return ((u.profile or {}).get("country") or "IN").upper()[:2]

def feature_on(db: Session, u: M.User | None, flag: str) -> bool:
    f = R.resolve(db, u)["features"]
    return bool(f.get("money")) and (flag == "money" or bool(f.get(flag)))
def gate(db: Session, u: M.User | None, flag: str):
    if not feature_on(db, u, flag): raise HTTPException(403, "Not enabled")

def display(amount: int, symbol: str) -> str:
    v = amount / 100
    return f"{symbol}{v:,.0f}" if amount % 100 == 0 else f"{symbol}{v:,.2f}"
def price_for(db: Session, prices: dict, country: str) -> dict | None:
    """Caller's country price if both the plan and the country table have it; else INR (IN)."""
    cs = countries(db)
    for c in (country, "IN"):
        if c in prices and c in cs and isinstance(prices[c], int):
            return {"amount": prices[c], "currency": cs[c]["currency"], "display": display(prices[c], cs[c]["symbol"]), "country": c}
    return None
def inr(amount: int, currency: str = "INR") -> dict:
    sym = next((c["symbol"] for c in DEFAULT_COUNTRIES.values() if c["currency"] == currency), currency + " ")
    return {"amount": amount, "currency": currency, "display": display(amount, sym)}

def plan_json(db, p: M.Plan, country: str) -> dict:
    from .plan_extras import meta
    from .routes_subs import plan_features
    return {"id": p.id, "name": p.name, "perks": p.perks or [], "period": p.period, "price": price_for(db, p.prices or {}, country), "demo": p.demo, **meta(db, p.id),
            "autoRenew": False, "features": plan_features(db, p.id)}

def order_json(o: M.Order, staff: bool = False) -> dict:
    """ONE LIST 684: a person's own view never names the payment gateway (one checkout); staff views do."""
    from .first_release import open_link
    return {"id": o.id, "kind": o.kind, "refId": o.ref_id, "creatorId": o.creator_id, "amount": o.amount, "currency": o.currency, **({"provider": o.provider} if staff else {}),
            "status": o.status, "fee": o.fee, "payUrl": open_link(o.pay_url), "testMode": o.test_mode, "at": o.at, "paidAt": o.paid_at, "note": o.note,
            "sandbox": (o.provider_ref or "").startswith("sbx_")}

def usable(db: Session, p: str | None) -> bool:
    """A gateway the server may use: keys stored AND switched on in Connect (and not under the emergency off)."""
    from . import connect
    return p in ("razorpay", "cashfree") and bool(get_config(db, p)) and connect.policy(db, p)["enabled"] and not connect.global_state(db).get("emergencyOff")


def checkout_provider(db: Session) -> str:
    """ONE LIST 684, one checkout: the server picks the gateway, never the person. The admin's Connect routes for payments
    (primary, then fallback) are tried in order; a gateway counts only when its keys are stored AND its switch is on."""
    from . import connect
    r = connect.routes(db).get("payments") or {}
    order = [p for p in (r.get("primary"), r.get("fallback"), "razorpay", "cashfree") if p in ("razorpay", "cashfree")]
    for p in dict.fromkeys(order):
        if usable(db, p): return p
    return "razorpay"   # none usable: the sandbox (staging) or the 409 below answers


def fee_quote(db: Session, kind: str, amount: int, creator_id: str | None) -> dict:
    """ONE LIST 1493/1661: what the platform keeps, shown BEFORE payment, by the same rule the paid path books
    (ledger.split: versioned rule, else feePercent when platformFees is on). The payer pays `amount` either way; the fee comes
    out of the creator's share. A subscription or a sale with no creator is VibeLoop's own sale: no fee line."""
    from . import ledger
    product = ledger.ORDER_PRODUCT.get(kind, kind)
    if not creator_id or product == "subscription": return {"amount": amount, "platformFee": 0, "creatorGets": 0, "creatorSale": False}
    sp = ledger.split(db, amount, product, creator_id)
    return {"amount": amount, "platformFee": sp["commission"], "creatorGets": sp["creatorShare"], "creatorSale": True}


def create_order(db: Session, u: M.User, *, kind: str, ref_id: str, creator_id: str | None, amount: int, currency: str, provider: str | None, description: str, note: str = "") -> dict:
    """Creates the order + a real hosted payment link. 409 when the admin hasn't configured the provider."""
    from .first_release import payments_closed; payments_closed()   # every order comes through here: before anything is written or a payment page is asked for
    from . import billing_rules; billing_rules.check(db, kind)        # R30: an item type the admin sent to store billing never goes direct
    # Old apps still send a provider: it is used only if the admin has it switched on; otherwise the server picks (vibeloop2 M1)
    provider = provider if usable(db, provider) else checkout_provider(db)
    from . import connect
    if connect.global_state(db).get("emergencyOff"):   # also in staging's sandbox, so a check of the switch shows what production would do
        raise HTTPException(503, "Payments are paused right now. Nothing was charged. Please try again later.")
    cfg = get_config(db, provider) if usable(db, provider) else None   # a gateway switched off or under emergency off is never called
    from . import sandbox, pay_methods
    methods = pay_methods.check_order(db, amount)  # ADMIN-4
    if not cfg and not sandbox.enabled():
        if any(get_config(db, p) for p in ("razorpay", "cashfree")): raise HTTPException(503, "Payments are paused right now. Nothing was charged. Please try again later.")
        raise HTTPException(409, NOT_CONFIGURED)
    o = M.Order(user_id=u.id, kind=kind, ref_id=ref_id, creator_id=creator_id, amount=amount, currency=currency, provider=provider,
                test_mode=(cfg or {}).get("mode") != "live", note=note[:200])
    q = fee_quote(db, kind, amount, creator_id); o.fee = q["platformFee"]   # the quote; the paid path books the authoritative value
    db.add(o); db.flush()
    if not cfg:  # staging/dev sandbox: built-in checkout page, always test mode
        link = sandbox.link(o.id); o.provider_ref, o.pay_url, o.test_mode = link["ref"], link["url"], True
        audit(db, u.handle, "order.create", f"{o.id} {kind} {amount} {currency} via sandbox"); db.commit()
        return {"orderId": o.id, "status": o.status, "payUrl": o.pay_url, "sandbox": True, "testMode": True, "feeQuote": q,
                "message": "Opens the sandbox checkout (staging — no real money)."}
    try:
        if provider == "razorpay": link = razorpay.create_link(cfg, order_id=o.id, amount=amount, currency=currency, description=description, email=u.email, name=u.name, methods=methods)
        else: link = cashfree.create_link(cfg, order_id=o.id, amount=amount, currency=currency, description=description, email=u.email, name=u.name, phone=(u.profile or {}).get("phone"), methods=methods)
    except ProviderError as e:
        db.rollback()
        import logging; logging.getLogger("vibeloop.pay").warning("payment link failed (%s): %s", provider, e)   # the detail stays in our log
        raise HTTPException(502, "The payment page couldn't be opened. Nothing was charged. Please try again.")
    o.provider_ref, o.pay_url = link["ref"], link["url"]
    audit(db, u.handle, f"order.create", f"{o.id} {kind} {amount} {currency} via {provider}"); db.commit()
    return {"orderId": o.id, "status": o.status, "payUrl": o.pay_url, "sandbox": False, "testMode": o.test_mode, "feeQuote": q,
            "message": "Opens the payment page. Your order is confirmed only after the payment provider confirms it." + (" (test mode — no real money)" if o.test_mode else "")}

def mark_paid(db: Session, order_id: str | None, provider: str) -> M.Order | None:
    o = db.get(M.Order, order_id) if order_id else None
    if not o or o.provider != provider or o.status == "paid": return o
    s = settings(db)
    o.status, o.paid_at = "paid", M.now_ms()
    o.fee = round(o.amount * float(s["feePercent"]) / 100) if s.get("platformFees") and o.kind != "subscription" else 0
    if o.kind == "subscription":
        from .routes_subs import on_renewal_paid, period_ms
        if not on_renewal_paid(db, o):  # first purchase: new subscription for the plan's period
            db.add(M.Subscription(user_id=o.user_id, plan_id=o.ref_id, status="active", renews_at=o.paid_at + period_ms(db, o.ref_id), order_id=o.id))
    if o.kind == "product" and (p := db.get(M.Product, o.ref_id)) and p.stock is not None: p.stock = max(0, p.stock - 1)
    from .routes_advertisers import on_topup_paid
    if on_topup_paid(db, o):  # prepaid ad wallet: revenue is booked when spent, not at top-up
        audit(db, f"webhook:{provider}", "order.paid", f"{o.id} {o.amount} ad wallet"); return o
    from . import ledger  # authoritative creator/platform ledger; commission from versioned rules (falls back to feePercent)
    sp = ledger.record_paid_order(db, o)
    if sp and o.creator_id and o.kind != "subscription": o.fee = sp["commission"]
    if o.kind in ("gift", "membership"):
        from .routes_earn import on_earn_paid; on_earn_paid(db, o)  # gift delivered / membership started or extended
    audit(db, f"webhook:{provider}", "order.paid", f"{o.id} {o.amount} fee {o.fee}")
    return o

# ---------- app endpoints ----------
@router.get("/money/plans")
def plans(module: Literal["glow", "hush"] | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "subscriptions"); c = country_of(u)
    out = [plan_json(db, p, c) for p in db.scalars(select(M.Plan).where(M.Plan.active == True).order_by(M.Plan.sort, M.Plan.at))]  # noqa: E712
    return [x for x in out if not module or x["module"] in (module, "both")]

@router.get("/money/fee-quote")
def quote(kind: Literal["tip", "product", "membership", "gift"], amount: int = Query(ge=100, le=10_000_000), creatorId: str = Query(max_length=40),
          u: M.User = Depends(write_limit("fee_quote")), db: Session = Depends(get_db)):
    """Before checkout: the platform fee and what the creator gets, for this kind and amount (row 1661). A per-creator rate is
    seen by whoever is about to pay that creator (that is the point of showing the fee); the limit stops reading everyone's."""
    gate(db, u, "money")
    if not db.get(M.User, creatorId): raise HTTPException(404, "Creator not found")
    return fee_quote(db, kind, amount, creatorId)

class SubscribeIn(BaseModel): planId: str = Field(max_length=40); provider: Literal["razorpay", "cashfree"] | None = None
@router.post("/money/subscribe")
def subscribe(b: SubscribeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "subscriptions")
    p = db.get(M.Plan, b.planId)
    if not p or not p.active: raise HTTPException(404, "Plan not found")
    pr = price_for(db, p.prices or {}, country_of(u))
    if not pr: raise HTTPException(400, "This plan has no price for your country")
    return create_order(db, u, kind="subscription", ref_id=p.id, creator_id=None, amount=pr["amount"], currency=pr["currency"], provider=b.provider, description=f"{p.name} ({p.period})")

class TipIn(BaseModel):
    to: str = Field(max_length=40); amount: int = Field(ge=100, le=10_000_000); provider: Literal["razorpay", "cashfree"] | None = None; note: str = Field(default="", max_length=200)
@router.post("/money/tips")
def tip(b: TipIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "tips")
    to = db.get(M.User, b.to)
    if not to or to.suspended: raise HTTPException(404, "User not found")
    if to.id == u.id: raise HTTPException(400, "You can't tip yourself")
    from .routes_creator_money import paused
    if paused(db, to.id): raise HTTPException(409, "This creator has paused tips")
    return create_order(db, u, kind="tip", ref_id=to.id, creator_id=to.id, amount=b.amount, currency="INR", provider=b.provider, description=f"Props for {to.handle}", note=b.note)

@router.get("/money/me")
def money_me(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "money")
    sub = db.scalar(select(M.Subscription).where(M.Subscription.user_id == u.id, M.Subscription.status == "active").order_by(M.Subscription.at.desc()))
    # Income comes from the authoritative ledger (refunds already netted); gross per kind, platform fees = commission.
    from . import ledger as L
    rows = db.execute(select(L.LedgerEntry.kind, func.coalesce(func.sum(L.LedgerEntry.gross), 0), func.coalesce(func.sum(L.LedgerEntry.commission), 0),
                             func.coalesce(func.sum(L.LedgerEntry.net), 0)).where(L.LedgerEntry.account == "creator", L.LedgerEntry.creator_id == u.id,
                                                                                  L.LedgerEntry.kind.not_in(("payout", "adjustment"))).group_by(L.LedgerEntry.kind)).all()
    g = {k: int(gr) for k, gr, _, _ in rows}
    inc = {"tips": g.get("tip", 0), "store": g.get("digital", 0), "subs": g.get("membership", 0), "gifts": g.get("gift", 0),
           "fees": sum(int(c) for _, _, c, _ in rows), "net": sum(int(n) for _, _, _, n in rows)}
    refunds = db.execute(select(func.coalesce(func.sum(L.LedgerEntry.gross), 0)).where(L.LedgerEntry.account == "creator", L.LedgerEntry.creator_id == u.id, L.LedgerEntry.kind == "refund")).scalar() or 0
    inc["refunded"] = -int(refunds); inc["balance"] = L.balances(db, u.id)
    orders = db.scalars(select(M.Order).where(M.Order.user_id == u.id).order_by(M.Order.at.desc()).limit(50)).all()
    return {"subscription": {"planId": sub.plan_id, "status": sub.status, "renewsAt": sub.renews_at} if sub else None, "income": inc, "currency": "INR",
            "orders": [order_json(o) for o in orders]}

# ---------- webhooks (signature-verified only) ----------
def _secret(db, name, *keys):
    cfg = get_config(db, name) or {}
    return next((cfg[k] for k in keys if cfg.get(k)), None)

def provider_confirms(db: Session, o: M.Order) -> bool | None:
    """Payments spec §4: before activating, ask the provider itself whether this order's link was paid in full.
    True = confirmed, False = provider says not paid / short, None = provider unreachable (left unpaid; staff re-check later).
    Sandbox links have no provider to ask."""
    if not o.provider_ref or o.provider_ref.startswith("sbx_"): return True
    mod = {"razorpay": razorpay, "cashfree": cashfree}.get(o.provider)
    try: paid = mod.link_paid(get_config(db, o.provider) or {}, o.provider_ref)
    except (ProviderError, KeyError) as e: log.warning("provider re-check failed for %s: %s", o.id, e); return None
    return paid >= o.amount


def confirm_and_mark(db: Session, ref: str | None, provider: str) -> M.Order | None:
    o = db.get(M.Order, ref) if ref else None
    if o and o.provider == provider and o.status != "paid":
        ok = provider_confirms(db, o)
        if not ok:
            audit(db, f"webhook:{provider}", "order.paid_unconfirmed", f"{o.id} provider={'unreachable' if ok is None else 'not paid'}"); return o
    return mark_paid(db, ref, provider)


WEBHOOK_TOLERANCE_SEC = 300  # Cashfree signs the timestamp; reject anything older/newer than 5 min (replay window)

def first_time(db: Session, provider: str, event_id: str) -> bool:
    """Replay protection: record the event id; False if this exact event was already processed."""
    if db.get(M.WebhookEvent, (provider, event_id)): return False
    db.add(M.WebhookEvent(provider=provider, event_id=event_id[:100]))
    try: db.flush(); return True
    except IntegrityError: db.rollback(); return False  # concurrent delivery of the same event

def fresh_timestamp(ts: str | None) -> bool:
    try: t = float(ts or "")
    except ValueError: return False
    if t > 1e12: t /= 1000  # milliseconds
    return abs(time.time() - t) <= WEBHOOK_TOLERANCE_SEC

@router.post("/webhooks/razorpay")
async def wh_razorpay(req: Request, x_razorpay_signature: str | None = Header(default=None), x_razorpay_event_id: str | None = Header(default=None), db: Session = Depends(get_db)):
    body = await req.body()
    if not razorpay.verify_webhook(_secret(db, "razorpay", "webhookSecret") or "", body, x_razorpay_signature):
        log.warning("razorpay webhook rejected: bad signature"); raise HTTPException(401, "Invalid signature")
    try: ev = json.loads(body)
    except ValueError: raise HTTPException(400, "Bad JSON")
    eid = "sha256:" + hashlib.sha256(body).hexdigest()  # the event-id header isn't signed; the body (with its event id + created_at) is
    if not first_time(db, "razorpay", eid): return {"ok": True, "duplicate": True}
    from .disputes import from_webhook
    if (d := from_webhook(db, "razorpay", ev)) is not None: db.commit(); return {"ok": True, "dispute": d.get("id"), "status": d.get("status")}
    if (rev := razorpay.refund_event(ev)):
        from .routes_recon import on_refund_event
        r = on_refund_event(db, "razorpay", rev); db.commit(); return {"ok": True, "refund": r.id if r else None, "status": r.status if r else None}
    o = confirm_and_mark(db, razorpay.paid_reference(ev), "razorpay"); db.commit()
    return {"ok": True, "order": o.id if o else None, "status": o.status if o else None}

@router.post("/webhooks/cashfree")
async def wh_cashfree(req: Request, x_webhook_signature: str | None = Header(default=None), x_webhook_timestamp: str | None = Header(default=None), db: Session = Depends(get_db)):
    body = await req.body()
    if not cashfree.verify_webhook(_secret(db, "cashfree", "webhookSecret", "secretKey") or "", x_webhook_timestamp, body, x_webhook_signature):
        log.warning("cashfree webhook rejected: bad signature"); raise HTTPException(401, "Invalid signature")
    if not fresh_timestamp(x_webhook_timestamp):
        log.warning("cashfree webhook rejected: timestamp outside tolerance"); raise HTTPException(401, "Stale webhook timestamp")
    try: ev = json.loads(body)
    except ValueError: raise HTTPException(400, "Bad JSON")
    eid = (req.headers.get("x-idempotency-key") or "")[:100] or "sha256:" + hashlib.sha256((x_webhook_timestamp or "").encode() + body).hexdigest()
    if not first_time(db, "cashfree", eid): return {"ok": True, "duplicate": True}
    from .disputes import from_webhook
    if (d := from_webhook(db, "cashfree", ev)) is not None: db.commit(); return {"ok": True, "dispute": d.get("id"), "status": d.get("status")}
    if (rev := cashfree.refund_event(ev)):
        from .routes_recon import on_refund_event
        r = on_refund_event(db, "cashfree", rev); db.commit(); return {"ok": True, "refund": r.id if r else None, "status": r.status if r else None}
    o = confirm_and_mark(db, cashfree.paid_reference(ev), "cashfree"); db.commit()
    return {"ok": True, "order": o.id if o else None, "status": o.status if o else None}

def ad_revenue(db: Session) -> int:
    from . import ledger as L
    return int(db.scalar(select(func.coalesce(func.sum(L.LedgerEntry.net), 0)).where(L.LedgerEntry.account == "platform", L.LedgerEntry.note.startswith("campaign "))) or 0)

# ---------- admin ----------
@router.get("/admin/money/settings")
def get_settings(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return settings(db)

@router.put("/admin/money/settings")
def put_settings(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    s = settings(db); before = dict(s)
    for k, v in b.items():
        if k in FLAGS:
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
        elif k == "feePercent":
            if not isinstance(v, (int, float)) or not 0 <= v <= 50: raise HTTPException(400, "feePercent must be 0–50")
        elif k == "minPayout":
            if not isinstance(v, int) or not 0 <= v <= 100_000_000: raise HTTPException(400, "minPayout is in paise (0–₹10,00,000)")
        elif k == "currency":
            if v != "INR": raise HTTPException(400, "Only INR is supported as the base currency")
        elif k == "holdDays":
            if not isinstance(v, int) or not 0 <= v <= 90: raise HTTPException(400, "holdDays must be 0–90 (days before creator earnings become available)")
        else: raise HTTPException(400, f"Unknown setting: {k}")
        s[k] = v
    if s["feePercent"] != before["feePercent"] or s["platformFees"] != before["platformFees"]:   # R29: the fee needs a second person when maker-checker is on
        from . import makerchecker as MC
        if (g := MC.gate(db, a, "fee", "money.settings", b, 0, f"platform fee {before['feePercent']}% → {s['feePercent']}%, fees {'on' if s['platformFees'] else 'off'}")): return g
    db.merge(M.KV(ns="money", key="settings", value=s))
    # mirror into the config base layer so the app (and server gates) see the same switches
    layers = R.layers(db); base = dict(layers.get("base") or {})
    base["features"] = {**(base.get("features") or {}), **{k: bool(s[k]) for k in FLAGS}}
    base["fees"] = {**(base.get("fees") or {}), "platformFee": round(float(s["feePercent"]) / 100, 4)}
    if err := R.validate_layer("base", base, layers): raise HTTPException(400, err)
    db.merge(M.KV(ns="config", key="base", value=base))
    from .routes_config import bump
    v = bump(db); audit(db, a.handle, "money.settings", f"{json.dumps({k: s[k] for k in FLAGS})} fee {s['feePercent']}% v{v}"); db.commit()
    return {**s, "configVersion": v}

class PlanIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[\w-]{3,40}$"); name: str = Field(min_length=1, max_length=80)
    perks: list[str] = Field(default_factory=list, max_length=10)
    # month | year | week | once | "<N>d" (1–1095 days: 1d 7d 15d 30d 90d 180d 365d or custom) — India pricing spec §3
    period: str = Field(default="month", pattern=r"^(month|year|week|once|[1-9]\d{0,3}d)$")
    prices: dict[str, int] = Field(default_factory=dict); active: bool = True; sort: int = 0
    trialDays: int = Field(default=0, ge=0, le=30)   # 0 = no free trial
    features: list[str] = Field(default_factory=list, max_length=20)   # what this plan unlocks (vlq #336); nothing by default
def admin_plan_json(p: M.Plan, db: Session) -> dict:
    from .routes_subs import plan_features
    from .plan_extras import meta
    td = meta(db, p.id)["trialDays"]   # one trial setting: plan_extras (#175) meta
    return {"features": plan_features(db, p.id), "id": p.id, "name": p.name, "perks": p.perks, "period": p.period, "prices": p.prices, "active": p.active, "demo": p.demo, "sort": p.sort, "trialDays": td}

@router.get("/admin/money/plans")
def admin_plans(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return [admin_plan_json(p, db) for p in db.scalars(select(M.Plan).order_by(M.Plan.sort, M.Plan.at))]

@router.put("/admin/money/plans")
def put_plans(items: list[PlanIn] = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Full replace: plans not in the list are deactivated (kept for order history)."""
    cs = countries(db); keep = set()
    for it in items:
        for c, amt in it.prices.items():
            if c not in cs: raise HTTPException(400, f"{it.name}: add {c} to country pricing first")
            if amt < 0 or amt > 100_000_000: raise HTTPException(400, f"{it.name}: price for {c} is out of range")
        if any(not x.strip() or len(x) > 100 for x in it.perks): raise HTTPException(400, "Perks are 1–100 characters")
        if it.period.endswith("d") and int(it.period[:-1]) > 1095: raise HTTPException(400, f"{it.name}: custom duration is 1–1095 days")
        p = db.get(M.Plan, it.id) if it.id else None
        if not p: p = M.Plan(id=it.id or M.nid("plan")); db.add(p)
        p.name, p.perks, p.period, p.prices, p.active, p.sort = it.name.strip(), [x.strip() for x in it.perks], it.period, it.prices, it.active, it.sort
        keep.add(p.id)
        from .plan_extras import meta as _pm   # trials live in plan_extras meta (#175); no second store
        db.merge(M.KV(ns="plans", key=f"meta:{p.id}", value={**_pm(db, p.id), "trialDays": it.trialDays}))
        from .routes_subs import FEATURE_KEYS
        bad = [f for f in it.features if f not in FEATURE_KEYS]
        if bad: raise HTTPException(400, f"{it.name}: unknown feature {bad[0]}")
        db.merge(M.KV(ns="plan_features", key=p.id, value={"keys": sorted(set(it.features))}))
    db.flush()
    for p in db.scalars(select(M.Plan)):
        if p.id not in keep: p.active = False
    audit(db, a.handle, "money.plans", ",".join(sorted(keep))); db.commit()
    return admin_plans(a, db)

@router.get("/admin/money/country-pricing")
def get_countries(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return countries(db)
@router.put("/admin/money/country-pricing")
def put_countries(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if "IN" not in b: raise HTTPException(400, "IN (INR) is the base country and must stay")
    for c, v in b.items():
        if not (len(c) == 2 and c.isalpha() and c.isupper()): raise HTTPException(400, f"{c}: use an ISO2 code like US")
        if not isinstance(v, dict) or not isinstance(v.get("currency"), str) or len(v["currency"]) != 3 or not isinstance(v.get("symbol"), str) or not 1 <= len(v["symbol"]) <= 5:
            raise HTTPException(400, f"{c}: needs a 3-letter currency and a symbol")
    val = {c: {"currency": v["currency"].upper(), "symbol": v["symbol"]} for c, v in b.items()}
    db.merge(M.KV(ns="money", key="countries", value=val)); audit(db, a.handle, "money.countries", ",".join(val)); db.commit(); return val

@router.get("/admin/money/income")
def income(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Real paid orders only (verified webhooks). Demo data is never counted."""
    paid = db.scalars(select(M.Order).where(M.Order.status == "paid", ~M.Order.note.startswith("demo")).order_by(M.Order.paid_at)).all()  # v5: labelled demo orders never count
    by_day: dict[str, dict] = {}
    import datetime as dt
    for o in paid:
        d = dt.datetime.fromtimestamp((o.paid_at or o.at) / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
        x = by_day.setdefault(d, {"day": d, "fees": 0, "subs": 0, "store": 0, "tips": 0, "adTopups": 0, "orders": 0})
        x["fees"] += o.fee; x["orders"] += 1
        x[{"subscription": "subs", "product": "store", "tip": "tips", "ad_topup": "adTopups"}.get(o.kind, "store")] += o.amount
    tot = {"fees": sum(o.fee for o in paid), "subs": sum(o.amount for o in paid if o.kind == "subscription"),
           "store": sum(o.amount for o in paid if o.kind == "product"), "tips": sum(o.amount for o in paid if o.kind == "tip"), "ads": ad_revenue(db)}
    tot["platform"] = tot["fees"] + tot["subs"] + tot["ads"]
    return {"currency": "INR", "paidOrders": len(paid), "totals": tot, "byDay": list(by_day.values()),
            "pending": db.scalar(select(func.count()).select_from(M.Order).where(M.Order.status == "created")) or 0,
            "activeSubscriptions": db.scalar(select(func.count()).select_from(M.Subscription).where(M.Subscription.status == "active")) or 0,
            "adImpressions": db.scalar(select(func.coalesce(func.sum(M.Ad.impressions), 0))) or 0,
            "note": "Counts only orders confirmed by a signature-verified provider webhook. Ads = campaign spend recognised in the ledger (prepaid top-ups are not income until spent)."}


@router.post("/admin/money/orders/{oid}/recheck")
def recheck(oid: str, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    """Ask the provider again for an order a webhook could not confirm; marks it paid only if the provider says so."""
    o = db.get(M.Order, oid)
    if not o: raise HTTPException(404, "Order not found")
    if o.status == "paid": return order_json(o, staff=True)
    ok = provider_confirms(db, o)
    if ok is None: raise HTTPException(503, "Payment provider unreachable — try again")
    if not ok: raise HTTPException(409, "The provider does not show this order as fully paid")
    mark_paid(db, o.id, o.provider); audit(db, a.handle, "order.recheck_paid", o.id); db.commit()
    return order_json(db.get(M.Order, oid), staff=True)


def _register_mc():
    from . import makerchecker as MC
    MC.register("money.settings")(lambda db, p, ap: put_settings(p, ap, db))
_register_mc()
