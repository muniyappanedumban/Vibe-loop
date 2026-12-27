"""Owner decision 2 (12 Dec): TDS/TCS rates, SAC codes per category and how promo credit is booked, as finance settings
(features.taxRules, OFF). Values come from the owner and the CA; nothing is filled in here: every SAC is blank and both rates are unset
until finance enters them (maker-checker, like the GST settings). Invoice numbering already has its own settings (gst_series).

  GET /admin/finance/tax-rules   (finance)
  PUT /admin/finance/tax-rules   (finance, maker-checker "tax") {sac: {category: code}, tdsBps, tcsBps, promoCredit, caReference, reason}

payout {bps, noPanBps, fromPaise, whole, section}: tax held back on creators' payouts (payout_tax.py, switch payoutTax); a rate needs the CA's reference.

Switch taxCare (OFF): every rate of GST, TDS and TCS needs the accountant's reference beside it, and
  GET /admin/finance/with-gst?kind&amount   works out the price with GST from a price without it (all prices here are typed with GST inside)

Switch platformGst (OFF): platformPays {food: {on, bps, kinds}, delivery: {on, bps}}: the GST that LoopVib pays to the government itself, not the store. food: what stores of the ticked kinds cook,
  with their packing; delivery: what LoopVib's delivery person brings. Switch gstPriceSteps (OFF): priceSteps {kind of product: {upTo, bps, aboveBps}}: one rate up to a price of one piece, another above it.
  Both start empty, always need the CA's reference, and count for new orders only: the order keeps the rate and who pays it (shop_money.quote).

Read by: receipts and invoice PDFs (SAC of the category when set). TDS/TCS: what is taken off a shop's money
(shop_pay.tax_rates), only with the switch on."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .perms import perm
from .security import audit

router = APIRouter()
for _k in ("platformGst", "gstPriceSteps"): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("money", "vibeloop4", "high", ["taxRules"]))
BASE["features"].setdefault("taxCare", False); META.setdefault("taxCare", ("money", "vibeloop5", "high", []))
FIN = perm("finance")
from .money_pauses import KINDS  # noqa: E402
from .payout_tax import PayoutRule, says  # noqa: E402
CATEGORIES = (*(k for k in KINDS if k not in ("ad_topup", "shop_wallet")), "ad_spend")      # every kind of payment; money put into a wallet is taxed when it is spent
DEFAULTS = {"sac": {}, "rateBps": {}, "tdsBps": None, "tcsBps": None, "promoCredit": "discount", "caReference": "", "payout": {}, "platformPays": {}, "priceSteps": {}}


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "taxRules") is True


def get(db: Session) -> dict:
    r = db.get(M.KV, ("money", "tax_rules")); return {**DEFAULTS, **((r.value if r else None) or {})}


def rate_for(db: Session, category: str | None) -> int | None:
    """The one reader of our GST rate, before paying and in the books (basis points): the dated change in force, else finance's rate for this kind, else the one rate of the GST settings.
    None: no rate is set, so there is no GST line; no_rate() tells finance. Confirm each with the CA."""
    from . import money_next
    if (x := money_next.scheduled_rate(db, category)) is not None: return x     # dated change already in force (taxSchedule, OFF)
    v = (get(db).get("rateBps") or {}).get(category) if category and on(db) else None
    if v is None:
        from . import gst
        v = gst.settings(db)["rateBps"]
    return int(v) if v is not None else None


def careful(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "taxCare") is True

def need_reference(db: Session, old: dict, new: dict, reference: str) -> None:
    """taxCare: a rate that is new or different is not saved without who said it. Taking a rate away needs nothing."""
    if careful(db) and not reference.strip() and any(v is not None and v != old.get(k) for k, v in new.items()): raise HTTPException(400, "Write the accountant's reference first: every tax rate comes from them")


def no_rate(db: Session) -> list[str]:
    """GST is on and these kinds of payment have no rate: they are sold without a GST line until finance sets one. Said on the GST page."""
    from . import gst
    return [n for k, n in names().items() if rate_for(db, k) is None] if gst.on(db) else []


FEE_OF = {"lift_person": "lift_fee", "lift_driver": "lift_fee", "lift_open": "lift_fee", "banner": "shop_banner", "home_fee": "booking", "home_advance": "booking"}
def fee_kind(rule_kind: str) -> str:
    """Which kind of payment a fee rule of the shop's table belongs to."""
    return FEE_OF.get(rule_kind, "shop_fee")


def names() -> dict:
    from .money_pauses import NAMES
    return {**{k: NAMES[k] for k in CATEGORIES if k in NAMES}, "ad_spend": "Ads"}


def sac_for(db: Session, category: str) -> str | None:
    """The SAC finance set for this category, or None (switch off or not set): never a guessed code."""
    return (get(db)["sac"].get(category) or None) if on(db) else None


def shop_rules(db: Session) -> dict:
    """What a new order of the shop has to know: {food: {bps, kinds}, delivery: bps, steps}. Only what is switched on and filled in. LoopVib can pay GST only while it has its own GST number."""
    from . import gst
    from .realtime import feature
    if not on(db): return {}
    r = get(db); out: dict = {}; pays = (r.get("platformPays") or {}) if feature(db, None, "platformGst") is True and gst.on(db) else {}; set_ = lambda x: bool(x and x.get("on") and x.get("bps") is not None)      # noqa: E731
    if set_(f := pays.get("food")) and f.get("kinds"): out["food"] = {"bps": f["bps"], "kinds": f["kinds"]}
    if set_(d := pays.get("delivery")): out["delivery"] = d["bps"]
    if feature(db, None, "gstPriceSteps") is True and r.get("priceSteps"): out["steps"] = r["priceSteps"]
    return out


def step_of(db: Session, rules: dict, kind_id: str | None) -> dict | None:
    """The price rule for this kind of product: its own, else the nearest one above it."""
    from .models_shop import ShopKind
    steps = rules.get("steps") or {}; k = kind_id if steps else None
    for _ in range(8):
        if not k: return None
        if k in steps: return steps[k]
        row = db.get(ShopKind, k); k = row.parent_id if row else None
    return None


def _shop_lists(db: Session) -> dict:
    """For the admin page: the two parts that are on, with the kinds to choose from."""
    from .realtime import feature
    out: dict = {}
    if feature(db, None, "platformGst") is True:
        from .shop_kinds_start import STORES
        out["storeKinds"] = [{"id": x["id"], "name": x["name"]} for x in STORES]
    if feature(db, None, "gstPriceSteps") is True:
        from sqlalchemy import select
        from .models_shop import ShopKind as K
        out["productKinds"] = [{"id": i, "name": n, "under": p} for i, n, p in db.execute(select(K.id, K.name, K.parent_id).where(K.active.is_(True)).order_by(K.parent_id.nulls_first(), K.pos, K.name).limit(2000))]
    return out


def shown(db: Session) -> dict:
    from .realtime import feature
    return {**get(db), **_shop_lists(db), "categories": list(CATEGORIES), "names": names(), "noRate": no_rate(db), "payoutOn": feature(db, None, "payoutTax") is True, "careful": careful(db)}


class PaysIn(BaseModel):
    on: bool = False; bps: int | None = None; kinds: list[str] = Field(default_factory=list, max_length=40)      # kinds: of stores, for food only
class PlatformIn(BaseModel): food: PaysIn = Field(default_factory=PaysIn); delivery: PaysIn = Field(default_factory=PaysIn)
class StepIn(BaseModel): upTo: int = Field(gt=0, le=10**9); bps: int; aboveBps: int      # upTo: paise for one piece as the buyer pays it, GST inside, after the discount

class RulesIn(BaseModel):
    sac: dict[str, str] = Field(default_factory=dict)
    rateBps: dict[str, int] | None = None      # left out: the rates stay as they are. GST rate per kind; a kind not here uses the GST settings' rate
    tdsBps: int | None = Field(default=None, ge=0, le=3000)
    tcsBps: int | None = Field(default=None, ge=0, le=3000)
    promoCredit: Literal["discount", "expense"] = "discount"      # promo credit: a discount on the invoice, or a marketing expense
    caReference: str = Field(default="", max_length=200)
    payout: PayoutRule | None = None      # left out: stays as it is
    platformPays: PlatformIn | None = None; priceSteps: dict[str, StepIn] | None = Field(default=None, max_length=300)      # left out: stay as they are
    reason: str = Field(min_length=5, max_length=300)

RATES = (0, 500, 1200, 1800, 2800, 4000)
def _shop_part(db: Session, b: RulesIn, was: dict) -> dict:
    """The two parts for the shop, checked. A rule that is new or different needs the CA's reference, whatever the switch taxCare says."""
    out = {k: was.get(k) or {} for k in ("platformPays", "priceSteps")}
    if b.platformPays is not None:
        from .shop_kinds_start import STORES
        known = {x["id"] for x in STORES}; p = b.platformPays
        for name, x in (("food", p.food), ("delivery", p.delivery)):
            if x.bps is not None and x.bps not in RATES: raise HTTPException(400, "A GST rate is 0, 5, 12, 18, 28 or 40 per cent")
            if x.on and x.bps is None: raise HTTPException(400, f"Type the rate for {name} first")
        if p.food.on and not p.food.kinds: raise HTTPException(400, "Tick which kinds of store this counts for")
        if set(p.food.kinds) - known: raise HTTPException(400, "Unknown kind of store")
        out["platformPays"] = {"food": {"on": p.food.on, "bps": p.food.bps, "kinds": sorted(set(p.food.kinds))}, "delivery": {"on": p.delivery.on, "bps": p.delivery.bps}}
    if b.priceSteps is not None:
        from sqlalchemy import select
        from .models_shop import ShopKind
        if any(x not in RATES for s in b.priceSteps.values() for x in (s.bps, s.aboveBps)): raise HTTPException(400, "A GST rate is 0, 5, 12, 18, 28 or 40 per cent")
        if set(b.priceSteps) - set(db.scalars(select(ShopKind.id).where(ShopKind.id.in_(list(b.priceSteps))))): raise HTTPException(400, "Unknown kind of product")
        out["priceSteps"] = {k: s.model_dump() for k, s in b.priceSteps.items()}
    new_pay = any(x != (was.get("platformPays") or {}).get(k) and (x["on"] or x["bps"] is not None) for k, x in out["platformPays"].items()); new_step = any(s != (was.get("priceSteps") or {}).get(k) for k, s in out["priceSteps"].items())
    if (new_pay or new_step) and not b.caReference.strip(): raise HTTPException(400, "Write the accountant's reference first: who pays the GST and at which rate comes from them")
    return out

def _says_shop(b: RulesIn) -> str:
    """For the second person: what changes, in words."""
    pc = lambda n: "no rate" if n is None else f"{n / 100:g}%"; out = []      # noqa: E731
    if b.platformPays: out += [f"LoopVib pays the GST on {n}: {'yes, ' + pc(x.bps) if x.on else 'no'}" for n, x in (("food", b.platformPays.food), ("delivery", b.platformPays.delivery))]
    if b.priceSteps is not None: out.append(f"GST by price for {len(b.priceSteps)} kinds: " + ", ".join(f"{k} up to Rs {s.upTo / 100:g} {pc(s.bps)}, above {pc(s.aboveBps)}" for k, s in b.priceSteps.items()) if b.priceSteps else "No GST by price")
    return "".join(f", {x}" for x in out)


@router.get("/admin/finance/tax-rules")
def read(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not available")
    return shown(db)


@router.get("/admin/finance/with-gst")
def with_gst(kind: str = Query(max_length=40), amount: int = Query(gt=0, le=10**10), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """A price typed without GST: what has to be typed so that this much stays before tax. Nothing is saved."""
    if not careful(db): raise HTTPException(404, "Not available")
    if kind not in CATEGORIES: raise HTTPException(400, "Unknown kind of payment")
    from . import gst
    bps = rate_for(db, kind) if gst.on(db) else None
    if bps is None: raise HTTPException(409, "No GST rate counts for this kind now, so there is nothing to add")
    total = amount + (amount * bps * 2 + 10_000) // 20_000; tax = gst.split_inclusive(total, bps)[1]; return {"before": total - tax, "tax": tax, "total": total, "bps": bps}


@router.put("/admin/finance/tax-rules")
def write(b: RulesIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not available")
    import re
    bad = [k for k in [*b.sac, *(b.rateBps or {})] if k not in CATEGORIES]
    if any(v not in (0, 500, 1200, 1800, 2800, 4000) for v in (b.rateBps or {}).values()): raise HTTPException(400, "A GST rate is 0, 5, 12, 18, 28 or 40 per cent")
    if bad: raise HTTPException(400, f"Unknown categories: {', '.join(sorted(bad))}")
    if any(v and not re.fullmatch(r"99\d{4}", v) for v in b.sac.values()): raise HTTPException(400, "A SAC for services is 6 digits starting with 99")
    from . import makerchecker as MC
    val = b.model_dump(exclude={"reason"}); val["sac"] = {k: v for k, v in b.sac.items() if v}
    if b.rateBps is None: val["rateBps"] = get(db).get("rateBps") or {}
    if b.payout is None: val["payout"] = get(db).get("payout") or {}
    elif b.payout.bps is not None and not b.caReference.strip(): raise HTTPException(400, "Write the CA's reference first: a rate for tax on payouts comes from them")
    was = get(db); val |= _shop_part(db, b, was); need_reference(db, {**(was.get("rateBps") or {}), "tds": was["tdsBps"], "tcs": was["tcsBps"]}, {**(val.get("rateBps") or {}), "tds": b.tdsBps, "tcs": b.tcsBps}, b.caReference)
    if (r := MC.gate(db, a, "tax", "tax.rules", b.model_dump(), 0, f"Tax rules: TDS {b.tdsBps}, TCS {b.tcsBps}, promo {b.promoCredit}" + (", tax on payouts " + says(b.payout) if b.payout else "") + _says_shop(b))): return r
    kv = db.get(M.KV, ("money", "tax_rules"))
    if kv: kv.value = val
    else: db.add(M.KV(ns="money", key="tax_rules", value=val))
    audit(db, a.handle, "tax.rules", f"{val} · {b.reason}"[:300]); db.commit()
    return shown(db)


def _register():
    from . import makerchecker as MC
    MC.register("tax.rules")(lambda db, payload, approver: write(RulesIn(**payload), approver, db))
_register()
