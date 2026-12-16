"""Money limits the admin sets. Defaults are today's values; changes go through the money approval."""
from sqlalchemy.orm import Session

from . import models as M

DEFAULTS = {"briefFeeMin": 10_000, "briefFeeMax": 10_000_000, "payLinkHours": 24, "pendingHours": 24, "quoteMinutes": 30, "b2clLimit": 10_000_000, "lowCredits": 10, "packBonusPct": 0,
            **{f"settleDays_{g}": 0 for g in ("razorpay", "cashfree", "phonepe", "paytm", "payu")}}      # 0 = not set: no day is guessed
RANGES = {"briefFeeMin": (0, 1_000_000_000), "briefFeeMax": (1, 1_000_000_000), "payLinkHours": (1, 168), "pendingHours": (1, 168),
          "quoteMinutes": (5, 1440), "b2clLimit": (1, 1_000_000_000), "lowCredits": (0, 1_000)}      # lowCredits: tell a person when fewer are left; 0 = never
RANGES |= {"packBonusPct": (0, 50), **{k: (0, 30) for k in DEFAULTS if k.startswith("settleDays_")}}      # extra credits on a paid pack; bank days until a gateway pays out


def get(db: Session, key: str) -> int:
    r = db.get(M.KV, ("money", "settings"))
    v = (r.value or {}).get(key) if r else None
    return DEFAULTS[key] if v is None else v


def link_ttl_ms(db: Session) -> int: return get(db, "payLinkHours") * 3_600_000
def pending_ttl_ms(db: Session) -> int: return get(db, "pendingHours") * 3_600_000
def quote_ttl_ms(db: Session) -> int: return get(db, "quoteMinutes") * 60_000
