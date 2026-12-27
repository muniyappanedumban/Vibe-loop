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
from fastapi import HTTPException
from sqlalchemy import String, Integer, BigInteger, Boolean, select, func, or_, and_, Index
from sqlalchemy.orm import Mapped, mapped_column, Session
from sqlalchemy.exc import IntegrityError
from .db import Base
from . import models as M

PRODUCTS = ("tip", "membership", "gift", "digital", "subscription", "campaign", "views", "ads", "level", "milestone", "referral", "any")
SCOPES = ("global", "product", "creator", "campaign")
NOT_OURS = ("ad_topup", "shop_wallet", "shop_order", "part")      # no creator stands on these orders either, and they are still not our income: paid ahead for ads, or held for a person or a store
ORDER_PRODUCT = {"tip": "tip", "product": "digital", "coaching": "digital", "booking": "digital", "subscription": "subscription", "membership": "membership", "gift": "gift", "brief": "partnership", "shop": "digital", "ticket": "digital"}      # shop: a business's chat order paid through the gateway (R163)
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
    if r is None or r.scope in ("product", "global"):      # owner #35: the creator's state has its own share (features.placePayouts, OFF); a creator's or campaign's own rule still wins
        from . import place_rules
        if (ps := place_rules.share_for(db, creator_id)):
            creator = amount * ps[0] // 10000
            return {"gross": amount, "creatorShare": creator, "commission": amount - creator, "creatorShareBps": ps[0], "ruleId": None, "source": f"place:{ps[1]}"}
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

def held(db: Session, creator_id: str) -> bool: return db.scalar(select(PayoutHold.creator_id).where(PayoutHold.creator_id == creator_id)) is not None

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
    """Reverse a refunded amount proportionally from the creator and platform entries of the order (idempotent per refund). Owner decision 53: refunds
    and lost disputes together never take back more than the sale. What went back beyond it is booked nowhere (how: not decided) and the owners are told. The caller holds the order's lock."""
    sent = amount
    if o.kind in ("shop_wallet", "shop_order"):      # not our sale: held for a person or a store
        from .shop_pay import returned; return returned(db, o, refund_id, amount)
    if o.kind == "upi_test":      # not a sale
        from .pay_own_test import returned as _test_back; return _test_back(db, o, refund_id, amount)
    if o.kind == "part":      # held (pay_parts.py), not a sale
        from .pay_parts import returned as _part_back; return _part_back(db, o, refund_id, amount)
    if o.kind == "ad_topup":   # no sale in this ledger: the money is in the business's ad wallet
        from .routes_advertisers import topup_returned; return topup_returned(db, o, refund_id, amount)
    gone = -int(db.scalar(select(func.coalesce(func.sum(LedgerEntry.gross), 0)).where(LedgerEntry.order_id == o.id, LedgerEntry.account == "platform", LedgerEntry.kind == "refund",
                                                                                     LedgerEntry.idem != f"refund:{refund_id}:platform")) or 0)
    amount = max(0, min(amount, o.amount - gone))
    entries = db.scalars(select(LedgerEntry).where(LedgerEntry.order_id == o.id, LedgerEntry.kind != "refund")).all()
    if entries and sent > amount:
        from .pay_orders import alert
        alert(db, o, f"{sent - amount} paise of {refund_id} went back beyond the sale ({o.amount}); they are not in the books. Decide with the accountant")
    if not amount: return
    parts: dict[str, int] = {}
    # The refund that completes the sale takes what is left of each share: parts are rounded down, and the paise they leave would stay with somebody.
    back = {(a, c): (int(m), int(n)) for a, c, m, n in db.execute(select(LedgerEntry.account, LedgerEntry.creator_id, func.sum(LedgerEntry.commission), func.sum(LedgerEntry.net)).where(
        LedgerEntry.order_id == o.id, LedgerEntry.kind == "refund", LedgerEntry.idem.not_like(f"refund:{refund_id}:%")).group_by(LedgerEntry.account, LedgerEntry.creator_id))} if gone and gone + amount == o.amount else None
    for e in entries:
        collab = e.account == "creator" and e.creator_id != o.creator_id  # PRD-165 collaborator row (gross 0): refunded pro rata too
        if not e.gross and not collab: continue
        was = back.get((e.account, e.creator_id), (0, 0)) if back is not None else None
        commission, net = (-e.commission - was[0], -e.net - was[1]) if was else (-(e.commission * amount // o.amount), -(e.net * amount // o.amount))
        _add(db, account=e.account, creator_id=e.creator_id, kind="refund", order_id=o.id, gross=0 if collab else -amount, commission=commission,
             net=net, currency=e.currency, status="available" if e.account == "creator" else "booked", rule_id=e.rule_id,
             idem=f"refund:{refund_id}:{e.account}" + (f":{e.creator_id}" if collab else ""), note=f"refund {refund_id}")
        if e.account == "creator": parts[e.creator_id] = parts.get(e.creator_id, 0) - net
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

def creator_lock(db: Session, creator_id: str, wait: bool = True) -> bool:
    """One at a time per creator until this transaction ends: a payout request, a hold put on or taken off, rows coming due. The order of
    locks is in locks.py. release_due for everybody never waits."""
    from sqlalchemy import text
    from .locks import took
    db.flush()
    if wait: took(db, "creator", creator_id)   # a try never waits, so it can't be part of a circle
    return bool(db.scalar(text(f"SELECT {'pg_advisory_xact_lock' if wait else 'pg_try_advisory_xact_lock'}(hashtextextended(:k, 0))" + (" IS NOT NULL" if wait else "")), {"k": f"creatormoney:{creator_id}"}))

def release_due(db: Session, creator_id: str | None = None) -> int:
    """Pending creator rows whose hold window passed become available, or held while a hold is on. Held rows without a hold become what they
    would be (a sale booked just as the hold ended; disputes used to leave them behind). Each is one UPDATE that decides on what is stored
    then, under the creator's lock; for everybody at once (staff pages) a creator who is busy is left for the next time."""
    from sqlalchemy import update
    E, now = LedgerEntry, M.now_ms(); due = and_(E.status == "pending", E.available_at <= now)
    on = select(PayoutHold.creator_id).where(PayoutHold.creator_id == E.creator_id).exists()
    work = and_(E.account == "creator", E.creator_id.is_not(None), or_(due, and_(E.status == "held", ~on)))
    db.flush(); q = select(E.creator_id).where(work).distinct().order_by(E.creator_id)
    n = 0
    for cid in db.scalars(q.where(E.creator_id == creator_id) if creator_id else q).all():   # usually nobody: then nothing is locked or written
        if not creator_lock(db, cid, wait=bool(creator_id)): continue
        free = db.scalar(select(PayoutHold.creator_id).where(PayoutHold.creator_id == cid)) is None
        n += db.execute(update(E).where(E.account == "creator", E.creator_id == cid, due).values(status="available" if free else "held").execution_options(synchronize_session=False)).rowcount * free
        if free: n += _unheld(db, cid, now)
    db.flush(); _forget_status(db); return n

def _unheld(db: Session, creator_id: str, now: int) -> int:
    from sqlalchemy import case, update
    E = LedgerEntry
    return db.execute(update(E).where(E.account == "creator", E.creator_id == creator_id, E.status == "held")
                      .values(status=case((func.coalesce(E.available_at, 0) <= now, "available"), else_="pending")).execution_options(synchronize_session=False)).rowcount

def _forget_status(db: Session):
    """The UPDATEs above go past the objects this session may hold: they are read again when next used, never written back."""
    for e in list(db.identity_map.values()):
        if isinstance(e, LedgerEntry) and e not in db.dirty: db.expire(e, ["status"])

def set_hold(db: Session, creator_id: str, on: bool, reason: str, by: str):
    from sqlalchemy import update
    creator_lock(db, creator_id); E = LedgerEntry
    h = db.get(PayoutHold, creator_id, populate_existing=True)
    if on:
        if not h: db.add(PayoutHold(creator_id=creator_id, reason=reason[:200], by=by))
        elif h.reason.startswith("chargeback ") and not reason.startswith("chargeback "): h.reason, h.by = reason[:200], by   # a person's or the risk engine's hold outlives the dispute
        db.flush()
        db.execute(update(E).where(E.account == "creator", E.creator_id == creator_id, E.status.in_(("pending", "available"))).values(status="held").execution_options(synchronize_session=False))
    elif h:
        db.delete(h); db.flush(); _unheld(db, creator_id, M.now_ms())
    db.flush(); _forget_status(db)


def payable(db: Session, creator_id: str):
    """Owner decision 42: while a hold or an open dispute is on, a payout is neither approved nor sent; it waits. Under the creator's lock until the
    commit, so a hold that comes at the same time is either seen here or comes after the payout was claimed. A dispute whose hold two people ended doesn't count."""
    from . import disputes as D
    creator_lock(db, creator_id)
    why = "payouts are on hold for this creator" if db.get(PayoutHold, creator_id, populate_existing=True) else f"payment dispute {d[0]['id']} is open" if (d := D.holding(db, creator_id)) else None
    if why: raise HTTPException(409, f"It waits: {why}. Nothing was approved or sent")

def end_hold(db: Session, creator_id: str, by: str):
    """A person's or the risk engine's hold ends; a payment dispute that still holds goes on under its own name."""
    from . import disputes as D
    creator_lock(db, creator_id); set_hold(db, creator_id, False, "", by)
    if (d := D.holding(db, creator_id)): set_hold(db, creator_id, True, D._reason(d[0]), by)


def balances(db: Session, creator_id: str, release: bool = True) -> dict:
    """available = cleared earnings (status available) minus payouts requested or paid. Payout rows carry negative net
    with status requested -> paid, or reversed when rejected/failed (then they no longer count)."""
    if release: release_due(db, creator_id)   # False: the caller goes through many creators and has released before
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

from .journal import _ledger_guard as _lg; _lg()   # R67: ledger money columns never change; corrections are new rows
