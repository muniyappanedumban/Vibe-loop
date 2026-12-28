"""Money limits the admin sets. Defaults are today's values; changes go through the money approval."""
from sqlalchemy.orm import Session

from . import models as M

DEFAULTS = {"rajiTaskMax": 200_000, "briefFeeMin": 10_000, "briefFeeMax": 10_000_000, "payLinkHours": 24, "pendingHours": 24, "quoteMinutes": 30, "b2clLimit": 10_000_000, "lowCredits": 10, "packBonusPct": 0, "recheckTimes": 13, "ownUpiHours": 72,
            **{f"settleDays_{g}": 0 for g in ("razorpay", "cashfree", "phonepe", "paytm", "payu")}}      # 0 = not set: no day is guessed
RANGES = {"rajiTaskMax": (0, 10_000_000), "briefFeeMin": (0, 1_000_000_000), "briefFeeMax": (1, 1_000_000_000), "payLinkHours": (1, 168), "pendingHours": (1, 168),
          "quoteMinutes": (5, 1440), "b2clLimit": (1, 1_000_000_000), "lowCredits": (0, 1_000)}      # lowCredits: tell a person when fewer are left; 0 = never
RANGES |= {"ownUpiHours": (1, 720), "recheckTimes": (1, 13), "packBonusPct": (0, 50), **{k: (0, 30) for k in DEFAULTS if k.startswith("settleDays_")}}      # extra credits on a paid pack; bank days until a gateway pays out


def get(db: Session, key: str) -> int:
    r = db.get(M.KV, ("money", "settings"))
    v = (r.value or {}).get(key) if r else None
    return DEFAULTS[key] if v is None else v


def own_times(db: Session, kind: str) -> dict:
    r = db.get(M.KV, ("money", "payTimes")); v = (r.value or {}).get(kind) if r else None; return dict(v) if isinstance(v, dict) else {}

def times(db: Session, kind: str) -> dict:
    """One kind of payment: minutes a payment page stays open, days before an end that the person is told, days of grace, and how often one payment may be opened again (0 = no limit). Not set = what counts today."""
    v = own_times(db, kind); s = {}
    if not {"notice", "grace"} <= set(v):
        r = db.get(M.KV, ("money", "subs")); s = (r.value or {}) if r else {}
    return {"page": v.get("page", get(db, "payLinkHours") * 60), "notice": v.get("notice", s.get("renewalNoticeDays", 3)), "grace": v.get("grace", s.get("graceDays", 3)), "tries": v.get("tries", 0), "set": bool(v)}

def link_ttl_ms(db: Session, kind: str | None = None) -> int: return times(db, kind)["page"] * 60_000 if kind else get(db, "payLinkHours") * 3_600_000
def link_ttls(db: Session) -> tuple[int, int]:
    """The shortest and the longest of all kinds."""
    r = db.get(M.KV, ("money", "payTimes")); xs = [link_ttl_ms(db), *(v["page"] * 60_000 for v in (r.value or {}).values() if isinstance(v, dict) and v.get("page"))] if r else [link_ttl_ms(db)]; return min(xs), max(xs)
def own_upi_ttl_ms(db: Session) -> int: return get(db, "ownUpiHours") * 3_600_000      # a payment to our own UPI ID that nobody paid (pay_direct.close_old)
def pending_ttl_ms(db: Session) -> int: return get(db, "pendingHours") * 3_600_000
def quote_ttl_ms(db: Session) -> int: return get(db, "quoteMinutes") * 60_000
