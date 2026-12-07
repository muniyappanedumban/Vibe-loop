"""R71: does a price look like a slip of the finger (a zero too many, paise for rupees)? Compared with what items of the same kind cost here. The seller is
asked to look again; nothing is refused or changed. features.priceCheck, OFF."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE

BASE["features"].setdefault("priceCheck", False)
LEAST, FAR = 20, 10      # items needed before anything is said; how many times off the usual range


def odd(price: int, others: list[int]) -> str | None:
    """"high", "low" or None: far outside what nine in ten of the others cost."""
    if price <= 0 or len(others) < LEAST: return None
    s = sorted(others); lo, hi = s[len(s) // 20], s[-1 - len(s) // 20]
    return "high" if price > hi * FAR else "low" if price * FAR < lo else None


def note(db: Session, u: M.User, p: M.Product) -> str | None:
    from .realtime import feature
    from .routes_money import inr
    if p.price <= 0 or not feature(db, u, "priceCheck"): return None
    others = list(db.scalars(select(M.Product.price).where(M.Product.active == True, M.Product.demo == False, M.Product.price > 0, M.Product.kind == p.kind, M.Product.currency == p.currency, M.Product.id != p.id)  # noqa: E712
                             .order_by(M.Product.at.desc()).limit(500)))
    o = odd(p.price, others)
    return f"{inr(p.price, p.currency)['display']} is much {'higher' if o == 'high' else 'lower'} than similar items cost. Is it right?" if o else None
