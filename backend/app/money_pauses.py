"""Four small stops for money (R67 "micro switches"), next to the big ones (payments, plans, coupons, gateways). Nothing is paused until finance says so.

  purchases       nothing new can be ordered, ad wallet top-ups included (renewals go on)
  renewals        a plan can't be renewed now
  refundRequests  no new refund requests in the app; what was asked is still decided, and finance can always refund
  receipts        receipts and invoices can't be opened; the list stays

A payment that was already started can still be finished: its page is at the gateway. 409, not 503: released apps take a 503 for maintenance.

  GET /admin/money/pauses · PUT /admin/money/pauses {what, paused, reason}"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
SAYS = {"purchases": "New purchases are paused right now. Nothing was charged. Please try again later.",
        "renewals": "Renewals are paused right now. Nothing was charged. Please try again later.",
        "refundRequests": "Refund requests are paused right now. Please write to support if it can't wait.",
        "receipts": "Receipts can't be opened right now. Please try again later."}
# R193 owner spec §13: one stop per kind of payment. It stops NEW payments of that kind only: what was already paid keeps its
# receipt / tax invoice and stays downloadable (a paid sale without its invoice would break GST rules).
NAMES = {"subscription": "Plans", "membership": "Creator memberships", "product": "Creator shop items", "shop": "Orders in a business chat", "tip": "Props (tips)", "gift": "Gifts", "ad_topup": "Ads: money added", "coaching": "Coaching",
         "service": "LoopVib services and checks", "ticket": "Live tickets", "shop_order": "Shop orders", "shop_fee": "Shop fees", "shop_wallet": "Shop wallet", "shop_banner": "Shop banners", "lift_fee": "Lift fees", "booking": "Booked services",
         "brief": "Brand work", "rji": "RAJI plans", "myday": "My Day", "early": "Early access", "apply_fee": "Application fees", "join_fee": "Verification amount", "join_second": "Verification for another account", "cater_fee": "Catering & Events: registration and booking fees", "edition_fee": "Creator and brand editions"}
KINDS = tuple(NAMES)
for _k in KINDS: SAYS[f"buy.{_k}"] = "This kind of payment is paused right now. Nothing was charged. Please try again later."


def paused(db: Session) -> dict:
    r = db.get(M.KV, ("money", "pauses")); return (r.value if r else None) or {}

def check(db: Session, what: str):
    if what in paused(db): raise HTTPException(409, SAYS[what])

# ---------- Z2 and Z5 (owner, 17 Dec): no payment is seen or taken anywhere until the admin activates payments; then every listed kind is open and each can be switched off ----------
# `payments` is the main switch and OFF, `pay_<kind>` is one for each kind and ON under it: ordinary switches, so every rule for a place, a plan or one person holds. A kind that isn't in KINDS is off.
MAIN = "payments"
CASH = {"delivery": ("cashDelivery", "shop_order", "Cash on delivery"), "driver": ("cashDriver", "lift_fee", "Cash to the driver"), "helper": ("cashHelper", "booking", "Cash to the helper")}
SEE = {"receipts": "Receipts and tax invoices", "refunds": "Money that came back or is coming back", "paid": "What was paid for, and until when", "owed": "Money LoopVib owes the person"}
OFF = "This payment isn't open now. Nothing was charged"
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
for _k in (MAIN, *(f"pay_{k}" for k in KINDS), *(c[0] for c in CASH.values())): _BASE["features"].setdefault(_k, _k.startswith("pay_")); _META[_k] = ("core", "vibeloop5", "high", [])

def _f(db: Session, u, flag: str) -> bool:
    from .realtime import feature
    return feature(db, u, flag) is True

def shown(db: Session, u: M.User | None, kind: str) -> bool:
    """The one answer: may this person see and begin this kind of payment now? Also no when no way to pay is left for it."""
    from . import pay_methods as PM
    return kind in KINDS and _f(db, u, MAIN) and _f(db, u, f"pay_{kind}") and bool(PM.ways(db, kind)) and not _stopped(db)

def _stopped(db: Session) -> bool:
    from .pay_direct import stopped
    return stopped(db)

def check_shown(db: Session, u: M.User | None, kind: str) -> None:
    if not shown(db, u, kind):
        from .pay_orders import PayError
        raise PayError(409, OFF, "pay_off")

def cash_most(db: Session) -> dict:
    r = db.get(M.KV, ("money", "cash")); v = r.value if r and isinstance(r.value, dict) else {}; return {k: v[k] if type(v.get(k)) is int else 0 for k in CASH}

def cash(db: Session, u: M.User | None, what: str, amount: int = 0) -> bool:
    """May this NEW order be paid in cash at the door, to the driver or to the helper? Only with the main switch, its own switch and a highest amount. An order that was made is never asked again."""
    if what not in CASH or not (_f(db, u, MAIN) and _f(db, u, CASH[what][0])): return False
    if what == "delivery" and not _f(db, u, "pay_shop_order"): return False
    most = cash_most(db)[what]; return 0 < most and amount <= most

def _see(db: Session) -> dict:
    r = db.get(M.KV, ("money", "see")); v = r.value if r and isinstance(r.value, dict) else {}; return {k: v.get(k) is not False for k in SEE}

def sees(db: Session, u: M.User | None, item: str) -> bool:
    """Receipts, refunds, what was paid for, money owed: always there, unless payments are off and staff hid it (two people). Help, the person's own data and staff pages don't ask this."""
    return _see(db)[item] or _f(db, u, MAIN)

def check_sees(db: Session, u: M.User, item: str) -> None:
    if not sees(db, u, item): raise HTTPException(409, f"{SEE[item]}: this page is closed at the moment. Nothing was deleted. Write to us in Help and you get it")

class _Once:
    """The money settings read once for all kinds: the start-up call of the app made about 200 small reads before (load check, 26 Dec). Everything else goes to the real session."""
    KEYS = ("modes", "direct", "direct_next", "methods", "settings", "payTimes", "subs", "cash", "see", "goLive")

    def __init__(self, db: Session):
        from sqlalchemy import select
        from .pay_config import promote
        promote(db); self._db = db; self._rows = {r.key: r for r in db.scalars(select(M.KV).where(M.KV.ns == "money", M.KV.key.in_(self.KEYS)).execution_options(populate_existing=True))}

    def get(self, model, key, **kw):
        return self._rows.get(key[1]) if model is M.KV and key[0] == "money" and key[1] in self.KEYS else self._db.get(model, key, **kw)

    def __getattr__(self, name): return getattr(self._db, name)


def public(db: Session, u: M.User | None) -> dict:
    """/app-config "pay". What isn't in a list is not shown at all: no price, no button, no promise."""
    from . import money_limits as ML, pay_methods as PM
    from .pay_open import hidden
    if not _f(db, u, MAIN): return {"shown": [], "minutes": {}, "ways": {}, "cash": [], "see": [k for k in SEE if _see(db)[k]], "own": []}      # the usual case today: nothing to look up for each kind
    db = _Once(db); ks = [k for k in KINDS if shown(db, u, k)]; no = hidden(db) if ks else set(); ks = [k for k in ks if k not in no]; most = cash_most(db); every = PM.ways(db)
    return {"shown": ks, "minutes": {k: ML.times(db, k)["page"] for k in ks}, "ways": {k: w for k in ks if (w := PM.ways(db, k)) != every},
            "cash": [{"what": k, "most": most[k]} for k in CASH if cash(db, u, k)], "see": [k for k in SEE if sees(db, u, k)], "own": [k for k in ks if _own(db, u, k)]}      # own: paid to the company's UPI ID, so no card or netbanking is promised

def _own(db: Session, u: M.User | None, kind: str) -> bool:
    from .pay_direct import mode
    return mode(db, u, kind) == "direct"

def check_order(db: Session, kind: str, note: str | None):
    """The kind as well: the note of a tip is typed by the person."""
    check(db, "renewals" if kind == "subscription" and (note or "").startswith("renewal:") else "purchases")
    if kind in KINDS: check(db, f"buy.{kind}")


class PauseIn(BaseModel):
    what: str = Field(pattern=r"^(purchases|renewals|refundRequests|receipts|buy\.(" + "|".join(KINDS) + r"))$"); paused: bool; reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/money/pauses")
def get_pauses(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    p = paused(db); return [{"what": k, "paused": k in p, **p.get(k, {})} for k in SAYS]

@router.put("/admin/money/pauses")
def put_pause(b: PauseIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    r = kv_lock(db, "money", "pauses"); v = dict(r.value or {})
    if b.paused: v[b.what] = {"by": a.handle, "at": M.now_ms(), "reason": b.reason.strip()}
    else: v.pop(b.what, None)
    r.value = v; audit(db, a.handle, "money.pause" if b.paused else "money.unpause", f"{b.what}: {b.reason.strip()}"[:300]); db.commit()
    return get_pauses(a, db)


# ---------- currency (owner row 557 and 12 Dec #3: India only, rupees only) ----------
# There is no second currency to switch on: every order is INR, integer paise. Admin sees the rule; create_order asks check_currency.
def check_currency(db: Session, currency: str | None):
    if (currency or "").upper() != "INR": raise HTTPException(400, "LoopVib takes payments in Indian Rupees (INR) only")

@router.get("/admin/money/currencies")
def get_currencies(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    return {"indiaOnly": True, "taken": ["INR"], "country": "IN"}


# ---------- Z2 and Z4: the admin's page of all kinds, cash, and what stays visible ----------
from . import makerchecker as _MC  # noqa: E402
READ = perm("finance.read")

def _layers(db: Session, flag: str) -> bool:
    """Open for somebody by a place, plan or person, though not for everybody."""
    from . import config_resolver as R
    return any(((v or {}).get("features") or {}).get(flag) is True for k, v in R.layers(db).items() if k != "base") \
        or any(((r.value or {}).get("features") or {}).get(flag) is True for r in db.scalars(__import__("sqlalchemy").select(M.KV).where(M.KV.ns == R.USER_NS, M.KV.value["features"][flag].as_boolean().is_(True)).limit(1)))

@router.get("/admin/money/pay-kinds")
def pay_kinds(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from . import money_limits as ML, pay_methods as PM
    db = _Once(db); p = paused(db); most = cash_most(db); cash_of = {c[1]: k for k, c in CASH.items()}
    return {"main": _f(db, None, MAIN), "kinds": [{"kind": k, "name": n, "switch": f"pay_{k}", "on": _f(db, None, f"pay_{k}"), "some": _layers(db, f"pay_{k}"), "paused": f"buy.{k}" in p or "purchases" in p, "open": shown(db, None, k),
                                                   "ways": PM.ways(db, k), "cash": cash_of.get(k), **ML.times(db, k)} for k, n in NAMES.items()],
            "cash": [{"what": k, "name": n, "switch": s, "on": _f(db, None, s), "some": _layers(db, s), "most": most[k], "needs": None if most[k] else "Set the highest amount first"} for k, (s, _o, n) in CASH.items()],
            "see": [{"what": k, "name": n, "visible": _see(db)[k]} for k, n in SEE.items()]}

class CashIn(BaseModel): most: int = Field(ge=0, le=10_000_000); reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/money/cash/{what}")
def put_cash(what: str, b: CashIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """The highest amount in cash, in paise; 0 = no cash. Higher: a second person."""
    from .kvutil import kv_lock
    if what not in CASH: raise HTTPException(404, "Not found")
    was = cash_most(db)[what]
    if b.most > was and (g := _MC.gate(db, a, "policy", "pay.cash", {"what": what, "was": was, **b.model_dump()}, b.most, f"{CASH[what][2]} up to ₹{b.most / 100:g}: {b.reason}", always=True)): return g
    r = kv_lock(db, "money", "cash"); r.value = {**(r.value or {}), what: b.most}; audit(db, a.handle, "pay.cash", f"{what} {was} -> {b.most} {b.reason}"[:300]); db.commit(); return pay_kinds(a, db)["cash"]

@_MC.register("pay.cash")
def _cash_yes(db: Session, p: dict, ap: M.User):
    if cash_most(db)[p["what"]] != p["was"]: raise HTTPException(409, "It was changed since this was asked for. Ask again")
    return put_cash(p["what"], CashIn(most=p["most"], reason=p["reason"]), ap, db)

class SeeIn(BaseModel): visible: bool; reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/money/see/{what}")
def put_see(what: str, b: SeeIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Hide: always a second person. Show again: one person, at once."""
    from .kvutil import kv_lock
    if what not in SEE: raise HTTPException(404, "Not found")
    if not b.visible and (g := _MC.gate(db, a, "policy", "pay.see", {"what": what, **b.model_dump()}, 0, f"Hide from people while payments are off: {SEE[what]}. They can still ask in Help: {b.reason}", always=True)): return g
    r = kv_lock(db, "money", "see"); r.value = {**(r.value or {}), what: b.visible}; audit(db, a.handle, "pay.see", f"{what} {b.visible} {b.reason}"[:300]); db.commit(); return pay_kinds(a, db)["see"]

@_MC.register("pay.see")
def _see_yes(db: Session, p: dict, ap: M.User): return put_see(p["what"], SeeIn(visible=p["visible"], reason=p["reason"]), ap, db)

class TimesIn(BaseModel):
    page: int | None = Field(default=None, ge=10, le=10_080); notice: int | None = Field(default=None, ge=0, le=60); grace: int | None = Field(default=None, ge=0, le=60); tries: int | None = Field(default=None, ge=0, le=20); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/money/pay-times")
def get_times(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from . import money_limits as ML
    return {"kinds": [{"kind": k, "name": n, "switch": f"pay_{k}", **ML.times(db, k)} for k, n in NAMES.items()]}

@router.put("/admin/money/pay-times/{kind}")
def put_times(kind: str, b: TimesIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from . import money_limits as ML
    from .kvutil import kv_lock
    if kind not in KINDS: raise HTTPException(404, "Not found")
    v = {k: x for k in ("page", "notice", "grace", "tries") if (x := getattr(b, k)) is not None}; was = ML.own_times(db, kind)
    if not v: raise HTTPException(422, "Choose a time")
    if g := _MC.gate(db, a, "policy", "pay.times", {"kind": kind, "was": was, "b": b.model_dump()}, 0, f"{NAMES[kind]}: {', '.join(f'{k} {x}' for k, x in v.items())}: {b.reason}", always=True): return g
    r = kv_lock(db, "money", "payTimes"); r.value = {**(r.value or {}), kind: {**was, **v}}; audit(db, a.handle, "pay.times", f"{kind} {v} {b.reason}"[:300]); db.commit(); return get_times(a, db)

@_MC.register("pay.times")
def _times_yes(db: Session, p: dict, ap: M.User):
    from . import money_limits as ML
    if ML.own_times(db, p["kind"]) != p["was"]: raise HTTPException(409, "The times were changed since this was asked for. Ask again")
    return put_times(p["kind"], TimesIn(**p["b"]), ap, db)
