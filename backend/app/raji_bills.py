"""RAJI finds a person's own bills, by text or voice (owner, 17 Dec: REST_23 section Z3 point 6; switch rajiBills OFF). Fixed rules, no model.

"show my bill for the tea shop"   the newest bill with those words, with a button that opens it; more than one: the list with those words
"how much did I pay this month"   the sum of what was paid, and apart from it what came back
"send this bill to Meena"         opens the bill's own Send page. The person picks the chat and taps Send there; RAJI sends nothing and never sees a chat or a contact

It reads only the Transactions list of this person (rows(), vibeloop9) and keeps nothing. It never pays, refunds or asks for a payment. What was paid may be told also while payments are off."""
import datetime as dt
import re
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META
from fastapi import APIRouter, Depends, HTTPException
from .db import get_db
from .security import current_user
router = APIRouter(tags=["raji"])

BASE["features"].setdefault("rajiBills", False); META["rajiBills"] = ("rji", "vibeloop3", "low", ["rji"])
LIST = "transactions"      # the switch of that list (vibeloop9); its own part registers it
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MOST = 500
MONTHS = "january february march april may june july august september october november december".split()
BILL = r"(?:bills?|receipts?|invoices?)"
SHOW = re.compile(r"\b(?:show|find|open|see|get|where(?:'s| is| are)|give me)\b.{0,12}\b(?:my|the|all|this|last)?\s?" + BILL + r"\b(?:\s+(?:for|from|of|about)\s+(?:the |my )?(.{2,60}))?", re.I)
SHOW2 = re.compile(r"\b(?:show|find|open)\b\s+(?:me )?(?:my|the)\s+(.{2,40}?)\s+" + BILL + r"\b", re.I)
SUM = re.compile(r"\bhow much\b.{0,12}\b(?:did i|have i|i)\b.{0,8}\b(?:pay|paid|spend|spent)\b(?:\s+(?:for|on|to)\s+(?:the |my )?(.{2,40}?))?(?=\s+(?:this|last|in|today|yesterday)\b|\W*$)", re.I)
SEND = re.compile(r"\b(?:send|share|forward)\b\s+(?:this|that|the|my|last)?\s*(?:(.{2,40}?)\s+)?" + BILL + r"\s+(?:to|with)\s+(.{2,40}?)\W*$", re.I)
EMPTY = {"this", "that", "last", "my", "the", "all", "me", "new", "month", "year", "this month", "last month", "today", "yesterday"}


def rs(p: int) -> str:
    """₹1,24,050 or ₹449.50: Indian grouping, paise with two figures or not at all."""
    from .raji_basics import show
    from decimal import Decimal
    t = "₹" + show(Decimal(p) / 100); return t + "0" if re.search(r"\.\d$", t) else t

def when(q: str, today: dt.date) -> tuple[str, str] | None:
    """(month "2026-12", its words) the person named, or None. A month without a year is the last one that has begun."""
    low = q.lower(); last = (today.replace(day=1) - dt.timedelta(days=1))
    if re.search(r"\blast month\b", low): return last.strftime("%Y-%m"), "last month"
    if re.search(r"\bthis month\b", low): return today.strftime("%Y-%m"), "this month"
    for i, m in enumerate(MONTHS, 1):
        if x := re.search(rf"\b(?:in|of|for|from)\s+{m}\b(?:\s+(20\d\d))?", low):
            y = int(x[1]) if x[1] else today.year - (i > today.month); return f"{y}-{i:02d}", f"in {m.title()} {y}"
    return None

def words(s: str | None) -> str:
    """The name in the question, without the month and the small words round it."""
    s = re.sub(r"\b(?:this|last) month\b|\b(?:in|of|for|from)\s+(?:" + "|".join(MONTHS) + r")\b(?:\s+20\d\d)?|\bplease\b", " ", s or "", flags=re.I); s = " ".join(s.split()).strip(" .?!,'\"").lower()
    return "" if s in EMPTY else s

def rows(db: Session, u: M.User, month: str | None) -> list[dict] | None:
    """The person's own list, newest first; None: that part isn't here or is off for them."""
    from .config_resolver import resolve
    from .raji_paywords import part
    f = part("transactions", "mine"); return f(db, u, month, MOST) if f and resolve(db, u)["features"].get(LIST) is True else None

def _hit(name: str, r: dict) -> bool:
    text = f"{r['what']} {r['kind']}".lower(); return all(w in text for w in re.findall(r"\w+", name))

def bill_answer(db: Session, u: M.User, q: str, today: dt.date | None = None) -> dict | None:
    """{say, open, params} or None when it isn't such a question, or the part is off."""
    from .realtime import feature
    today = today or dt.datetime.now(IST).date(); send, total = SEND.search(q), SUM.search(q); show = None if send or total else SHOW.search(q) or SHOW2.search(q)
    if not (send or total or show) or feature(db, u, "rajiBills") is not True: return None
    month = when(q, today); out = lambda say, go=None, params=None: {"kind": "part", "say": say, "open": go, **({"params": params} if params else {})}
    if total and not month: month = (today.strftime("%Y-%m"), "this month")
    got = rows(db, u, month[0] if month else None)
    if got is None: return None
    full = len(got) >= MOST; got = [r for r in got if not r.get("test")]; name = words((total or send or show)[1]); mine = [r for r in got if not name or _hit(name, r)]; about = f" for {name}" if name else ""; at = f" {month[1]}" if month else ""
    if total:
        money = [r for r in mine if r["amount"] is not None and not r.get("credits") and r.get("currency", "INR") == "INR"]; back = sum(r["amount"] for r in money if r["id"].startswith("back:"))      # money that came back has its own line
        paid = [r for r in money if r["state"] in ("paid", "refunded") and not r["id"].startswith("back:")]; most = "at least " if full else ""
        if not paid: return out(f"I see no payment{about}{at} in your list.", "Transactions", {"month": month[0]})
        return out(f"You paid {most}{rs(sum(r['amount'] for r in paid))}{about}{at}, in {len(paid)} payment{'s' if len(paid) != 1 else ''}." + (f" {rs(back)} came back." if back else ""), "Transactions", {"month": month[0]})
    bills = [r for r in mine if r.get("hasBill")]
    if not bills: return out(f"I can't find a bill{about}{at} in your list.", "Transactions")
    b = bills[0]; line = f"{b['what']}, " + (f"{rs(b['amount'])}, " if b["amount"] is not None else "") + f"{dt.datetime.fromtimestamp(b['at'] / 1000, IST).strftime('%d-%m-%Y')}"
    if send:
        if len(bills) > 1 and name: return out(f"I found {len(bills)} bills{about}. Open the one you mean and tap Send.", "Transactions", {"q": name})
        return out(f"Here is the bill: {line}. Pick the chat and tap Send. I don't send it myself.", "BillSend", {"id": b["id"], "q": send[2].strip()[:40]})
    if len(bills) > 1 and (name or month): return out(f"I found {len(bills)} bills{about}{at}. The newest: {line}.", "Transactions", {"q": name, **({"month": month[0]} if month else {})})
    return out(f"Your {'newest ' if len(bills) > 1 else ''}bill{about}: {line}.", "Transaction", {"id": b["id"]})



# ---- bill due dates (owner's yes 21 Dec, idea "bill due radar"; switch rajiBillDue OFF): from the person's own paid list only, no other app. ----
BASE["features"].setdefault("rajiBillDue", False); META["rajiBillDue"] = ("rji", "vibeloop10", "normal", ["rji", "rajiBills"])

def due_soon(rs_: list[dict], now: int, days: int = 30) -> list[dict]:
    """A payee paid in 2+ different months, on about the same day: its next date is guessed one month after the last payment. Said as a guess."""
    by: dict[str, list[int]] = {}
    for r in rs_:
        if r.get("state") not in ("paid", "done", "success") or r.get("test"): continue
        k = " ".join(re.findall(r"[a-z]+", (r.get("what") or "").lower())[:4])
        if k: by.setdefault(k, []).append(int(r["at"]))
    out = []
    for k, ats in by.items():
        ats.sort(); months = {dt.datetime.fromtimestamp(a / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m") for a in ats}
        if len(months) < 2: continue
        gaps = [b - a for a, b in zip(ats, ats[1:]) if b - a > 20 * 86_400_000]
        if not gaps or any(not 25 * 86_400_000 <= g <= 35 * 86_400_000 for g in gaps[-2:]): continue
        nxt = ats[-1] + round(sum(gaps[-2:]) / len(gaps[-2:]))
        if now - 3 * 86_400_000 <= nxt <= now + days * 86_400_000: out.append({"what": k, "about": nxt, "last": ats[-1], "times": len(ats)})
    return sorted(out, key=lambda x: x["about"])

@router.get("/raji/bills/due")
def bills_due(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rajiBillDue") is not True: raise HTTPException(404, "Not available")
    rs_ = rows(db, u, None)
    if rs_ is None: raise HTTPException(404, "Not available")
    return {"due": due_soon(rs_, M.now_ms()), "note": "A guess from what you paid before. Check the real bill."}
