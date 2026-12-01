"""Commission engine + authoritative money ledger.

Commission rules are versioned and never edited in place: changing a rate ends the current rule (effective_to) and adds
a new one, so every past transaction keeps pointing at the exact rule that priced it. Rule precedence (most specific
wins) at the transaction time: campaign > creator+product > creator (any product) > product > global. A rule with an
effective_to is a temporary rate. With no rule at all, the platform falls back to the money settings fee percent
(platformFees on) so existing behaviour is unchanged until finance sets rules.

Ledger: one row per money movement, append-only (corrections are new rows), idempotent by key.
  account "creator"  — what we owe the creator: net = gross - commission - tax
  account "platform" — platform revenue: commission on creator sales, or the whole amount for platform sales
Creator entry status: pending (inside the hold window) -> available -> paid; "held" while a payout hold is active.
Balances are computed from these rows only — never from client data or dashboards."""
from sqlalchemy import String, Integer, BigInteger, Boolean, select, func, or_, and_, Index
from sqlalchemy.orm import Mapped, mapped_column, Session
from sqlalchemy.exc import IntegrityError
from .db import Base
from . import models as M

PRODUCTS = ("tip", "membership", "gift", "digital", "subscription", "campaign", "any")
SCOPES = ("global", "product", "creator", "campaign")
ORDER_PRODUCT = {"tip": "tip", "product": "digital", "coaching": "digital", "subscription": "subscription", "membership": "membership", "gift": "gift", "brief": "partnership"}
BRIEF_DEFAULTS = {"tip": 9000, "membership": 8500, "gift": 8000, "digital": 9000}  # creator share in basis points
DAY = 86_400_000


class CommissionRule(Base):
    __tablename__ = "commission_rules"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("cr"))
    scope: Mapped[str] = mapped_column(String(10))
    product: Mapped[str] = mapped_column(String(12), default="any")
    subject_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)  # creator or campaign id
    creator_share_bps: Mapped[int] = mapped_column(Integer)  # 0..10000; platform share = 10000 - this
    effective_from: Mapped[int] = mapped_column(BigInteger, index=True)
    effective_to: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    supersedes: Mapped[str | None] = mapped_column(String(40), nullable=True)
    note: Mapped[str] = mapped_column(String(200), default="")
    created_by: Mapped[str] = mapped_column(String(120))
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("le"))
    account: Mapped[str] = mapped_column(String(10))  # creator | platform
    creator_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    kind: Mapped[str] = mapped_column(String(14))  # tip|membership|gift|digital|subscription|campaign|refund|adjustment|payout
    order_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    gross: Mapped[int] = mapped_column(Integer, default=0)       # minor units; negative for reversals
    commission: Mapped[int] = mapped_column(Integer, default=0)
    tax: Mapped[int] = mapped_column(Integer, default=0)
    net: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending|available|held|paid (creator); booked (platform)
    rule_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    available_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    payout_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    settlement_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    idem: Mapped[str] = mapped_column(String(120), unique=True)
    note: Mapped[str] = mapped_column(String(200), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)
    __table_args__ = (Index("ix_ledger_creator_status", "creator_id", "status"),)


class PayoutHold(Base):
    __tablename__ = "payout_holds"
    creator_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    reason: Mapped[str] = mapped_column(String(200), default="")
    by: Mapped[str] = mapped_column(String(120))
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


# ---------------- settings ----------------
def money_settings(db: Session) -> dict:
    from .routes_money import settings
    return settings(db)

def hold_days(db: Session) -> int:
    return int(money_settings(db).get("holdDays", 7))


# ---------------- commission ----------------
def active_rules(db: Session, at: int | None = None):
    t = at or M.now_ms()
    return select(CommissionRule).where(CommissionRule.effective_from <= t, or_(CommissionRule.effective_to.is_(None), CommissionRule.effective_to > t))

def resolve_rule(db: Session, product: str, creator_id: str | None = None, campaign_id: str | None = None, at: int | None = None) -> CommissionRule | None:
    rules = db.scalars(active_rules(db, at)).all()
    def pick(pred):
        c = [r for r in rules if pred(r)]
        return max(c, key=lambda r: r.effective_from) if c else None
    order = [
        lambda r: campaign_id and r.scope == "campaign" and r.subject_id == campaign_id,
        lambda r: creator_id and r.scope == "creator" and r.subject_id == creator_id and r.product == product,
        lambda r: creator_id and r.scope == "creator" and r.subject_id == creator_id and r.product == "any",
        lambda r: r.scope == "product" and r.product == product,
        lambda r: r.scope == "global",
    ]
    for f in order:
        if (r := pick(f)): return r
    return None

def split(db: Session, amount: int, product: str, creator_id: str | None, campaign_id: str | None = None, at: int | None = None) -> dict:
    """Commission for a creator sale. Integer math; the platform takes the rounding remainder (never the creator)."""
    r = resolve_rule(db, product, creator_id, campaign_id, at)
    if r: bps = r.creator_share_bps
    else:
        s = money_settings(db); bps = 10000 - (round(float(s["feePercent"]) * 100) if s.get("platformFees") else 0)
    creator = amount * bps // 10000
    return {"gross": amount, "creatorShare": creator, "commission": amount - creator, "creatorShareBps": bps, "ruleId": r.id if r else None,
            "source": "rule" if r else "settings.feePercent"}


# ---------------- ledger writes ----------------
def _add(db: Session, **kw) -> LedgerEntry | None:
    """Insert unless an entry with the same idempotency key exists (returns None then)."""
    if db.scalar(select(LedgerEntry.id).where(LedgerEntry.idem == kw["idem"])): return None
    e = LedgerEntry(**kw)
    try:
        with db.begin_nested(): db.add(e); db.flush()  # add inside the savepoint: a lost race rolls back only this row
    except IntegrityError:
        return None
    return e

def held(db: Session, creator_id: str) -> bool: return db.get(PayoutHold, creator_id) is not None

def collab_parts(db: Session, o: M.Order, creator_share: int) -> dict[str, int]:
    """PRD-165: {collaborator: paise} for a Store product sale, from the split the creator set (KV creator/split:<creator>:<product>).
    Shares are basis points of the creator's share; rounding stays with the creator."""
    if o.kind != "product" or not o.creator_id: return {}
    r = db.get(M.KV, ("creator", f"split:{o.creator_id}:{o.ref_id}"))
    out: dict[str, int] = {}
    for x in (r.value if r else []) or []:
        if x.get("accepted") and x.get("userId") and x["userId"] != o.creator_id and 0 < int(x.get("bps", 0)) < 10000:
            out[x["userId"]] = out.get(x["userId"], 0) + creator_share * int(x["bps"]) // 10000
    return {k: v for k, v in out.items() if v > 0}

def record_paid_order(db: Session, o: M.Order) -> dict | None:
    """Called when a provider webhook marks an order paid. Idempotent per order. Returns the split (or None for demo/test)."""
    if o.note.startswith("demo"): return None
    product = ORDER_PRODUCT.get(o.kind, o.kind)
    now = o.paid_at or M.now_ms()
    if o.creator_id and product != "subscription":
        sp = split(db, o.amount, product, o.creator_id, at=now)
        status = "held" if held(db, o.creator_id) else "pending"
        collab = collab_parts(db, o, sp["creatorShare"])  # PRD-165: collaborators' agreed shares come out of the creator's share
        main = sp["creatorShare"] - sum(collab.values())
        _add(db, account="creator", creator_id=o.creator_id, kind=product, order_id=o.id, gross=o.amount, commission=sp["commission"],
             net=main, currency=o.currency, status=status, rule_id=sp["ruleId"], available_at=now + hold_days(db) * DAY,
             idem=f"order:{o.id}:creator", note="test mode" if o.test_mode else "")
        for uid, part in collab.items():
            _add(db, account="creator", creator_id=uid, kind=product, order_id=o.id, gross=0, commission=0, net=part, currency=o.currency,
                 status="held" if held(db, uid) else "pending", rule_id=sp["ruleId"], available_at=now + hold_days(db) * DAY,
                 idem=f"order:{o.id}:creator:{uid}", note=f"collaborator share of {o.creator_id}" + (" · test mode" if o.test_mode else ""))
        _add(db, account="platform", creator_id=o.creator_id, kind=product, order_id=o.id, gross=o.amount, commission=sp["commission"],
             net=sp["commission"], currency=o.currency, status="booked", rule_id=sp["ruleId"], idem=f"order:{o.id}:platform", note="test mode" if o.test_mode else "")
        from . import journal; journal.on_creator_sale(db, o, product, sp["creatorShare"], sp["commission"], parts={o.creator_id: main, **collab} if collab else None)
        return sp
    _add(db, account="platform", creator_id=None, kind=product, order_id=o.id, gross=o.amount, commission=o.amount, net=o.amount, currency=o.currency,
         status="booked", idem=f"order:{o.id}:platform", note="test mode" if o.test_mode else "")
    from . import journal; journal.on_platform_sale(db, o, product)
    return {"gross": o.amount, "creatorShare": 0, "commission": o.amount, "creatorShareBps": 0, "ruleId": None, "source": "platform sale"}

def record_refund(db: Session, o: M.Order, refund_id: str, amount: int):
    """Reverse a refunded amount proportionally from the creator and platform entries of the order (idempotent per refund)."""
    entries = db.scalars(select(LedgerEntry).where(LedgerEntry.order_id == o.id, LedgerEntry.kind != "refund")).all()
    parts: dict[str, int] = {}
    for e in entries:
        collab = e.account == "creator" and e.creator_id != o.creator_id  # PRD-165 collaborator row (gross 0): refunded pro rata too
        if not e.gross and not collab: continue
        share = lambda v: -(v * amount // o.amount)  # noqa: E731
        _add(db, account=e.account, creator_id=e.creator_id, kind="refund", order_id=o.id, gross=0 if collab else -amount, commission=share(e.commission),
             net=share(e.net), currency=e.currency, status="available" if e.account == "creator" else "booked", rule_id=e.rule_id,
             idem=f"refund:{refund_id}:{e.account}" + (f":{e.creator_id}" if collab else ""), note=f"refund {refund_id}")
        if e.account == "creator": parts[e.creator_id] = parts.get(e.creator_id, 0) - share(e.net)
    if entries:
        from . import journal
        creator_part = sum(parts.values())
        journal.on_refund(db, o, refund_id, amount, creator_part, amount - creator_part, ORDER_PRODUCT.get(o.kind, o.kind),
                          parts=parts if len(parts) > 1 else None)

def adjust(db: Session, creator_id: str, amount: int, reason: str, key: str, by: str) -> LedgerEntry | None:
    """Manual creator balance correction by finance staff (positive credit or negative debit)."""
    e = _add(db, account="creator", creator_id=creator_id, kind="adjustment", gross=0, commission=0, net=amount, status="available",
             idem=f"adjust:{key}", note=f"{by}: {reason}"[:200])
    if e:
        from . import journal; journal.on_adjustment(db, creator_id, amount, key, by, reason)
    return e

def release_due(db: Session, creator_id: str | None = None) -> int:
    """Move pending creator entries whose hold window passed to available (not while a payout hold is active)."""
    q = db.query(LedgerEntry).filter(LedgerEntry.account == "creator", LedgerEntry.status == "pending", LedgerEntry.available_at <= M.now_ms())
    if creator_id: q = q.filter(LedgerEntry.creator_id == creator_id)
    holds = set(db.scalars(select(PayoutHold.creator_id)))
    n = 0
    for e in q.all():
        if e.creator_id in holds: e.status = "held"
        else: e.status = "available"; n += 1
    db.flush()  # sessions here don't autoflush; balance queries right after must see the new statuses
    return n

def set_hold(db: Session, creator_id: str, on: bool, reason: str, by: str):
    h = db.get(PayoutHold, creator_id)
    if on and not h:
        db.add(PayoutHold(creator_id=creator_id, reason=reason[:200], by=by))
        db.flush()
        db.query(LedgerEntry).filter(LedgerEntry.account == "creator", LedgerEntry.creator_id == creator_id, LedgerEntry.status.in_(("pending", "available"))).update({"status": "held"}, synchronize_session="fetch")
    elif not on and h:
        db.delete(h); db.flush()
        now = M.now_ms()
        for e in db.query(LedgerEntry).filter(LedgerEntry.account == "creator", LedgerEntry.creator_id == creator_id, LedgerEntry.status == "held"):
            e.status = "available" if (e.available_at or 0) <= now else "pending"
    db.flush()


def balances(db: Session, creator_id: str) -> dict:
    """available = cleared earnings (status available) minus payouts requested or paid. Payout rows carry negative net
    with status requested -> paid, or reversed when rejected/failed (then they no longer count)."""
    release_due(db, creator_id)
    mine = (LedgerEntry.account == "creator", LedgerEntry.creator_id == creator_id)
    rows = db.execute(select(LedgerEntry.status, func.coalesce(func.sum(LedgerEntry.net), 0)).where(*mine, LedgerEntry.kind != "payout")
                      .group_by(LedgerEntry.status)).all()
    b = {s: int(v) for s, v in rows}
    po = dict(db.execute(select(LedgerEntry.status, func.coalesce(func.sum(LedgerEntry.net), 0)).where(*mine, LedgerEntry.kind == "payout")
                         .group_by(LedgerEntry.status)).all())
    requested, paid = -int(po.get("requested", 0)), -int(po.get("paid", 0))
    by_kind = dict(db.execute(select(LedgerEntry.kind, func.coalesce(func.sum(LedgerEntry.net), 0)).where(*mine, LedgerEntry.kind != "payout")
                              .group_by(LedgerEntry.kind)).all())
    tot = db.execute(select(func.coalesce(func.sum(LedgerEntry.gross), 0), func.coalesce(func.sum(LedgerEntry.commission), 0))
                     .where(*mine, LedgerEntry.kind.not_in(("payout", "adjustment")))).one()
    return {"currency": "INR", "available": b.get("available", 0) - requested - paid, "pending": b.get("pending", 0), "held": b.get("held", 0),
            "payoutRequested": requested, "paid": paid, "gross": int(tot[0]), "commission": int(tot[1]),
            "byKind": {k: int(v) for k, v in by_kind.items()}, "onHold": held(db, creator_id)}


# ---------------- payouts ----------------
def reserve_payout(db: Session, creator_id: str, payout_id: str, amount: int) -> LedgerEntry | None:
    return _add(db, account="creator", creator_id=creator_id, kind="payout", net=-amount, status="requested", payout_id=payout_id,
                idem=f"payout:{payout_id}", note="payout requested")

def settle_payout(db: Session, payout_id: str, status: str, reference: str | None = None):
    """status: paid (money sent; reference = bank/UTR/provider id) or reversed (rejected/failed: amount returns to available)."""
    e = db.scalar(select(LedgerEntry).where(LedgerEntry.idem == f"payout:{payout_id}"))
    if e:
        was = e.status
        e.status = status
        if reference: e.settlement_id = reference[:80]
        db.flush()
        from . import journal
        if status == "paid" and was != "paid": journal.on_payout(db, payout_id, e.creator_id, -e.net, True, reference)
        elif status == "reversed" and was == "paid": journal.on_payout(db, payout_id, e.creator_id, -e.net, False, reference or e.settlement_id)
    return e
