"""ADMIN-4 payment-method settings (INR; finance perm; audited). KV money/methods.
  {upi: {enabled, intent, collect, qr, maxPerTxn (paise)}, card, netbanking, wallet, minOrder (paise)}
- Payment links: when some methods are off, the order's provider link is limited to the enabled ones
  (Razorpay options.checkout.method, Cashfree link_meta.payment_methods). All on (default) = no change to the link.
- UPI sub-flows (intent / collect / QR) are shown to the app in /app-config `payments.methods`; hosted links pick the
  flow themselves, so these switches guide the app UI and the sandbox checkout only.
- UPI's per-transaction cap (NPCI default ₹1,00,000) applies when UPI is the only method on.
Turning methods off or changing caps takes effect for new orders only."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
DEFAULTS = {"upi": {"enabled": True, "intent": True, "collect": True, "qr": True, "maxPerTxn": 10_000_000},
            "card": True, "netbanking": True, "wallet": True, "minOrder": 100, "maxOf": {"card": 0, "netbanking": 0, "wallet": 0}, "kinds": {}, "cardTypes": {"debit": True, "credit": True}}      # maxOf: paise, 0 = no limit of ours
OTHER = ("card", "netbanking", "wallet")


CLOSED = {**DEFAULTS, "upi": {**DEFAULTS["upi"], "enabled": False, "intent": False, "collect": False, "qr": False}, "card": False, "netbanking": False, "wallet": False}   # every way off; the numbers are the usual ones, so nobody saves made-up limits with the first way that is switched on again
FLOWS = ("enabled", "intent", "collect", "qr")

WAYS = ("upi", *OTHER)

def problem(v) -> str | None:
    """Why this isn't a setting: shared by what is stored and what is sent."""
    if not isinstance(v, dict): return "an object"
    for k, x in v.items():
        if k in OTHER:
            if not isinstance(x, bool): return f"{k} must be true/false"
        elif k == "minOrder":
            if type(x) is not int or not 100 <= x <= 1_000_000: return "minOrder is paise, ₹1–₹10,000"
        elif k == "maxOf":
            if not isinstance(x, dict) or set(x) - set(OTHER) or any(type(n) is not int or n and not 100 <= n <= 100_000_000 for n in x.values()): return "maxOf is paise for card, netbanking and wallet: 0 (no limit) or ₹1 to ₹10,00,000"
        elif k == "cardTypes":
            if not isinstance(x, dict) or set(x) - {"debit", "credit"} or any(not isinstance(n, bool) for n in x.values()): return "cardTypes: debit and credit, true/false"
        elif k == "kinds":
            from .money_pauses import KINDS
            if not isinstance(x, dict) or any(n not in KINDS or w is not None and (not isinstance(w, list) or len(set(map(str, w))) != len(w) or set(map(str, w)) - {"upi", *OTHER}) for n, w in x.items()): return "kinds: for a kind of payment the ways that are open (upi, card, netbanking, wallet), or null for all"
        elif k == "upi":
            if not isinstance(x, dict): return "upi is an object"
            for uk, uv in x.items():
                if uk in FLOWS:
                    if not isinstance(uv, bool): return f"upi.{uk} must be true/false"
                elif uk == "maxPerTxn":
                    if type(uv) is not int or not 100 <= uv <= 50_000_000: return "upi.maxPerTxn is paise, ₹1–₹5,00,000"
                else: return f"Unknown setting: upi.{uk}"
        else: return f"Unknown setting: {k}"
    return None

def wider(old: dict, new: dict) -> list[str]:
    """What the new one allows that the old one doesn't: a way to pay, a higher limit, a smaller payment."""
    return [k for k in OTHER if new[k] and not old[k]] + [f"cardTypes.{k}" for k in ("debit", "credit") if new["cardTypes"][k] and not old["cardTypes"][k]] + [f"upi.{k}" for k in FLOWS if new["upi"][k] and not old["upi"][k]] \
        + (["upi.maxPerTxn"] if new["upi"]["maxPerTxn"] > old["upi"]["maxPerTxn"] else []) + (["minOrder"] if new["minOrder"] < old["minOrder"] else []) \
        + [f"maxOf.{k}" for k in OTHER if old["maxOf"][k] and (not new["maxOf"][k] or new["maxOf"][k] > old["maxOf"][k])] \
        + [f"kinds.{k}" for k, w in old["kinds"].items() if set(new["kinds"].get(k, WAYS)) - set(w)]

def settings(db: Session) -> dict:
    """No row: the defaults. A row that can't be read: nothing is payable (check_order says so), never an error and never the wide defaults."""
    r = db.get(M.KV, ("money", "methods"), populate_existing=True); v = r.value if r else {}
    if r and problem(v): return {**CLOSED, "upi": dict(CLOSED["upi"]), "unreadable": True}
    return {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS and k not in ("upi", "maxOf", "kinds", "cardTypes")}, "cardTypes": {**DEFAULTS["cardTypes"], **(v.get("cardTypes") or {})}, "kinds": {k: w for k, w in (v.get("kinds") or {}).items() if w is not None}, "maxOf": {**DEFAULTS["maxOf"], **(v.get("maxOf") or {})}, "upi": {**DEFAULTS["upi"], **(v.get("upi") or {})}}

def enabled(s: dict) -> dict:
    return {"upi": s["upi"]["enabled"], **{k: s[k] for k in OTHER}}

def ways(db: Session, kind: str | None = None) -> list[str]:
    """The ways to pay online that are open, for one kind of payment or in general."""
    s = settings(db); own = s["kinds"].get(kind, WAYS) if kind else WAYS; return [k for k, v in enabled(s).items() if v and k in own]

def all_on(s: dict) -> bool: return all(enabled(s).values())

def check_order(db: Session, amount: int, kind: str | None = None) -> dict | None:
    """Raises 400 for amounts the enabled methods can't take. Returns the enabled map when the link must be limited."""
    s = settings(db); open_ = ways(db, kind); on = {k: k in open_ for k in WAYS}
    if s.get("unreadable"): raise HTTPException(503, "Payments aren't available at the moment. Nothing was ordered")
    if amount < s["minOrder"]: raise HTTPException(400, f"The minimum payment is ₹{s['minOrder'] / 100:g}")
    if not any(on.values()): raise HTTPException(409, "No way to pay is open for this now. Nothing was charged")
    was = dict(on)
    for k in OTHER: on[k] = on[k] and not 0 < s["maxOf"][k] < amount      # too dear for this way: the payment page shows the others
    if not any(on.values()): raise HTTPException(400, f"The largest payment is ₹{max(s['maxOf'][k] for k in OTHER if was[k]) / 100:,.0f}")
    if on["upi"] and not any(on[k] for k in OTHER) and amount > s["upi"]["maxPerTxn"]:
        raise HTTPException(400, f"UPI payments are limited to ₹{s['upi']['maxPerTxn'] / 100:,.0f} per transaction")
    if on["card"] and not all(s["cardTypes"].values()): return {**on, "cardTypes": s["cardTypes"]}
    return None if all(on.values()) else on

def public(db: Session) -> dict:
    s = settings(db); u = s["upi"]
    return {"upi": {"enabled": u["enabled"], "intent": u["enabled"] and u["intent"], "collect": u["enabled"] and u["collect"], "qr": u["enabled"] and u["qr"],
                    "maxPerTxn": u["maxPerTxn"]}, **{k: s[k] for k in OTHER}, "cardTypes": s["cardTypes"], "minOrder": s["minOrder"]}

@router.get("/admin/money/methods")
def get_methods(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return settings(db)

def merged(s: dict, b: dict) -> dict:
    b = {k: v for k, v in b.items() if k != "unreadable"} if isinstance(b, dict) else b      # the page sends back what it was shown
    if why := problem(b): raise HTTPException(400, why)
    n = {k: v for k, v in s.items() if k != "unreadable"}
    n = {**n, **{k: v for k, v in b.items() if k not in ("upi", "maxOf", "kinds", "cardTypes")}, "cardTypes": {**n["cardTypes"], **(b.get("cardTypes") or {})}, "kinds": {k: w for k, w in {**n["kinds"], **(b.get("kinds") or {})}.items() if w is not None}, "maxOf": {**n["maxOf"], **(b.get("maxOf") or {})}, "upi": {**n["upi"], **(b.get("upi") or {})}}
    if n["card"] and not any(n["cardTypes"].values()): raise HTTPException(400, "Turn on debit or credit cards, or turn cards off")
    if not any(enabled(n).values()): raise HTTPException(400, "Keep at least one payment method on")
    if n["upi"]["enabled"] and not (n["upi"]["intent"] or n["upi"]["collect"] or n["upi"]["qr"]): raise HTTPException(400, "Turn on at least one UPI flow, or turn UPI off")
    return n

@router.put("/admin/money/methods")
def put_methods(b: dict, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Narrower: one finance person, at once. Wider (a way to pay, a higher limit, a smaller payment): the owner, or two people; the owner too while maker-checker is on."""
    from . import makerchecker as MC
    from .kvutil import kv_lock
    kv_lock(db, "money", "methods_lock"); old = settings(db); s = merged(old, b)
    if more := wider(old, s):
        p, why = {"change": b, "from": old}, f"payment methods, wider: {', '.join(more)}"
        if not MC._executing.get() and (g := MC.stop_off(db, a, "pay.methods", p, why)): return g
        if (g := MC.gate(db, a, "policy", "pay.methods", p, 0, why)): return g
    db.merge(M.KV(ns="money", key="methods", value=s))
    from .routes_config import bump
    bump(db); audit(db, a.handle, "money.methods", str(b)[:300]); db.commit(); return s

def _apply(db: Session, p: dict, ap: M.User):
    """Only on the settings the first person saw: a later change isn't overwritten by an older approval."""
    from .kvutil import kv_lock
    kv_lock(db, "money", "methods_lock")
    if settings(db) != p.get("from"): raise HTTPException(409, "The payment methods were changed since this was asked for. Ask again")
    return put_methods(p.get("change") or {}, ap, db)
from . import makerchecker as _MC  # noqa: E402
_MC.register("pay.methods")(_apply)
