"""One more finished design or story after the day's free ones, paid with service credits (service_credits.py; 1 credit = 1 paisa). No second wallet.

Sold only while ALL hold: the tool's admin rule is "paid" with a price (OFF by default), money is on, no payment gateway is live (test mode only until the
owner opens it), and the person is a known adult. Credits come only from a credit pack paid by a verified webhook, once (price_book.on_paid); a pack's
refund takes unused credits back. Each extra is an ordinary paid order with provider "credits": it is in the person's orders, staff can refund it (the
credits come back, no money moves), and its GST code is the one finance set for "service" (tax_rules.sac_for), or none.
A price change in PUT /admin/maker waits for a second finance person (agreed with vibeloop6, 13 Dec).
The caller holds the person's count for the day (maker.use), so the charge and the count are saved together or not at all."""
import hashlib
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, service_credits as SC
from .security import audit

NAMES = {"design": "One more design", "story": "One more story", "adpic": "One more ad picture", "advid": "One more ad video", "scene": "One more 3D story", "clean": "One save without the watermark", "clean.pack": "A pack of saves without the watermark"}

def ready(db: Session, u: M.User) -> bool:
    from .adult import is_known_adult
    from .auto_topup import live_gateway
    from .routes_money import settings
    return settings(db).get("money") is True and not live_gateway(db) and is_known_adult(u)

AGAIN_MS = 86_400_000      # how long a repeat of the same request counts as "the answer was lost"

def _ref(u: M.User, tool: str, idem: str) -> str: return "maker:" + hashlib.sha256(f"{u.id}:{tool}:{idem}".encode()).hexdigest()[:32]

def paid(db: Session, u: M.User, tool: str, idem: str) -> bool:
    """This very item of this tool is paid and still stands. Refunded, or older than a day: no; the same id then pays for nothing more (service_credits.spend refuses it)."""
    return db.scalar(select(M.Order.id).where(M.Order.ref_id == _ref(u, tool, idem), M.Order.user_id == u.id, M.Order.status == "paid", M.Order.paid_at > M.now_ms() - AGAIN_MS).limit(1)) is not None

def charge(db: Session, u: M.User, tool: str, code: str, price: int, idem: str) -> M.Order:
    """Spends the credits and writes the order. Not enough: 402 from service_credits. Does not commit."""
    if len(idem) < 8: raise HTTPException(400, "Send this again from the app")      # without its own id a repeat could pay twice
    from .money_settled import may_begin
    from .price_book import OrderLine
    from . import money_pauses; money_pauses.check_shown(db, u, "service")
    may_begin(db, u.id); ref = _ref(u, tool, idem); SC.spend(db, u.id, price, ref, note=NAMES[tool])
    o = M.Order(user_id=u.id, kind="service", ref_id=ref, creator_id=None, amount=price, currency="INR", provider="credits", test_mode=True, status="paid", paid_at=M.now_ms(), note="paid with service credits")
    db.add(o); db.flush(); db.add(OrderLine(order_id=o.id, code=code, name=NAMES[tool], unit_price=price, qty=1, amount=price, refundable=True, status="paid")); db.flush()
    audit(db, u.handle, "credits.spend", f"{o.id} {code} {price}"); return o
