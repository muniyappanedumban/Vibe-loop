"""HGV2-22 (vlq #173) · Service credits: prepaid, non-transferable credit for small platform services (owner decision 4).

Credits come only from credit packs (₹10–₹1,000, price_book section "credit_packs") paid through a verified provider
webhook. 1 credit = 1 paisa, so a ₹5 job post costs 500 credits. They pay for ₹1–₹9 services that are too small to pay
directly. Never transferable, never cashed out (there is no endpoint for either). The ad wallet (advertisers) stays separate.

Balance = append-only entries (idempotent by `idem`), split into available and reserved:
  topup    +available            pack paid
  reserve  −available +reserved  hold for a service that is being set up
  release  +available −reserved  hold given back (service not created)
  capture  −reserved             hold spent
  spend    −available            immediate spend (quote paid with credits)
  refund   −available            a pack is being paid back (restore: that refund failed, they come back)
  settle   −reserved             a disputed pack: what the bank took goes, the rest comes back
  adjust   ±available            staff correction (finance.write; maker-checker "adjustment")
Every movement takes a row lock on the person's service_credit_accounts row, so two requests can't spend the same credit.
Limits: balance cap (MAX_BALANCE) so this never works as a stored-value wallet; a frozen account can't spend or top up.

  GET  /me/service-credits                           available, reserved, frozen, recent entries
  POST /pricing/quotes/{id}/pay-credits              pay a quote with credits → paid service order (provider "credits")
  GET  /admin/service-credits/{userId}               finance.read
  POST /admin/service-credits/{userId}/freeze|unfreeze {reason}   finance.write, audited
  POST /admin/service-credits/{userId}/adjust {amount, reason}    finance.write, audited, second person above the maker-checker limit
Internal: reserve(), capture(), release() for modules that hold credits while they set something up."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit, current_user
from .config_resolver import BASE
from .feature_registry import META
from .perms import perm

BASE["features"].setdefault("myServiceCredits", False); META.setdefault("myServiceCredits", ("money", "vibeloop5", "money", []))      # the part in "My money tools"; what a person has is counted with it off too

router = APIRouter()
MAX_BALANCE = 200_000  # credits (= ₹2,000): two Enterprise packs; above that a top-up is refused
KINDS = ("topup", "reserve", "release", "capture", "spend", "adjust", "refund", "restore", "settle")


class CreditAccount(Base):
    __tablename__ = "service_credit_accounts"
    user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    frozen: Mapped[bool] = mapped_column(Boolean, default=False); freeze_reason: Mapped[str] = mapped_column(String(200), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class ServiceCreditEntry(Base):
    __tablename__ = "service_credit_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(40), index=True); kind: Mapped[str] = mapped_column(String(8))
    available: Mapped[int] = mapped_column(Integer, default=0); reserved: Mapped[int] = mapped_column(Integer, default=0)  # deltas
    ref: Mapped[str] = mapped_column(String(80), default="", index=True); idem: Mapped[str] = mapped_column(String(120), unique=True)
    note: Mapped[str] = mapped_column(String(200), default=""); by: Mapped[str] = mapped_column(String(120), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)


def _lock(db: Session, uid: str) -> CreditAccount:
    a = db.get(CreditAccount, uid, with_for_update=True)
    if not a:
        try:
            with db.begin_nested(): db.add(CreditAccount(user_id=uid)); db.flush()
        except IntegrityError: pass
        a = db.get(CreditAccount, uid, with_for_update=True, populate_existing=True)
    return a

def entries(db: Session, start: int, end: int, most: int):
    """The entries of a time, oldest first, for the finance file. Read only."""
    C = ServiceCreditEntry; return db.scalars(select(C).where(C.at >= start, C.at < end).order_by(C.at, C.id).limit(most))

def balance(db: Session, uid: str) -> dict:
    av, rs = db.execute(select(func.coalesce(func.sum(ServiceCreditEntry.available), 0), func.coalesce(func.sum(ServiceCreditEntry.reserved), 0))
                        .where(ServiceCreditEntry.user_id == uid)).one()
    return {"available": int(av), "reserved": int(rs)}

def _entry(db: Session, uid: str, kind: str, idem: str, *, available: int = 0, reserved: int = 0, ref: str = "", note: str = "", by: str = "") -> ServiceCreditEntry | None:
    if db.scalar(select(ServiceCreditEntry.id).where(ServiceCreditEntry.idem == idem)): return None
    e = ServiceCreditEntry(user_id=uid, kind=kind, available=available, reserved=reserved, ref=ref[:80], idem=idem[:120], note=note[:200], by=by[:120])
    try:
        with db.begin_nested(): db.add(e); db.flush()
    except IntegrityError: return None
    return e

def _usable(a: CreditAccount):
    if a.frozen: raise HTTPException(423, "Service credits on this account are frozen — contact support")

def topup(db: Session, uid: str, amount: int, order_id: str, line: int) -> ServiceCreditEntry | None:
    """Pack paid (called from the verified-webhook path only). Frozen accounts still receive what they paid for."""
    _lock(db, uid)
    e = _entry(db, uid, "topup", f"topup:{order_id}:{line}", available=amount, ref=order_id, note="credit pack")
    if e:
        from .money_limits import get
        extra = min(amount * get(db, "packBonusPct") // 100, MAX_BALANCE - balance(db, uid)["available"])      # the admin's bonus, inside the same cap. Same order: a refund of the pack takes it back too
        if extra > 0: _entry(db, uid, "topup", f"bonus:{order_id}:{line}", available=extra, ref=order_id, note="bonus credits")
    return e

def bonus_back(db: Session, uid: str, oid: str, did: str) -> None:
    """The pack's payment was lost to the bank: its bonus goes too, as far as it is still there."""
    _lock(db, uid)
    n = int(db.scalar(select(func.coalesce(func.sum(ServiceCreditEntry.available), 0)).where(ServiceCreditEntry.user_id == uid, ServiceCreditEntry.ref == oid, ServiceCreditEntry.idem.like("bonus:%"))) or 0)
    n = min(n, pack_left(db, uid, oid), balance(db, uid)["available"])
    if n > 0: _entry(db, uid, "refund", f"bonusback:{did}", available=-n, ref=oid, note="bonus of a disputed pack")

# ---------- a pack's money goes back: so do its credits. Every entry about a pack carries its order id in `ref` ----------
def _sum(db: Session, uid: str, oid: str, col) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(col), 0)).where(ServiceCreditEntry.user_id == uid, ServiceCreditEntry.ref == oid)) or 0)
def _by_idem(db: Session, idem: str) -> ServiceCreditEntry | None: return db.scalar(select(ServiceCreditEntry).where(ServiceCreditEntry.idem == idem))

def pack_left(db: Session, uid: str, oid: str) -> int: return _sum(db, uid, oid, ServiceCreditEntry.available)      # bought with this order, not yet taken back or held
def refunded(db: Session, uid: str, oid: str) -> int:
    return -int(db.scalar(select(func.coalesce(func.sum(ServiceCreditEntry.available), 0)).where(ServiceCreditEntry.user_id == uid, ServiceCreditEntry.ref == oid, ServiceCreditEntry.kind.in_(("refund", "restore")))) or 0)
def disputed(db: Session, uid: str, oid: str) -> int: return _sum(db, uid, oid, ServiceCreditEntry.reserved)

def take_back(db: Session, uid: str, oid: str, rid: str, n: int):
    """A refund is requested: its credits go now, so they can't be spent while the money is on its way. Only unused credits are refundable."""
    _lock(db, uid); free = balance(db, uid)["available"]
    if disputed(db, uid, oid): raise HTTPException(409, "This credit pack is disputed. Wait until the dispute is closed")
    if n > free: raise HTTPException(409, f"Only unused credits can be refunded: {max(0, free)} of {n} are left")
    if n > 0: _entry(db, uid, "refund", f"refund:{rid}", available=-n, ref=oid, note="credit pack refund")

def refund_settled(db: Session, o: M.Order, rid: str, status: str):
    """Failed: the credits come back. Paid out after all (the gateway said failed first): they go again, as far as they are still there."""
    e = _by_idem(db, f"refund:{rid}")
    if not e: return
    _lock(db, e.user_id); back = _by_idem(db, f"restore:{rid}")
    if status == "failed" and not back: _entry(db, e.user_id, "restore", f"restore:{rid}", available=-e.available, ref=e.ref, note="refund failed")
    elif status == "processed" and back and not _by_idem(db, f"again:{rid}"):
        n = min(-e.available, max(0, balance(db, e.user_id)["available"]))
        if n: _entry(db, e.user_id, "refund", f"again:{rid}", available=-n, ref=e.ref, note="refund paid out after all")
        if n < -e.available:
            from .pay_orders import alert
            alert(db, o, f"refund {rid} was paid out, but {-e.available - n} of its service credits are already used")

def paid_back(db: Session, o: M.Order, r) -> bool:
    """A refund of an order paid with credits: they come back at once and no money moves. Every place that makes a refund asks this (else credits become cash)."""
    if o.provider != "credits": return False
    from .price_book import on_refunded
    from .routes_recon import refunded_sum
    db.flush(); _lock(db, o.user_id)
    if not _entry(db, o.user_id, "restore", f"credited:{r.id}", available=r.amount, ref=o.id, note="paid with credits"): return True
    r.status, r.processed_by, r.processed_at = "processed", "system:credits", M.now_ms(); db.flush()
    if refunded_sum(db, o.id) >= o.amount: o.status = "refunded"
    on_refunded(db, o, r, o.status == "refunded")
    db.add(M.Notice(user_id=o.user_id, kind="payment", title="Credits returned", body=f"{r.amount} service credits are back on your account.", route="Payments"))
    return True

def hold_disputed(db: Session, uid: str, oid: str, did: str, n: int):
    _lock(db, uid); n = min(n, pack_left(db, uid, oid), balance(db, uid)["available"])
    if n > 0: _entry(db, uid, "reserve", f"hold:{did}", available=-n, reserved=n, ref=oid, note="disputed payment")

def settle_disputed(db: Session, uid: str, did: str, took: int) -> int:
    """took: what the bank took back. 0 = the dispute was won. Returns how many credits were held."""
    _lock(db, uid); e = _by_idem(db, f"hold:{did}")
    if e: _entry(db, uid, "settle", f"settle:{did}", available=max(0, e.reserved - took), reserved=-e.reserved, ref=e.ref, note="dispute closed")
    return e.reserved if e else 0

def spend(db: Session, uid: str, amount: int, ref: str, note: str = "") -> ServiceCreditEntry:
    a = _lock(db, uid); _usable(a)
    if amount <= 0: raise HTTPException(400, "Nothing to pay")
    if balance(db, uid)["available"] < amount: raise HTTPException(402, "Not enough service credits — buy a credit pack")
    e = _entry(db, uid, "spend", f"spend:{ref}", available=-amount, ref=ref, note=note)
    if not e: raise HTTPException(409, "Already paid")
    _low(db, uid, amount); return e

def _low(db: Session, uid: str, spent: int) -> None:
    """Said once, when this payment is the one that takes the credits below the mark (creditsLow, OFF)."""
    from .money_limits import get
    from .realtime import feature
    if feature(db, None, "creditsLow") is not True: return
    left, mark = balance(db, uid)["available"], get(db, "lowCredits")
    if left < mark <= left + spent: db.add(M.Notice(user_id=uid, kind="payment", title="Your service credits are low", body=f"{left} left. You can add a pack in Wallet.", route="Wallet"))

def reserve(db: Session, uid: str, amount: int, ref: str, note: str = "") -> ServiceCreditEntry:
    a = _lock(db, uid); _usable(a)
    if amount <= 0: raise HTTPException(400, "Nothing to reserve")
    if balance(db, uid)["available"] < amount: raise HTTPException(402, "Not enough service credits — buy a credit pack")
    e = _entry(db, uid, "reserve", f"reserve:{ref}", available=-amount, reserved=amount, ref=ref, note=note)
    if not e: raise HTTPException(409, "Already reserved")
    return e

def _held(db: Session, uid: str, ref: str) -> int:
    r = db.scalar(select(ServiceCreditEntry).where(ServiceCreditEntry.idem == f"reserve:{ref}", ServiceCreditEntry.user_id == uid))
    done = db.scalar(select(ServiceCreditEntry.id).where(ServiceCreditEntry.idem.in_((f"capture:{ref}", f"release:{ref}"))))
    return 0 if not r or done else r.reserved

def capture(db: Session, uid: str, ref: str) -> ServiceCreditEntry | None:
    _lock(db, uid); n = _held(db, uid, ref)
    return _entry(db, uid, "capture", f"capture:{ref}", reserved=-n, ref=ref) if n else None

def release(db: Session, uid: str, ref: str) -> ServiceCreditEntry | None:
    _lock(db, uid); n = _held(db, uid, ref)
    return _entry(db, uid, "release", f"release:{ref}", available=n, reserved=-n, ref=ref) if n else None

def ej(e: ServiceCreditEntry) -> dict:
    return {"id": e.id, "kind": e.kind, "available": e.available, "reserved": e.reserved, "ref": e.ref, "note": e.note, "at": e.at}

def summary(db: Session, uid: str, admin: bool = False) -> dict:
    a = db.get(CreditAccount, uid)
    rows = db.scalars(select(ServiceCreditEntry).where(ServiceCreditEntry.user_id == uid).order_by(ServiceCreditEntry.id.desc()).limit(100))
    d = {**balance(db, uid), "frozen": bool(a and a.frozen), "max": MAX_BALANCE, "unit": "paise",
         "note": "Prepaid service credits: non-transferable, no cash-out.", "entries": [ej(e) for e in rows]}
    if admin: d["freezeReason"] = (a.freeze_reason or None) if a else None
    return d


@router.get("/me/service-credits")
def my_credits(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return summary(db, u.id)

@router.post("/pricing/quotes/{qid}/pay-credits")
def pay_with_credits(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import price_book as PB
    q = db.get(PB.ServiceQuote, qid, with_for_update=True)
    if not q or q.user_id != u.id: raise HTTPException(404, "Quote not found")
    if PB.has_order(db, q): raise HTTPException(409, "This quote already has an order")
    if q.expires_at < M.now_ms(): raise HTTPException(409, "This quote has expired — get a new one")
    if q.book_version != PB.ensure(db): raise HTTPException(409, "Prices changed since this quote — get a new one")
    if any(x["code"].startswith("credit_packs.") for x in q.lines): raise HTTPException(400, "Credit packs are bought with a payment, not with credits")
    from . import money_pauses; money_pauses.check_shown(db, u, "service")
    from .money_settled import may_begin; may_begin(db, u.id)   # a paid order is begun: same check as every other way to pay
    spend(db, u.id, q.total, f"quote:{q.id}", note=", ".join(f"{x['name']}×{x['qty']}" for x in q.lines)[:200])
    # No money comes in with this order: it came with the pack. Every sum of money (finance pages, the day's close, a person's month) leaves out provider "credits"; tests/test_pay_words.py looks at each.
    o = M.Order(user_id=u.id, kind="service", ref_id=q.id, creator_id=None, amount=q.total, currency="INR", provider="credits",
                test_mode=False, status="paid", paid_at=M.now_ms(), note="paid with service credits")
    db.add(o); db.flush(); q.order_id = o.id
    db.add_all(PB.OrderLine(order_id=o.id, code=x["code"], name=x["name"], unit_price=x["unitPrice"], qty=x["qty"], amount=x["amount"],
                            refundable=x["refundable"], status="paid") for x in q.lines)
    db.flush(); PB.on_paid(db, o)      # a photo or video paid with credits opens too, or its credits come back
    audit(db, u.handle, "credits.spend", f"{o.id} {q.total}"); db.commit()
    return {"orderId": o.id, "status": "paid", "provider": "credits", **balance(db, u.id)}


FIN = perm("finance")
class ReasonIn(BaseModel): reason: str = Field(min_length=3, max_length=200)
class AdjustIn(BaseModel):
    amount: int = Field(ge=-MAX_BALANCE, le=MAX_BALANCE); reason: str = Field(min_length=3, max_length=200)
    key: str = Field(default="", max_length=60)

def _user(db: Session, uid: str) -> M.User:
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    return u

@router.get("/admin/service-credits/{uid}")
def admin_get(uid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _user(db, uid); return summary(db, uid, True)

@router.post("/admin/service-credits/{uid}/adjust")
def admin_adjust(uid: str, b: AdjustIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    _user(db, uid)
    if b.amount == 0: raise HTTPException(400, "Amount can't be zero")
    from . import makerchecker as MC
    _lock(db, uid)      # LEDGER-10: a day's small corrections for one person count together
    day = db.scalar(select(func.coalesce(func.sum(func.abs(ServiceCreditEntry.available)), 0)).where(ServiceCreditEntry.user_id == uid, ServiceCreditEntry.kind == "adjust",
                    ServiceCreditEntry.at >= M.now_ms() - 86_400_000, ServiceCreditEntry.idem != f"adjust:{uid}:{b.key}"))
    if (g := MC.gate(db, a, "adjustment", "credits.adjust", {"uid": uid, **b.model_dump()}, abs(b.amount), f"credits {uid} {b.amount:+} {b.reason}"[:300], earlier=int(day))): return g
    return _adjust(db, a, uid, b)

@router.post("/admin/service-credits/{uid}/{action}")
def admin_freeze(uid: str, action: str, b: ReasonIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    if action not in ("freeze", "unfreeze"): raise HTTPException(404, "Unknown action")
    _user(db, uid); acc = _lock(db, uid)
    acc.frozen, acc.freeze_reason = action == "freeze", b.reason if action == "freeze" else ""
    audit(db, a.handle, f"credits.{action}", f"{uid} {b.reason}"[:300]); db.commit(); return summary(db, uid, True)

def _adjust(db: Session, a: M.User, uid: str, b: AdjustIn):
    _lock(db, uid); bal = balance(db, uid)["available"]
    if bal + b.amount < 0: raise HTTPException(409, "That would make the balance negative")
    if b.amount > 0 and bal + b.amount > MAX_BALANCE: raise HTTPException(409, "Above the balance cap")
    e = _entry(db, uid, "adjust", f"adjust:{uid}:{b.key or M.now_ms()}", available=b.amount, note=b.reason, by=a.handle)
    if not e: raise HTTPException(409, "Already applied")
    audit(db, a.handle, "credits.adjust", f"{uid} {b.amount:+} {b.reason}"[:300]); db.commit(); return summary(db, uid, True)

def _register():
    from . import makerchecker as MC
    MC.register("credits.adjust")(lambda db, p, ap: _adjust(db, ap, p["uid"], AdjustIn(**{k: v for k, v in p.items() if k != "uid"})))
_register()
