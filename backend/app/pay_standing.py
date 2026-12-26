"""Where a payment stands, in one word and worked out in one place (switch payStatuses, OFF; booking27 A4). For staff: the list of transactions, its filter and its file.
People read their own words (pay_words.py). Nothing is written: the order keeps its status, and refunds and disputes keep theirs.

  created          the payment was started, its page isn't ready yet          successful       the money was taken
  pending          the page is ready, nobody paid yet                         failed · expired · cancelled
  processing       the payment company or our team is checking                refund_pending   money is on its way back
  disputed         the bank asks for it back, or took it                      partly_refunded · refunded
"Authorized" and "captured" are not states of their own here: our payment companies are asked to take the money at once, so an amount that is only blocked never happens."""
from sqlalchemy import and_, case, exists, or_, select
from sqlalchemy.orm import Session, aliased
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

SWITCH = "payStatuses"; BASE["features"].setdefault(SWITCH, False); META.setdefault(SWITCH, ("money", "vibeloop5", "money", []))
NAMES = {"created": "Started", "pending": "Waiting for the payer", "processing": "Being checked", "successful": "Paid", "failed": "Failed", "expired": "Time is over", "cancelled": "Cancelled",
         "partly_refunded": "Part given back", "refund_pending": "Money on its way back", "refunded": "Given back", "disputed": "Disputed"}

def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "payStatuses") is True

def expr():
    from .models_recon import Refund as R
    O = M.Order; D, U = aliased(M.KV), aliased(M.KV); back = lambda *st: exists().where(R.order_id == O.id, R.status.in_(st)).correlate(O)      # noqa: E731
    return case(
        (or_(O.status == "chargeback", exists().where(D.ns == "disputes", D.value["status"].as_string() == "open", D.value["orderId"].as_string() == O.id).correlate(O)), "disputed"),
        (O.status == "refunded", "refunded"),
        (and_(O.status.in_(("paid", "voided", "cancelled")), back("requested", "processing")), "refund_pending"),
        (and_(O.status == "paid", back("processed")), "partly_refunded"), (O.status == "paid", "successful"), (O.status == "failed", "failed"), (O.status == "expired", "expired"), (O.status.in_(("voided", "cancelled")), "cancelled"),
        (or_(O.status == "unknown", exists().where(U.ns == "utr_check", U.key == O.id, U.value["state"].as_string() == "waiting").correlate(O)), "processing"),
        (and_(O.status == "created", or_(O.pay_url.is_not(None), O.provider == "upi_direct")), "pending"), else_="created")

def of(db: Session, ids: list[str]) -> dict[str, str]: return dict(db.execute(select(M.Order.id, expr()).where(M.Order.id.in_(ids))).all()) if ids else {}
