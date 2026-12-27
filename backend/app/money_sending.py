"""Sending money to stores and delivery people, the rest of it (switch shopSettle, OFF; 27 Dec, booking27 part 18). shop_pay.py stays the one place that works out and sends; this file adds:

  sending days   every day, on one weekday or on days of the month: for all stores, all delivery people, or one store. The days after delivery still count first.
  a hold         all money of one store or one delivery person waits, with a reason they can read. What they earned isn't changed.
  a correction   one line more or less on the next payment, always with a second person; it is a line of its own in the books.
  came back      the bank sent a payment back: the books turn it round, the orders are ready again, and the same reference can't be used twice.
  a question     the store or delivery person asks about a payment; staff answer it as a case (shop_cases, about = money).
  a statement    one payment, line by line, as a file.
Off: nothing new is shown and no new rule works. A hold, a correction or a question that is there already goes on to its end.

KV shoppayout: hold:{side}:{id} · fix:{side}:{id}:{no} · sent:{side}:{id}:{mark of the reference}      side = store | driver, id = the store or the person
  GET  /shop/stores/{id}/money/sent · GET …/money/statement?ref=&format=json|csv|xlsx|pdf · POST …/money/ask {text, ref, key}
  GET  /shop/driver/money/sent      · GET /shop/driver/money/statement?ref=&format=        · POST /shop/driver/money/ask {text, ref, key}"""
import datetime as dt
import hashlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, aliased
from . import makerchecker as MC, models as M, models_shop as S, shop_admin as SA, shop_papers as PA, shop_pay as SP
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

PART, NS, C, SE = "shopSettle", "shoppayout", S.ShopCase, S.ShopSettlement
SA.PARTS.setdefault(PART, ("Sending days, holds and questions", "Fixed days to send money, holds with a reason, corrections, payments that came back, questions.", "Money"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop15", "money", [SA.MASTER]))
router = APIRouter(tags=["shop-money"]); DAY, IST = 86_400_000, dt.timezone(dt.timedelta(hours=5, minutes=30))
WEEK = ("mon", "tue", "wed", "thu", "fri", "sat", "sun"); HOW = [["day", "Every day"], ["week", "One day a week"], ["month", "Days of the month"]]

def live(db: Session) -> bool: return SA.live(db, PART)


# ---------------------------------------------------------------- sending days
def read_days(how: str | None, on: str | None) -> dict | None:
    """{"how", "on"} as it is kept, or None for every day. Words that can't be read are refused, never guessed."""
    if how in (None, "", "day"): return None
    ws = [w.strip().lower() for w in str(on or "").replace("/", ",").split(",") if w.strip()]
    if how == "week":
        if len(ws) != 1 or ws[0][:3] not in WEEK or not (ws[0] == ws[0][:3] or ws[0].endswith("day")): raise HTTPException(422, "Write one day, like Mon")
        return {"how": how, "on": [WEEK.index(ws[0][:3])]}
    if how == "month":
        if not ws or len(ws) > 10 or not all(w.isascii() and w.isdigit() and 1 <= int(w) <= 31 for w in ws): raise HTTPException(422, "Write days of the month, like 1, 16")
        return {"how": how, "on": sorted({int(w) for w in ws})}
    raise HTTPException(422, "Choose every day, one day a week or days of the month")

def words(c: dict | None) -> str:
    if not c: return "Every day"
    return f"Every {('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')[c['on'][0]]}" if c["how"] == "week" else "On day " + ", ".join(map(str, c["on"])) + " of the month"

def next_day(c: dict | None, t: int) -> int:
    """The first moment at or after t that a sending day begins (India). A day of the month that isn't there (31 in June) is the month's last day."""
    if not c: return t
    d = dt.datetime.fromtimestamp(t / 1000, IST); x = d.date() + dt.timedelta(1 if d.time() != dt.time() else 0)
    for _ in range(64):
        last = (x.replace(day=28) + dt.timedelta(4)).replace(day=1) - dt.timedelta(1)
        if x.weekday() == c["on"][0] if c["how"] == "week" else x.day in {min(n, last.day) for n in c["on"]}: return int(dt.datetime.combine(x, dt.time(), IST).timestamp() * 1000)
        x += dt.timedelta(1)
    return t

def _rules(db: Session) -> dict: r = db.get(M.KV, ("shop", "sendon")); return r.value if r and isinstance(r.value, dict) else {}
def days_of(db: Session, side: str, store_id: str | None = None) -> dict | None:
    """This store's own days, else the days of its side. Off: every day, as before."""
    if not live(db): return None
    v = _rules(db); own = (v.get("own") or {}).get(store_id) if store_id else None
    return (own if own.get("how") != "day" else None) if own else v.get(side)

def fields(db: Session) -> list[dict]:
    """On the desk When money is sent."""
    if not live(db): return []
    v = _rules(db); on = lambda c: "" if not c else WEEK[c["on"][0]].title() if c["how"] == "week" else ", ".join(map(str, c["on"]))  # noqa: E731
    return [x for side, who in (("store", "Stores"), ("driver", "Delivery people")) for x in ({"key": f"{side}How", "name": f"{who}: sending days", "note": "Counted after the days above", "kind": "choice", "choices": HOW, "value": (v.get(side) or {}).get("how", "day")},
            {"key": f"{side}On", "name": f"{who}: on which day", "note": "Mon, or 1, 16. Every day: leave it empty", "kind": "text", "value": on(v.get(side))})]

def save_fields(db: Session, got: dict) -> None:
    if not got: return
    now = {f["key"]: f["value"] for f in fields(db)} | got; r = kv_lock(db, "shop", "sendon"); v = dict(r.value or {})
    for side in ("store", "driver"): v[side] = read_days(now.get(f"{side}How"), now.get(f"{side}On"))
    r.value = v

def own_days(db: Session, store_id: str, how: str, on: str) -> str:
    r = kv_lock(db, "shop", "sendon"); v = dict(r.value or {}); own = dict(v.get("own") or {})
    if how == "all": own.pop(store_id, None)
    else: own[store_id] = read_days(how, on) or {"how": "day", "on": []}
    r.value = {**v, "own": own}; return "As for all stores" if how == "all" else words(read_days(how, on))


# ---------------------------------------------------------------- a hold on everything of one store or one delivery person
def _key(what: str, side: str, who: str, more: str = "") -> str: return f"{what}:{side}:{who}" + (f":{more}" if more else "")
def held(db: Session, side: str, who: str) -> dict | None:
    r = db.get(M.KV, (NS, _key("hold", side, who))); return r.value if r and (r.value or {}).get("on") else None

def hold_money(db: Session, side: str, who: str, on: bool, why: str, by: str) -> str:
    SP.lock(db, f"{'send' if side == 'store' else 'senddriver'}:{who}"); r = kv_lock(db, NS, _key("hold", side, who)); v = dict(r.value or {})
    if bool(v.get("on")) == on: raise HTTPException(409, "It is held already" if on else "It isn't held")
    now = M.now_ms(); r.value = {"on": on, "why": why[:300], "at": now, "log": [*(v.get("log") or [])[-19:], {"on": on, "why": why[:300], "by": by, "at": now}]}
    if u := _person(db, side, who): _tell(db, side, who, u, "Your money waits" if on else "Your money goes on", why[:250] if on else "It is sent on the next sending day")
    return "Held. They read your reason" if on else "Not held any more"

def _person(db: Session, side: str, who: str) -> str | None:
    if side == "driver": return who if db.get(M.User, who) else None
    s = db.get(S.ShopStore, who); return s.owner_id if s else None

def _tell(db: Session, side: str, who: str, uid: str, title: str, body: str) -> None:
    db.add(M.Notice(user_id=uid, kind="payment", title=title[:120], body=body[:300], route="ShopStoreMoney" if side == "store" else "ShopDriverMoney", params={"id": who} if side == "store" else {}))


# ---------------------------------------------------------------- corrections: a line more or less on the next payment
def fixes(db: Session, side: str, who: str, lock: bool = False) -> list[M.KV]:
    """Corrections that weren't sent yet."""
    q = select(M.KV).where(M.KV.ns == NS, M.KV.key.like(_key("fix", side, who).replace("_", r"\_") + ":%", escape="\\")).order_by(M.KV.key)
    return [r for r in db.scalars(q.with_for_update().execution_options(populate_existing=True) if lock else q) if not r.value.get("sent")]

def fix(db: Session, side: str, who: str, n: int, why: str, no: str, asked: str, by: str) -> int:
    """Two people said yes. One line in the books: LoopVib's cost against what we owe them. The same number twice is written once."""
    SP.lock(db, f"{'send' if side == 'store' else 'senddriver'}:{who}"); r = kv_lock(db, NS, _key("fix", side, who, no))
    if r.value: return r.value["n"]
    if not n: raise HTTPException(422, "Write an amount")
    r.value = {"n": n, "why": why[:300], "asked": asked, "by": by, "at": M.now_ms(), "sent": None}
    SP.post(db, "shop_fix", [("adjustments_expense", None, n), ("shop_payable" if side == "store" else "driver_payable", who, -n)], f"shopfix:{no}", who, why[:150], False, by)
    if u := _person(db, side, who): _tell(db, side, who, u, "A correction on your money", f"₹{PA.rupees(abs(n))} {'more' if n > 0 else 'less'} on the next payment. {why[:180]}")
    db.flush(); return n


# ---------------------------------------------------------------- what went out, and what came back
def _mark(ref: str) -> str: return hashlib.sha256(ref.strip().encode()).hexdigest()[:16]
def sent_row(db: Session, side: str, who: str, ref: str, lock: bool = False) -> M.KV | None: return db.get(M.KV, (NS, _key("sent", side, who, _mark(ref))), **({"with_for_update": True, "populate_existing": True} if lock else {}))

def keep(db: Session, side: str, who: str, ref: str, by: str, rows: list, fs: list[M.KV], online: int, test: bool) -> None:
    """Called by send() and send_driver(), in the same transaction. rows: [id, paise, more...]."""
    db.add(M.KV(ns=NS, key=_key("sent", side, who, _mark(ref)), value={"ref": ref, "n": sum(r[1] for r in rows) + sum(f.value["n"] for f in fs), "at": M.now_ms(), "by": by, "rows": rows, "fixes": [[f.key, f.value["n"], f.value["why"]] for f in fs], "online": online, "test": test, "state": "sent"}))
    for f in fs: f.value = {**f.value, "sent": ref}

def came_back(db: Session, side: str, who: str, ref: str, why: str, by: str) -> int:
    """The bank gave a payment back. Counter-entries only: the first entry stays, and everything in it is ready to be sent again with another reference."""
    SP.lock(db, f"{'send' if side == 'store' else 'senddriver'}:{who}"); r = sent_row(db, side, who, ref, True); now = M.now_ms()
    if not r: raise HTTPException(404, "No payment with this reference is written down here")
    v = r.value
    if v["state"] != "sent": raise HTTPException(409, "It is written down already that this came back")
    more = sum(x[1] for x in v["fixes"])
    if side == "store":
        for i, n, *_ in v["rows"]:
            x = db.get(SE, i, with_for_update=True, populate_existing=True)
            if x: x.sums = {**x.sums, "sent": x.sums.get("sent", 0) - n, "backAt": now}; x.amount += n; x.ref = ""; x.state = "held" if x.state == "held" else "ready"
        SP.post(db, "shop_payout_back", [(SP.OWED_TO, who, -v["n"]), ("gateway_clearing", None, v["online"]), ("bank", None, v["n"] - v["online"])], f"shopback:{who}:{_mark(ref)}", who, ref, v["test"], by)
    else:
        for i, n, till, k, *acc in v["rows"]: SP.post(db, "shop_job_back", [("driver_payable", who, -n) if acc[:1] == ["driver_payable"] else (SP.CARRY, None, -n), (till, None, n)], f"shopjobback:{i}:{k}", who, ref, v["test"], by)
        if more: SP.post(db, "shop_fix_back", [("driver_payable", who, -more), ("bank", None, more)], f"shopfixback:{who}:{_mark(ref)}", who, ref, False, by)
    for key, *_ in v["fixes"]:
        if f := db.get(M.KV, (NS, key), with_for_update=True, populate_existing=True): f.value = {**f.value, "sent": None}
    r.value = {**v, "state": "back", "backAt": now, "backWhy": why[:300], "backBy": by}
    if u := _person(db, side, who): db.add(M.Notice(user_id=u, kind="payment", title="A payment to you came back", body=f"₹{PA.rupees(v['n'])}, reference {ref}. Look at your bank account or UPI ID, then we send it again.", route="PayoutDetails"))
    db.flush(); return v["n"]

def book_issues(db: Session) -> list[dict]:
    """Daily check: what the books owe each store and each delivery person, against their orders, jobs and corrections that weren't sent yet."""
    from .journal import balances
    from .models_shop_drivers import ShopJob as J
    from .journal import JournalEntry as E
    X = aliased(E); b = balances(db, include_test=True, party=True); owe: dict = {("shop_payable", s): int(n or 0) for s, n in db.execute(select(SE.store_id, func.sum(SE.amount)).group_by(SE.store_id))}
    out = exists().where(X.idem == "shopjob:" + J.id).correlate(J); again = turns(db)
    for d, i, n, gone in db.execute(select(J.driver_id, J.id, J.pay_paise, out).join(E, E.idem == "shopearn:" + J.id).where(or_(~out, J.id.in_(list(again) or [""])))):
        if gone and db.scalar(select(E.id).where(E.idem == f"shopjob:{i}:{again[i]}")): continue      # sent once more after it came back
        k = ("driver_payable", d); owe[k] = owe.get(k, 0) + int(n or 0)
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("fix:%"))):
        if r.value and not r.value.get("sent"): _, side, who, *_ = r.key.split(":"); k = ("shop_payable" if side == "store" else "driver_payable", who); owe[k] = owe.get(k, 0) + r.value["n"]
    have = {k: -v for k, v in b.items() if k[0] in ("shop_payable", "driver_payable")}
    return [{"kind": "store_books_differ" if a == "shop_payable" else "driver_books_differ", "severity": "error", "orderId": None, "ref": p, "detail": f"{'Store' if a == 'shop_payable' else 'Delivery person'} {p}: the books owe {have.get((a, p), 0)}, the orders and corrections {owe.get((a, p), 0)}"}
            for a, p in sorted(set(have) | set(owe)) if have.get((a, p), 0) != owe.get((a, p), 0)]

def turns(db: Session, uid: str | None = None) -> dict[str, int]:
    """How often the pay of a job came back (job -> times)."""
    from .journal import JournalEntry as E
    out: dict = {}
    for i in db.scalars(select(E.idem).where(E.kind == "shop_job_back", *([E.ref == uid] if uid else []))): j = i.split(":")[1]; out[j] = out.get(j, 0) + 1
    return out


# ---------------------------------------------------------------- for the store and the delivery person
def sends(db: Session, side: str, who: str, most: int = 60) -> list[dict]:
    """Every payment that went out, newest first. From the books, so also those from before this part."""
    from .journal import JournalEntry as E, JournalLine as L
    kinds = ("shop_payout",) if side == "store" else ("shop_job_pay", "shop_fix_pay")
    kept = {r.value["ref"]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(_key("sent", side, who).replace("_", r"\_") + ":%", escape="\\")))}
    rows = db.execute(select(E.memo, func.max(E.at), -func.sum(L.amount)).join(L, L.entry_id == E.id).where(E.kind.in_(kinds), E.ref == who, L.account.in_(("bank", "gateway_clearing"))).group_by(E.memo).order_by(func.max(E.at).desc()).limit(most)).all()
    return [{"ref": m, "at": int(t), "amount": int(n), "state": kept.get(m, {}).get("state", "sent"), "backAt": kept.get(m, {}).get("backAt")} for m, t, n in rows]

def statement(db: Session, side: str, who: str, ref: str) -> dict:
    """One payment line by line, ready for a file."""
    r = sent_row(db, side, who, ref); v = r.value if r else None; lines: list = []
    if side == "store":
        have = {i: n for i, n, *_ in v["rows"]} if v else {x.id: x.sums.get("sent", 0) for x in db.scalars(select(SE).where(SE.store_id == who, SE.ref == ref))}
        for x, no in db.execute(select(SE, S.ShopOrder.number).join(S.ShopOrderPart, S.ShopOrderPart.id == SE.part_id).join(S.ShopOrder, S.ShopOrder.id == S.ShopOrderPart.order_id).where(SE.id.in_(have or [""]), SE.store_id == who).order_by(SE.at)): lines.append([_day(x.at), no, PA.rupees(have[x.id])])
        n = sum(have.values())
    else:
        have = {i: n for i, n, *_ in v["rows"]} if v else {x["id"]: x["earned"] for x in SP.driver_rows(db, who, 0, M.now_ms() + 1) if x["reference"] == ref}
        from .models_shop_drivers import ShopJob as J
        for i, t in db.execute(select(J.id, J.over_at).where(J.id.in_(have or [""]), J.driver_id == who).order_by(J.over_at)): lines.append([_day(t or 0), i[-8:].upper(), PA.rupees(have[i])])
        n = sum(have.values())
    if not have and not (v and v["fixes"]): raise HTTPException(404, "No payment with this reference")
    for _k, m, why in (v or {}).get("fixes", []): lines.append(["", PA.csv_safe.cell(f"Correction: {why}"), PA.rupees(m)]); n += m
    return {"title": f"Payment {PA.csv_safe.cell(ref)}", "header": ["Day", "Order" if side == "store" else "Job", "₹"], "rows": lines, "total": ["Total", "", PA.rupees(n)], **({"below": [f"This payment came back on {_day(v['backAt'])}."]} if v and v["state"] == "back" else {})}
def _day(t: int) -> str: return dt.datetime.fromtimestamp(t / 1000, IST).strftime("%d %b %Y") if t else ""

def ask_json(c: C) -> dict:
    a = next((x for x in reversed(c.steps or []) if x["what"] == "answered"), None)
    return {"id": c.id, "ref": (c.steps or [{}])[0].get("ref") or "", "text": c.reason, "state": c.state, "at": c.at, "answer": a["why"] if a else "", "answeredAt": a["at"] if a else None}
def asks(db: Session, side: str, who: str) -> list[dict]:
    return [ask_json(c) for c in db.scalars(select(C).where(C.about == "money", C.about_id == who).order_by(C.at.desc()).limit(50)) if (c.steps or [{}])[0].get("side") == side]

class AskIn(BaseModel): text: str = Field(min_length=5, max_length=500); ref: str = Field("", max_length=80); key: str = Field(min_length=8, max_length=60)

def ask(db: Session, u: M.User, side: str, who: str, b: AskIn) -> dict:
    if not live(db): raise HTTPException(404, "Not found")
    text, ref = b.text.strip(), b.ref.strip(); SP.lock(db, f"moneyask:{who}"); have = [c for c in db.scalars(select(C).where(C.about == "money", C.about_id == who).order_by(C.at.desc()).limit(200))]
    if same := next((c for c in have if c.steps[0].get("key") == b.key), None): return ask_json(same)
    if len(text) < 5: raise HTTPException(422, "Tell us what you want to know")
    if ref and ref not in {x["ref"] for x in sends(db, side, who, 1000)}: raise HTTPException(404, "No payment with this reference")
    if sum(c.state == "asked" for c in have) >= 5: raise HTTPException(409, "Five questions are open. Wait for an answer first")
    now = M.now_ms(); c = C(about="money", about_id=who, person_id=u.id, reason=text, proof=[], answer="", state="asked", at=now, steps=[{"what": "opened", "kind": "question", "by": u.id, "at": now, "side": side, "ref": ref, "key": b.key}]); db.add(c); db.flush()
    audit(db, u.handle, "shop.money.ask", c.id); return ask_json(c)

def _all(db: Session, side: str, who: str) -> dict:
    h = held(db, side, who); on = live(db)
    return {"on": on, "sends": sends(db, side, who), "hold": {"why": h["why"], "at": h["at"]} if h else None, "corrections": [{"amount": f.value["n"], "why": f.value["why"], "at": f.value["at"]} for f in fixes(db, side, who)], "days": words(days_of(db, side, who if side == "store" else None)) if on else None,
            "asks": asks(db, side, who), "bank": SP.bank_ok(db, _person(db, side, who) or "")}
def _store(db: Session, u: M.User, sid: str) -> None:
    from .shop_base import store_of
    store_of(db, u, sid, "accounts")
Fmt = Literal["json", "csv", "xlsx", "pdf", "png"]

@router.get("/shop/stores/{sid}/money/sent")
def store_sent(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): _store(db, u, sid); return _all(db, "store", sid)
@router.get("/shop/stores/{sid}/money/statement")
def store_statement(sid: str, ref: str = Query(..., min_length=1, max_length=80), format: Fmt = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)): _store(db, u, sid); return SP.file_of(statement(db, "store", sid, ref), format, f"payment-{_mark(ref)}")
@router.post("/shop/stores/{sid}/money/ask")
def store_ask(sid: str, b: AskIn, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)): _store(db, u, sid); out = ask(db, u, "store", sid, b); db.commit(); return out
@router.get("/shop/driver/money/sent")
def driver_sent(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _all(db, "driver", u.id)
@router.get("/shop/driver/money/statement")
def driver_statement(ref: str = Query(..., min_length=1, max_length=80), format: Fmt = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)): return SP.file_of(statement(db, "driver", u.id, ref), format, f"payment-{_mark(ref)}")
@router.post("/shop/driver/money/ask")
def driver_ask(b: AskIn, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)): out = ask(db, u, "driver", u.id, b); db.commit(); return out


def erase(db: Session, uid: str) -> None:
    """Somebody leaves: the words of their questions go, and a hold on their delivery money. What was sent, came back or was corrected is a money record and stays, with the number only."""
    for c in db.scalars(select(C).where(C.about == "money", C.person_id == uid)): c.reason = ""; c.notes = None; c.state = "refused" if c.state == "asked" else c.state
    if r := db.get(M.KV, (NS, _key("hold", "driver", uid))): db.delete(r)


# ---------------------------------------------------------------- on the two desks Money to stores and Money to delivery people
def facts(db: Session, side: str, who: str) -> list:
    out = []
    if h := held(db, side, who): out.append(["All money is held", h["why"], {"at": h["at"]}])
    out += [["Correction on the next payment", f.value["why"], {"paise": f.value["n"]}] for f in fixes(db, side, who)]
    if live(db): out.append(["Sending days", "", words(days_of(db, side, who if side == "store" else None))])
    return out

def acts(db: Session, side: str, who: str) -> list[dict]:
    on, h = live(db), held(db, side, who); out = []
    if h: out.append({"key": "go", "name": "Stop holding all money"})
    if not on: return out
    if not h: out.append({"key": "stop", "name": "Hold all money", "note": "They read your reason. What they earned stays theirs", "danger": True})
    out.append({"key": "fix", "name": "Correct an amount", "note": "Not for a penalty. A second person says yes, and they read your reason", "fields": [{"key": "way", "name": "More or less", "kind": "choice", "choices": [["more", "They get more"], ["less", "They get less"]], "value": None, "must": True}, {"key": "amount", "name": "How much", "kind": "paise", "value": None, "must": True}]})
    if went := [x for x in sends(db, side, who) if x["state"] == "sent" and sent_row(db, side, who, x["ref"])]:
        out.append({"key": "back", "name": "A payment came back", "note": "The bank gave it back. It is ready to be sent again", "fields": [{"key": "ref", "name": "Which payment", "kind": "choice", "choices": [[x["ref"], f"{x['ref']}, ₹{PA.rupees(x['amount'])}"] for x in went], "value": None, "must": True}]})
    if side == "store": out.append({"key": "days", "name": "Own sending days", "fields": [{"key": "how", "name": "How often", "kind": "choice", "choices": [["all", "As for all stores"], *HOW], "value": None, "must": True}, {"key": "on", "name": "On which day", "note": "Mon, or 1, 16", "kind": "text", "value": None}]})
    return out

def act(db: Session, a: M.User, side: str, who: str, action: str, reason: str, v: dict):
    """None: not one of these."""
    if action in ("stop", "go"): return {"said": hold_money(db, side, who, action == "stop", reason, a.handle)}
    if action == "days" and side == "store": return {"said": own_days(db, who, str(v.get("how") or ""), str(v.get("on") or ""))}
    if action == "back":
        ref = str(v.get("ref") or ""); r = sent_row(db, side, who, ref); n = r.value["n"] if r else 0
        if not r or r.value["state"] != "sent": raise HTTPException(409, "Choose the payment that came back")
        if g := MC.gate(db, a, "payout_paid", "shop.moneyback", {"side": side, "who": who, "ref": ref, "reason": reason}, n, f"₹{PA.rupees(n)}, reference {ref}, came back from the bank. {reason}"): return g
        return {"said": f"₹{PA.rupees(came_back(db, side, who, ref, reason, a.handle))} is ready to be sent again"}
    if action == "fix":
        n = v.get("amount"); n = int(n) if isinstance(n, (int, float)) and not isinstance(n, bool) and n == int(n) else 0
        if v.get("way") not in ("more", "less") or not 0 < n <= 100_000_000: raise HTTPException(422, "Choose more or less, and write the amount")
        n = n if v["way"] == "more" else -n
        if _person(db, side, who) == a.id: raise HTTPException(403, "Somebody else must do this one")
        return MC.gate(db, a, "adjustment", "shop.moneyfix", {"side": side, "who": who, "n": n, "no": M.nid("fix"), "reason": reason, "by": a.handle}, n, f"₹{PA.rupees(abs(n))} {'more' if n > 0 else 'less'} for {'a store' if side == 'store' else 'a delivery person'}. {reason}", always=True)
    return None

@MC.register("shop.moneyback")
def _back_yes(db, p, approver):
    n = came_back(db, p["side"], p["who"], p["ref"], p["reason"], approver.handle); audit(db, approver.handle, "shop.money.back", f"{p['who']}: {p['reason']}"); db.commit(); return {"back": n}
@MC.register("shop.moneyfix")
def _fix_yes(db, p, approver):
    if _person(db, p["side"], p["who"]) == approver.id: raise HTTPException(403, "Somebody else must decide this one")
    n = fix(db, p["side"], p["who"], p["n"], p["reason"], p["no"], p["by"], approver.handle); audit(db, approver.handle, "shop.money.fix", f"{p['who']}: {p['reason']}"); db.commit(); return {"corrected": n}
MC.LOOK["shop.moneyback"] = "Money to stores or to delivery people: is this payment marked as come back? Never write it down twice."
MC.LOOK["shop.moneyfix"] = "Money to stores or to delivery people: is the correction there? Its number makes a second one impossible."


# ---------------------------------------------------------------- questions: staff
SAY = {"asked": "Open", "solved": "Answered", "refused": "Closed, nothing to change"}
def _open(db: Session) -> bool: return db.scalar(select(C.id).where(C.about == "money", C.state == "asked").limit(1)) is not None

@SA.desk("money-asks", "Questions about payments", area="shop_money", group="Money", part=PART, by_place=False, busy=_open)
def _asks(db, a, q):
    s = select(C).where(C.about == "money", C.state != "asked" if q.tab == "done" else C.state == "asked", *([C.agent_id == a.id] if q.tab == "mine" else []), *([C.reason.icontains(q.q, autoescape=True) | (C.id == q.q)] if q.q else [])).order_by(C.at.desc() if q.tab == "done" else C.at)
    off = int(q.after) if q.after.isdigit() else 0; cs = list(db.scalars(s.offset(off).limit(q.limit + 1))); who = _staff_names(db, cs)
    return {"head": ["Who", "Question", "Payment", "Who has it", "State", "Since"], "tabs": [["", "Open"], ["mine", "Mine"], ["done", "Closed"]], "next": str(off + q.limit) if len(cs) > q.limit else None,
            "rows": [{"id": c.id, "cells": [_name(db, c), c.reason[:80], c.steps[0].get("ref") or "", who.get(c.agent_id, "Nobody yet"), SAY.get(c.state, c.state), {"at": c.at}]} for c in cs[:q.limit]]}
def _name(db: Session, c: C) -> str:
    if c.steps[0].get("side") == "store": s = db.get(S.ShopStore, c.about_id); return s.name if s else "Store left"
    u = db.get(M.User, c.about_id); return u.handle if u else "Left LoopVib"
def _staff_names(db: Session, cs: list) -> dict: return dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_({i for c in cs for i in (c.agent_id, *(x["by"] for x in c.steps or []), *(n["by"] for n in c.notes or [])) if i} or {""}))).all())

@SA.one("money-asks")
def _ask_one(db, a, rid):
    c = db.get(C, rid)
    if not c or c.about != "money": return None
    who = _staff_names(db, [c]); st = c.steps[0]; row = sent_row(db, st["side"], c.about_id, st["ref"]) if st.get("ref") else None; say = {"opened": "Asked", "taken": "Taken", "answered": "Answered"}
    return {"title": _name(db, c), "tags": [SAY.get(c.state, c.state)], "place": {}, "facts": [["Question", "", c.reason], ["Payment", "", st.get("ref") or "Not about one payment"], *([["Amount", "", {"paise": row.value["n"]}]] if row else []), ["Who has it", "", who.get(c.agent_id, "Nobody yet")], *([["Note for staff only", who.get(n["by"], "Left"), n["text"]] for n in c.notes or []])],
            "table": {"head": ["Step", "Who", "When", "Words"], "rows": [[say.get(x["what"], x["what"]), who.get(x["by"], "Left"), {"at": x["at"]}, x.get("why", "")] for x in c.steps]},
            "actions": [] if c.state != "asked" or c.person_id == a.id else [*([{"key": "take", "name": "I take it"}] if c.agent_id != a.id else []), {"key": "note", "name": "Write a note", "note": "Only staff read it", "fields": [{"key": "text", "name": "Note", "kind": "text", "value": None, "must": True}]},
                        {"key": "yes", "name": "Answer and close", "note": "They read the reason you write. To change an amount, use Money to stores or Money to delivery people"}, {"key": "no", "name": "Close, nothing to change", "note": "They read the reason you write"}]}

@SA.act("money-asks")
def _ask_act(db, a, rid, action, reason, v):
    c = db.get(C, rid, with_for_update=True, populate_existing=True); now = M.now_ms()
    if c.state != "asked": raise HTTPException(409, "It is closed already")
    if action == "take": c.agent_id = a.id; c.steps = [*c.steps, {"what": "taken", "by": a.id, "at": now}]; return {"said": "It is yours"}
    if action == "note":
        t = str(v.get("text") or "").strip()[:500]
        if len(t) < 2: raise HTTPException(422, "Write a note")
        c.notes = [*(c.notes or [])[-49:], {"by": a.id, "at": now, "text": t}]; return {"said": "Written down for staff"}
    c.agent_id = c.agent_id or a.id; c.state = "solved" if action == "yes" else "refused"; c.decided_by, c.decided_at = a.id, now; c.steps = [*c.steps, {"what": "answered", "by": a.id, "at": now, "why": reason}]
    _tell(db, c.steps[0]["side"], c.about_id, c.person_id, "An answer about your money", reason[:250]); return {"said": "Answered"}
