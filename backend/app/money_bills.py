"""Bills a business writes to others (owner 17 Dec, module 57; bizBills, bizBillsMail, both OFF). They belong to the business book (money_book.py) and carry the business's own name, address and numbers:
never LoopVib's name, never a number of LoopVib's GST series. LoopVib takes no money for them and gives no tax advice: each GST rate is typed by the business; without its own GST number a bill has no GST.
  quote    a price offer; with one tap it becomes an invoice
  invoice  to a customer, a business, a brand (agreed work, ads), for travel or a rental; paid in one or more parts
  receipt  money that came in without an invoice
  refund   a note for money given back on an invoice, never more than the invoice
  claim    what an employee paid for the business, with the rows of their costs
A draft may be changed. Once sent it has its number and never changes; a mistake is put right with a refund note. What is paid goes into the book as a row by itself, once."""
import datetime as dt, io
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import Field
from sqlalchemy import JSON, BigInteger, Index, Integer, String, func, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M, money_book as MB, shop_papers as PA
from .activity import today
from .config_resolver import BASE
from .db import Base, get_db
from .feature_registry import META
from .money_book import ADDS, BOSS, DATE, MAXP, In
from .ratelimit import enforce_daily, write_limit
from .security import audit, current_user

router = APIRouter(tags=["money"])
for _k, _n in (("bizBills", ["moneyBook", "moneyTogether"]), ("bizBillsMail", ["bizBills"]), ("madeWithFooter", ["bizBills"])): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("money", "vibeloop5", "money", _n))
KINDS = {"quote": ("Quotation", "QT"), "invoice": ("Invoice", "IN"), "receipt": ("Receipt", "RC"), "refund": ("Refund note", "RF"), "claim": ("Expense claim", "EX")}
ABOUT = {"customer": "Customer", "business": "Business", "creator": "Creator work", "brand": "Work with a brand", "ads": "Advertising", "travel": "Travel", "rental": "Rental", "subscription": "Subscription"}
STYLES = {"plain": ("#EEF0F6", "#222222"), "blue": ("#DCE8FF", "#1B3F8B"), "dark": ("#22252E", "#FFFFFF"), "warm": ("#FBE9DC", "#7A3B12")}


class MoneyBill(Base):
    __tablename__ = "money_bills"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("mbl")); book_id: Mapped[str] = mapped_column(String(40)); kind: Mapped[str] = mapped_column(String(8)); about: Mapped[str] = mapped_column(String(12), default="customer")
    number: Mapped[str | None] = mapped_column(String(16), nullable=True); state: Mapped[str] = mapped_column(String(8), default="draft")      # draft | sent | paid | yes | no | old (a quote that became an invoice) | stopped
    to: Mapped[dict] = mapped_column(JSON, default=dict); to_user: Mapped[str] = mapped_column(String(40), default="", index=True); seller: Mapped[dict] = mapped_column(JSON, default=dict); lines: Mapped[list] = mapped_column(JSON, default=list)
    sums: Mapped[dict] = mapped_column(JSON, default=dict); total: Mapped[int] = mapped_column(BigInteger, default=0); paid: Mapped[int] = mapped_column(BigInteger, default=0); back: Mapped[int] = mapped_column(BigInteger, default=0)
    day: Mapped[str] = mapped_column(String(10)); due_day: Mapped[str] = mapped_column(String(10), default=""); note: Mapped[str] = mapped_column(String(600), default=""); ref: Mapped[str] = mapped_column(String(40), default="")
    told: Mapped[int] = mapped_column(Integer, default=0); log: Mapped[list] = mapped_column(JSON, default=list); by: Mapped[str] = mapped_column(String(40), default=""); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("ix_money_bills_book_day", "book_id", "day"), Index("ux_money_bills_number", "book_id", "number", unique=True), Index("ix_money_bills_due", "state", "due_day"))
D = MoneyBill


# ---------------------------------------------------------------- sums. Whole paise; GST of a line is rounded once, halves upwards
def gst_year(day: str) -> str: y, m = int(day[:4]), int(day[5:7]); a = y - (m < 4); return f"{a % 100:02d}{(a + 1) % 100:02d}"

def sums(lines: list[dict], seller: str, buyer: str) -> dict:
    """lines: {what, code, qty (thousandths), price (paise for one, before GST), off (paise), bps}. seller, buyer: the two digits of the state."""
    from .shop_money import by_state
    rows = []; tax: dict[int, list[int]] = {}
    for l in lines:
        base = (l["qty"] * l["price"] + 500) // 1000 - l["off"]
        if base < 0: raise HTTPException(400, f"The discount on {l['what']} is bigger than its price")
        t = (base * l["bps"] + 5000) // 10_000; rows.append({**l, "base": base, "tax": t}); x = tax.setdefault(l["bps"], [0, 0]); x[0] += base; x[1] += t
    return {"rows": rows, "base": sum(r["base"] for r in rows), "tax": sum(r["tax"] for r in rows), "total": sum(r["base"] + r["tax"] for r in rows), "rates": [{"bps": k, "base": v[0], "tax": v[1], **by_state(v[1], seller, buyer or seller)} for k, v in sorted(tax.items()) if k]}

def title_of(d: D) -> str:
    if d.kind == "invoice" and (d.seller or {}).get("gstin"): return "Tax invoice" if (d.sums or {}).get("tax") else "Bill of supply"
    if d.kind == "refund" and (d.seller or {}).get("gstin"): return "Credit note"
    return KINDS[d.kind][0]

def left(d: D) -> int: return max(0, d.total - d.back - d.paid) if d.kind == "invoice" else 0

def bill_json(d: D) -> dict:
    return {"id": d.id, "kind": d.kind, "title": title_of(d), "about": d.about, "number": d.number or "", "state": d.state, "to": d.to or {}, "seller": d.seller or {}, "lines": d.lines or [], "sums": d.sums or {}, "total": d.total, "paid": d.paid, "back": d.back, "left": left(d), "day": d.day, "dueDay": d.due_day,
            "late": d.kind == "invoice" and d.state == "sent" and bool(d.due_day) and d.due_day < today() and left(d) > 0, "note": d.note, "ref": d.ref, "at": d.at}


# ---------------------------------------------------------------- what stands on every bill of this business
class LookIn(In):
    name: str = Field(min_length=2, max_length=120); address: str = Field("", max_length=300); state: str = Field("", pattern=r"^(\d\d)?$"); gstin: str = Field("", max_length=15); phone: str = Field("", max_length=20); email: str = Field("", max_length=120); logo: str = Field("", max_length=300)
    terms: str = Field("", max_length=400); words: str = Field("", max_length=300); dueDays: int | None = Field(None, ge=0, le=365); style: Literal["plain", "blue", "dark", "warm"] = "plain"; prefix: str = Field("", pattern=r"^[A-Z0-9]{0,3}$")

def _book(db: Session, u: M.User, bid: str, *roles: str, lock: bool = False):
    b, r = MB.get(db, u, bid, *roles, lock=lock)
    if b.kind != "business" or not MB._on(db, u, "bizBills"): raise HTTPException(404, "Not available")
    return b, r

@router.get("/me/money/{bid}/bill-look")
def get_look(bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b, _ = _book(db, u, bid, *BOSS); return {"look": (b.look or {}).get("bill"), "kinds": [{"key": k, "name": v[0]} for k, v in KINDS.items()], "about": [{"key": k, "name": v} for k, v in ABOUT.items()], "styles": list(STYLES), "mail": MB._on(db, u, "bizBillsMail")}

@router.put("/me/money/{bid}/bill-look")
def put_look(bid: str, x: LookIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_org import gstin_ok
    b, _ = _book(db, u, bid, "owner", lock=True); v = x.model_dump(); v["gstin"] = x.gstin.strip().upper()
    if v["gstin"] and not gstin_ok(v["gstin"]): raise HTTPException(400, "This GST number isn't right. Copy it from the certificate")
    if v["gstin"]: v["state"] = v["gstin"][:2]
    old = ((b.look or {}).get("bill") or {}).get("logo", "")
    if x.logo and x.logo != old:
        from .shop_base import files
        files(db, u, [x.logo], 1)
    b.look = {**(b.look or {}), "bill": v}; db.commit(); return {"look": v}


# ---------------------------------------------------------------- writing one
class LineIn(In): what: str = Field(min_length=1, max_length=200); code: str = Field("", max_length=10, pattern=r"^\d*$"); qty: int = Field(1000, ge=1, le=10**9); price: int = Field(ge=0, le=10**11); off: int = Field(0, ge=0, le=10**12); bps: int = Field(0, ge=0, le=10_000)
class ToIn(In): name: str = Field(min_length=1, max_length=120); address: str = Field("", max_length=300); state: str = Field("", pattern=r"^(\d\d)?$"); gstin: str = Field("", max_length=15); email: str = Field("", max_length=120); phone: str = Field("", max_length=20); handle: str = Field("", max_length=40)
class BillIn(In):
    kind: Literal["quote", "invoice", "receipt", "claim"]; about: Literal["customer", "business", "creator", "brand", "ads", "travel", "rental", "subscription"] = "customer"; to: ToIn; lines: list[LineIn] = Field(min_length=1, max_length=100); day: str = Field(pattern=DATE); dueDay: str = Field("", max_length=10); note: str = Field("", max_length=600)

def _put(db: Session, u: M.User, b, d: D, x: BillIn) -> D:
    from .routes_org import gstin_ok
    from .leaving import gone_for
    from .v2common import blocked_between
    se = dict((b.look or {}).get("bill") or {})
    if not se.get("name"): raise HTTPException(409, "First write the name and address that stand on your bills")
    t = x.to.model_dump(); t["gstin"] = t["gstin"].strip().upper(); h = t.pop("handle").strip().lstrip("@").lower(); who = db.scalar(select(M.User).where(M.User.handle == "@" + h)) if h else None
    if t["gstin"] and not gstin_ok(t["gstin"]): raise HTTPException(400, "The customer's GST number isn't right")
    if h and (gone_for(u, who) or blocked_between(db, u.id, who.id)): raise HTTPException(404, "This person isn't on LoopVib")
    if t["gstin"]: t["state"] = t["gstin"][:2]
    if any(l.bps for l in x.lines) and not se.get("gstin"): raise HTTPException(400, "Without your own GST number a bill can't have GST on it")
    if any(l.bps for l in x.lines) and not (t["state"] or x.kind in ("receipt", "claim")): raise HTTPException(400, "Choose the customer's state: it decides how the GST is split")
    if x.dueDay and MB._day(x.dueDay) < x.day: raise HTTPException(400, "The last day to pay is before the day of the bill")
    s = sums([l.model_dump() for l in x.lines], se.get("state") or "", t["state"])
    if not 0 < s["total"] <= MAXP: raise HTTPException(400, "The bill has no amount")
    d.kind, d.about, d.to, d.to_user, d.seller, d.lines, d.sums, d.total, d.day, d.due_day, d.note = x.kind, x.about, {**t, "handle": who.handle if who else ""}, who.id if who and who.id != u.id else "", se, s.pop("rows"), s, s["total"], MB._day(x.day), x.dueDay, x.note.strip(); return d

@router.post("/me/money/{bid}/bills")
def write(bid: str, x: BillIn, id: str = Query("", max_length=40), u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """A draft, or the draft with this id again. A member with "adds" writes claims only, about what they paid."""
    b, r = _book(db, u, bid, *ADDS)
    if r == "adds" and x.kind != "claim": raise HTTPException(403, "The owner or a manager writes bills")
    d = _one(db, u, b, r, id, lock=True) if id else D(book_id=b.id, by=u.id, state="draft", log=[], seller={}, sums={}, lines=[])
    if d.state != "draft": raise HTTPException(409, "This bill was sent and can't be changed. Write a refund note instead")
    _put(db, u, b, d, x); db.add(d); db.commit(); return bill_json(d)

def _one(db: Session, u: M.User, b, r: str, did: str, lock: bool = False) -> D:
    q = select(D).where(D.id == did, D.book_id == b.id); d = db.scalar(q.with_for_update() if lock else q)
    if not d or r == "adds" and d.by != u.id: raise HTTPException(404, "This bill isn't there")
    return d

def _number(b, d: D) -> None:
    """The next number of this business, for its kind and its GST year: at most 16 letters and figures, without a gap."""
    pre, y = (d.seller or {}).get("prefix") or "", gst_year(d.day); k = f"{d.kind}:{y}"; n = int((b.series or {}).get(k, 0)) + 1; b.series = {**(b.series or {}), k: n}; d.number = f"{pre}{KINDS[d.kind][1]}/{y}/{n:05d}"

def _book_row(db: Session, b, d: D, way: str, amount: int, key: str, day: str, paid_by: str, uid: str) -> None:
    cat = {"claim": "Other", "refund": "Money back"}.get(d.kind, "Sales"); MB.add_row(db, b, way=way, amount=amount, category=cat, day=day, paid_by=paid_by, party=(d.to or {}).get("name", "")[:120], note=f"{title_of(d)} {d.number}", state="ok", key=key, by=uid, person=d.by if d.kind == "claim" else "", module=d.about)

def _log(d: D, what: str, u: M.User, **more) -> None: d.log = [*(d.log or []), {"what": what, "by": u.id, "at": M.now_ms(), **more}][-200:]

def _say(d: D, title: str, body: str) -> None:
    from .routes_addons import push
    if d.to_user: push(d.to_user, title, body, "MoneyBill", {"id": d.id})

class StepIn(In): amount: int | None = Field(None, ge=1, le=MAXP); day: str = Field("", max_length=10); paidBy: Literal["cash", "upi", "card", "bank", "cheque", "wallet", "other", ""] = ""; why: str = Field("", max_length=300); key: str = Field("", max_length=40)

@router.post("/me/money/{bid}/bills/{did}/{what}")
def step(bid: str, did: str, what: Literal["send", "paid", "refund", "invoice", "yes", "no", "stop", "drop", "remind"], x: StepIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """send: gives the number, then it never changes · paid: a part or all · refund: a note for money given back · invoice: from a quote · yes, no: a manager about a claim · stop: a quote that isn't valid any more · drop: a draft · remind: asks the customer on LoopVib, once a day."""
    b, r = _book(db, u, bid, *ADDS, lock=True); d = _one(db, u, b, r, did, lock=True); day = MB._day(x.day) if x.day else today()
    if day > today(): raise HTTPException(400, "Choose today or an earlier day")
    if r == "adds" and what not in ("send", "drop"): raise HTTPException(403, "The owner or a manager does that")
    if what == "drop":
        if d.state != "draft": raise HTTPException(409, "Only a draft can be thrown away")
        db.delete(d); db.commit(); return {"dropped": True}
    if what == "send":
        if d.state != "draft": raise HTTPException(409, "This was sent already")
        d.seller = dict((b.look or {}).get("bill") or {}); s = sums([{k: l[k] for k in ("what", "code", "qty", "price", "off", "bps")} for l in d.lines], d.seller.get("state") or "", (d.to or {}).get("state") or "")
        if s["tax"] and not d.seller.get("gstin"): raise HTTPException(409, "Without your own GST number a bill can't have GST on it. Change the draft first")
        d.lines = s.pop("rows"); d.sums = s; d.total = s["total"]; _number(b, d); d.state = "sent"; _log(d, "sent", u)
        if d.kind == "receipt": d.paid = d.total; d.state = "paid"; db.flush(); _book_row(db, b, d, "in", d.total, f"bill:{d.id}:0", d.day, x.paidBy, u.id)
        if d.kind == "claim": MB.tell(MB.bosses(db, b), b, b.name, f"{u.name} sent an expense claim", u.id)
        else: _say(d, f"{title_of(d)} from {d.seller['name']}", f"{PA.rupees(d.total)} rupees" + (f", to pay by {d.due_day}" if d.kind == "invoice" and d.due_day else ""))
    elif what == "paid":
        if d.kind != "invoice" or d.state != "sent": raise HTTPException(409, "There is nothing to pay on this")
        same = next((l for l in d.log or [] if l.get("key") and l.get("key") == x.key), None)
        if same: return bill_json(d)      # the same tap twice
        n = x.amount or left(d)
        if n > left(d): raise HTTPException(400, f"Only {PA.rupees(left(d))} rupees are still open")
        k = sum(l["what"] == "paid" for l in d.log or []) + 1; d.paid += n; _log(d, "paid", u, amount=n, day=day, key=x.key); _book_row(db, b, d, "in", n, f"bill:{d.id}:{k}", day, x.paidBy, u.id)
        if not left(d): d.state = "paid"
        _say(d, d.seller["name"], f"{PA.rupees(n)} rupees for {d.number} are written down as paid")
    elif what == "refund":
        if d.kind != "invoice" or d.state not in ("sent", "paid"): raise HTTPException(409, "A refund note is for an invoice that was sent")
        n = x.amount or d.total - d.back
        if not 0 < n <= d.total - d.back: raise HTTPException(400, f"At most {PA.rupees(d.total - d.back)} rupees can go back on this invoice")
        if len(x.why.strip()) < 3: raise HTTPException(400, "Say why")
        c = _back(d, n); f = D(book_id=b.id, by=u.id, kind="refund", about=d.about, to=d.to, to_user=d.to_user, seller=d.seller, day=day, ref=d.id, note=x.why.strip(), total=n, state="paid", **c); _number(b, f); db.add(f); d.back += n; over = max(0, d.paid - (d.total - d.back)); f.paid = over; f.log = [{"what": "sent", "by": u.id, "at": M.now_ms()}]; db.flush()
        if over: d.paid -= over; _book_row(db, b, f, "out", over, f"bill:{f.id}:0", day, x.paidBy, u.id)      # only what had really been paid goes out
        if d.state == "sent" and not left(d): d.state = "paid"
        _log(d, "refund", u, amount=n, day=day, ref=f.id); _say(f, f"{title_of(f)} from {d.seller['name']}", f"{PA.rupees(n)} rupees for {d.number}"); db.commit(); return bill_json(f)
    elif what == "invoice":
        if d.kind != "quote" or d.state != "sent": raise HTTPException(409, "Only a quotation that is open becomes an invoice")
        days = (d.seller or {}).get("dueDays"); n = D(book_id=b.id, by=u.id, kind="invoice", about=d.about, to=d.to, to_user=d.to_user, seller=d.seller, lines=d.lines, sums=d.sums, total=d.total, day=day, due_day="" if days is None else (dt.date.fromisoformat(day) + dt.timedelta(days=days)).isoformat(), note=d.note, ref=d.id, log=[])
        db.add(n); d.state = "old"; _log(d, "invoice", u); db.commit(); return bill_json(n)
    elif what in ("yes", "no"):
        if d.kind != "claim" or d.state != "sent": raise HTTPException(409, "There is nothing to decide here")
        if d.by == u.id and r != "owner": raise HTTPException(403, "Another manager decides about this")
        if what == "no" and len(x.why.strip()) < 3: raise HTTPException(400, "Say why")
        d.state = what; _log(d, what, u, why=x.why.strip())
        if what == "yes": d.paid = d.total; _book_row(db, b, d, "out", d.total, f"bill:{d.id}:0", day, x.paidBy, u.id)
        MB.tell([d.by], b, b.name, f"Your expense claim {d.number} is {'accepted' if what == 'yes' else 'not accepted: ' + x.why.strip()}", u.id)
    elif what == "stop":
        if d.kind != "quote" or d.state != "sent": raise HTTPException(409, "Only an open quotation can be taken back. For an invoice write a refund note")
        d.state = "stopped"; _log(d, "stopped", u)
    else:
        if not d.to_user or d.kind != "invoice" or d.state != "sent": raise HTTPException(409, "Only somebody on LoopVib with an open invoice can be reminded")
        if any(l["what"] == "reminded" and today(l["at"]) == today() for l in d.log or []): raise HTTPException(429, "They were reminded today already")
        _log(d, "reminded", u); _say(d, f"Reminder from {d.seller['name']}", f"{PA.rupees(left(d))} rupees for {d.number} are open")
    db.commit(); return bill_json(d)

def _back(d: D, n: int) -> dict:
    """The rows of a refund note: each GST rate in the same part as on the invoice; the last note takes what rounding left. The whole invoice back gives exactly its own sums."""
    if n == d.total and not d.back: return {"lines": d.lines, "sums": d.sums}
    groups: dict[int, list[int]] = {}
    for l in d.lines: g = groups.setdefault(l["bps"], [0, 0]); g[0] += l["base"]; g[1] += l["tax"]
    out = []; rest = n; ks = sorted(groups)
    for i, k in enumerate(ks):
        whole = sum(groups[k]); part = rest if i == len(ks) - 1 else n * whole // d.total; rest -= part; tax = (part * k + (10_000 + k) // 2) // (10_000 + k); out.append({"what": f"Part of {d.number}", "code": "", "qty": 1000, "price": part - tax, "off": 0, "bps": k, "base": part - tax, "tax": tax})
    from .shop_money import by_state
    se, bu = (d.seller or {}).get("state") or "", (d.to or {}).get("state") or ""; t = sum(l["tax"] for l in out)
    return {"lines": out, "sums": {"base": n - t, "tax": t, "total": n, "rates": [{"bps": l["bps"], "base": l["base"], "tax": l["tax"], **by_state(l["tax"], se, bu or se)} for l in out if l["bps"]]}}


# ---------------------------------------------------------------- looking, files, e-mail
@router.get("/me/money/{bid}/bills")
def listed(bid: str, kind: Literal["", "quote", "invoice", "receipt", "refund", "claim"] = "", state: Literal["", "draft", "open", "late", "paid"] = "", month: str = Query("", pattern=r"^(20\d\d-(0[1-9]|1[0-2]))?$"), q: str = Query("", max_length=80), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    b, r = _book(db, u, bid); c = [D.book_id == b.id, *([D.by == u.id] if r == "adds" else [])]
    if kind: c.append(D.kind == kind)
    if state: c += {"draft": [D.state == "draft"], "open": [D.state == "sent"], "late": [D.state == "sent", D.kind == "invoice", D.due_day != "", D.due_day < today()], "paid": [D.state.in_(("paid", "yes"))]}[state]
    if month: c.append(D.day.like(month + "-%"))
    if q.strip(): w = MB._like(q.strip()); c.append(or_(D.number.ilike(w, escape="\\"), D.to["name"].as_string().ilike(w, escape="\\"), D.to["phone"].as_string().ilike(w, escape="\\"), D.to["email"].as_string().ilike(w, escape="\\")))
    ds = list(db.scalars(select(D).where(*c).order_by(D.at.desc()).limit(200))); owed = db.execute(select(func.coalesce(func.sum(D.total - D.back - D.paid), 0), func.count()).where(D.book_id == b.id, D.kind == "invoice", D.state == "sent")).one() if r != "adds" else (0, 0)
    return {"bills": [bill_json(d) for d in ds], "open": {"amount": int(owed[0]), "count": owed[1]}, "look": bool(((b.look or {}).get("bill") or {}).get("name")), "can": {"write": r in BOSS, "claim": r in ADDS, "mail": r in BOSS and MB._on(db, u, "bizBillsMail")}}

@router.get("/me/money/{bid}/bills/month")
def monthly(bid: str, month: str = Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), format: Literal["pdf", "xlsx", "csv"] = "xlsx", u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """Every invoice and refund note of a month with its GST, for the accountant."""
    b, _ = _book(db, u, bid, *BOSS); ds = list(db.scalars(select(D).where(D.book_id == b.id, D.day.like(month + "-%"), D.number.is_not(None), D.kind.in_(("invoice", "refund"))).order_by(D.day, D.number).limit(10_000))); rs = PA.rupees
    if not ds: raise HTTPException(404, "No bills in this month")
    sg = lambda d: -1 if d.kind == "refund" else 1; part = lambda d, k: sg(d) * sum(r[k] for r in (d.sums or {}).get("rates", []))  # noqa: E731
    rows = [[d.day, title_of(d), d.number, (d.to or {}).get("name", ""), (d.to or {}).get("gstin", ""), rs(sg(d) * (d.sums or {}).get("base", 0)), *(rs(part(d, k)) for k in ("cgst", "sgst", "igst")), rs(sg(d) * d.total)] for d in ds]
    return MB.as_file({"title": f"Bills of {b.name}, {month}", "header": ["Day", "Paper", "Number", "To", "GST number", "Before GST (₹)", "CGST (₹)", "SGST (₹)", "IGST (₹)", "Total (₹)"], "rows": rows,
                       "total": ["Total", "", "", "", "", rs(sum(sg(d) * (d.sums or {}).get("base", 0) for d in ds)), *(rs(sum(part(d, k) for d in ds)) for k in ("cgst", "sgst", "igst")), rs(sum(sg(d) * d.total for d in ds))], "below": ["Made in LoopVib from the bills of this business. Your accountant checks it before it is filed."]}, f"bills-{month}", format)

def _mine(db: Session, u: M.User, did: str) -> D:
    """The bill for whoever it was sent to, or for the people of the book. The same 404 for everybody else."""
    d = db.get(D, did); b = db.get(MB.MoneyBook, d.book_id) if d else None; r = MB.role(db, b, u.id) if b else None
    if not d or not MB._on(db, u, "bizBills") or not (d.to_user == u.id and d.state != "draft" or r in BOSS or r == "sees" or r == "adds" and d.by == u.id): raise HTTPException(404, "This bill isn't there")
    return d

@router.get("/me/money-bills")
def to_me(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not MB._on(db, u, "bizBills"): raise HTTPException(404, "Not available")
    from .v2common import blocked_with
    ds = list(db.scalars(select(D).where(D.to_user == u.id, D.state != "draft").order_by(D.at.desc()).limit(200))); bad = blocked_with(db, u.id, {d.by for d in ds if d.by}); return {"bills": [bill_json(d) for d in ds if d.by not in bad]}

@router.get("/me/money-bills/{did}")
def one(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    d = _mine(db, u, did); b = db.get(MB.MoneyBook, d.book_id); mine = MB.role(db, b, u.id) is not None
    return {**bill_json(d), "bookId": d.book_id if mine else None, "log": [{k: v for k, v in l.items() if k not in ("by", "key")} for l in d.log or []] if mine else [], "role": MB.role(db, b, u.id), "mail": mine and MB._on(db, u, "bizBillsMail")}

@router.get("/me/money-bills/{did}/pdf")
def pdf(did: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    d = _mine(db, u, did); return Response(render(db, d), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{(d.number or "draft").replace("/", "-")}.pdf"', "Cache-Control": "no-store"})

def render(db: Session, d: D) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import Image, SimpleDocTemplate, Spacer, Table, TableStyle
    from .invoice_pdf import _rs, _sheet
    _, T, head = _sheet(title_of(d) + (" (draft, not sent)" if d.state == "draft" else "")); se, to = d.seller or {}, d.to or {}; fill, ink = STYLES.get(se.get("style") or "plain", STYLES["plain"]); s = d.sums or {}
    block = lambda x, name: "\n".join(v for v in (name, x.get("address"), f"GSTIN {x['gstin']}" if x.get("gstin") else "", x.get("phone"), x.get("email")) if v)  # noqa: E731
    day = lambda v: dt.date.fromisoformat(v).strftime("%d %b %Y")  # noqa: E731
    src = db.get(D, d.ref) if d.ref else None; qty = lambda n: f"{n / 1000:g}"  # noqa: E731
    top = Table([[T(block(se, se.get("name", ""))), T("\n".join(v for v in (f"No. {d.number}" if d.number else "", f"Date {day(d.day)}", f"To pay by {day(d.due_day)}" if d.due_day else "", f"For {src.number}" if src and src.number else "", f"Place of supply {to['state']}" if to.get("state") and se.get("gstin") else "") if v))]], colWidths=[300, 200])
    rows = [["What", "HSN/SAC", "How many", "Price", "Less", "GST", "Amount"]] + [[T(l["what"]), l["code"], qty(l["qty"]), _rs(l["price"]), _rs(l["off"]) if l["off"] else "", f"{l['bps'] / 100:g}%" if l["bps"] else "", _rs(l["base"])] for l in d.lines or []]
    if s.get("tax"): rows.append(["Before GST", "", "", "", "", "", _rs(s["base"])])
    for r in s.get("rates") or []: rows += [[f"{k.upper()} {r['bps'] / (100 if k == 'igst' else 200):g}%", "", "", "", "", "", _rs(r[k])] for k in ("cgst", "sgst", "igst") if r[k]]
    rows.append(["Total", "", "", "", "", "", _rs(d.total)])
    if d.kind == "invoice" and (d.paid or d.back): rows += [*([["Refund notes", "", "", "", "", "", "-" + _rs(d.back)]] if d.back else []), *([["Paid", "", "", "", "", "", "-" + _rs(d.paid)]] if d.paid else []), ["Still to pay", "", "", "", "", "", _rs(left(d))]]
    g = Table(rows, colWidths=[170, 55, 50, 65, 50, 35, 75], repeatRows=1); g.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(fill)), ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(ink)), ("ALIGN", (2, 0), (-1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story = [head, top, Spacer(1, 8), T("To:\n" + block(to, to.get("name", ""))), Spacer(1, 10), g, Spacer(1, 10), *(T(v) for v in (d.note, se.get("terms"), se.get("words")) if v), Spacer(1, 12), T(f"Written by {se.get('name', '')}. LoopVib only made this file: it is not the seller and took no payment for it."), *_made_with(db, d, T)]
    if (logo := _logo(db, se.get("logo"))): im = Image(io.BytesIO(logo)); k = min(120 / im.imageWidth, 50 / im.imageHeight); im.drawWidth, im.drawHeight = im.imageWidth * k, im.imageHeight * k; im.hAlign = "LEFT"; story.insert(0, im)  # noqa: E702
    buf = io.BytesIO(); SimpleDocTemplate(buf, pagesize=A4, title=f"{title_of(d)} {d.number or ''}", author=se.get("name", "")).build(story); return buf.getvalue()

def _made_with(db: Session, d: D, T) -> list:
    """Idea 10 (owner yes 21 Dec, features.madeWithFooter, OFF; admin + per business owner): one small line at the foot of a shared bill
    with a link to LoopVib. Never in the seller's block, never as the seller's name."""
    import os
    from .realtime import feature
    b = db.get(MB.MoneyBook, d.book_id); who = db.get(M.User, b.owner_id) if b else None
    if not who or feature(db, who, "madeWithFooter") is not True: return []
    site = os.environ.get("SITE_URL", "").rstrip("/") or "https://vibeloop.app"
    return [T(f'Made with LoopVib: <link href="{site}/?from=bill">{site.split("//")[-1]}</link>')]

def _logo(db: Session, url: str | None) -> bytes | None:
    """The logo from our own storage. One that can't be read never holds up a bill."""
    if not url: return None
    try:
        import os
        from PIL import Image as Pic
        from . import routes_media as RM, storage
        name = url[7:].split("?")[0]; path = storage.inside(RM.MEDIA_DIR, name); raw = None
        if path and os.path.isfile(path):
            with open(path, "rb") as h: raw = h.read()
        elif storage.is_s3() and (got := storage.open_stream(name)): raw = b"".join(got[0])
        if not raw: return None
        im = Pic.open(io.BytesIO(raw)); im.thumbnail((600, 600)); out = io.BytesIO(); im.convert("RGB").save(out, "PNG"); return out.getvalue()
    except Exception: return None

@router.post("/me/money-bills/{did}/mail")
def mail(did: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """Sends the bill as a PDF to the address on it, through the admin's own mail service. At most 30 a day and the same bill three times."""
    from .providers import smtp
    d = _mine(db, u, did); b = db.get(MB.MoneyBook, d.book_id); to = (d.to or {}).get("email") or ""; cfg = smtp.config(db)
    if MB.role(db, b, u.id) not in BOSS or not MB._on(db, u, "bizBillsMail"): raise HTTPException(404, "Not available")
    if d.state == "draft": raise HTTPException(409, "Send the bill first, so that it has a number")
    if "@" not in to: raise HTTPException(400, "There is no e-mail address on this bill")
    if sum(l["what"] == "mailed" for l in d.log or []) >= 3: raise HTTPException(429, "This bill was e-mailed three times already")
    if not cfg: raise HTTPException(503, "E-mail isn't set up yet. Save the PDF and share it yourself")
    enforce_daily("billmail", u.id, cap=30); body = f"{title_of(d)} {d.number} from {d.seller.get('name', '')}: {PA.rupees(d.total)} rupees." + (f"\nTo pay by {d.due_day}." if d.kind == "invoice" and d.due_day else "") + f"\n\nThe file is attached. It was sent through LoopVib by {d.seller.get('name', '')}. Questions? Ask them directly."
    pdf_ = render(db, d); name = (d.number or "bill").replace("/", "-") + ".pdf"; subject = " ".join(f"{title_of(d)} {d.number} from {d.seller.get('name', '')}".split()); db.commit()      # nothing is held while the mail server is asked
    if not smtp.send_note(cfg, to=to, subject=subject, body=body, pdf=(name, pdf_)).get("ok"): raise HTTPException(502, "The e-mail didn't go out. Try again later, or save the PDF")
    d = db.scalar(select(D).where(D.id == did).with_for_update()); _log(d, "mailed", u); audit(db, u.handle, "bill.mailed", d.id); db.commit(); return {"sent": True}


def remind(db: Session) -> int:
    """An invoice whose day is over: the business is told once. The customer is only reminded when the business asks for it."""
    n = 0
    for d, b in db.execute(select(D, MB.MoneyBook).join(MB.MoneyBook, MB.MoneyBook.id == D.book_id).where(D.kind == "invoice", D.state == "sent", D.due_day != "", D.due_day < today(), D.told == 0, MB.MoneyBook.closed_at.is_(None)).limit(500).with_for_update(of=D, skip_locked=True)).all():
        who = db.get(M.User, b.owner_id)
        if not who or not MB._on(db, who, "bizBills"): continue
        d.told = 1; MB.tell(MB.bosses(db, b), b, b.name, f"{d.number} to {(d.to or {}).get('name', '')} is not paid yet: {PA.rupees(left(d))} rupees, due on {d.due_day}"); n += 1
    db.commit(); return n
