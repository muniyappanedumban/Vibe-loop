"""Money books (owner 17 Dec, module 47): one private book for a person, and one book shared by a family or a business. All switches OFF, no amount is filled in, no money moves.
  moneyBook      a person's own book: what came in, what went out, bills to pay, limits, reports as files
  moneyTogether  a book for a family or a business with members: everybody invited says yes first
  bizBills       bills of a business (money_bills.py) · brandBooks  the books of our own brands, staff only (brand_books.py)
Who sees a book: its owner and its members, nobody else, staff neither (the desk shows counts only). In a shared book a member with "adds" sees only what they added; "sees" and "manager" see all.
A row never disappears: it is taken back with a reason (state void). Only rows in the state ok count; a bill to pay (due) counts when it is paid, a row that waits counts after a manager's yes."""
import csv, datetime as dt, io, logging
from collections import defaultdict
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import JSON, BigInteger, Index, Integer, String, case, delete, func, or_, select, update
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M, shop_papers as PA
from .activity import today
from .config_resolver import BASE
from .db import Base, get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

log = logging.getLogger("vibeloop.money_book"); router = APIRouter(tags=["money"]); MAXP = 10**12; DATE = r"^20\d\d-(0[1-9]|1[0-2])-\d\d$"; SPANS = Literal["day", "week", "month", "year", "gstyear", "dates"]
for _k, _n in (("moneyBook", []), ("moneyTogether", ["moneyBook"])): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("money", "vibeloop5", "money", _n))
KINDS = ("person", "family", "business"); ROLES = ("owner", "manager", "adds", "sees"); WAYS = ("cash", "upi", "card", "bank", "cheque", "wallet", "other")
OUT = {"person": ("Food", "Home", "Rent", "Travel", "Health", "School", "Shopping", "Bills and recharges", "Subscriptions", "Loan", "Gifts", "Fun", "Tax", "Other"),
       "business": ("Stock", "Salaries", "Rent", "Marketing", "Suppliers", "Travel", "Delivery", "Tools and software", "Power and internet", "Commission", "Tax", "Money back", "Other")}
IN = {"person": ("Salary", "Business", "Creator income", "Rent received", "Interest", "Gift", "Money back", "Other"), "business": ("Sales", "Services", "Advance", "Commission", "Interest", "Money back", "Other")}
# numbers of the admin: key -> (at the start, smallest, biggest, what it is). None of them is an amount of money
RULES = {"books": (5, 1, 50, "Shared books one person may open"), "members": (20, 2, 500, "People in one shared book"), "rowsMonth": (2000, 50, 100_000, "Rows in one book in a month"), "nearPct": (80, 50, 99, "Tell when this part of a limit is used, in percent"),
         "soonDays": (3, 1, 30, "Days before a bill is due to remind"), "photos": (3, 0, 10, "Pictures of receipts on one row")}


class MoneyBook(Base):
    __tablename__ = "money_books"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("mbk")); kind: Mapped[str] = mapped_column(String(10)); name: Mapped[str] = mapped_column(String(80))
    owner_id: Mapped[str] = mapped_column(String(40), index=True)      # the person; for kind brand: the id of the brand
    look: Mapped[dict] = mapped_column(JSON, default=dict)             # own categories, departments, storeId; for bills: name, address, gstin, state, logo, terms, words, style, prefix
    limits: Mapped[list] = mapped_column(JSON, default=list)           # [{id, span, by, of, amount}]
    count: Mapped[int] = mapped_column(Integer, default=0); series: Mapped[dict] = mapped_column(JSON, default=dict)      # the last number of a row, and of each kind of bill in a year
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); closed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

class MoneyMember(Base):
    __tablename__ = "money_members"
    book_id: Mapped[str] = mapped_column(String(40), primary_key=True); user_id: Mapped[str] = mapped_column(String(40), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(10)); state: Mapped[str] = mapped_column(String(6), default="asked"); department: Mapped[str] = mapped_column(String(40), default="")
    ask_over: Mapped[int | None] = mapped_column(BigInteger, nullable=True)      # what they add above this waits for a manager; 0: everything; empty: nothing waits
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class MoneyEntry(Base):
    __tablename__ = "money_entries"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("mey")); book_id: Mapped[str] = mapped_column(String(40)); number: Mapped[int] = mapped_column(Integer)
    way: Mapped[str] = mapped_column(String(3)); amount: Mapped[int] = mapped_column(BigInteger); category: Mapped[str] = mapped_column(String(40)); day: Mapped[str] = mapped_column(String(10))
    paid_by: Mapped[str] = mapped_column(String(10), default=""); note: Mapped[str] = mapped_column(String(300), default=""); party: Mapped[str] = mapped_column(String(120), default=""); contact: Mapped[str] = mapped_column(String(120), default="")
    photos: Mapped[list] = mapped_column(JSON, default=list); person: Mapped[str] = mapped_column(String(40), default=""); department: Mapped[str] = mapped_column(String(40), default=""); module: Mapped[str] = mapped_column(String(40), default="")
    state: Mapped[str] = mapped_column(String(6), default="ok")        # ok | waits | due | no | void
    due_day: Mapped[str] = mapped_column(String(10), default=""); repeat: Mapped[str] = mapped_column(String(6), default=""); told: Mapped[int] = mapped_column(Integer, default=0)
    between: Mapped[str] = mapped_column(String(40), default=""); key: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)      # between: the other brand of ours · key: a row made by itself, once
    by: Mapped[str] = mapped_column(String(120), default=""); why: Mapped[str] = mapped_column(String(300), default=""); decided: Mapped[str] = mapped_column(String(120), default=""); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_money_entries_book_day", "book_id", "day"), Index("ix_money_entries_due", "state", "due_day"), Index("ux_money_entries_number", "book_id", "number", unique=True))
E, B, P = MoneyEntry, MoneyBook, MoneyMember


# ---------------------------------------------------------------- who may what
def _on(db: Session, u: M.User, name: str = "moneyBook") -> bool:
    from .realtime import feature
    return feature(db, u, name) is True

def rules(db: Session) -> dict:
    r = db.get(M.KV, ("moneybook", "rules")); v = r.value if r and isinstance(r.value, dict) else {}; return {k: v.get(k, d[0]) for k, d in RULES.items()}

def own(db: Session, u: M.User) -> B:
    """The person's private book, made when it is opened for the first time."""
    b = db.scalar(select(B).where(B.owner_id == u.id, B.kind == "person"))
    if b: return b
    kv_lock(db, "moneybook_first", u.id, {}); b = db.scalar(select(B).where(B.owner_id == u.id, B.kind == "person"))
    if not b: b = B(kind="person", name="My money", owner_id=u.id, look={}, limits=[], series={}); db.add(b); db.flush()
    db.execute(delete(M.KV).where(M.KV.ns == "moneybook_first", M.KV.key == u.id)); return b

def role(db: Session, b: B, uid: str) -> str | None:
    if b.kind == "brand": return None
    if b.owner_id == uid: return "owner"
    m = db.get(P, (b.id, uid)); return m.role if m and m.state == "yes" else None

def get(db: Session, u: M.User, bid: str, *roles: str, lock: bool = False) -> tuple[B, str]:
    """The book and what this person may do in it. Somebody who isn't in it hears the same as for a book that isn't there."""
    if not _on(db, u): raise HTTPException(404, "Not available")
    q = select(B).where(B.id == bid, B.closed_at.is_(None), B.kind != "brand"); b = own(db, u) if bid == "me" else db.scalar(q)
    if b and lock: b = db.scalar(select(B).where(B.id == b.id).with_for_update().execution_options(populate_existing=True))
    r = role(db, b, u.id) if b else None
    if not r or b.kind != "person" and not _on(db, u, "moneyTogether"): raise HTTPException(404, "This book isn't there")
    if roles and r not in roles: raise HTTPException(403, "The owner or a manager of this book does that")
    return b, r
BOSS = ("owner", "manager"); ADDS = (*BOSS, "adds")

def bosses(db: Session, b: B) -> list[str]: return [b.owner_id, *db.scalars(select(P.user_id).where(P.book_id == b.id, P.role == "manager", P.state == "yes"))]
def _side(b: B) -> str: return "business" if b.kind in ("business", "brand") else "person"
def kinds_of(b: B, way: str) -> list[str]: return list(dict.fromkeys([*(IN if way == "in" else OUT)[_side(b)], *((b.look or {}).get("categories") or {}).get(way, [])]))
def tell(uids, b: B, title: str, body: str, but: str = "") -> None:
    from .routes_addons import push
    for x in dict.fromkeys(uids):
        if x and x != but: push(x, title, body, "MoneyBook", {"id": b.id})
GONE = ("", "Someone who left")
def _handles(db: Session, ids, me: M.User | None = None) -> dict[str, tuple[str, str]]:
    """@ID and name by id. Somebody who is leaving, erased or stopped isn't named any more: their rows stay, and they can be taken out by id."""
    from .leaving import gone_for
    ids = {x for x in ids if x}; return {t.id: GONE if gone_for(me, t) else (t.handle, t.name) for t in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}


# ---------------------------------------------------------------- limits and warnings
def span_of(kind: str, day: str) -> tuple[str, str]:
    """First and last day, both inside, of the day, week (from Monday), month or year around this day."""
    a, z = PA.period(kind, day); return today(a), today(z - 1)

def used(db: Session, b: B, l: dict, day: str) -> int:
    a, z = span_of(l["span"], day); col = {"category": E.category, "person": E.person, "department": E.department}.get(l["by"])
    return int(db.scalar(select(func.coalesce(func.sum(E.amount), 0)).where(E.book_id == b.id, E.way == "out", E.state == "ok", E.day >= a, E.day <= z, *([col == l["of"]] if col is not None else []))) or 0)

def _hits(l: dict, e: E) -> bool: return l["by"] == "all" or getattr(e, l["by"]) == l["of"]
def limit_name(l: dict, names: dict) -> str: return {"day": "Daily", "week": "Weekly", "month": "Monthly"}[l["span"]] + " limit" + ("" if l["by"] == "all" else f" for {(names.get(l['of']) or ('', l['of']))[1]}")

def warn(db: Session, b: B, e: E) -> list[dict]:
    """What a new row that counts sets off. Said when a line is crossed, so once, not at every row after it."""
    out = []; near = rules(db)["nearPct"]; names = _handles(db, [l["of"] for l in b.limits or [] if l["by"] == "person"])
    if e.way != "out" or e.state != "ok": return out
    for l in b.limits or []:
        if not _hits(l, e): continue
        now = used(db, b, l, e.day); was = now - e.amount; line = None
        if was <= l["amount"] < now: line = "over"
        elif was < l["amount"] == now: line = "reached"
        elif was * 100 < l["amount"] * near <= now * 100: line = "near"
        if line: out.append({"kind": line, "limit": l["id"], "words": f"{limit_name(l, names)}: " + {"over": f"over by {PA.rupees(now - l['amount'])} rupees", "reached": "reached", "near": f"{now * 100 // l['amount']}% is used"}[line]})
    since = (dt.date.fromisoformat(e.day) - dt.timedelta(days=90)).isoformat()
    n, avg = db.execute(select(func.count(), func.avg(E.amount)).where(E.book_id == b.id, E.way == "out", E.state == "ok", E.category == e.category, E.day >= since, E.day <= e.day, E.id != e.id)).one()
    if n >= 5 and avg and e.amount > 3 * float(avg): out.append({"kind": "unusual", "words": f"Much more than usual for {e.category}"})
    return out

def twin(db: Session, b: B, way: str, amount: int, category: str, day: str, but: str = "") -> int | None:
    return db.scalar(select(E.number).where(E.book_id == b.id, E.way == way, E.amount == amount, E.category == category, E.day == day, E.state.not_in(("void", "no")), E.id != but).order_by(E.number).limit(1))


# ---------------------------------------------------------------- rows
def add_row(db: Session, b: B, **v) -> E:
    """Under the lock of the book (get(lock=True)): gives the row its number."""
    b.count = (b.count or 0) + 1; e = E(book_id=b.id, number=b.count, **v); db.add(e); db.flush(); return e

def next_day(day: str, repeat: str, first: int | None = None) -> str:
    d = dt.date.fromisoformat(day)
    if repeat == "week": return (d + dt.timedelta(days=7)).isoformat()
    y, m = (d.year + 1, d.month) if repeat == "year" else (d.year + d.month // 12, d.month % 12 + 1)
    last = (dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(days=1)).day; return dt.date(y, m, min(first or d.day, last)).isoformat()

def shown(db: Session, me: M.User | None, rows: list[E], prefix: str = "M") -> list[dict]:
    from .media_scope import viewer_links
    h = _handles(db, [x for e in rows for x in (e.by, e.person)], me); now = today()
    return [{"id": e.id, "number": f"{prefix}{e.number:06d}", "way": e.way, "amount": e.amount, "category": e.category, "day": e.day, "paidBy": e.paid_by, "note": e.note, "party": e.party, "contact": e.contact,
             "photos": [viewer_links(db, p, me.id) for p in e.photos or []] if me else [], "person": {"id": e.person, "name": h[e.person][1], "handle": h[e.person][0]} if e.person in h else None, "department": e.department, "module": e.module, "state": e.state, "dueDay": e.due_day,
             "late": e.state == "due" and bool(e.due_day) and e.due_day < now, "repeat": e.repeat, "between": e.between, "by": h[e.by][1] if e.by in h else "", "mine": bool(me and e.by == me.id), "auto": bool(e.key), "why": e.why, "at": e.at} for e in rows]

def may_see(db: Session, me: M.User, ref: str) -> bool:
    """The picture of a receipt (media_scope): whoever sees the row. Staff don't."""
    e = db.get(E, ref); b = db.get(B, e.book_id) if e else None; r = role(db, b, me.id) if b else None
    return r in ("owner", "manager", "sees") or r == "adds" and me.id in (e.by, e.person)

def _photos(db: Session, u: M.User, urls: list[str], eid: str) -> list[str]:
    from . import media_scope as MS, shop_base as SB
    if not urls: return []
    SB.files(db, u, urls, rules(db)["photos"]); db.flush()
    for x in urls: db.merge(M.MediaUse(media_id=MS._mid(x), place="money_receipt", ref_id=eid, audience=MS.AUDIENCE, owner_id=u.id))
    db.flush(); MS.recompute(db, [MS._mid(x) for x in urls]); return list(urls)

class In(BaseModel): model_config = {"extra": "forbid"}
class RowIn(In):
    way: Literal["in", "out"]; amount: int = Field(ge=1, le=MAXP); category: str = Field(min_length=1, max_length=40); day: str = Field(pattern=DATE)
    paidBy: Literal["cash", "upi", "card", "bank", "cheque", "wallet", "other", ""] = ""; note: str = Field("", max_length=300); party: str = Field("", max_length=120); contact: str = Field("", max_length=120)
    photos: list[str] = Field(default_factory=list, max_length=10); person: str = Field("", max_length=40); department: str = Field("", max_length=40); due: bool = False; repeat: Literal["", "week", "month", "year"] = ""; same: bool = False

def _day(d: str) -> str:
    try: return dt.date.fromisoformat(d).isoformat()
    except ValueError: raise HTTPException(422, "Use a real day")

def _check(db: Session, b: B, x: RowIn) -> None:
    _day(x.day)
    if x.category not in kinds_of(b, x.way): raise HTTPException(400, "Choose a category of this book")
    if x.person and role(db, b, x.person) is None: raise HTTPException(400, "This person isn't in the book")
    if x.department and x.department not in ((b.look or {}).get("departments") or []): raise HTTPException(400, "Choose a department of this book")
    if x.repeat and not x.due: raise HTTPException(400, "Only a bill with a due day can repeat")
    if not x.due and x.day > today(): raise HTTPException(400, "A day in the future is for a bill that is still due")

def _full(db: Session, b: B) -> None:
    a = M.now_ms() - 30 * 86_400_000
    if int(db.scalar(select(func.count()).where(E.book_id == b.id, E.at >= a)) or 0) >= rules(db)["rowsMonth"]: raise HTTPException(429, "This book has had too many new rows this month")

@router.post("/me/money/{bid}/rows")
def add(bid: str, x: RowIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """same: the person saw that one like it is there and adds it all the same."""
    b, r = get(db, u, bid, *ADDS, lock=True); _check(db, b, x); _full(db, b)
    if not x.same and (n := twin(db, b, x.way, x.amount, x.category, x.day)): raise HTTPException(409, {"code": "same_row", "message": f"The same amount is there on this day already (M{n:06d}). Add it all the same?"})
    m = db.get(P, (b.id, u.id)) if r == "adds" else None; waits = bool(m and m.ask_over is not None and x.amount > m.ask_over); who = x.person if r in BOSS else u.id
    if b.kind == "person": who = ""
    e = add_row(db, b, way=x.way, amount=x.amount, category=x.category, day=_day(x.day), paid_by=x.paidBy, note=x.note.strip(), party=x.party.strip(), contact=x.contact.strip(), person=who or (u.id if b.kind != "person" else ""), department=x.department or (m.department if m else ""),
                state="waits" if waits else "due" if x.due else "ok", due_day=x.day if x.due else "", repeat=x.repeat, by=u.id)
    e.photos = _photos(db, u, x.photos, e.id); db.flush(); said = warn(db, b, e); db.commit()
    if waits: tell(bosses(db, b), b, b.name, f"{u.name} added a cost that waits for your yes", u.id)
    elif said: tell(bosses(db, b), b, b.name, said[0]["words"], u.id)
    return {"row": shown(db, u, [e])[0], "warnings": said}

def _row(db: Session, b: B, r: str, u: M.User, eid: str) -> E:
    e = db.scalar(select(E).where(E.id == eid, E.book_id == b.id).with_for_update())
    if not e or r == "adds" and u.id not in (e.by, e.person): raise HTTPException(404, "This row isn't there")
    return e

class DoIn(In): why: str = Field("", max_length=300); day: str = Field("", max_length=10); paidBy: Literal["cash", "upi", "card", "bank", "cheque", "wallet", "other", ""] = ""

@router.post("/me/money/{bid}/rows/{eid}/{what}")
def act(bid: str, eid: str, what: Literal["yes", "no", "paid", "void"], x: DoIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """yes, no: a manager about a row that waits (never about their own) · paid: a bill that was due; the next one is made when it repeats · void: taken back, with a reason."""
    b, r = get(db, u, bid, *ADDS, lock=True); e = _row(db, b, r, u, eid)
    if what in ("yes", "no"):
        if r not in BOSS or e.by == u.id and r != "owner": raise HTTPException(403, "Another manager decides about this")
        if e.state != "waits": raise HTTPException(409, "This was decided already")
        if what == "no" and len(x.why.strip()) < 3: raise HTTPException(400, "Say why")
        e.state = "no" if what == "no" else "due" if e.due_day else "ok"; e.why = x.why.strip(); e.decided = u.id
    elif what == "paid":
        if e.state != "due": raise HTTPException(409, "This bill is not open")
        d = _day(x.day) if x.day else today()
        if d > today(): raise HTTPException(400, "Choose the day it was paid, not a later one")
        e.state = "ok"; e.day = d; e.paid_by = x.paidBy or e.paid_by; e.decided = u.id; _again(db, b, e)
    else:
        if e.key: raise HTTPException(409, "This row comes from a bill or the shop. Change it there")
        if e.state == "void": raise HTTPException(409, "This was taken back already")
        if r == "adds" and (e.by != u.id or e.state not in ("waits", "due", "ok") or e.decided): raise HTTPException(403, "A manager does that now")
        if len(x.why.strip()) < 3: raise HTTPException(400, "Say why")
        e.state = "void"; e.why = x.why.strip(); e.decided = u.id
    db.flush(); said = warn(db, b, e) if what in ("yes", "paid") else []; db.commit()
    if what in ("yes", "no"): tell([e.by], b, b.name, f"Your cost {'is accepted' if what == 'yes' else 'is not accepted: ' + e.why}", u.id)
    if said: tell(bosses(db, b), b, b.name, said[0]["words"], u.id)
    return {"row": shown(db, u, [e])[0], "warnings": said}

def _again(db: Session, b: B, e: E) -> None:
    """The next bill of one that repeats, once. The wish stands on the newest one only."""
    if not e.repeat: return
    key = f"rep:{e.id}"
    if db.scalar(select(E.id).where(E.key == key)): return
    root = int(e.module[4:]) if e.module.startswith("day:") else int(e.due_day[8:]); d = next_day(e.due_day, e.repeat, root)
    add_row(db, b, way=e.way, amount=e.amount, category=e.category, day=d, due_day=d, repeat=e.repeat, paid_by=e.paid_by, note=e.note, party=e.party, contact=e.contact, person=e.person, department=e.department, module=f"day:{root}", state="due", by=e.by, key=key); e.repeat = ""


# ---------------------------------------------------------------- looking
def _like(s: str) -> str: return "%" + s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"

def find(db: Session, b: B, r: str, u: M.User | None, a: str | None = None, z: str | None = None, q: str = "", way: str = "", category: str = "", person: str = "", department: str = "", state: str = "", low: int | None = None, high: int | None = None):
    """The rows this person may see, as a question. q: the number of a row, a name, a mobile number or e-mail written on it, a person of the book, or words of the note."""
    c = [E.book_id == b.id]
    if r == "adds": c.append(or_(E.by == u.id, E.person == u.id))
    if a: c += [E.day >= a, E.day <= z]
    for col, v in ((E.way, way), (E.category, category), (E.person, person), (E.department, department), (E.state, state)):
        if v: c.append(col == v)
    if not state: c.append(E.state != "void")
    if low is not None: c.append(E.amount >= low)
    if high is not None: c.append(E.amount <= high)
    if q := q.strip():
        n = q.lstrip("Mm#"); w = _like(q); ors = [x.ilike(w, escape="\\") for x in (E.note, E.party, E.contact, E.category)]
        if n.isdigit() and len(n) < 10: ors.append(E.number == int(n))
        if b.kind != "person": ors.append(E.person.in_(select(M.User.id).where(or_(M.User.name.ilike(w, escape="\\"), M.User.handle.ilike(w, escape="\\")), M.User.id.in_(select(P.user_id).where(P.book_id == b.id).union(select(B.owner_id).where(B.id == b.id))))))
        c.append(or_(*ors))
    return select(E).where(*c)

def totals(db: Session, b: B, c) -> dict:
    s = c.subquery(); g = lambda col: db.execute(select(col, s.c.way, func.sum(s.c.amount), func.count()).where(s.c.state == "ok").group_by(col, s.c.way)).all()  # noqa: E731
    cats = [{"name": k, "way": w, "amount": int(v), "count": n} for k, w, v, n in g(s.c.category)]; i, o = (sum(x["amount"] for x in cats if x["way"] == w) for w in ("in", "out"))
    due = {w: int(v) for w, v in db.execute(select(s.c.way, func.sum(s.c.amount)).where(s.c.state == "due").group_by(s.c.way))}; ps = g(s.c.person) if b.kind not in ("person", "brand") else []; h = _handles(db, [k for k, *_ in ps])
    return {"in": i, "out": o, "left": i - o, "toPay": due.get("out", 0), "toGet": due.get("in", 0), "categories": sorted(cats, key=lambda x: -x["amount"]),
            "people": [{"id": k, "name": h[k][1], "way": w, "amount": int(v)} for k, w, v, _ in ps if k in h], "departments": [{"name": k, "way": w, "amount": int(v)} for k, w, v, _ in (g(s.c.department) if b.kind in ("business", "brand") else []) if k]}

def _api(db: Session, b: B) -> bool:
    """Did the Business API ever take money from the wallet of this book's owner?"""
    from . import models_ads as A
    return b.kind == "business" and db.scalar(select(A.AdWalletEntry.id).join(A.Advertiser, A.Advertiser.id == A.AdWalletEntry.advertiser_id).where(A.Advertiser.owner_id == b.owner_id, A.AdWalletEntry.kind == "bizapi").limit(1)) is not None

def book_json(db: Session, b: B, r: str) -> dict:
    return {"id": b.id, "kind": b.kind, "name": b.name, "role": r, "categories": {w: kinds_of(b, w) for w in ("in", "out")}, "departments": (b.look or {}).get("departments") or [], "storeId": (b.look or {}).get("storeId") if r in BOSS else None, "apiCosts": r == "owner" and _api(db, b)}

@router.get("/me/money")
def books(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    mine = own(db, u); db.commit(); many = _on(db, u, "moneyTogether"); a, z = span_of("month", today()); out = [(mine, "owner")]; asks = []
    if many:
        out += [(b, "owner") for b in db.scalars(select(B).where(B.owner_id == u.id, B.kind.in_(("family", "business")), B.closed_at.is_(None)).order_by(B.at))]
        for b, m in db.execute(select(B, P).join(P, P.book_id == B.id).where(P.user_id == u.id, B.closed_at.is_(None)).order_by(B.at)):
            if m.state == "yes": out.append((b, m.role))
            else: h = _handles(db, [b.owner_id]).get(b.owner_id); asks.append({"id": b.id, "kind": b.kind, "name": b.name, "role": m.role, "from": h[1] if h else ""})
    def line(b, r): t = totals(db, b, find(db, b, r, u, a, z)); return {**book_json(db, b, r), "in": t["in"], "out": t["out"]}  # noqa: E704
    return {"books": [line(b, r) for b, r in out], "asks": asks, "together": many, "bills": _on(db, u, "bizBills")}

Q = Query
@router.get("/me/money/{bid}")
def look(bid: str, span: SPANS = "month", day: str | None = Q(None, pattern=DATE), to: str | None = Q(None, pattern=DATE), q: str = Q("", max_length=80), way: Literal["", "in", "out"] = "", category: str = Q("", max_length=40), person: str = Q("", max_length=40),
         department: str = Q("", max_length=40), state: Literal["", "ok", "waits", "due", "no", "void"] = "", low: int | None = Q(None, ge=0, le=MAXP), high: int | None = Q(None, ge=0, le=MAXP), before: int | None = Q(None, ge=1), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The rows of a time with their sums; open bills show whatever their day is. before: the number of the last row shown, for the next 100."""
    b, r = get(db, u, bid); a, z = PA.period(span, day or today(), to); a, z = today(a), today(z - 1); c = find(db, b, r, u, a, z, q, way, category, person, department, state, low, high); now = today()
    rows = list(db.scalars((c.where(E.number < before) if before else c).order_by(E.number.desc()).limit(101))); open_ = [] if before else list(db.scalars(find(db, b, r, u, state="due").order_by(E.due_day).limit(50))); wait = [] if before or r not in BOSS else list(db.scalars(find(db, b, r, u, state="waits").order_by(E.number).limit(50)))
    names = _handles(db, [l["of"] for l in b.limits or [] if l["by"] == "person"]); ls = [{**l, "name": limit_name(l, names), "used": used(db, b, l, now)} for l in b.limits or []] if r != "adds" else []
    res = {"book": book_json(db, b, r), "from": a, "to": z, "totals": totals(db, b, c), "rows": shown(db, u, rows[:100]), "more": len(rows) > 100, "open": shown(db, u, open_), "waiting": shown(db, u, wait), "limits": ls, "can": {"add": r in ADDS, "decide": r in BOSS, "bills": b.kind == "business" and r in BOSS and _on(db, u, "bizBills")}}
    db.commit(); return res

@router.get("/me/money/{bid}/file")
def file(bid: str, by: Literal["rows", "category", "month", "person", "department"] = "rows", span: SPANS = "month", day: str | None = Q(None, pattern=DATE), to: str | None = Q(None, pattern=DATE), q: str = Q("", max_length=80), way: Literal["", "in", "out"] = "", category: str = Q("", max_length=40), person: str = Q("", max_length=40),
         department: str = Q("", max_length=40), format: Literal["pdf", "xlsx", "csv"] = "pdf", u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    b, r = get(db, u, bid); a, z = PA.period(span, day or today(), to); a, z = today(a), today(z - 1); rows = list(db.scalars(find(db, b, r, u, a, z, q, way, category, person, department, "ok").order_by(E.day, E.number).limit(20_001)))
    if not rows: raise HTTPException(404, "Nothing is written down for this time")
    if len(rows) > 20_000: raise HTTPException(400, "Choose a shorter time")
    h = _handles(db, [e.person for e in rows]); return as_file(table_of(rows, by, f"{b.name}, {a} to {z}", lambda e: (h.get(e.person) or ("", ""))[1]), f"money-{a}-{z}", format)

def table_of(rows: list[E], by: str, title: str, person=lambda e: "") -> dict:
    rs = PA.rupees; i, o = (sum(e.amount for e in rows if e.way == w) for w in ("in", "out"))
    if by == "rows": head = ["Day", "Number", "What", "From or to", "Person", "Paid by", "Note", "In (₹)", "Out (₹)"]; body = [[e.day, f"M{e.number:06d}", e.category, e.party, person(e), e.paid_by, e.note, rs(e.amount) if e.way == "in" else "", rs(e.amount) if e.way == "out" else ""] for e in rows]
    else:
        g: dict = defaultdict(lambda: [0, 0])
        for e in rows: g[{"category": e.category, "month": e.day[:7], "person": person(e) or "Nobody named", "department": e.department or "None"}[by]][e.way == "out"] += e.amount
        head = [by.title(), "In (₹)", "Out (₹)"]; body = [[k, rs(v[0]), rs(v[1])] for k, v in sorted(g.items())]
    return {"title": title, "header": head, "rows": body, "total": ["Total", *[""] * (len(head) - 3), rs(i), rs(o)], "below": [f"Left: {rs(i - o)}", "A list made in LoopVib from what was written down. It is not a tax invoice or an audit."]}

def as_file(t: dict, name: str, fmt: str) -> Response:
    pad = lambda x: [x, *[""] * (len(t["header"]) - 1)]; every = [*t["rows"], t["total"], *map(pad, t.get("below") or [])]  # noqa: E731
    if fmt == "pdf": from .invoice_pdf import render_table; body, mime = render_table(t), "application/pdf"  # noqa: E702
    elif fmt == "xlsx": from .lead_billing import _xlsx; body, mime = _xlsx(t["header"], every, "Money", numbers=True), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"  # noqa: E702
    else:
        from .csv_safe import row
        f = io.StringIO(); w = csv.writer(f); [w.writerow(row(x)) for x in (t["header"], *every)]; body, mime = ("﻿" + f.getvalue()).encode(), "text/csv; charset=utf-8"
    return Response(body, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}.{fmt}"', "Cache-Control": "no-store"})


# ---------------------------------------------------------------- the book itself: name, categories, limits, members
class BookIn(In): kind: Literal["family", "business"]; name: str = Field(min_length=2, max_length=80)
@router.post("/me/money")
def open_book(x: BookIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if not _on(db, u) or not _on(db, u, "moneyTogether"): raise HTTPException(404, "Not available")
    kv_lock(db, "moneybook_first", u.id, {}); n = int(db.scalar(select(func.count()).where(B.owner_id == u.id, B.kind.in_(("family", "business")), B.closed_at.is_(None))) or 0)
    if n >= rules(db)["books"]: raise HTTPException(409, f"You have {n} shared books, the most there can be")
    b = B(kind=x.kind, name=x.name.strip(), owner_id=u.id, look={}, limits=[], series={}); db.add(b); db.execute(delete(M.KV).where(M.KV.ns == "moneybook_first", M.KV.key == u.id)); db.commit(); return book_json(db, b, "owner")

class LimitIn(In): id: str = Field("", max_length=40); span: Literal["day", "week", "month"]; by: Literal["all", "category", "person", "department"] = "all"; of: str = Field("", max_length=40); amount: int = Field(ge=1, le=MAXP)
class SetIn(In):
    name: str | None = Field(None, min_length=2, max_length=80); categories: dict[Literal["in", "out"], list[str]] | None = None; departments: list[str] | None = Field(None, max_length=40); limits: list[LimitIn] | None = Field(None, max_length=40); storeId: str | None = Field(None, max_length=40)
def _words(xs: list[str], most: int) -> list[str]:
    v = list(dict.fromkeys(x.strip() for x in xs if x.strip()))
    if len(v) > most or any(len(x) > 40 for x in v): raise HTTPException(400, f"At most {most}, each up to 40 letters")
    return v

@router.put("/me/money/{bid}")
def settings(bid: str, x: SetIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    b, r = get(db, u, bid, *BOSS, lock=True); v = dict(b.look or {})
    if x.name is not None: b.name = x.name.strip()
    if x.categories is not None: v["categories"] = {w: [c for c in _words(cs, 40) if c not in (IN if w == "in" else OUT)[_side(b)]] for w, cs in x.categories.items()}
    if x.departments is not None:
        if b.kind != "business": raise HTTPException(400, "Departments are for a business")
        v["departments"] = _words(x.departments, 40)
    if x.storeId is not None:
        from . import models_shop as S, shop_base as SB
        s = db.get(S.ShopStore, x.storeId) if x.storeId else None
        if b.kind != "business" or x.storeId and (not s or SB.role_in(db, u, s) != "owner"): raise HTTPException(400, "Choose a store you own, for the book of a business")
        v["storeId"] = x.storeId or None
    b.look = v
    if x.limits is not None:
        seen = set()
        for l in x.limits:
            good = l.by == "all" and not l.of or l.by == "category" and l.of in kinds_of(b, "out") or l.by == "person" and role(db, b, l.of) is not None or l.by == "department" and l.of in (v.get("departments") or [])
            if not good or (l.span, l.by, l.of) in seen: raise HTTPException(400, "Each limit is for everything, or for one category, person or department of this book, once")
            seen.add((l.span, l.by, l.of))
        b.limits = [{"id": l.id or M.nid("lim"), **l.model_dump(include={"span", "by", "of", "amount"})} for l in x.limits]
    db.commit(); return {**book_json(db, b, r), "limits": b.limits}

@router.get("/me/money/{bid}/members")
def members(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b, r = get(db, u, bid); ms = list(db.scalars(select(P).where(P.book_id == b.id).order_by(P.at))); h = _handles(db, [b.owner_id, *(m.user_id for m in ms)], u); boss = r in BOSS
    return {"members": [{"id": b.owner_id, "name": h.get(b.owner_id, ("", ""))[1], "handle": h.get(b.owner_id, ("", ""))[0], "role": "owner", "state": "yes", "department": "", "askOver": None},
                        *({"id": m.user_id, "name": h[m.user_id][1], "handle": h[m.user_id][0], "role": m.role, "state": m.state, "department": m.department, "askOver": m.ask_over if boss or m.user_id == u.id else None} for m in ms if m.user_id in h and (boss or m.state == "yes"))], "can": boss and b.kind != "person"}

class MemberIn(In): role: Literal["manager", "adds", "sees"]; department: str = Field("", max_length=40); askOver: int | None = Field(None, ge=0, le=MAXP)
@router.put("/me/money/{bid}/members/{handle}")
def member(bid: str, handle: str, x: MemberIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """Asks a friend to join, or changes what a member may do. Nobody is in a book without their own yes; more rights are asked again."""
    from .v2common import are_friends
    b, r = get(db, u, bid, *BOSS, lock=True); t = db.scalar(select(M.User).where(or_(M.User.handle == ("@" + handle.lstrip("@")).lower(), M.User.id == handle)))
    if b.kind == "person": raise HTTPException(400, "Your own book stays private. Open a family or business book to share")
    if x.department and x.department not in ((b.look or {}).get("departments") or []): raise HTTPException(400, "Choose a department of this book")
    m = db.get(P, (b.id, t.id)) if t else None
    if not t or t.id == b.owner_id or not m and not are_friends(db, u.id, t.id): raise HTTPException(404, "Choose one of your friends")
    if r != "owner" and (x.role == "manager" or m and m.role == "manager"): raise HTTPException(403, "The owner chooses the managers")
    if not m:
        if int(db.scalar(select(func.count()).where(P.book_id == b.id)) or 0) + 1 >= rules(db)["members"]: raise HTTPException(409, "This book is full")
        m = P(book_id=b.id, user_id=t.id, role=x.role, state="asked"); db.add(m)
    m.role, m.department, m.ask_over = x.role, x.department, x.askOver; db.commit()
    if m.state == "asked": tell([t.id], b, "A shared money book", f"{u.name} asks you to join {b.name}")
    return members(b.id, u, db)

class AnswerIn(In): yes: bool
@router.post("/me/money/{bid}/answer")
def answer(bid: str, x: AnswerIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if not _on(db, u, "moneyTogether"): raise HTTPException(404, "Not available")
    m = db.scalar(select(P).where(P.book_id == bid, P.user_id == u.id).with_for_update()); b = db.get(B, bid)
    if not m or m.state != "asked" or not b or b.closed_at: raise HTTPException(404, "This question isn't open any more")
    if x.yes: m.state = "yes"; m.at = M.now_ms()
    else: db.delete(m)
    db.commit()
    if x.yes: tell([b.owner_id], b, b.name, f"{u.name} joined the book")
    return {"yes": x.yes}

@router.delete("/me/money/{bid}/members/{uid}")
def leave(bid: str, uid: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """A member goes by themselves at any time, or the owner takes somebody out. What they wrote down stays in the book."""
    b, r = get(db, u, bid, lock=True); uid = u.id if uid == "me" else uid; m = db.get(P, (b.id, uid))
    if not m: raise HTTPException(404, "This person isn't in the book")
    if uid != u.id and not (r == "owner" or r == "manager" and m.role != "manager"): raise HTTPException(403, "The owner does that")
    b.limits = [l for l in b.limits or [] if not (l["by"] == "person" and l["of"] == uid)]; db.delete(m); db.commit(); return {"left": True}

class CloseIn(In): name: str = Field(max_length=80)
@router.post("/me/money/{bid}/close")
def close(bid: str, x: CloseIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """The owner closes a shared book after typing its name. It is only put away: nothing is deleted, and it stays in the owner's copy of their data."""
    b, _ = get(db, u, bid, "owner", lock=True)
    if b.kind == "person" or x.name.strip() != b.name: raise HTTPException(400, "Type the name of the book to close it")
    b.closed_at = M.now_ms(); who = list(db.scalars(select(P.user_id).where(P.book_id == b.id, P.state == "yes"))); db.commit(); tell(who, b, b.name, "The owner closed this book"); return {"closed": True}

@router.post("/me/money/{bid}/fill")
def fill(bid: str, month: str = Q(pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """Brings in what LoopVib knows already: the finished orders and rides of a person, or what the store of this business sold and what the Business API cost it, one row a day. Each bill once; what changed since is put right."""
    b, _ = get(db, u, bid, *BOSS, lock=True); got: list[tuple] = []; n = same = 0
    if b.kind == "person":
        from .own_bills import items
        got = [(f"own:{b.id}:{x['source']}:{x['id']}", "out", x["amount"], "Travel" if x["source"] == "ride" else "Food" if x["source"] == "food" else "Shopping", today(x["at"]), x["title"], x["number"]) for x in items(db, u, month) if not x["test"] and (x["amount"] or 0) > 0]
    else:
        from .biz_access import GRANTS, role_in as seat
        from .biz_api import day_costs
        adv, r = seat(db, u); a, z = PA.period("month", f"{month}-01"); sid = (b.look or {}).get("storeId")
        costs = day_costs(db, adv.id, a, z) if adv and adv.owner_id == b.owner_id and "billing.read" in GRANTS.get(r, set()) else {}      # only somebody who may see the bills of this business
        got = [(f"bizapi:{b.id}:{d}", "out", p, "Tools and software", d, "LoopVib Business API", "") for d, p in sorted(costs.items())]
        if not sid and not costs and not _api(db, b): raise HTTPException(400, "Choose your store in the settings of this book first")
    if b.kind != "person" and sid:
        from . import models_shop as S, shop_base as SB
        s = db.get(S.ShopStore, sid)
        if not s or SB.role_in(db, u, s) is None: raise HTTPException(403, "Only somebody of the store can bring in its sales")
        for p, num, bill in db.execute(select(S.ShopOrderPart, S.ShopOrder.number, M.KV.value).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).join(M.KV, (M.KV.ns == "shop_bill") & (M.KV.key == S.ShopOrderPart.id)).where(S.ShopOrderPart.store_id == sid, S.ShopOrderPart.state == "delivered", S.ShopOrderPart.state_at >= a, S.ShopOrderPart.state_at < z).limit(5000)):
            ds = [d for d in (bill or {}).get("papers") or [] if not d.get("test") and (d.get("seller") or {}).get("name") == s.name]; net = sum(d["total"] * (-1 if d["kind"] == "credit" else 1) for d in ds)
            if ds: got.append((f"shop:{b.id}:{p.id}", "in", net, "Sales", today(p.state_at), "LoopVib shop", num))
    had = {e.key: e for k in range(0, len(got), 500) for e in db.scalars(select(E).where(E.key.in_([g[0] for g in got[k:k + 500]])))}
    for key, way, amount, cat, day, party, num in got:
        if e := had.get(key):
            same += 1
            if amount <= 0: e.state = "void"; e.why = "Money back for all of it"
            elif e.amount != amount: e.why = "Changed: money back for a part" if amount < e.amount else "Changed: more was charged on this day"; e.amount = amount
        elif amount > 0: add_row(db, b, way=way, amount=amount, category=cat, day=day, party=party[:120], note=f"Order {num}"[:300] if num else "", by=u.id, person="", state="ok", key=key); n += 1
    db.commit(); return {"added": n, "there": same}


# ---------------------------------------------------------------- the clock: bills that are due soon or late
def remind(db: Session) -> int:
    now = today(); soon = (dt.date.fromisoformat(now) + dt.timedelta(days=rules(db)["soonDays"])).isoformat(); n = 0
    for e, b in db.execute(select(E, B).join(B, B.id == E.book_id).where(E.state == "due", E.due_day <= soon, E.told < case((E.due_day < now, 2), else_=1), B.kind != "brand", B.closed_at.is_(None)).order_by(E.due_day).limit(500).with_for_update(of=E, skip_locked=True)).all():
        late = e.due_day < now; who = db.get(M.User, b.owner_id)
        if not who or not _on(db, who): continue
        e.told = 2 if late else 1; what = e.party or e.category; tell([*bosses(db, b), e.person], b, b.name, f"{what}: " + (("not paid yet" if e.way == "out" else "money not here yet") + f", it was due on {e.due_day}" if late else f"{'to pay' if e.way == 'out' else 'money comes'} by {e.due_day}")); n += 1
    db.commit(); return n

def loop(stop) -> None:
    from .db import SessionLocal
    while not stop.wait(3600):
        try:
            with SessionLocal() as db:
                remind(db)
                from .money_bills import remind as bills_due; bills_due(db)
        except Exception: log.exception("money book clock")


# ---------------------------------------------------------------- somebody leaves, or asks for their data
def erase(db: Session, uid: str) -> None:
    """Their own book goes. A shared one goes on with its first manager; without one it goes too. In other people's books the row stays without the person."""
    from .money_bills import MoneyBill as D
    for b in db.scalars(select(B).where(B.owner_id == uid, B.kind != "brand").with_for_update()).all():
        nxt = db.scalar(select(P).where(P.book_id == b.id, P.role == "manager", P.state == "yes").order_by(P.at).limit(1)) if b.kind != "person" and not b.closed_at else None
        if nxt: b.owner_id = nxt.user_id; db.delete(nxt); continue
        db.execute(delete(M.MediaUse).where(M.MediaUse.place == "money_receipt", M.MediaUse.ref_id.in_(select(E.id).where(E.book_id == b.id))))
        for t in (E, D, P): db.execute(delete(t).where(t.book_id == b.id))
        db.delete(b)
    for b in db.scalars(select(B).join(P, P.book_id == B.id).where(P.user_id == uid)).all(): b.limits = [l for l in b.limits or [] if not (l["by"] == "person" and l["of"] == uid)]
    db.execute(delete(P).where(P.user_id == uid))
    for col in (E.by, E.person, E.decided): db.execute(update(E).where(col == uid).values({col.key: ""}), execution_options={"synchronize_session": False})
    db.execute(update(D).where(D.to_user == uid).values(to_user=""), execution_options={"synchronize_session": False}); db.execute(update(D).where(D.by == uid).values(by=""), execution_options={"synchronize_session": False}); db.flush()

def copy(db: Session, uid: str) -> dict:
    """For the copy of one's data: own books in full, and what the person wrote down in books of others."""
    from .money_bills import MoneyBill as D, bill_json
    f = lambda e: {k: getattr(e, k) for k in ("number", "way", "amount", "category", "day", "paid_by", "note", "party", "contact", "state", "due_day", "repeat", "at")}  # noqa: E731
    out = {"books": [], "inOthers": [f(e) for e in db.scalars(select(E).join(B, B.id == E.book_id).where(E.by == uid, B.owner_id != uid, B.kind != "brand").order_by(E.at).limit(20_000))]}
    for b in db.scalars(select(B).where(B.owner_id == uid, B.kind != "brand")):
        out["books"].append({"kind": b.kind, "name": b.name, "limits": [{k: v for k, v in l.items() if k != "of" or l["by"] != "person"} for l in b.limits or []], "rows": [f(e) for e in db.scalars(select(E).where(E.book_id == b.id).order_by(E.number).limit(50_000))], "bills": [bill_json(d) for d in db.scalars(select(D).where(D.book_id == b.id).order_by(D.at).limit(20_000))]})
    return out


# ---------------------------------------------------------------- the desk: numbers and rules, never what is in a book
@router.get("/admin/money-books")
def desk(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    from .money_bills import MoneyBill as D
    n = lambda q: {k: int(v) for k, v in db.execute(q)}; v = rules(db); since = M.now_ms() - 30 * 86_400_000  # noqa: E731
    return {"rules": [{"key": k, "value": v[k], "least": d[1], "most": d[2], "name": d[3]} for k, d in RULES.items()], "books": n(select(B.kind, func.count()).where(B.closed_at.is_(None), B.kind != "brand").group_by(B.kind)),
            "rows30": int(db.scalar(select(func.count()).where(E.at >= since)) or 0), "bills30": int(db.scalar(select(func.count()).where(D.at >= since)) or 0), "note": "Only counts. What people write in their books is theirs; staff can't open it."}

class RulesIn(In): values: dict[str, int]; reason: str = Field(min_length=5, max_length=300)
@router.put("/admin/money-books")
def put_rules(x: RulesIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    for k, v in x.values.items():
        if k not in RULES or not RULES[k][1] <= v <= RULES[k][2]: raise HTTPException(400, "One of the numbers is outside what is allowed")
    r = kv_lock(db, "moneybook", "rules", {}); r.value = {**(r.value or {}), **x.values}; audit(db, a.handle, "moneybook.rules", f"{x.values} {x.reason}"[:300]); db.commit(); return desk(a, db)
