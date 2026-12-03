"""R136 item 2: "Wallet credits" on screen (credits.py holds "Points": never money, never spent here; nothing converts one into the other). NOT cash: credits can't be withdrawn or sent to anyone, and no endpoint for either exists. features.wallet OFF.

wallet_entries is append-only. Every row carries prev_balance and new_balance, written under the person's row lock, so the balance is the
last row's new_balance (and equals the sum of amounts: a test checks it). It is never negative. Every write has an idem_key (UNIQUE): a
repeat returns the first row and writes nothing. A mistake is fixed with a new 'correction' row, never by editing one.
Expiry: credits may carry expires_at. Bought and promotional credits are kept apart (C/61, pots()): promotional ones are spent first, the oldest first; what expires is the unspent part of a credit (expire_due()).
Spending in a purchase: spend() for categories the admin marks eligible (config wallet.eligible, empty by default). A refund goes back to
the original method unless the person chooses credit (refund_requests decides; this module only books it)."""
import secrets
from collections import deque
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import DDL, BigInteger, Index, event, Integer, String, UniqueConstraint, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["wallet"])
FIN = perm("finance")
MAX_AMOUNT = 1_000_000
NOT_CASH = "Credits can't be withdrawn or sent to anyone."
DEFAULT = {"eligible": []}


class WalletEntry(Base):
    __tablename__ = "wallet_entries"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("we"))
    user_id: Mapped[str] = mapped_column(String(40)); kind: Mapped[str] = mapped_column(String(10))
    amount: Mapped[int] = mapped_column(Integer); reason: Mapped[str] = mapped_column(String(300)); by: Mapped[str] = mapped_column(String(40))
    ref: Mapped[str | None] = mapped_column(String(80), nullable=True); idem_key: Mapped[str] = mapped_column(String(80))
    prev_balance: Mapped[int] = mapped_column(Integer); new_balance: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True); category: Mapped[str | None] = mapped_column(String(40), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("user_id", "idem_key", name="uq_wallet_idem"), Index("ix_wallet_user_at", "user_id", "at"))   # vibeloop5 MED-1: per person


# Postgres itself refuses an edit. Not DELETE: account erasure removes a person's rows. One list for the migration and for create_all (tests).
WALLET_LOCK_SQL = (
    "CREATE OR REPLACE FUNCTION wallet_entries_no_edit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'wallet_entries is append-only'; END $$",
    "DROP TRIGGER IF EXISTS wallet_entries_no_change ON wallet_entries",
    "CREATE TRIGGER wallet_entries_no_change BEFORE UPDATE ON wallet_entries FOR EACH ROW EXECUTE FUNCTION wallet_entries_no_edit()")
for _sql in WALLET_LOCK_SQL: event.listen(WalletEntry.__table__, "after_create", DDL(_sql).execute_if(dialect="postgresql"))


def balance(db: Session, uid: str) -> int:
    last = db.scalar(select(WalletEntry.new_balance).where(WalletEntry.user_id == uid).order_by(WalletEntry.at.desc(), WalletEntry.id.desc()).limit(1))
    return int(last or 0)


def post(db: Session, uid: str, kind: str, amount: int, reason: str, by: str, idem_key: str, ref: str | None = None,
         expires_at: int | None = None, category: str | None = None) -> WalletEntry:
    """amount: positive for credit, negative for debit/expire; correction either sign. Caller commits."""
    if kind not in ("credit", "debit", "expire", "correction"): raise ValueError("kind")
    if not isinstance(amount, int) or isinstance(amount, bool) or amount == 0 or abs(amount) > MAX_AMOUNT: raise HTTPException(400, "Amount must be a whole number of credits")
    if (kind == "credit" and amount < 0) or (kind in ("debit", "expire") and amount > 0): raise HTTPException(400, "Wrong sign for this kind")
    who = db.get(M.User, uid, with_for_update=True, populate_existing=True)                           # one writer per person
    if (ex := db.scalar(select(WalletEntry).where(WalletEntry.user_id == uid, WalletEntry.idem_key == idem_key[:80]))): return ex       # repeated for this person: nothing new (with the lock: a second tap at the same moment too)
    if not who: raise HTTPException(404, "Account not found")
    prev = balance(db, uid)
    if amount > 0:      # the same people who may receive points may receive wallet credits (known adult, active, not restricted): one rule, in credits.py
        from .credits import _may_receive
        from .user_app import setting
        _may_receive(who); cap = int(setting(db, "limits.walletMaxBalance") or 100_000)
        if prev + amount > cap: raise HTTPException(409, f"That would go over the most wallet credits one person can hold ({cap})")
    if prev + amount < 0: raise HTTPException(409, "Not enough credits")
    e = WalletEntry(id=M.nid("we"), user_id=uid, kind=kind, amount=amount, reason=reason[:300], by=by, ref=ref, idem_key=idem_key[:80],
                    prev_balance=prev, new_balance=prev + amount, expires_at=expires_at, category=category, at=max(M.now_ms(), _last_at(db, uid) + 1))
    try:
        with db.begin_nested(): db.add(e); db.flush()
    except IntegrityError:
        return db.scalar(select(WalletEntry).where(WalletEntry.user_id == uid, WalletEntry.idem_key == idem_key[:80]))
    return e


def _last_at(db: Session, uid: str) -> int:
    return int(db.scalar(select(func.max(WalletEntry.at)).where(WalletEntry.user_id == uid)) or 0)


BOUGHT = ("bought", "refund")      # categories of credits that stand for money: paid for, or chosen instead of a refund. Everything else is promotional (given)

class Pot:
    """A piece of credit and what is left of it. key: the row that gave it, with #n when one row gave several pieces; an expiry names it, so each piece expires once."""
    __slots__ = ("key", "left", "bought", "expires")
    def __init__(self, key, left, bought, expires): self.key, self.left, self.bought, self.expires = key, left, bought, expires

def pots(rows) -> list[Pot]:
    """What one person has, from all their rows, oldest first. Spending takes promotional credits first, then bought ones, each oldest first. What expires or is corrected comes off the credit it names.
    A correction gives back what was spent as what it was, with its expiry; only what had expired comes back without one, or it would be gone again at once."""
    line = {False: deque(), True: deque()}; gave: dict[str, list[Pot]] = {}; took: dict[str, list[tuple]] = {}; every: dict[str, Pot] = {}
    def give(r, n, bought, expires):
        mine = gave.setdefault(r.id, []); p = Pot(f"{r.id}#{len(mine)}" if mine else r.id, n, bought, expires); mine.append(p); every[p.key] = p; line[bought].append(p)
    for r in rows:
        left = abs(r.amount)
        if r.amount > 0:
            back = took.get(r.ref) if r.kind == "correction" else None; src = gave.get(r.ref) if r.kind == "correction" else None
            while back and left:      # what was taken last comes back first
                n, bought, expires = back.pop(); m = min(n, left); left -= m; give(r, m, bought, expires)
                if n > m: back.append((n - m, bought, expires))
            if left: give(r, left, *((src[0].bought, src[0].expires) if src else (r.category in BOUGHT, r.expires_at)))
            continue
        log = took[r.id] = []
        def take(p):
            nonlocal left
            d = min(p.left, left); p.left -= d; left -= d
            if d: log.append((d, p.bought, None if r.kind == "expire" else p.expires))      # noqa: B023  used at once
        if r.kind == "expire" and r.ref in every: take(every[r.ref])
        elif r.kind == "correction":
            for p in reversed(gave.get(r.ref) or []): take(p)
        for q in (line[False], line[True]):
            while left and q:
                take(q[0])
                if not q[0].left: q.popleft()
    return [p for q in (line[False], line[True]) for p in q if p.left]

def _pots(db: Session, uid: str) -> list[Pot]:
    W = WalletEntry; return pots(db.execute(select(W.id, W.amount, W.kind, W.category, W.ref, W.expires_at).where(W.user_id == uid).order_by(W.at, W.id)).all())

def settle(db: Session, uid: str) -> tuple[int, list[Pot]]:
    """(how many credits expired now, what is left). Caller commits."""
    due = lambda ps: [p for p in ps if p.expires and p.expires <= M.now_ms()]   # noqa: E731
    ps = _pots(db, uid)
    if not due(ps): return 0, ps
    db.get(M.User, uid, with_for_update=True, populate_existing=True); ps = _pots(db, uid); gone = due(ps)      # with the person's lock: a spend at the same moment is in it or waits
    for p in gone: post(db, uid, "expire", -p.left, f"expired credit {p.key}", "system", f"expire:{p.key}", ref=p.key)
    return sum(p.left for p in gone), [p for p in ps if p not in gone]

def expire_due(db: Session, uid: str) -> int: return settle(db, uid)[0]

def split(ps: list[Pot]) -> dict:
    """Bought and promotional apart. Together they are the balance."""
    return {"bought": sum(p.left for p in ps if p.bought), "promotional": sum(p.left for p in ps if not p.bought)}


def eligible(db: Session, u: M.User) -> list[str]:
    from .config_resolver import resolve
    return list(((resolve(db, u).get("wallet") or {}).get("eligible")) or [])


def spend(db: Session, u: M.User, amount: int, category: str, ref: str, idem_key: str) -> WalletEntry:
    if category not in eligible(db, u): raise HTTPException(403, "Credits can't be used for this")
    expire_due(db, u.id)
    return post(db, u.id, "debit", -abs(amount), f"used for {category}", u.id, idem_key, ref=ref, category=category)


def _on(db: Session, u: M.User | None):
    from .realtime import feature
    if not feature(db, u, "wallet"): raise HTTPException(404, "Not found")


def _ej(e: WalletEntry) -> dict:
    return {"id": e.id, "kind": e.kind, "amount": e.amount, "reason": e.reason, "at": e.at, "expiresAt": e.expires_at, "category": e.category}


@router.get("/me/wallet")
def mine(before: int | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    apart = split(settle(db, u.id)[1]); db.commit()
    q = select(WalletEntry).where(WalletEntry.user_id == u.id).order_by(WalletEntry.at.desc(), WalletEntry.id.desc()).limit(50)
    if before: q = q.where(WalletEntry.at < before)
    bal = sum(apart.values()); exp = -int(db.scalar(select(func.sum(WalletEntry.amount)).where(WalletEntry.user_id == u.id, WalletEntry.kind == "expire")) or 0)
    return {"balance": bal, "available": bal, "split": apart, "expired": exp, "notCash": NOT_CASH, "history": [_ej(e) for e in db.scalars(q)], "eligible": eligible(db, u)}


class AdjustIn(BaseModel):
    kind: str = Field(pattern="^(credit|debit)$"); amount: int = Field(gt=0, le=MAX_AMOUNT); reason: str = Field(min_length=5, max_length=300)
    idemKey: str = Field(min_length=8, max_length=80); expiresAt: int | None = None; category: str | None = Field(default=None, max_length=40)


@router.post("/admin/wallet/{uid}/adjust")
def adjust(uid: str, b: AdjustIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _on(db, a)
    if uid == a.id: raise HTTPException(403, "Somebody else has to change your own credits")
    if not db.get(M.User, uid): raise HTTPException(404, "Account not found")
    if b.kind == "credit" and b.category in BOUGHT: raise HTTPException(400, "Only a payment or a refund makes these credits")
    p = {"uid": uid, "kind": b.kind, "amount": b.amount if b.kind == "credit" else -b.amount, "reason": b.reason, "idem": f"adm:{b.idemKey}",
         "expiresAt": b.expiresAt, "category": b.category, "by": a.id}
    if _over(db, p):      # vibeloop5 MED-2 / R136: above the limit a second finance person approves (makerchecker)
        from . import makerchecker as MC
        if (r := MC.gate(db, a, "adjustment", "wallet.adjust", p, b.amount, f"wallet {b.kind} {b.amount} for {uid}", always=True)): return r
    e = _apply(db, p, a)
    return {**_ej(e), "balance": e.new_balance}


def _single_max(db: Session) -> int:
    from .user_app import setting
    return int(setting(db, "limits.walletAdminSingleMax") or 500)


def _over(db: Session, p: dict) -> bool:
    """Above what one finance person may change alone: in one go, or in small steps for the same person within a day (bigger ones had their second person)."""
    if db.scalar(select(WalletEntry.id).where(WalletEntry.user_id == p["uid"], WalletEntry.idem_key == p["idem"][:80])): return False      # a retry: nothing new happens
    most = _single_max(db)
    if abs(p["amount"]) > most: return True
    db.get(M.User, p["uid"], with_for_update=True, populate_existing=True)      # two steps at once: the second counts the first
    n = func.abs(WalletEntry.amount); same = WalletEntry.amount > 0 if p["amount"] > 0 else WalletEntry.amount < 0
    done = db.scalar(select(func.sum(n)).where(WalletEntry.user_id == p["uid"], WalletEntry.by == p["by"], WalletEntry.at > M.now_ms() - 86_400_000, n <= most, same,
                                              WalletEntry.idem_key.like("adm:%") | WalletEntry.idem_key.like("cor:%"))) or 0
    return int(done) + abs(p["amount"]) > most


def _apply(db: Session, p: dict, approver: M.User) -> WalletEntry:
    if p["uid"] == approver.id: raise HTTPException(403, "Somebody else has to change your own credits")
    e = post(db, p["uid"], p["kind"], int(p["amount"]), p["reason"], p["by"], p["idem"], ref=p.get("ref"), expires_at=p.get("expiresAt"), category=p.get("category"))
    audit(db, approver.handle, f"wallet.{p['kind']}", f"{p['uid']} {p['amount']} {p['reason'][:120]}"); db.commit()
    return e


def _register():
    from . import makerchecker as MC
    MC.register("wallet.adjust")(lambda db, p, ap: _ej(_apply(db, p, ap)))


_register()


class CorrectIn(BaseModel): amount: int = Field(ge=-MAX_AMOUNT, le=MAX_AMOUNT); reason: str = Field(min_length=5, max_length=300); idemKey: str = Field(min_length=8, max_length=80)

@router.post("/admin/wallet/entries/{eid}/correct")
def correct(eid: str, b: CorrectIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """A new row that corrects an old one; the old one is never edited."""
    _on(db, a)
    old = db.get(WalletEntry, eid)
    if not old: raise HTTPException(404, "Entry not found")
    if old.user_id == a.id: raise HTTPException(403, "Somebody else has to correct your own credits")
    p = {"uid": old.user_id, "kind": "correction", "amount": b.amount, "reason": f"correction of {eid}: {b.reason}", "idem": f"cor:{b.idemKey}", "ref": eid, "by": a.id}
    if _over(db, p):
        from . import makerchecker as MC
        if (r := MC.gate(db, a, "adjustment", "wallet.adjust", p, abs(b.amount), f"wallet correction {b.amount} of {eid}", always=True)): return r
    e = _apply(db, p, a)
    return {**_ej(e), "balance": e.new_balance}


@router.get("/admin/wallet/report")
def report(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    _on(db, a)
    by = dict(db.execute(select(WalletEntry.kind, func.sum(WalletEntry.amount)).group_by(WalletEntry.kind)).all())
    people = db.scalar(select(func.count(func.distinct(WalletEntry.user_id)))) or 0
    return {"byKind": {k: int(v or 0) for k, v in by.items()}, "people": people, "notCash": NOT_CASH}
