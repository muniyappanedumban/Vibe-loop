"""v3 money: admin-switchable subscriptions, tips, platform fees. Everything is OFF unless the admin turns it on.
No fake payments: orders get a real provider payment link, and only a signature-verified webhook marks them paid."""
import hashlib, json, logging, time
from sqlalchemy.exc import IntegrityError
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Body, Request, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy import case, select, func, text
from sqlalchemy.orm import Session
from .leaving import gone_for
from .db import get_db
from . import models as M
from .security import current_user, audit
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
from . import marketplace as _MKT  # noqa: E402  #180 creator / promoter marketplace
router.include_router(_MKT.router)
from . import price_book as _PB  # noqa: E402  HGV2-07 price book, quotes, service orders
router.include_router(_PB.router)
from .perms import perm
from . import money_limits
from .money_limits import link_ttl_ms
STAFF = perm("finance")
FLAGS = ["money", "subscriptions", "store", "tips", "ads", "platformFees", "adAutoTopup"]
DEFAULT_SETTINGS = {**{k: False for k in FLAGS}, "feePercent": 0.0, "minPayout": 50000, "currency": "INR", "holdDays": 7, **money_limits.DEFAULTS}  # §13: percentage fees off until approved
DEFAULT_COUNTRIES = {"IN": {"currency": "INR", "symbol": "₹"}}   # R44/R90: India only — every price is INR (no USD/GBP/AED tables)
NOT_CONFIGURED = "Payments not configured by admin"
MONTH_MS = 30 * 86_400_000

def kvget(db, ns, key, default):
    r = db.get(M.KV, (ns, key)); return r.value if r else default
def settings(db: Session) -> dict: return {**DEFAULT_SETTINGS, **kvget(db, "money", "settings", {})}
def countries(db: Session) -> dict:
    """India only (owner 28 Nov / R90): an older stored table with other countries is read as IN alone."""
    v = kvget(db, "money", "countries", DEFAULT_COUNTRIES) or DEFAULT_COUNTRIES
    return {"IN": v.get("IN") or DEFAULT_COUNTRIES["IN"]}
def country_of(u: M.User) -> str: return "IN"   # India-only (owner 28 Nov 2026): every viewer is IN, whatever the profile says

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
    for c in ("IN",):                                    # India only (R90): a profile country elsewhere still sees the INR price
        if c in prices and c in cs and isinstance(prices[c], int):
            return {"amount": prices[c], "currency": cs[c]["currency"], "display": display(prices[c], cs[c]["symbol"]), "country": c}
    return None
def inr(amount: int, currency: str = "INR") -> dict:
    sym = next((c["symbol"] for c in DEFAULT_COUNTRIES.values() if c["currency"] == currency), currency + " ")
    return {"amount": amount, "currency": currency, "display": display(amount, sym)}

def plan_json(db, p: M.Plan, country: str, u: M.User | None = None, mt: dict | None = None) -> dict:
    from .plan_extras import meta, area_price
    from .plan_slots import names
    from .routes_subs import FEATURE_KEYS, plan_features
    from .tax_rules import rate_for
    from . import gst
    pr = price_for(db, p.prices or {}, country); mt = mt if mt is not None else meta(db, p.id)
    if u is not None: pr = area_price(db, u, p.id, pr, mt)
    bps = rate_for(db, "subscription") if gst.on(db) else None
    return {"id": p.id, "name": p.name, "perks": p.perks or [], "period": p.period, "price": pr, "demo": p.demo, **mt,
            "autoRenew": False, "features": (fs := plan_features(db, p.id)), "included": names(fs), "locked": names(k for k in FEATURE_KEYS if k not in fs),
            "gst": {"included": True, "rateBps": bps} if bps is not None else None}       # R54: shown before purchase

def order_json(o: M.Order, staff: bool = False) -> dict:
    """ONE LIST 684: a person's own view never names the payment gateway (one checkout); staff views do."""
    from .first_release import open_link
    return {"id": o.id, "kind": o.kind, "refId": o.ref_id, "creatorId": o.creator_id, "amount": o.amount, "currency": o.currency, **({"provider": o.provider} if staff else {}),
            "status": o.status, "fee": o.fee, "payUrl": open_link(o.pay_url), "testMode": o.test_mode, "at": o.at, "paidAt": o.paid_at, "note": o.note,
            "sandbox": (o.provider_ref or "").startswith("sbx_")}

UNSURE = "We couldn't confirm this payment yet. Check My payments before trying again, so you don't pay twice."

def usable(db: Session, p: str | None) -> bool:
    """A gateway the server may use: keys stored AND switched on in Connect (and not under the emergency off)."""
    from . import connect
    from .pay_live import open_for
    from .providers.adapters import ADAPTERS, CHOSEN
    cfg = get_config(db, p) if p in ADAPTERS else None
    if cfg and p in CHOSEN and p not in (connect.routes(db).get("payments") or {}).values(): return False
    if not cfg or not open_for(db, p, cfg): return False      # live keys take nothing until the owner allows live payments
    return connect.policy(db, p)["enabled"] and not connect.global_state(db).get("emergencyOff")


def payer_phone(u: M.User | None) -> str | None:
    """The number the gateway needs: the one proven at sign-up; else the one written in the profile."""
    from .providers.common import phone10
    return (phone10(u.phone) or phone10((u.profile or {}).get("phone"))) if u else None

def lacks(u: M.User, p: str) -> str | None:
    """What this gateway must have from a person and this person hasn't given, in words for them."""
    from .v2common import real_email
    if p == "cashfree" and not payer_phone(u): return "Add your mobile number in Account first, then pay. Nothing was charged."
    if p == "payu" and not real_email(u.email): return "Add your email address in Account first, then pay. Nothing was charged."
    return None

def checkout_provider(db: Session, u: M.User | None = None) -> str:
    """ONE LIST 684, one checkout: the server picks the gateway, never the person. The admin's Connect routes for payments
    (primary, then fallback) are tried in order; a gateway counts only when its keys are stored AND its switch is on."""
    from . import connect
    from .providers.adapters import ADAPTERS
    r = connect.routes(db).get("payments") or {}
    order = [p for p in (r.get("primary"), r.get("fallback"), "razorpay", "cashfree") if p in ADAPTERS]
    open_ = [p for p in dict.fromkeys(order) if usable(db, p)]
    if open_: return next((p for p in open_ if u is None or not lacks(u, p)), open_[0])      # a gateway that can take this person goes first
    return "razorpay"   # none usable: the sandbox (staging) or the 409 below answers


def fee_quote(db: Session, kind: str, amount: int, creator_id: str | None) -> dict:
    """ONE LIST 1493/1661: what the platform keeps, shown BEFORE payment, by the same rule the paid path books
    (ledger.split: versioned rule, else feePercent when platformFees is on). The payer pays `amount` either way; the fee comes
    out of the creator's share. A subscription or a sale with no creator is LoopVib's own sale: no fee line."""
    from . import ledger
    product = ledger.ORDER_PRODUCT.get(kind, kind)
    if not creator_id or product == "subscription": return {"amount": amount, "platformFee": 0, "creatorGets": 0, "creatorSale": False}
    sp = ledger.split(db, amount, product, creator_id)
    return {"amount": amount, "platformFee": sp["commission"], "creatorGets": sp["creatorShare"], "creatorSale": True}


def create_order(db: Session, u: M.User, *, kind: str, ref_id: str, creator_id: str | None, amount: int, currency: str, provider: str | None, description: str, note: str = "", on_created=None, same=None) -> dict:
    """Saves the order, THEN asks the gateway for a hosted link. 409 when the admin hasn't configured the provider.
    on_created(order) runs in the same transaction as the insert, so whatever points at the order survives a lost answer.
    same(order): is an open order really for this, when the kind, thing, amount and note don't say it all (the colour of an item)."""
    from .first_release import payments_closed; payments_closed()   # every order comes through here: before anything is written or a payment page is asked for
    from . import pay_parts; of_ = pay_parts.under(db, kind, ref_id)      # a part of a payment follows the switches, stops and ways of what it pays for
    from . import money_pauses; money_pauses.check_order(db, of_, note)
    money_pauses.check_currency(db, currency)  # India only: every new order is INR, integer paise (owner row 557)
    if type(amount) is not int or amount <= 0: raise HTTPException(400, "Amount must be whole paise above zero")      # not a bool either (vibeloop5)
    from . import billing_rules; billing_rules.check(db, of_)        # R30: an item type the admin sent to store billing never goes direct
    from . import money_next; money_next.check_pause_day(db, u, of_); money_next.check_self(db, u, amount)   # vl5 next phase: pause days, own freeze/limit (all OFF)
    if pay_parts.wanted.get() and kind != pay_parts.KIND: return pay_parts.start(db, u, kind=kind, ref_id=ref_id, creator_id=creator_id, amount=amount, currency=currency, provider=provider, description=description, note=note, on_created=on_created)
    from . import pay_direct      # owner 21 Dec: the admin may send this kind to the company's own UPI ID (payDirectUpi, OFF): no gateway then
    if pay_direct.mode(db, u, of_) == "direct":
        gate(db, u, "money")      # the main money switch holds for our own UPI ID as for a gateway
        money_pauses.check_shown(db, u, of_); return pay_direct.start(db, u, kind=kind, ref_id=ref_id, creator_id=creator_id, amount=amount, currency=currency, note=note, on_created=on_created)
    from .providers.adapters import ADAPTERS
    if provider and provider not in ADAPTERS: raise HTTPException(400, "Unknown payment gateway")   # a name no gateway has is refused, never swapped (test_pay_order_safety)
    # Old apps still send a provider: it is used only if the admin has it switched on; otherwise the server picks (vibeloop2 M1)
    provider = provider if usable(db, provider) and not lacks(u, provider) else checkout_provider(db, u)
    from . import connect
    if connect.global_state(db).get("emergencyOff"):   # also in staging's sandbox, so a check of the switch shows what production would do
        raise HTTPException(503, "Payments are paused right now. Nothing was charged. Please try again later.")
    from . import sandbox, pay_methods, pay_orders as PO
    from .providers.common import ProviderRefused
    from .providers.adapters import ADAPTERS, own_page
    if provider not in ADAPTERS: raise HTTPException(400, "Unknown payment gateway")
    cfg = get_config(db, provider) if usable(db, provider) else None   # a gateway switched off or under emergency off is never called
    # The admin's money switch, for every kind of order (vibeloop1, 3 Dec): a route that forgets its own check still can't reach a gateway.
    # The sandbox reaches none, so it isn't asked. NOT behind this switch, on purpose: refunds (money already taken must be returnable),
    # asking a gateway what became of an earlier order, and payouts (their own stops: payouts_stopped, the owner's live switch, NO_PAYMENTS).
    if cfg: gate(db, u, "money")
    if cfg and (w := lacks(u, provider)): raise HTTPException(409, w)
    methods = pay_methods.check_order(db, amount, of_)  # ADMIN-4
    if not cfg and not sandbox.enabled():
        if any(get_config(db, p) for p in ADAPTERS): raise HTTPException(503, "Payments are paused right now. Nothing was charged. Please try again later.")
        raise HTTPException(409, NOT_CONFIGURED)
    # One attempt at a time for the same thing: while an earlier one is unresolved a second link could be paid too.
    what = (kind, ref_id, creator_id, amount, currency, note[:200])
    if (had := PO.replay(db, u, *what)): return had
    old = db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == kind, M.Order.ref_id == ref_id, *(() if kind == "subscription" and not note.startswith("renewal:") else (M.Order.amount == amount,)),
                                             M.Order.status.in_(PO.UNRESOLVED)).limit(1))
    if old: raise PO.PayError(409, f"{UNSURE} ({PO.label(old)})", "order_unresolved", old.id)
    if kind not in REPEATED and (o := db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == kind, M.Order.ref_id == ref_id, M.Order.creator_id.is_(None) if creator_id is None else M.Order.creator_id == creator_id, M.Order.amount == amount, M.Order.currency == currency, M.Order.note == note[:200],
            M.Order.status == "created", M.Order.pay_url.is_not(None), M.Order.provider == provider, M.Order.at > M.now_ms() - link_ttl_ms(db, kind) + 120_000).order_by(M.Order.at.desc()).limit(1))) and (same is None or same(o)):
        PO.remember(db, u, o, *what); db.commit()      # a second phone, or the app opened again: the page that is open already, never two that can both be paid
        return {"orderId": o.id, "status": o.status, "payUrl": o.pay_url, "amount": o.amount, "currency": o.currency, "testMode": o.test_mode, "sandbox": (o.provider_ref or "").startswith("sbx_"), "reused": True, "message": "Continue the payment you already started."}
    money_pauses.check_shown(db, u, of_)      # Z2: nothing new of a kind that isn't switched on for this person; what is under way was answered above
    from .money_settled import may_begin; may_begin(db, u.id, creator_id)   # after replay: what was begun can still be looked at
    o = M.Order(user_id=u.id, kind=kind, ref_id=ref_id, creator_id=creator_id, amount=amount, currency=currency, provider=provider,
                test_mode=not cfg or __import__("app.pay_live", fromlist=["mode"]).mode(provider, cfg) == "test", note=note[:200], status="creating" if cfg else "created")
    q = fee_quote(db, kind, amount, creator_id); o.fee = q["platformFee"]   # the quote; the paid path books the authoritative value
    db.add(o); db.flush(); PO.remember(db, u, o, *what)
    if on_created: on_created(o)
    if not cfg:  # staging/dev sandbox: built-in checkout page, always test mode
        link = sandbox.link(o.id); o.provider_ref, o.pay_url, o.test_mode = link["ref"], link["url"], True
        audit(db, u.handle, "order.create", f"{o.id} {kind} {amount} {currency} via sandbox"); db.commit()
        return {"orderId": o.id, "status": o.status, "payUrl": o.pay_url, "sandbox": True, "testMode": True, "feeQuote": q,
                "message": "Opens the sandbox checkout (staging — no real money)."}
    audit(db, u.handle, "order.create", f"{o.id} {kind} {amount} {currency} via {provider}")
    oid, handle, args = o.id, u.handle, dict(order_id=o.id, amount=amount, currency=currency, description=description, email=__import__("app.v2common", fromlist=["x"]).real_email(u.email), name=u.name, methods=methods, expires_at=(o.at + link_ttl_ms(db, o.kind)) // 1000)
    if provider == "cashfree": args["phone"] = payer_phone(u)
    if not own_page(provider): args["back"] = __import__("app.pay_pages", fromlist=["back_url"]).back_url(o.id)
    db.commit()  # from here the order exists whatever happens to the call; no lock or transaction is held during it
    try:
        if own_page(provider):      # the gateway itself is asked when the person opens our page
            from .pay_pages import link as own
            if provider == "payu" and not args["email"]: raise ProviderRefused("PayU needs an email address and this account has none")
            link = own(oid)
        else: link = ADAPTERS[provider].create_link(cfg, **args)
        if not link.get("ref") or not link.get("url") or len(link["ref"]) > 80 or len(link["url"]) > 300: raise ProviderError("unusable link")
    except Exception as e:  # noqa: BLE001  anything but a definite refusal may have created a link
        refused = isinstance(e, ProviderRefused)
        if not isinstance(e, ProviderError): log.exception("create link failed for %s", oid)
        db.rollback(); o = PO.locked(db, oid)
        if o.status == "creating":
            o.status = "failed" if refused else "unknown"
            audit(db, handle, "order.refused" if refused else "order.unknown", f"{oid} {str(e) if isinstance(e, ProviderError) else type(e).__name__}"[:200])
        db.commit()
        if refused: raise PO.PayError(502, "The payment could not be started. Nothing was charged. Please try again.", "refused", oid)  # the gateway's own words are in the audit row
        raise PO.PayError(503, UNSURE, "order_unresolved", oid)
    o = PO.locked(db, oid)
    if not o.provider_ref: o.provider_ref, o.pay_url = link["ref"], link["url"]
    if o.status in PO.UNRESOLVED: o.status = "created"
    db.commit()
    return {"orderId": o.id, "status": o.status, "payUrl": o.pay_url, "sandbox": False, "testMode": o.test_mode, "feeQuote": q,
            "message": "Opens the payment page. Your order is confirmed only after the payment provider confirms it." + (" (test mode — no real money)" if o.test_mode else "")}

AFTER = "money_after"      # KV, key = a cancelled order whose money came all the same: it is in the books as owed to the payer, and the Refunds page can give it back
def late(db: Session, o: M.Order, ans: dict | None = None):
    """ans: what the gateway itself said, or what a proven payment showed. Only then the money of a cancelled payment is written down; an event alone is no proof."""
    from .pay_orders import alert, locked
    alert(db, o, f"a payment event arrived for an order that is {o.status}; check whether money was taken")
    if o.status != "voided" or (ans or {}).get("state") != "paid" or (ans.get("paid") if ans.get("paid") is not None else o.amount) < o.amount: return
    if owe_back(db, locked(db, o.id), o.amount, "paid after it was cancelled: to give back"): alert(db, o, "the money of this cancelled payment arrived: give it back on the Refunds page")

def owe_back(db: Session, o: M.Order, amount: int, memo: str) -> bool:
    """Money came for a cancelled order: it stands in the books as owed to the payer, once. The caller holds the order."""
    if db.get(M.KV, (AFTER, o.id)): return False
    from .journal import post, till
    db.add(M.KV(ns=AFTER, key=o.id, value={"amount": amount, "at": M.now_ms()}))
    post(db, "late_money", [(till(o), None, amount), ("to_give_back", None, -amount)], idem=f"late:{o.id}", ref=o.id, memo=memo, currency=o.currency, test_mode=o.test_mode); db.flush(); return True

REPEATED = ("tip", "gift", "ad_topup", "shop_wallet")   # kinds people rightly buy again, also with two pages open
def same_thing(o: M.Order):
    """A plan bought with a coupon is the same plan (another amount and note); a renewal is only the same renewal."""
    return M.Order.note.not_like("renewal:%") if o.kind == "subscription" and not (o.note or "").startswith(("renewal:", "change:")) else M.Order.note == o.note

def began_again(db: Session, o: M.Order) -> str | None:
    """An earlier order for the same thing that was still open when this one was started, and was paid since: the person may have started
    again. A repeat bought after the first was paid is not one. For REPEATED kinds only if the first page was already closed (a day) and the
    amount is the same. Only a report: nothing is refunded by itself."""
    q = select(M.Order.id).where(M.Order.user_id == o.user_id, M.Order.kind == o.kind, M.Order.ref_id == o.ref_id, same_thing(o), M.Order.id != o.id,
                                 M.Order.status == "paid", M.Order.at < o.at, M.Order.paid_at >= o.at)
    if o.kind in REPEATED: q = q.where(M.Order.amount == o.amount, M.Order.at <= o.at - link_ttl_ms(db, o.kind))
    return db.scalar(q.order_by(M.Order.at).limit(1))

def mark_paid(db: Session, order_id: str | None, provider: str, paid: int | None = None) -> M.Order | None:
    """The only way an order becomes paid. The row lock makes every caller (webhooks, recheck, sandbox, job) take turns; the
    second one sees the committed status and does nothing. Refunded, charged-back and voided orders never become paid again."""
    from .pay_orders import FINAL, locked
    o = locked(db, order_id) if order_id else None
    if not o or o.provider != provider: return o
    if o.status in FINAL:
        if o.status != "paid": late(db, o, {"state": "paid", "paid": paid})
        return o
    from .pay_orders import alert
    if paid is not None and paid < o.amount:      # the gateway's paid amount, when known, must cover the order: less is never paid
        o.status = "unknown"; alert(db, o, f"gateway shows {paid} paid, order is {o.amount}"); from .pay_notices import tell; tell(db, o, "wait"); db.flush(); return o
    if paid is not None and paid > o.amount: alert(db, o, f"gateway shows {paid} paid, order is {o.amount}: paid more than once? Give back what is too much")
    s = settings(db)
    # The person was told it was over, or could start again because its page had expired, or owns the item already: maybe paid twice.
    from .pay_orders import alert
    over = o.status in ("failed", "expired", "cancelled"); old = M.now_ms() - o.at > link_ttl_ms(db, o.kind)
    if over or old or o.kind in ("product", "subscription"):      # a plan: the page opened first may be paid after a newer one (with a coupon)
        q = select(M.Order.id).where(M.Order.user_id == o.user_id, M.Order.kind == o.kind, M.Order.ref_id == o.ref_id, M.Order.id != o.id, M.Order.status == "paid", same_thing(o))
        twin = db.scalar((q if o.kind == "product" else q.where(M.Order.at >= o.at)).limit(1))
        if over or twin: alert(db, o, (f"paid after it was {o.status}" if over else "paid, but the same had been paid already") + (f"; the same was also paid as {twin}: refund one of them" if twin else ""))
    earlier = None if o.kind == "product" else began_again(db, o)
    if earlier: alert(db, o, f"paid, but {earlier}, started earlier for the same, was paid after this one was started: check whether one must be refunded")
    o.status, o.paid_at = "paid", M.now_ms()
    from .realtime import feature
    if not o.test_mode and feature(db, None, "invoiceNotice") is True:   # R193: once per order (only the first caller gets here)
        db.add(M.Notice(user_id=o.user_id, kind="account", title="Your receipt is ready", body="View or download it in My receipts.", route="MyReceipts"))
    from .pay_notices import tell; tell(db, o, "paid")
    o.fee = round(o.amount * float(s["feePercent"]) / 100) if s.get("platformFees") and o.kind != "subscription" else 0
    if o.kind == "subscription":
        from .routes_subs import on_renewal_paid, period_ms
        from .plan_now import on_paid as _changed
        if not _changed(db, o) and not on_renewal_paid(db, o):  # first purchase: new subscription for the plan's period
            s_ = M.Subscription(user_id=o.user_id, plan_id=o.ref_id, status="active", renews_at=o.paid_at + period_ms(db, o.ref_id), order_id=o.id); db.add(s_); db.flush()
            from .plan_terms import keep; keep(db, s_)
            from .plan_seats import paid as _seats; _seats(db, s_, o)
    if o.kind == "product" and not __import__("app.product_variants", fromlist=["take_stock"]).take_stock(db, o.user_id, o.id, lambda: alert(db, o, "paid, but this colour was sold out by then: decide about a refund. Nothing is refunded by itself")) and (p := db.get(M.Product, o.ref_id, with_for_update=True, populate_existing=True)) and p.stock is not None:   # R72: a colour with its own stock
        if p.stock <= 0: alert(db, o, "paid, but the item was sold out by then: decide about a refund. Nothing is refunded by itself")
        p.stock = max(0, p.stock - 1)
    from .routes_advertisers import on_topup_paid
    if on_topup_paid(db, o):  # prepaid ad wallet: revenue is booked when spent, not at top-up
        o.fee = 0; audit(db, f"webhook:{provider}", "order.paid", f"{o.id} {o.amount} ad wallet"); return o
    if o.kind in ("shop_wallet", "shop_order", "shop_fee", "shop_banner", "lift_fee"):
        from .shop_pay import on_paid as _shop_paid
        if _shop_paid(db, o): o.fee = 0; audit(db, f"webhook:{provider}", "order.paid", f"{o.id} {o.amount} {o.kind}"); return o      # held, not earned
    if o.kind == "upi_test":
        from .pay_own_test import on_paid as _tested; o.fee = 0; _tested(db, o); audit(db, f"webhook:{provider}", "order.paid", f"{o.id} {o.amount} test of our own UPI ID"); return o      # real money, bought nothing: owed back
    if o.kind == "part":
        from .pay_parts import on_paid as _part_paid; o.fee = 0; _part_paid(db, o); audit(db, f"webhook:{provider}", "order.paid", f"{o.id} {o.amount} part of {o.ref_id}"); return o      # held until the last part is there
    from . import ledger  # authoritative creator/platform ledger; commission from versioned rules (falls back to feePercent)
    sp = ledger.record_paid_order(db, o)
    if sp and o.creator_id and o.kind != "subscription": o.fee = sp["commission"]
    if o.kind in ("join_fee", "join_second", "edition_fee"):
        from .join_fee import on_paid as _joined; _joined(db, o)
    if o.kind == "cater_fee":
        from .catering_money import on_paid as _cater_paid; _cater_paid(db, o)  # catering: a registration fee of a store, or a booking's LoopVib fees (28 Dec)
    if o.kind == "brief":
        from .marketplace import on_paid as _brief_paid; _brief_paid(db, o)  # #180: partnership paid after verified work
    if o.kind == "service":
        from .price_book import on_paid; on_paid(db, o)  # HGV2-07: order lines paid (services activate from here, never from the client)
    if o.kind in ("gift", "membership"):
        from .routes_earn import on_earn_paid; on_earn_paid(db, o)  # gift delivered / membership started or extended
    if o.kind == "booking":
        from .service_pay import on_paid as _booking_paid; _booking_paid(db, o)  # a booked service of a professional
    if o.kind == "coaching":
        from .routes_creator_money import on_coaching_paid; on_coaching_paid(db, o)
    if o.kind == "shop":
        from .biz_tools import on_shop_paid; on_shop_paid(db, o)
    if o.kind == "ticket":
        from .live_tickets import on_ticket_paid; on_ticket_paid(db, o)
    if o.kind == "myday":
        from .my_day import on_paid as _myday_paid; _myday_paid(db, o)  # My Day plan period or one part for a day
    if o.kind == "rji":
        from .rji_plans import on_paid as _rji_paid; _rji_paid(db, o)  # RAJI plan period starts or extends (separate from the LoopVib plan)
    audit(db, f"webhook:{provider}", "order.paid", f"{o.id} {o.amount} fee {o.fee}")
    return o

# ---------- app endpoints ----------
@router.get("/money/plans")
def plans(module: Literal["glow", "hush"] | None = None, type: Literal["business"] | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "subscriptions"); c = country_of(u)
    from . import money_pauses
    if not money_pauses.shown(db, u, "subscription"): return []      # Z2: no plan and no price; the plan that runs is on My plan
    from .plan_extras import offered, meta as _meta
    ps = list(db.scalars(select(M.Plan).where(M.Plan.active == True).order_by(M.Plan.sort, M.Plan.at)))  # noqa: E712
    ms = {p.id: _meta(db, p.id) for p in ps}                                                  # one read of each plan's extras
    out = [plan_json(db, p, c, u, ms[p.id]) for p in ps if offered(db, u, p.id, ms[p.id])]   # where-am-I is asked once per request
    from . import gst
    from .tax_rules import rate_for
    if gst.on(db) and (bps := rate_for(db, "subscription")):      # the GST that is inside the price, said before paying
        for x in out:
            if x.get("price"): x["price"] = {**x["price"], "gstIncluded": gst.split_inclusive(x["price"]["amount"], bps)[1], "gstPercent": bps / 100}
    from .business_plans import listed
    from .routes_subs import current_sub
    mine = s.plan_id if (s := current_sub(db, u.id)) else None
    from .plan_terms import for_people
    from .plan_seats import sells
    for x in out:
        if (more := sells(db, u, x["id"], ms[x["id"]])): x["moreSeats"] = more
    return [x for x in for_people(db, out) if (not module or x["module"] in (module, "both")) and listed(db, u, type, x, mine)]

@router.get("/money/fee-quote")
def quote(kind: Literal["tip", "product", "membership", "gift", "coaching"], amount: int = Query(ge=100, le=10_000_000), creatorId: str = Query(max_length=40),
          u: M.User = Depends(write_limit("fee_quote")), db: Session = Depends(get_db)):
    """Before checkout: the platform fee and what the creator gets, for this kind and amount (row 1661). A per-creator rate is
    seen by whoever is about to pay that creator (that is the point of showing the fee); the limit stops reading everyone's."""
    gate(db, u, "money")
    if not db.get(M.User, creatorId): raise HTTPException(404, "Creator not found")
    return fee_quote(db, kind, amount, creatorId)

class SubscribeIn(BaseModel): planId: str = Field(max_length=40); provider: Literal["razorpay", "cashfree"] | None = None; coupon: str | None = Field(default=None, max_length=40); seats: int = Field(default=0, ge=0, le=500); amount: int | None = Field(default=None, ge=0)      # seats: people beyond those in the plan (plan_seats); amount: what was shown
@router.post("/money/subscribe")
def subscribe(b: SubscribeIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "subscriptions")
    p = db.get(M.Plan, b.planId)
    from .plan_terms import may_buy
    if not p or not p.active or not may_buy(db, p.id): raise HTTPException(404, "Plan not found")
    from .plan_pause import paused
    if paused(db, u.id): raise HTTPException(409, "Your plan is paused. Start it again in My plan first")
    from .ads_plan import covered
    if why := covered(db, u, p.id): raise HTTPException(409, why)
    from .play_billing import stop_double; stop_double(db, u.id, "subscription")
    pr = price_for(db, p.prices or {}, country_of(u))
    if not pr: raise HTTPException(400, "This plan has no price for your country")
    from .plan_extras import area_price; pr = area_price(db, u, p.id, pr)       # R54: offered here? the same offer price as the list
    from . import plan_seats as PS
    more = PS.first(db, u, p.id, b.seats); pr = PS.plus(pr, more)
    if more and b.coupon: raise HTTPException(409, "A code counts for the plan without more people. Take one of the two away")
    if more and b.amount != pr["amount"]: raise HTTPException(409, "The price has changed since you saw it. Nothing was ordered. Look at the new price and confirm it")
    if b.coupon:
        from . import coupons as CP
        from . import connect, pay_orders as PO
        from .first_release import payments_closed
        from .ratelimit import client_ip, enforce_write
        CP.on(db, u); enforce_write("coupon", u.id, client_ip(req)); payments_closed()
        from . import money_pauses; money_pauses.check(db, "purchases")      # before an earlier payment page is given out again
        if connect.global_state(db).get("emergencyOff"): raise HTTPException(503, "Payments are paused right now. Nothing was charged. Please try again later.")
        if (same := PO.replay(db, u, "subscription", p.id, None, pr["amount"], pr["currency"], CP.note(b.coupon.strip().upper()))): return same      # a retry gets its order, also when it has been paid
        if (o := CP.begun(db, u, b.coupon, p.id)): return {"orderId": o.id, "status": o.status, "payUrl": o.pay_url, "amount": o.amount, "currency": o.currency, "testMode": o.test_mode, "reused": True, "message": "Continue the payment you already started."}
        amount, row = CP.price(db, u, b.coupon, p.id, pr["amount"], hold=True)
        def used(o): row.value = {**row.value, "open": [*row.value["open"], o.id]}
        return create_order(db, u, kind="subscription", ref_id=p.id, creator_id=None, amount=amount, currency=pr["currency"], provider=b.provider, description=f"{p.name} ({p.period})", note=CP.note(row.key), on_created=used)
    return create_order(db, u, kind="subscription", ref_id=p.id, creator_id=None, amount=pr["amount"], currency=pr["currency"], provider=b.provider, description=f"{p.name} ({p.period})" + (f", {b.seats} more people" if more else ""),
                        **({"note": f"seats:{b.seats}", "on_created": lambda o: PS.note_order(db, o, more)} if more else {}))

class TipIn(BaseModel):
    to: str = Field(max_length=40); amount: int = Field(ge=100, le=10_000_000); provider: Literal["razorpay", "cashfree"] | None = None; note: str = Field(default="", max_length=200)
@router.post("/money/tips")
def tip(b: TipIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "tips")
    to = db.get(M.User, b.to)
    if gone_for(u, to): raise HTTPException(404, "User not found")
    if to.id == u.id: raise HTTPException(400, "You can't tip yourself")
    from . import monetize_eligibility as _ME  # EM-13-115: the recipient must be allowed to earn (teen / suspended → never; criteria when on)
    if not _ME.eligible(db, to): raise HTTPException(409, "This creator can't receive tips yet")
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
            "orders": [{**order_json(o), "status": "created" if o.status in ("creating", "unknown") else o.status} for o in orders]}  # names old apps know

# ---------- webhooks (signature-verified only) ----------
def _secret(db, name, *keys):
    cfg = get_config(db, name) or {}
    return next((cfg[k] for k in keys if cfg.get(k)), None)

def ask_first(db: Session, ref: str | None, provider: str, event_id: str) -> dict | None:
    """What the gateway says about a paid event's order, asked before anything is written: no connection is held during the call. The replay mark and the
    result are then saved together, so a crash in between leaves nothing, and the gateway sends the event again. Two at once both ask; only one is saved."""
    from . import pay_orders as PO
    if not ref or db.get(M.WebhookEvent, (provider, event_id)): return None
    o = db.get(M.Order, ref)
    if not o or o.provider != provider or (o.status in PO.FINAL and (o.status != "voided" or db.get(M.KV, (AFTER, o.id)))): return None
    return PO.ask(db, o, claimed_paid=True, free=True)

RAZORPAY_MAX_AGE_SEC = 48 * 3600   # Razorpay retries for 24 h; anything older (or from the future) is a replay
RESEND_SEC = 6 * 3600      # Razorpay sends a refused event again for 24 hours and then switches the webhook off: older ones are accepted, and the re-check or staff find the payment
def refuse_for_now(db: Session, ref: str | None, ans: dict | None, made_at) -> None:
    """The gateway couldn't be asked: the order waits as "unknown" (nobody pays twice meanwhile), the event isn't counted as received, and Razorpay sends it again.
    Not for Cashfree: it sends an event only a few times, and switches the webhook off after six failures in a row."""
    if not ans or not ans.get("again") or not isinstance(made_at, (int, float)) or time.time() - made_at > RESEND_SEC: return
    from . import pay_orders as PO
    PO.apply(db, ref, {**ans, "refused": True}, "webhook:razorpay", claimed_paid=True); db.commit()
    raise HTTPException(503, "The payment can't be checked right now. Send this event again")

def confirm_and_mark(db: Session, ref: str | None, provider: str, ans: dict | None = None) -> M.Order | None:
    """A signed event is a reason to ask the gateway, never proof by itself (payments spec §4). ans: from ask_first; the order's state is read again here, and once more under its lock."""
    from . import pay_orders as PO
    o = db.get(M.Order, ref, populate_existing=True) if ref else None
    if not o or o.provider != provider: return o  # an order belongs to the gateway it was created with, for life
    if o.status in PO.FINAL:
        if o.status != "paid": late(db, o, ans)
        return o
    ans = ans or PO.ask(db, o, claimed_paid=True)
    return PO.apply(db, o.id, ans, f"webhook:{provider}", claimed_paid=True)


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

async def _in_thread(fn, *a):
    """Webhook work waits on row locks and asks the gateway, so it must not run on the event loop: one slow order would stop the whole
    worker. The body is read on the loop; everything else, including opening and closing the session, happens in one worker thread."""
    from starlette.concurrency import run_in_threadpool
    def work():
        from .db import SessionLocal
        from .pay_more import told
        try:
            with SessionLocal() as db: out = fn(db, *a)
        except Exception as e: told(fn.__name__, a, err=e); raise
        told(fn.__name__, a, out); return out
    return await run_in_threadpool(work)

@router.post("/webhooks/razorpay")
async def wh_razorpay(req: Request, x_razorpay_signature: str | None = Header(default=None), x_razorpay_event_id: str | None = Header(default=None)):
    return await _in_thread(_wh_razorpay, await req.body(), x_razorpay_signature)

def _wh_razorpay(db: Session, body: bytes, x_razorpay_signature: str | None):
    if not razorpay.verify_webhook(_secret(db, "razorpay", "webhookSecret") or "", body, x_razorpay_signature):
        log.warning("razorpay webhook rejected: bad signature"); raise HTTPException(401, "Invalid signature")
    try: ev = json.loads(body)
    except ValueError: raise HTTPException(400, "Bad JSON")
    made = ev.get("created_at") if isinstance(ev, dict) else None
    if isinstance(made, (int, float)) and abs(time.time() - made) > RAZORPAY_MAX_AGE_SEC:   # created_at is inside the signed body (Razorpay always sends it)
        log.warning("razorpay webhook ignored: created_at outside the window"); return {"ok": True, "ignored": "stale"}
    eid = "sha256:" + hashlib.sha256(body).hexdigest()  # the event-id header isn't signed; the body (with its event id + created_at) is
    ref = razorpay.paid_reference(ev); ans = ask_first(db, ref, "razorpay", eid); refuse_for_now(db, ref, ans, ev.get("created_at"))
    if not first_time(db, "razorpay", eid): return {"ok": True, "duplicate": True}
    from .disputes import from_webhook
    if (d := from_webhook(db, "razorpay", ev)) is not None: db.commit(); return {"ok": True, "dispute": d.get("id"), "status": d.get("status")}
    if (rev := razorpay.refund_event(ev)):
        from .routes_recon import on_refund_event
        r = on_refund_event(db, "razorpay", rev); db.commit(); return {"ok": True, "refund": r.id if r else None, "status": r.status if r else None}
    o = confirm_and_mark(db, ref, "razorpay", ans); db.commit()
    return {"ok": True, "order": o.id if o else None, "status": o.status if o else None}

@router.post("/webhooks/cashfree")
async def wh_cashfree(req: Request, x_webhook_signature: str | None = Header(default=None), x_webhook_timestamp: str | None = Header(default=None)):
    return await _in_thread(_wh_cashfree, await req.body(), x_webhook_signature, x_webhook_timestamp, req.headers.get("x-idempotency-key") or "")

def _wh_cashfree(db: Session, body: bytes, x_webhook_signature: str | None, x_webhook_timestamp: str | None, idem: str):
    if not cashfree.verify_webhook(_secret(db, "cashfree", "webhookSecret", "secretKey") or "", x_webhook_timestamp, body, x_webhook_signature):
        log.warning("cashfree webhook rejected: bad signature"); raise HTTPException(401, "Invalid signature")
    if not fresh_timestamp(x_webhook_timestamp):
        log.warning("cashfree webhook rejected: timestamp outside tolerance"); raise HTTPException(401, "Stale webhook timestamp")
    try: ev = json.loads(body)
    except ValueError: raise HTTPException(400, "Bad JSON")
    eid = "sha256:" + hashlib.sha256((x_webhook_timestamp or "").encode() + body).hexdigest()      # R162: from what is signed; the idempotency header isn't, so a captured body could come again under another one
    ref = cashfree.paid_reference(ev); ans = ask_first(db, ref, "cashfree", eid)
    if not first_time(db, "cashfree", eid): return {"ok": True, "duplicate": True}
    from .disputes import from_webhook
    if (d := from_webhook(db, "cashfree", ev)) is not None: db.commit(); return {"ok": True, "dispute": d.get("id"), "status": d.get("status")}
    if (rev := cashfree.refund_event(ev)):
        from .routes_recon import on_refund_event
        r = on_refund_event(db, "cashfree", rev); db.commit(); return {"ok": True, "refund": r.id if r else None, "status": r.status if r else None}
    o = confirm_and_mark(db, ref, "cashfree", ans); db.commit()
    return {"ok": True, "order": o.id if o else None, "status": o.status if o else None}

def ad_revenue(db: Session) -> int:
    from . import ledger as L
    return int(db.scalar(select(func.coalesce(func.sum(L.LedgerEntry.net), 0)).where(L.LedgerEntry.account == "platform", L.LedgerEntry.note.startswith("campaign "))) or 0)

# ---------- admin ----------
def _flags_now(db: Session) -> dict:
    """The money switches as they are. They are also changed elsewhere (Activate, the switch desk): the copy kept with these settings must not put an old answer back when somebody saves the fee."""
    s, f = settings(db), (R.layers(db).get("base") or {}).get("features") or {}; return {k: bool(f.get(k, s[k])) for k in FLAGS}

@router.get("/admin/money/settings")
def get_settings(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return {**money_limits.DEFAULTS, **settings(db), **_flags_now(db)}      # the times and limits too, so staff see what applies

@router.put("/admin/money/settings")
def put_settings(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .settings_guard import hold_settings; hold_settings(db)      # onto the settings as they are now, not as they were when this request began
    s = {**settings(db), **_flags_now(db)}; before = dict(s); b = dict(b); reason = str(b.pop("reason", "") or "").strip()[:300]
    changes = {k: (s.get(k), v) for k, v in b.items() if s.get(k) != v}
    if "ads" in changes and len(reason) < 5: raise HTTPException(400, "Turning ads on or off needs a reason (≥ 5 characters)")  # A13 master kill switch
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
        elif k in money_limits.RANGES:
            lo, hi = money_limits.RANGES[k]
            if not isinstance(v, int) or not lo <= v <= hi: raise HTTPException(400, f"{k} must be {lo}–{hi}")
        else: raise HTTPException(400, f"Unknown setting: {k}")
        s[k] = v
    limits = [k for k in changes if k in money_limits.DEFAULTS or k == "adAutoTopup"]
    fee_changed = s["feePercent"] != before["feePercent"] or s["platformFees"] != before["platformFees"]
    if fee_changed or limits:   # R29: the fee and the money limits need a second person when maker-checker is on
        from . import makerchecker as MC
        what = f"platform fee {before['feePercent']}% → {s['feePercent']}%, fees {'on' if s['platformFees'] else 'off'}" if fee_changed else "money settings: " + ", ".join(limits)
        if (g := MC.gate(db, a, "fee", "money.settings", {**b, **({"reason": reason} if reason else {})}, 0, what)): return g
    db.merge(M.KV(ns="money", key="settings", value=s))
    # mirror into the config base layer so the app (and server gates) see the same switches
    layers = R.layers(db); base = dict(layers.get("base") or {})
    base["features"] = {**(base.get("features") or {}), **{k: bool(s[k]) for k in FLAGS}}
    base["fees"] = {**(base.get("fees") or {}), "platformFee": round(float(s["feePercent"]) / 100, 4)}
    if err := R.validate_layer("base", base, layers): raise HTTPException(400, err)
    db.merge(M.KV(ns="config", key="base", value=base))
    from .routes_config import bump
    v = bump(db); audit(db, a.handle, "money.settings", (f"{reason} · " if reason else "") + "; ".join(f"{k}: {o} → {n}" for k, (o, n) in changes.items()) + f" · v{v}"); db.commit()
    return {**s, "configVersion": v}

class PlanIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[\w-]{3,40}$"); name: str = Field(min_length=1, max_length=80)
    perks: list[str] = Field(default_factory=list, max_length=10)
    # month | year | week | once | "<N>d" (1–1095 days: 1d 7d 15d 30d 90d 180d 365d or custom) — India pricing spec §3
    period: str = Field(default="month", pattern=r"^(month|quarter|year|week|once|[1-9]\d{0,3}d)$")
    prices: dict[str, int] = Field(default_factory=dict); active: bool = True; sort: int = 0
    trialDays: int = Field(default=0, ge=0, le=30)   # 0 = no free trial
    features: list[str] = Field(default_factory=list, max_length=30)   # what this plan unlocks (vlq #336); nothing by default
def admin_plan_json(p: M.Plan, db: Session) -> dict:
    from .routes_subs import plan_features
    from .plan_extras import meta
    td = meta(db, p.id)["trialDays"]   # one trial setting: plan_extras (#175) meta
    return {"features": plan_features(db, p.id), "id": p.id, "name": p.name, "perks": p.perks, "period": p.period, "prices": p.prices, "active": p.active, "demo": p.demo, "sort": p.sort, "trialDays": td}

@router.get("/admin/money/plans")
def admin_plans(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return [admin_plan_json(p, db) for p in db.scalars(select(M.Plan).order_by(M.Plan.sort, M.Plan.at))]

def plans_seen(db: Session) -> dict:
    """Every plan as it is sold now, and the currencies its prices are in. The approver approves a change of exactly this, or nothing."""
    ps = db.scalars(select(M.Plan).order_by(M.Plan.id).execution_options(populate_existing=True))
    return {"plans": {p.id: admin_plan_json(p, db) for p in ps}, "countries": countries(db)}

def lock_plans(db: Session):
    """One plan change at a time: a save and an approval can't each overwrite what the other just wrote."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('plan-prices'))"))

def plan_price_changes(items: list[PlanIn], live: dict) -> list[str]:
    """What in this list changes what people would pay: a price, a period, a free trial, a new plan, or a plan coming on sale.
    Names, perks, order, features and taking a plan off sale change no price."""
    out = []
    for it in items:
        o = live.get(it.id) if it.id else None
        if o is None: out.append(f"new plan {it.name} {it.period} {it.prices}"); continue
        if it.prices != (o["prices"] or {}): out.append(f"{it.id} prices {o['prices']} -> {it.prices}")
        if it.period != o["period"]: out.append(f"{it.id} period {o['period']} -> {it.period}")
        if it.trialDays != o["trialDays"]: out.append(f"{it.id} trial {o['trialDays']} -> {it.trialDays} days")
        if it.active and not o["active"]: out.append(f"{it.id} on sale")
    return out

@router.put("/admin/money/plans")
def put_plans(items: list[PlanIn] = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Full replace: plans not in the list are deactivated (kept for order history). Whatever changes what people pay needs a second person."""
    from . import makerchecker as MC
    from .routes_subs import GIVES
    lock_plans(db)
    from .plan_terms import shape
    seen = plans_seen(db); cs = seen["countries"]; keep = set(); items = shape(items, seen["plans"])
    if len({it.id for it in items if it.id}) != sum(1 for it in items if it.id): raise HTTPException(400, "A plan is in the list twice")
    for it in items:
        for c, amt in it.prices.items():
            if c not in cs: raise HTTPException(400, f"{it.name}: add {c} to country pricing first")
            if amt < 0 or amt > 100_000_000: raise HTTPException(400, f"{it.name}: price for {c} is out of range")
        if any(not x.strip() or len(x) > 100 for x in it.perks): raise HTTPException(400, "Perks are 1–100 characters")
        if it.period.endswith("d") and int(it.period[:-1]) > 1095: raise HTTPException(400, f"{it.name}: custom duration is 1–1095 days")
        bad = [f for f in it.features if f not in GIVES]
        if bad: raise HTTPException(400, f"{it.name}: unknown feature {bad[0]}")
        # A paid period is counted from the plan when the payment arrives: changing it would change what someone already paid or is paying for.
        o = seen["plans"].get(it.id)
        if o and o["period"] != it.period and db.scalar(select(M.Order.id).where(M.Order.kind == "subscription", M.Order.ref_id == it.id).limit(1)):
            raise HTTPException(409, f"{it.name}: people have ordered this plan, so its length stays. Add a new plan instead")
    if (why := plan_price_changes(items, seen["plans"])):
        if (g := MC.gate(db, a, "policy", "plans.set", {"items": [it.model_dump() for it in items], "seen": seen}, 0, "; ".join(why)[:300], always=a.role != "owner")): return g      # owner 26 Dec: the owner saves at once; everybody else, and the owner while maker-checker is on, needs a second person
    for it in items:
        p = db.get(M.Plan, it.id) if it.id else None
        if not p: p = M.Plan(id=it.id or M.nid("plan")); db.add(p)
        p.name, p.perks, p.period, p.prices, p.active, p.sort = it.name.strip(), [x.strip() for x in it.perks], it.period, it.prices, it.active, it.sort
        keep.add(p.id)
        from .plan_extras import meta as _pm   # trials live in plan_extras meta (#175); no second store
        db.merge(M.KV(ns="plans", key=f"meta:{p.id}", value={**_pm(db, p.id), "trialDays": it.trialDays}))
        db.merge(M.KV(ns="plan_features", key=p.id, value={"keys": sorted(set(it.features))}))
    db.flush()
    for p in db.scalars(select(M.Plan)):
        if p.id not in keep: p.active = False
    audit(db, a.handle, "money.plans", ",".join(sorted(keep))); db.commit()
    return admin_plans(a, db)

def _register_plans():
    from . import makerchecker as MC
    def do_plans(db, p, ap):
        from .price_book import may_approve_prices
        may_approve_prices(db, ap); lock_plans(db)
        if plans_seen(db) != p["seen"]: raise HTTPException(409, "The plans changed since the request. Ask again.")
        put_plans([PlanIn(**i) for i in p["items"]], ap, db); return {"plans": plans_seen(db)["plans"]}
    MC.register("plans.set")(do_plans)
_register_plans()

@router.get("/admin/money/country-pricing")
def get_countries(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return countries(db)
@router.put("/admin/money/country-pricing")
def put_countries(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if set(b) != {"IN"} or (b["IN"] or {}).get("currency", "INR").upper() != "INR":
        raise HTTPException(400, "LoopVib is India-only: the only country is IN and the only currency is INR (₹)")
    for c, v in b.items():
        if not isinstance(v, dict) or not isinstance(v.get("currency"), str) or len(v["currency"]) != 3 or not isinstance(v.get("symbol"), str) or not 1 <= len(v["symbol"]) <= 5:
            raise HTTPException(400, f"{c}: needs a 3-letter currency and a symbol")
    val = {c: {"currency": v["currency"].upper(), "symbol": v["symbol"]} for c, v in b.items()}
    db.merge(M.KV(ns="money", key="countries", value=val)); audit(db, a.handle, "money.countries", ",".join(val)); db.commit(); return val

@router.get("/admin/money/income")
def income(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Real paid orders only (verified webhooks). Demo data is never counted."""
    import datetime as dt
    day = ((func.coalesce(M.Order.paid_at, M.Order.at) + 19_800_000) // 86_400_000).label("day")      # India's day; added up by the database: there can be millions of orders
    from .ledger import NOT_OURS
    live = (M.Order.test_mode.is_(False), M.Order.provider != "credits", ~M.Order.note.startswith("demo"), M.Order.kind != "part")      # what was paid in parts counts when it is complete; v5: labelled demo orders never count, nor test payments, nor what was paid from credits
    what = case((M.Order.creator_id.is_not(None) | M.Order.kind.in_(("subscription", "ad_topup")), M.Order.kind), (M.Order.kind.in_(NOT_OURS), "held"), else_="own").label("kind")      # own: what LoopVib sells itself besides its plans
    o = select(what, M.Order.amount, M.Order.fee, day).where(M.Order.status == "paid", *live).subquery()
    by_day: dict[int, dict] = {}; sums: dict[str, int] = {}; fees = count = 0
    for n, kind, orders, amount, fee in db.execute(select(o.c.day, o.c.kind, func.count(), func.sum(o.c.amount), func.sum(o.c.fee)).group_by(o.c.day, o.c.kind).order_by(o.c.day)):
        x = by_day.setdefault(int(n), {"day": (dt.date(1970, 1, 1) + dt.timedelta(days=int(n))).isoformat(), "fees": 0, "subs": 0, "own": 0, "store": 0, "tips": 0, "adTopups": 0, "held": 0, "orders": 0})
        amount, fee = int(amount), 0 if kind in ("ad_topup", "held", "own") else int(fee)      # a fee is what we keep of somebody else's sale; our own sale is ours in full
        x["fees"] += fee; x["orders"] += orders; fees += fee; count += orders; sums[kind] = sums.get(kind, 0) + amount
        x[{"subscription": "subs", "own": "own", "held": "held", "tip": "tips", "ad_topup": "adTopups"}.get(kind, "store")] += amount
    tot = {"fees": fees, "subs": sums.get("subscription", 0), "own": sums.get("own", 0), "store": sums.get("product", 0), "tips": sums.get("tip", 0), "ads": ad_revenue(db)}
    tot["platform"] = tot["fees"] + tot["subs"] + tot["own"] + tot["ads"]
    return {"currency": "INR", "paidOrders": count, "totals": tot, "byDay": list(by_day.values()),
            "pending": db.scalar(select(func.count()).select_from(M.Order).where(M.Order.status.in_(("created", "creating", "unknown")), *live)) or 0,
            "activeSubscriptions": db.scalar(select(func.count()).select_from(M.Subscription).where(M.Subscription.status == "active")) or 0,
            "adImpressions": db.scalar(select(func.coalesce(func.sum(M.Ad.impressions), 0))) or 0,
            "note": "Counts only orders confirmed by a signature-verified provider webhook. Ads = campaign spend recognised in the ledger (prepaid top-ups are not income until spent)."}


@router.post("/admin/money/orders/{oid}/recheck")
def recheck(oid: str, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    """Ask the provider again for an order a webhook could not confirm; marks it paid only if the provider says so."""
    o = db.get(M.Order, oid)
    if not o: raise HTTPException(404, "Order not found")
    from . import pay_orders as PO
    if o.status in PO.FINAL: return order_json(o, staff=True)
    o, ans = PO.check(db, oid, a.handle)
    if ans["state"] == "down": raise HTTPException(503, "Payment provider unreachable — try again")
    if ans["state"] == "mismatch": raise HTTPException(409, f"Not marked paid: {ans['why']}")
    if ans["state"] != "paid": raise HTTPException(409, "The provider does not show this order as fully paid")
    audit(db, a.handle, "order.recheck_paid", o.id); db.commit()
    return order_json(o, staff=True)


def owner_finance(a: M.User = Depends(perm("finance"))) -> M.User:
    """The owner, through the same door as every finance action: require("owner") alone skips two-factor, the IP list, the session limit and step-up."""
    if a.role != "owner": raise HTTPException(403, "Only the owner can change this")
    return a

class LiveCheckIn(BaseModel): on: bool

@router.get("/admin/money/recheck-live")
def get_recheck_live(a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from . import pay_orders as PO
    return {"on": PO.live_on(db)}

@router.put("/admin/money/recheck-live")
def put_recheck_live(b: LiveCheckIn, a: M.User = Depends(owner_finance), db: Session = Depends(get_db)):
    """Owner only: may the job and "Check again" ask the gateway about LIVE orders? Off by default. Webhooks and staff Recheck always may."""
    db.merge(M.KV(ns="money", key="recheckLive", value={"on": b.on})); audit(db, a.handle, "order.recheck_live", str(b.on)); db.commit(); return {"on": b.on}

class CloseIn(BaseModel): note: str = Field(min_length=10, max_length=200)

@router.post("/admin/money/orders/{oid}/close-unknown")
def close_unknown(oid: str, b: CloseIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    """Last step: finance looked in the gateway's dashboard and there is no payment. Only after two days. Never marks anything paid, and a
    verified payment that turns up later still pays the order."""
    from . import pay_orders as PO
    o = PO.locked(db, oid)
    if not o: raise HTTPException(404, "Order not found")
    if o.status not in PO.UNRESOLVED: raise HTTPException(409, f"This order is {o.status}")
    if M.now_ms() - o.at < 2 * link_ttl_ms(db, o.kind): raise HTTPException(409, "Automatic checks are still running. This opens after two days; use Recheck now")
    o.status = "failed"; audit(db, a.handle, "order.close_unknown", f"{oid}: {b.note.strip()}"[:300]); db.commit(); return order_json(o, staff=True)


def _register_mc():
    from . import makerchecker as MC
    MC.register("money.settings")(lambda db, p, ap: put_settings(p, ap, db))
_register_mc()
