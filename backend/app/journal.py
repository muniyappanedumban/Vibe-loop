"""Double-entry journal (the ledger spine).

Every money event posts one journal entry whose lines balance per currency (sum of debits == sum of credits).
Entries are immutable: there is no update path; a correction is a reversal entry that mirrors the original lines.
`ledger_entries` (creator/platform rows) and `ad_wallet_entries` stay as sub-ledgers for statuses and per-party views;
the journal is the book of record, and nightly reconciliation checks the two agree.

Chart of accounts (normal balance in brackets):
  gateway_clearing         [asset]     money collected by a payment company, not yet settled to our bank (money paid to our own UPI ID is in `bank` at once: till())
  bank                     [asset]     our bank account (settlements in, creator payouts out)
  creator_payable          [liability] owed to creators (party = creator id)
  advertiser_wallet        [liability] prepaid ad balances (party = advertiser id) — not revenue until spent
  revenue_commission       [revenue]   platform share of creator sales (tips, gifts, memberships, digital)
  revenue_subscription     [revenue]   LoopVib plans
  revenue_ads              [revenue]   recognised ad spend
  deferred_revenue         [liability] subscription revenue paid for but not yet earned (LS-5; released daily)
  tax_payable              [liability] GST collected on platform supplies, owed to the government (LS-3; only when GST is on)
  tds_payable              [liability] income tax held back from creators' payouts, owed to the government (payout_tax.py; only with a rule)
  to_give_back             [liability] money that came for a payment that was already cancelled, until it is given back (routes_money.late)
  gateway_fees             [expense]   payment gateway charges (MDR) deducted from settlements (LS-6)
  gst_input_credit         [asset]     GST charged on gateway fees, claimable as input tax credit (LS-6)
  shop_wallet              [liability] what stores and delivery people keep for LoopVib's plans and fees (party = the person)
  shop_held                [liability] buyers' money for shop orders until the store delivers
  parts_held               [liability] what people paid in parts, until the last part is there (pay_parts.py)
  shop_payable             [liability] what a store is to get for what it delivered (party = the store); below zero: it took our part in cash
  driver_payable           [liability] what a delivery person is to get: jobs from the moment they are delivered, and corrections (party = the person; shop_pay.earned, money_sending.py)
  shop_delivery_cost       [expense]   what delivery people get for shop orders
  offer_funding            [expense]   the part of offers and codes that LoopVib pays itself (shop offers, free ad credit); a store's own offer only lowers its price
  adjustments_expense      [expense]   goodwill credits and corrections paid to creators
Signed amounts below: debit = positive, credit = negative."""
from collections import defaultdict
from sqlalchemy import String, Integer, BigInteger, ForeignKey, Index, and_, or_, select, func
from sqlalchemy.orm import Mapped, aliased, mapped_column, Session
from sqlalchemy.exc import IntegrityError
from .db import Base
from . import models as M

ACCOUNTS = {"gateway_clearing": "asset", "bank": "asset", "creator_payable": "liability", "advertiser_wallet": "liability",
            "revenue_commission": "revenue", "revenue_subscription": "revenue", "revenue_ads": "revenue", "adjustments_expense": "expense", "creator_rewards": "expense",
            "tax_payable": "liability", "tds_payable": "liability", "to_give_back": "liability", "deferred_revenue": "liability",
            "gateway_fees": "expense", "gst_input_credit": "asset", "receivable": "asset", "shop_wallet": "liability", "shop_held": "liability", "parts_held": "liability", "shop_payable": "liability", "driver_payable": "liability", "shop_delivery_cost": "expense", "offer_funding": "expense"}      # receivable: debit notes not paid yet
PARTY_ACCOUNTS = {"creator_payable", "advertiser_wallet", "shop_wallet", "shop_payable", "driver_payable"}      # shop_wallet: the person; shop_payable: the store


class JournalEntry(Base):
    __tablename__ = "journal_entries"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("je"))
    kind: Mapped[str] = mapped_column(String(24), index=True)        # sale|platform_sale|refund|ad_topup|ad_spend|ad_refund|adjustment|payout|payout_return|reversal
    ref: Mapped[str] = mapped_column(String(80), default="")          # order / refund / payout / campaign id
    memo: Mapped[str] = mapped_column(String(200), default="")
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    reverses_id: Mapped[str | None] = mapped_column(String(40), nullable=True, unique=True)  # one reversal per entry at most
    test_mode: Mapped[bool] = mapped_column(default=False)
    idem: Mapped[str] = mapped_column(String(120), unique=True)
    by: Mapped[str] = mapped_column(String(120), default="system")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)


class JournalLine(Base):
    __tablename__ = "journal_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[str] = mapped_column(ForeignKey("journal_entries.id"), index=True)
    account: Mapped[str] = mapped_column(String(24))
    party_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    amount: Mapped[int] = mapped_column(Integer)  # paise; + debit, − credit
    __table_args__ = (Index("ix_journal_lines_account_party", "account", "party_id"),)


class Unbalanced(ValueError): pass


def post(db: Session, kind: str, lines: list[tuple[str, str | None, int]], *, idem: str, ref: str = "", memo: str = "", currency: str = "INR",
         by: str = "system", test_mode: bool = False, reverses_id: str | None = None) -> JournalEntry | None:
    """lines = [(account, party_id, signed_amount)]. Zero lines are dropped. Raises Unbalanced; returns None if idem was already posted."""
    lines = [(a, p, int(v)) for a, p, v in lines if int(v) != 0]
    if not lines: return None
    for a, p, _ in lines:
        if a not in ACCOUNTS: raise ValueError(f"Unknown account {a}")
        if (a in PARTY_ACCOUNTS) != bool(p): raise ValueError(f"{a} {'needs' if a in PARTY_ACCOUNTS else 'takes no'} party id")
    if sum(v for _, _, v in lines) != 0: raise Unbalanced(f"{kind} {idem}: debits and credits differ by {sum(v for _, _, v in lines)}")
    if db.scalar(select(JournalEntry.id).where(JournalEntry.idem == idem)): return None
    e = JournalEntry(kind=kind, ref=ref[:80], memo=memo[:200], currency=currency, idem=idem[:120], by=by[:120], test_mode=test_mode, reverses_id=reverses_id)
    try:
        with db.begin_nested():
            db.add(e); db.flush()
            for a, p, v in lines: db.add(JournalLine(entry_id=e.id, account=a, party_id=p, amount=v))
            db.flush()
    except IntegrityError:
        return None
    return e

def reverse(db: Session, entry_id: str, by: str, memo: str) -> JournalEntry | None:
    """Mirror an entry's lines in a new entry (the only way to correct the book)."""
    orig = db.get(JournalEntry, entry_id)
    if not orig: raise LookupError("Entry not found")
    if orig.reverses_id: raise ValueError("A reversal can't be reversed — post a new entry instead")
    lines = [(l.account, l.party_id, -l.amount) for l in db.scalars(select(JournalLine).where(JournalLine.entry_id == entry_id))]
    return post(db, "reversal", lines, idem=f"rev:{entry_id}", ref=entry_id, memo=memo, currency=orig.currency, by=by, test_mode=orig.test_mode, reverses_id=entry_id)


# ---------------- event postings (called from the sub-ledger writers) ----------------
REVENUE_FOR = {"subscription": "revenue_subscription"}

def till(o: M.Order | None) -> str:
    """Where the money of a payment is: with the payment company until it settles. Paid to our own UPI ID (pay_direct) it is in our bank from the start: finance saw it there."""
    if o is not None and o.provider == "parts": return "parts_held"      # paid in parts: the money came with the parts
    return "bank" if o is not None and o.provider == "upi_direct" else "gateway_clearing"

def _tag(o: M.Order, memo: str) -> str:
    """Sandbox (staging simulator) money is labelled in the memo as well as flagged test_mode."""
    return f"[sandbox] {memo}" if (o.provider_ref or "").startswith("sbx_") else memo

def _gst(db: Session, source: str, ref: str, gross: int, party_id: str | None, test_mode: bool, category: str | None = None) -> int:
    """LS-3: snapshot GST on a platform supply (GST-inclusive gross) and return the tax to move out of revenue. 0 when off."""
    from . import gst
    if not gross or not gst.on(db): return 0
    s = gst.settings(db); u = db.get(M.User, party_id) if party_id else None
    from . import buyer_gst
    if (b := buyer_gst.of(db, party_id)): db.merge(M.KV(ns=buyer_gst.DOC, key=ref[:80], value=b))      # printed on this document for good
    return gst.total_tax(gst.snapshot(db, source, ref, gross, party_id, buyer_gstin=b["gstin"] if b else None, buyer_state=gst.state_of_user(u, s["stateCode"]), test_mode=test_mode, category=category))

def on_creator_sale(db: Session, o: M.Order, product: str, creator_share: int, commission: int, parts: dict[str, int] | None = None):
    tax = _gst(db, "commission", f"sale:{o.id}", commission, o.creator_id, o.test_mode, o.kind)  # our fee is a supply to the creator
    payable = [("creator_payable", p, -v) for p, v in parts.items()] if parts else [("creator_payable", o.creator_id, -creator_share)]  # PRD-165 split
    post(db, "sale", [(till(o), None, o.amount), *payable, ("revenue_commission", None, -(commission - tax)),
                      ("tax_payable", None, -tax)],
         idem=f"sale:{o.id}", ref=o.id, memo=_tag(o, f"{product} by {o.user_id}"), currency=o.currency, test_mode=o.test_mode)

def on_platform_sale(db: Session, o: M.Order, product: str):
    tax = _gst(db, "subscription" if product == "subscription" else "platform", f"sale:{o.id}", o.amount, o.user_id, o.test_mode, o.kind)
    acct = REVENUE_FOR.get(product, "revenue_commission")
    if product == "subscription" and not db.scalar(select(JournalEntry.id).where(JournalEntry.idem == f"sale:{o.id}")):
        from . import deferral
        if deferral.schedule(db, o, o.amount - tax): acct = "deferred_revenue"  # LS-5: earned over the paid period
    post(db, "platform_sale", [(till(o), None, o.amount), (acct, None, -(o.amount - tax)), ("tax_payable", None, -tax)],
         idem=f"sale:{o.id}", ref=o.id, memo=_tag(o, product), currency=o.currency, test_mode=o.test_mode)

def on_refund(db: Session, o: M.Order, refund_id: str, amount: int, creator_part: int, platform_part: int, product: str, parts: dict[str, int] | None = None):
    """creator_part/platform_part are the positive shares taken back; together they equal amount.
    If the sale was taxed, a GST credit note takes back the tax on the platform part at the original rate."""
    from . import gst
    from .models_recon import Refund
    earlier = [f"refund:{i}" for i in db.scalars(select(Refund.id).where(Refund.order_id == o.id, Refund.id != refund_id))]   # this order's other refunds: the tax is reversed to the paisa across them
    tax_back = gst.total_tax(gst.credit_note(db, f"sale:{o.id}", f"refund:{refund_id}", platform_part, earlier)) * -1 if platform_part else 0
    rev_acct = REVENUE_FOR.get(product, "revenue_commission")
    rev_back = platform_part - tax_back; from_def = 0
    if product == "subscription" and not db.scalar(select(JournalEntry.id).where(JournalEntry.idem == f"refund:{refund_id}")):
        from . import deferral
        from_def, rev_back = deferral.on_refund(db, o, rev_back)  # unearned part comes out of deferred revenue first
    lines = [(till(o), None, -amount), (rev_acct, None, rev_back), ("deferred_revenue", None, from_def), ("tax_payable", None, tax_back)]
    if parts: lines += [("creator_payable", p, v) for p, v in parts.items()]  # PRD-165: each collaborator gives back their share
    elif creator_part: lines.append(("creator_payable", o.creator_id, creator_part))
    post(db, "refund", lines, idem=f"refund:{refund_id}", ref=refund_id, memo=_tag(o, f"order {o.id}"), currency=o.currency, test_mode=o.test_mode)

def on_adjustment(db: Session, creator_id: str, amount: int, key: str, by: str, reason: str):
    post(db, "adjustment", [("adjustments_expense", None, amount), ("creator_payable", creator_id, -amount)], idem=f"adjust:{key}", ref=creator_id, memo=reason, by=by)

def on_payout(db: Session, payout_id: str, creator_id: str, amount: int, paid: bool, reference: str | None = None):
    """paid=True: money left our bank. paid=False after a paid payout bounced: it comes back."""
    sbx = (reference or "").startswith("SBX-")  # sandbox payouts never touch the real bank account
    memo = f"[sandbox] {reference}" if sbx else (reference or "")
    from .payout_tax import held
    t = held(db, payout_id); lines = [("creator_payable", creator_id, amount), ("bank", None, t - amount), ("tds_payable", None, -t)]      # t: tax held back, owed to the government and not to them
    if paid: post(db, "payout", lines, idem=f"payout:{payout_id}", ref=payout_id, memo=memo, test_mode=sbx)
    else: post(db, "payout_return", [(a, p, -n) for a, p, n in lines], idem=f"payout_return:{payout_id}", ref=payout_id, memo=memo, test_mode=sbx)

def on_ad_topup(db: Session, o: M.Order):
    post(db, "ad_topup", [(till(o), None, o.amount), ("advertiser_wallet", o.ref_id, -o.amount)], idem=f"adtopup:{o.id}", ref=o.id, memo=_tag(o, "ad wallet top-up"), test_mode=o.test_mode)

def on_ad_spend(db: Session, advertiser_id: str, amount: int, key: str, campaign_id: str):
    post(db, "ad_spend", [("advertiser_wallet", advertiser_id, amount), ("revenue_ads", None, -amount)], idem=f"adspend:{key}", ref=campaign_id)

def on_ad_tax(db: Session, invoice_id: str, tax: int, test_mode: bool = False):
    """Monthly ad tax invoice: ad spend was recognised GST-inclusive as it happened; the invoice moves the GST part out
    of revenue (negative tax = credit note, moves it back)."""
    post(db, "ad_tax", [("revenue_ads", None, tax), ("tax_payable", None, -tax)], idem=f"adtax:{invoice_id}", ref=invoice_id, memo="GST on ad spend", test_mode=test_mode)

def on_settlement(db: Session, provider: str, reference: str, gross: int, fees: int, fee_tax: int, by: str, test_mode: bool = False):
    """Gateway → bank. gross leaves clearing; the bank receives gross − fees − fee GST (LS-6 MDR booking)."""
    return post(db, "settlement", [("bank", None, gross - fees - fee_tax), ("gateway_fees", None, fees), ("gst_input_credit", None, fee_tax),
                                   ("gateway_clearing", None, -gross)], idem=f"settle:{provider}:{reference}", ref=reference,
                memo=f"{provider} settlement" + (f" · fees {fees} + GST {fee_tax}" if fees or fee_tax else ""), by=by, test_mode=test_mode)

def on_ad_refund(db: Session, advertiser_id: str, amount: int, key: str, campaign_id: str, reason: str):
    post(db, "ad_refund", [("revenue_ads", None, amount), ("advertiser_wallet", advertiser_id, -amount)], idem=f"adrefund:{key}", ref=campaign_id, memo=reason)


# ---------------- reports ----------------
def not_handed_over():
    """For sums of the GST a month collected: without tax that was paid to the government (payout_tax.py, kind tax_paid) and without the reversal of such an entry."""
    P = aliased(JournalEntry); return and_(JournalEntry.kind != "tax_paid", or_(JournalEntry.reverses_id.is_(None), JournalEntry.reverses_id.not_in(select(P.id).where(P.kind == "tax_paid"))))

def balances(db: Session, include_test: bool = False, party: bool = False) -> dict:
    q = select(JournalLine.account, *( [JournalLine.party_id] if party else []), func.sum(JournalLine.amount)).join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
    if not include_test: q = q.where(JournalEntry.test_mode == False)  # noqa: E712
    q = q.group_by(JournalLine.account, *( [JournalLine.party_id] if party else []))
    out: dict = defaultdict(int)
    for row in db.execute(q).all():
        key = (row[0], row[1]) if party else row[0]
        out[key] += int(row[-1] or 0)
    return dict(out)

def trial_balance(db: Session, include_test: bool = False) -> dict:
    b = balances(db, include_test)
    rows = [{"account": a, "type": ACCOUNTS[a], "debit": max(v, 0), "credit": max(-v, 0), "balance": v} for a, v in sorted(b.items())]
    return {"rows": rows, "totalDebit": sum(r["debit"] for r in rows), "totalCredit": sum(r["credit"] for r in rows),
            "balanced": sum(b.values()) == 0, "includesTestMode": include_test}

def integrity_issues(db: Session) -> list[dict]:
    """Unbalanced entries (should be impossible) and creator_payable vs the creator sub-ledger, per creator."""
    issues = []
    for eid, s in db.execute(select(JournalLine.entry_id, func.sum(JournalLine.amount)).group_by(JournalLine.entry_id).having(func.sum(JournalLine.amount) != 0)).all():
        issues.append({"kind": "journal_unbalanced", "severity": "error", "orderId": None, "detail": f"entry {eid} off by {s}"})
    from . import ledger as L
    jp = {p: -v for (a, p), v in balances(db, include_test=True, party=True).items() if a == "creator_payable"}
    sub = dict(db.execute(select(L.LedgerEntry.creator_id, func.sum(L.LedgerEntry.net)).where(L.LedgerEntry.account == "creator",
               ~((L.LedgerEntry.kind == "payout") & (L.LedgerEntry.status.in_(("requested", "reversed"))))).group_by(L.LedgerEntry.creator_id)).all())
    for cid in set(jp) | set(sub):
        if cid and jp.get(cid, 0) != int(sub.get(cid) or 0):
            issues.append({"kind": "journal_subledger_mismatch", "severity": "error", "orderId": None, "ref": cid,
                           "detail": f"creator {cid}: journal owes {jp.get(cid, 0)}, sub-ledger {int(sub.get(cid) or 0)}"})
    return issues


# ---------------------------------------------------------------- R67 part 3: money records are never rewritten (vibeloop5)
# A booked amount is history: a correction is a NEW row (ledger.adjust, a reversal entry), never an edit or a delete. The ORM refuses
# both for the journal, and for the ledger's money columns (its status, availability and payout/settlement links still move forward:
# pending → available → paid). Bulk UPDATE/DELETE statements on these tables are kept out of app code by test_r67_money_immutable.
from sqlalchemy import event, inspect as _inspect

class Immutable(RuntimeError): pass

LEDGER_FIXED = ("account", "creator_id", "kind", "order_id", "gross", "commission", "tax", "net", "currency", "idem", "at")

def _changed(obj, cols) -> list[str]:
    st = _inspect(obj); return [c for c in cols if st.attrs[c].history.has_changes()]

@event.listens_for(JournalEntry, "before_update")
@event.listens_for(JournalLine, "before_update")
def _no_journal_edit(mapper, conn, obj): raise Immutable(f"{type(obj).__name__} is a booked record: correct it with a new entry")

@event.listens_for(JournalEntry, "before_delete")
@event.listens_for(JournalLine, "before_delete")
def _no_journal_delete(mapper, conn, obj): raise Immutable(f"{type(obj).__name__} is a booked record and is never deleted")

def _ledger_guard():
    from .ledger import LedgerEntry
    @event.listens_for(LedgerEntry, "before_update")
    def _no_ledger_money_edit(mapper, conn, obj):
        if (bad := _changed(obj, LEDGER_FIXED)): raise Immutable(f"ledger amounts never change ({', '.join(bad)}): add an adjustment instead")
    @event.listens_for(LedgerEntry, "before_delete")
    def _no_ledger_delete(mapper, conn, obj): raise Immutable("a ledger entry is never deleted: add a reversal instead")
