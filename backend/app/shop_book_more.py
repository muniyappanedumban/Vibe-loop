"""What shop_book.py asks for more (owner's list, 27 Dec: sections 5, 8, 14, 23, 47). Bookings stay in shop_bookings; prices come from shop_money, payments from create_order and mark_paid.

  bookRules   least and most people, the step of the times, same day or not, the last moment to book and to call off, missed visits, the store's own conditions, full times shown as full
              The admin's number (All times, "Table booking") counts for everyone, a place or one store; a store may be stricter in its own settings, never looser
  bookFee     a fee for a booking, always the whole of it. The price is a rule of kind table_fee under Shop, Fees: by store, place, date and hour. No rule or an empty one: nothing is asked
              The store says yes first (or its free times do), then the place is kept while the person pays (state "pay"), and only mark_paid turns it into a booking
  bookAgain   as last time: the people and the hour of the last visit, at the next free day. Only a proposal: free places, conditions and price are shown before the yes
  bookDays    the store's day and week, and its numbers on the first page
  POST /shop/stores/{id}/booking/quote {service, at, people, marks?, table?, code?}      everything before the yes; `seen` comes back with the booking
  POST /shop/booking/{bid}/pay          the payment page of a kept booking; the same one again after a double tap
  GET  /shop/stores/{id}/booking/again · GET /shop/booking/again      as last time, here · the stores I was at
  GET  /shop/stores/{id}/booking/days?from=&days=                      the store's days
Switched OFF: no new fee and no new rule; a booking keeps what it was made with, also the way to pay and the money back."""
import hashlib, json
from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_book as BK, shop_money as MO, shop_papers as PA, shop_tables as TB
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import audit, current_user
from .shop_print import anywhere, store_for, tell
from .shop_times import TIMES, rule

RULES, FEE, AGAIN, DAYS = "bookRules", "bookFee", "bookAgain", "bookDays"; KIND, FEE_RULE = "booking", "table_fee"; R = S.ShopBooking
for _k, _v, _lvl, _n in ((RULES, ("Booking rules", "How many people, how early, how late and what happens when somebody doesn't come. Shown before the yes.", "Ways to buy"), "normal", []),
                         (FEE, ("Booking fee", "A booking may cost a fee, set in Shop, Fees. It is paid in full before the place is kept.", "Money"), "high", ["money"]),
                         (AGAIN, ("Book as last time", "People book a store again with the same people and hour, after seeing the price and conditions.", "Ways to buy"), "low", []),
                         (DAYS, ("Booking days for the store", "A store sees its bookings by day and week, and the next ones on its first page.", "Who sells"), "low", [])):
    SA.PARTS.setdefault(_k, _v); BASE["features"].setdefault(_k, False); META[_k] = ("core", "vibeloop15", _lvl, [SA.MASTER, "shopBookings", *_n])
G_ = "Table booking"
TIMES.update({"bookLeast": (1, 1, 50, "count", "Fewest people in one booking", G_), "bookMost": (50, 1, 50, "count", "Most people in one booking", G_), "bookStepMin": (0, 0, 240, "min", "A time every so many minutes (0: 15 for short visits, else 30)", G_),
              "bookNoticeMin": (0, 0, 10_080, "min", "Book at least so long before", G_), "bookSameDay": (1, 0, 1, "yes", "Booking for the same day", G_), "bookAheadMost": (180, 1, 180, "days", "Most days ahead", G_), "bookStayLeast": (5, 5, 720, "min", "Shortest stay a store may offer", G_),
              "bookStayMost": (720, 5, 720, "min", "Longest stay a store may offer", G_), "bookCancelH": (0, 0, 168, "hours", "Calling off counts as in time until so long before (0: until the start)", G_), "bookMissMost": (0, 0, 20, "count", "After so many missed visits the store says yes itself (0: never)", G_),
              "bookPayMin": (15, 5, 1440, "min", "The place is kept for paying the booking fee", G_), "bookFeeBack": (1, 0, 1, "yes", "The booking fee goes back when it is called off in time", G_)})
MO.KINDS = (*MO.KINDS, FEE_RULE) if FEE_RULE not in MO.KINDS else MO.KINDS; PA.FEES[FEE_RULE] = "Booking fee of a store (tables and visits)"
router = APIRouter(tags=["shop-booking"]); WRITE = write_limit("shop")


# ---------------------------------------------------------------- the rules of a store
OWN = ("least", "most", "step", "noticeMin", "sameDay", "cancelHours", "missMost", "text", "wait")      # the store's own part of settings["booking"]
def own(s: S.ShopStore) -> dict: v = (s.settings or {}).get("booking") or {}; return {k: v.get(k) for k in OWN}

def rules(db: Session, s: S.ShopStore) -> dict:
    """{} while the part is off for this store. The owner's switch counts, so everybody has the same rules."""
    if not B.on(db, db.get(M.User, s.owner_id), RULES, s): return {}
    v = own(s); a = {k: rule(db, k, s) for k in ("bookLeast", "bookMost", "bookStepMin", "bookNoticeMin", "bookSameDay", "bookAheadMost", "bookCancelH", "bookMissMost")}
    most = min(a["bookMost"], v["most"] or a["bookMost"]); least = min(most, max(a["bookLeast"], v["least"] or 1))
    return {"least": least, "most": most, "step": v["step"] or a["bookStepMin"] or None, "noticeMin": max(a["bookNoticeMin"], v["noticeMin"] or 0), "sameDay": a["bookSameDay"] == 1 and v["sameDay"] is not False, "ahead": a["bookAheadMost"],
            "cancelHours": a["bookCancelH"] if v["cancelHours"] is None else v["cancelHours"], "missMost": v["missMost"] or a["bookMissMost"], "text": v["text"] or ""}

def check_put(db: Session, s: S.ShopStore, services: list) -> None:
    if not rules(db, s): return
    lo, hi = rule(db, "bookStayLeast", s), rule(db, "bookStayMost", s)
    if bad := next((x for x in services if not lo <= x.minutes <= hi), None): raise HTTPException(400, f"{bad.name}: {lo} to {hi} minutes are possible")

def shown(db: Session, u: M.User, s: S.ShopStore, mine: bool) -> dict:
    """What GET /shop/stores/{id}/booking adds. While everything here is off: nothing."""
    out: dict = {}; r = rules(db, s)
    if r: out["rules"] = r
    if TB.on(db, s) and B.on(db, u, TB.KEY, s) and (ts := TB.tables(db, s.id)): out["tables"] = {"marks": sorted({m for t in ts for m in t.marks or []}), "most": max(t.seats for t in ts)}
    from .shop_wait import KEY as WAIT, set_on
    if out.get("tables") and B.on(db, u, WAIT, s) and (set_on(s) or mine): out["wait"] = set_on(s)
    if B.on(db, u, AGAIN, s) and not mine: out["again"] = True
    if r or B.on(db, u, FEE, s) or out.get("again"): out["quote"] = True      # the app shows what the quote says before the yes
    if mine and r: out["own"] = own(s)
    if mine and B.on(db, u, DAYS, s): out["days"] = True
    return out

def missed(db: Session, sid: str, uid: str | None) -> int:
    """Didn't come, or called off too late, at this one store."""
    return db.scalar(select(func.count()).select_from(R).where(R.store_id == sid, R.user_id == uid, or_(R.state == "missed", R.data["late"].as_boolean().is_(True)))) or 0 if uid else 0

def by_hand(db: Session, s: S.ShopStore, uid: str) -> bool: n = rules(db, s).get("missMost"); return bool(n) and missed(db, s.id, uid) >= n


# ---------------------------------------------------------------- the free times
def special(db: Session, s: S.ShopStore, d: date) -> dict | None:
    """What a special day changes (shop_days, another part)."""
    try: from .shop_days import day_rule
    except ImportError: return None
    return day_rule(db, s, "tables" if TB.on(db, s) and TB.tables(db, s.id) else "visits", d)

def spans(s: S.ShopStore, d: date, sd: dict | None) -> list[tuple[int, int]]:
    if not sd or not (sd.get("closed") or sd.get("hours")): return BK._open_spans(s, d)
    day = d.isoformat()
    if sd.get("closed") or day in BK.offer(s)["closed"] or any(x["from"] <= day <= x["to"] for x in (s.settings or {}).get("holidays") or []): return []
    zero = int(datetime(d.year, d.month, d.day, tzinfo=B.IST).timestamp() * 1000); out = []
    for a, b in sd["hours"]: x, y = B._minute(a), B._minute(b); out.append((zero + x * B.MIN, zero + (y if y > x else y + 1440) * B.MIN))
    return out

def slots(db: Session, s: S.ShopStore, minutes: int, d: date, but: str | None = None, people: int = 1, marks=(), table: str | None = None, every: bool = False) -> list[dict]:
    """The times of one day. every: the full ones too, with left 0. A store without tables, rules and special days: exactly shop_book.free."""
    r = rules(db, s); sd = special(db, s, d); sp = spans(s, d, sd); every = every and bool(r)
    rm = TB.room(db, s, sp[0][0], max(b for _, b in sp), but) if sp else None
    if not r and not sd and rm is None: return BK.free(db, s, minutes, d, but)
    v = BK.offer(s); now = M.now_ms(); today = datetime.fromtimestamp(now / 1000, B.IST).date(); out = []; most = (sd or {}).get("most")
    if not today <= d <= today + timedelta(days=min(v["ahead"], r.get("ahead") or v["ahead"])) or (r and not r["sameDay"] and d == today): return []
    first = max(now + 1, s.paused_until or 0, now + max(r.get("noticeMin") or 0, (sd or {}).get("cutoffMin") or 0) * B.MIN); step = r.get("step") or (15 if minutes < 30 else 30)
    for a, b in sp:
        busy = BK._busy(db, s, a, b, but) if rm is None or most is not None else []
        for at in range(a, b - minutes * B.MIN + 1, step * B.MIN):
            if at < first: continue
            e = at + minutes * B.MIN; n = rm.left(at, e, people, marks, table) if rm else BK._left(busy, at, e, v["together"])
            if n and most is not None: n = min(n, BK._left(busy, at, e, most))      # fewer places on a special day
            if n or every: out.append({"at": at, "left": n})
    return out

def next_free(db: Session, s: S.ShopStore, minutes: int, people: int = 1, marks=(), after: date | None = None, near: int | None = None) -> int | None:
    """The first free time from a day on, at most 31 days further. near: minutes after midnight, the time closest to it on that day."""
    d = max(after or date.min, datetime.now(B.IST).date())
    for k in range(min(31, BK.offer(s)["ahead"]) + 1):
        xs = slots(db, s, minutes, d + timedelta(days=k), people=people, marks=marks)
        if near is not None: xs = [x for x in xs if abs(_minute(x["at"]) - near) <= 90]
        if xs: return min(xs, key=lambda x: abs(_minute(x["at"]) - near) if near is not None else x["at"])["at"]
    return None

def _minute(ms: int) -> int: t = datetime.fromtimestamp(ms / 1000, B.IST); return t.hour * 60 + t.minute

def times(db: Session, s: S.ShopStore, x: dict, day: date, people: int, marks: list, table: str | None, every: bool) -> dict:
    items = slots(db, s, x["minutes"], day, people=people, marks=marks, table=table, every=every); out: dict = {"items": items}
    if rules(db, s) or (TB.on(db, s) and TB.tables(db, s.id)):
        if not any(i["left"] for i in items): out["next"] = next_free(db, s, x["minutes"], people, marks, day)
    if (sd := special(db, s, day)) and sd.get("notice"): out["notice"] = sd["notice"]
    return out


# ---------------------------------------------------------------- the fee
def can_pay(db: Session, u: M.User | None) -> bool:
    from .service_pay import pays
    return pays(db, u)

def _where(s: S.ShopStore, uid: str) -> dict: from .shop_pay import where_of; return where_of(s, uid)

OFFER_NO = {"none": "This code doesn't work for a booking here", "used": "You have used this code already", "up": "This code is used up", "small": "The fee is too small for this code", "who": "This code is not for you", "day": "This code doesn't work on that day", "off": "Codes don't work here now"}
def _offer(db: Session, u: M.User, s: S.ShopStore, full: int, at: int, code: str | None) -> tuple[dict | None, int, str | None]:
    """(the store's own offer, paise off, why the typed code doesn't work). Only the store's own: it gives the discount away from its own fee, so nobody's money is missing."""
    from .code_desk import not_for
    code = (code or "").strip().upper() or None
    if not B.on(db, u, "shopOffers", s): return None, 0, OFFER_NO["off"] if code else None
    now = M.now_ms(); w = _where(s, u.id); day = datetime.fromtimestamp(at / 1000, B.IST).date(); only = (special(db, s, day) or {}).get("offers")
    rows = [o for o in B.offers(db, "table") if o["by"] == "store" and o["scope"].get("store") == s.id and (not o.get("code") or o["code"] == code)]; mine = [o for o in rows if o.get("code")]
    which = R.data["fee"]["offer"].as_string(); no = not_for(db, u.id, rows) if rows else set(); ids = [o["id"] for o in rows]
    used = dict(db.execute(select(which, func.count()).where(R.user_id == u.id, which.in_(ids), R.state.not_in(("no", "cancelled"))).group_by(which)).all()) if ids else {}
    def why(o: dict) -> str | None:
        if o["left"] is not None and o["left"] <= 0: return "up"
        if (n := B.per_person(o, o.get("code"))) and used.get(o["id"], 0) >= n: return "used"
        if o["id"] in no: return "who"
        if only is not None and o.get("code") not in only: return "day"
        if full < (o.get("leastOrder") or 0): return "small"
        return None if MO.offer_off(o, full, w, now) else "none"
    said = None if not code else "none" if not mine else why(mine[0]); best, off, _ = MO._offer([o for o in rows if not why(o)], full, 0, w, now, code)
    if code and not said and best and best.get("code") != code: best, off, _ = MO._offer(mine, full, 0, w, now, code)      # the code that was typed is the one that counts
    return best, off, OFFER_NO[said] if said else None

def fee_for(db: Session, u: M.User, s: S.ShopStore, svc: dict, at: int, code: str | None = None) -> dict | None:
    """{amount, tax, bps, full, off, offer, codeWhy, rule}; None: no fee. Hours and days of the rule are those of the visit, not of now."""
    if not B.on(db, u, FEE, s) or not can_pay(db, u): return None
    l = MO.line([r for r in B.fee_rules(db) if r["kind"] == FEE_RULE], FEE_RULE, _where(s, u.id), at, gst=bool(B.gst_no(db, s)), base=svc.get("price") or 0)
    if not l or l.get("notSet") or not l["gross"]: return None
    o, off, why = _offer(db, u, s, l["gross"], at, code); n = l["gross"] - off
    return {"amount": n, "tax": MO.half_up(l["tax"] * n, l["gross"]), "bps": l["bps"], "full": l["gross"], "off": off, "offer": o["id"] if o else None, "offerName": o.get("code") or "" if o else "", "codeWhy": why, "rule": l["rule"]}

def _use(db: Session, oid: str | None, n: int) -> bool:
    if not oid: return True
    O = S.ShopOffer; ok = or_(O.most_uses.is_(None), O.used < O.most_uses) if n > 0 else O.used > 0
    return bool(db.execute(update(O).where(O.id == oid, ok).values(used=O.used + n)).rowcount)


# ---------------------------------------------------------------- everything before the yes
def quote(db: Session, u: M.User, s: S.ShopStore, svc: dict, at: int, people: int, marks=(), table: str | None = None, code: str | None = None, but: str | None = None) -> dict:
    from . import shop_plan_limits as PLIM
    r = rules(db, s); f = fee_for(db, u, s, svc, at, code); d = datetime.fromtimestamp(at / 1000, B.IST).date(); why = None
    if r and not r["least"] <= people <= r["most"]: why = f"Bookings here are for {r['least']} to {r['most']} people"
    if not why and not but and PLIM.full(db, s, "bookings"): why = "This store can't take new bookings now"
    left = 0 if why else next((x["left"] for k in (0, 1) for x in slots(db, s, svc["minutes"], d - timedelta(days=k), but, people, marks, table) if x["at"] == at), 0)
    back = rule(db, "bookFeeBack", s) == 1; until = at - (r.get("cancelHours") or 0) * B.HOUR; v = BK.offer(s)
    terms = {"text": r.get("text") or "", "cancelUntil": until if r else None, "changeUntil": at - v["changeHours"] * B.HOUR, "missMost": r.get("missMost") or 0, "minutes": svc["minutes"], **({"feeBackUntil": until if back else None, "payMin": rule(db, "bookPayMin", s)} if f and f["amount"] else {})}
    out = {"at": at, "until": at + svc["minutes"] * B.MIN, "people": people, "service": svc["id"], "what": svc["name"], "price": svc["price"], "left": left, "why": why, "fee": {k: f[k] for k in ("amount", "tax", "bps", "full", "off", "codeWhy")} | {"code": f["offerName"]} if f else None,
           "terms": terms, "mustAgree": bool(terms["text"] or (f and f["amount"])), "byHand": not v["auto"] or by_hand(db, s, u.id), "notice": (special(db, s, d) or {}).get("notice") or ""}
    keep = [svc["id"], svc["price"], at, people, f and [f["amount"], f["tax"], f["full"], f["offer"]], terms]; return {**out, "seen": hashlib.sha256(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:24], "_fee": f}

class QuoteIn(BaseModel):
    service: str = Field(max_length=12); at: int = Field(gt=0); people: int = Field(1, ge=1, le=50); marks: list[str] = Field(default_factory=list, max_length=6); table: str | None = Field(None, max_length=40); code: str | None = Field(None, max_length=24)

def _out(q: dict) -> dict: return {k: v for k, v in q.items() if k != "_fee"}

@router.post("/shop/stores/{sid}/booking/quote")
def get_quote(sid: str, b: QuoteIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = store_for(db, u, sid, BK.PART); return _out(quote(db, u, s, BK._service(s, b.service), b.at, b.people, BK.wish(b.marks), b.table, b.code))

def begin(db: Session, u: M.User, s: S.ShopStore, svc: dict, b) -> tuple[str, dict]:
    """(state, what the booking keeps) for a new booking; the caller holds the store's row and has checked the free time. 409 when the price or the conditions are not those the person saw."""
    q = quote(db, u, s, svc, b.at, b.people, BK.wish(b.marks), b.table, b.code); f = q["_fee"]; data: dict = {}
    if q["why"]: raise HTTPException(409, q["why"])
    if b.code and (not f or f["codeWhy"]): raise HTTPException(409, f["codeWhy"] if f else OFFER_NO["none"])
    if q["mustAgree"]:
        if not b.agree: raise HTTPException(400, "Read the conditions of this booking and say yes to them first")
        if b.seen != q["seen"]: raise HTTPException(409, "The price or the conditions changed. Look at them again")
    auto = BK.offer(s)["auto"] and not by_hand(db, s, u.id)
    if rules(db, s) or f: data["terms"] = q["terms"]
    if b.marks: data["marks"] = BK.wish(b.marks)
    if b.table: data["table"] = b.table
    if f:
        if not _use(db, f["offer"], 1): raise HTTPException(409, OFFER_NO["up"])
        data["fee"] = {k: f[k] for k in ("amount", "tax", "bps", "full", "off", "offer", "offerName", "rule")}
    if f and f["amount"] and auto: data["fee"]["until"] = _pay_until(db, s, b.at); return "pay", data
    return "yes" if auto else "asked", data

def many(db: Session, s: S.ShopStore, people: int) -> bool: r = rules(db, s); return not r or r["least"] <= people <= r["most"]

def shift(db: Session, u: M.User, s: S.ShopStore, r: R, at: int) -> None:
    """The conditions go along with a new time. A deadline that has passed stays passed, and a time with another fee is another booking."""
    d = r.data or {}; f = fee_of(r); by = at - r.from_at; now = M.now_ms(); svc = next((x for x in BK.offer(s)["services"] if x["id"] == d.get("service")), None) or {"price": d.get("price")}; new = fee_for(db, u, s, svc, at)
    if new and new["full"] != (f.get("full") or 0): raise HTTPException(409, "This time has another booking fee. Call this booking off and book the new time")
    if t := d.get("terms"): r.data = {**d, "terms": {**t, **{k: t[k] + by for k in ("cancelUntil", "feeBackUntil", "changeUntil") if t.get(k) and t[k] >= now}}}

def _pay_until(db: Session, s: S.ShopStore, at: int) -> int: return min(at, M.now_ms() + (rule(db, "bookPayMin", s) or 15) * B.MIN)
def fee_of(r: R) -> dict: return (r.data or {}).get("fee") or {}
def put(r: R, **more) -> None: r.data = {**(r.data or {}), "fee": {**fee_of(r), **more}}
def note(r: R, to: str, by: str) -> None: d = r.data or {}; r.data = {**d, "steps": [*(d.get("steps") or []), {"to": to, "at": M.now_ms(), "by": by}][-40:]}      # by: customer, store, staff, clock or payment; never a name

def after_yes(db: Session, s: S.ShopStore, r: R) -> str:
    """The store said yes: "pay" while a fee is open, else "yes". Payments closed since then: the booking is not held up by us, and nothing is asked."""
    f = fee_of(r)
    if not f.get("amount") or f.get("paid") or f.get("waived"): return "yes"
    if not can_pay(db, db.get(M.User, r.user_id) if r.user_id else None): put(r, waived=True); return "yes"
    put(r, until=_pay_until(db, s, r.from_at)); return "pay"

def ask_pay(db: Session, s: S.ShopStore, r: R) -> None: tell(db, r.user_id, f"Pay the booking fee for {s.name}", f"₹{PA.rupees(fee_of(r)['amount'])} until {BK.when(fee_of(r)['until'])}. Your place is kept until then.", "ShopBookings", r.id)

def ended(db: Session, r: R, by: str) -> None:
    """Called off, refused, missed or ended by the clock. by: customer, store, staff, clock. The offer can be used again, and what was paid is asked back when the conditions say so. Finance pays it back."""
    f = fee_of(r); now = M.now_ms(); t = (r.data or {}).get("terms") or {}
    if by == "customer" and r.state == "cancelled" and t.get("cancelUntil") is not None and now > t["cancelUntil"]: r.data = {**(r.data or {}), "late": True}
    if not f: return
    if r.state != "missed" and not f.get("free"): _use(db, f.get("offer"), -1); put(r, free=True)
    if not f.get("paid") or f.get("back"): return
    until = t.get("feeBackUntil")
    if r.state != "missed" and (by != "customer" or (until is not None and now <= until)): back(db, r, {"customer": "The booking was called off in time", "store": "The store called off the booking"}.get(by, "The booking ended without a visit"))

def back(db: Session, r: R, why: str) -> None:
    from .refund_requests import open_for
    o = db.get(M.Order, fee_of(r).get("paid") or "")
    if o and o.status == "paid": open_for(db, o, f"{r.what}, {BK.when(r.from_at)}: {why}"); put(r, back=M.now_ms())

def fee_view(db: Session, r: R, me: M.User, store: bool) -> dict | None:
    f = fee_of(r)
    if not f or f.get("waived") or (not f.get("amount") and not f.get("off")): return None
    o = db.get(M.Order, f["paid"]) if f.get("paid") else None
    st = ("back" if o and o.status == "refunded" else "coming" if f.get("back") else "paid") if o else "free" if not f["amount"] else "due" if r.state == "pay" else "wait" if r.state == "asked" else "none"
    return {k: f.get(k) for k in ("amount", "tax", "bps", "full", "off")} | {"code": f.get("offerName") or "", "state": st, "until": f.get("until") if st == "due" else None, "canPay": st == "due" and not store and can_pay(db, me), "order": f.get("paid") if not store else None}

def view(db: Session, r: R, u: M.User, store: bool) -> dict:
    """What a booking shows more than before. Empty for a booking without a table, a fee or conditions."""
    d = r.data or {}; out: dict = {}
    if d.get("terms"): out["terms"] = d["terms"]
    if d.get("marks"): out["marks"] = d["marks"]
    if f := fee_view(db, r, u, store): out["fee"] = f
    if r.state in ("asked", "pay", "yes", "came") and (t := TB.named(db, r.id)): out["table"] = t if store else {k: v for k, v in t.items() if k != "take"}
    if d.get("late"): out["late"] = True
    if d.get("steps") and out: out["steps"] = d["steps"]
    return out


# ---------------------------------------------------------------- paying
OPEN = ("creating", "created", "unknown")
def _orders(db: Session, bid: str) -> list[M.Order]: return list(db.scalars(select(M.Order).where(M.Order.kind == KIND, M.Order.ref_id == bid).order_by(M.Order.at)))

@router.post("/shop/booking/{bid}/pay")
def pay(bid: str, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    """The amount is the one the booking was made with; the phone sends none."""
    from .first_release import open_link
    from .routes_money import create_order
    from .routes_my_orders import pending_ttl_ms
    from .routes_trust import assert_not_restricted
    r, store = BK._mine(db, u, bid, lock=True); f = fee_of(r)
    if store or not f.get("amount"): raise HTTPException(404, "Nothing to pay for this booking")
    if f.get("paid"): raise HTTPException(409, "This booking is paid")
    if r.state == "asked": raise HTTPException(409, "You can pay once the store said yes. Nothing was charged.")
    if r.state != "pay" or f.get("until", 0) <= M.now_ms(): raise HTTPException(409, "This booking is no longer kept. Nothing was charged.")
    assert_not_restricted(u)
    if not can_pay(db, u): raise HTTPException(403, "Paying isn't open now. Nothing was charged.")
    s = db.get(S.ShopStore, r.store_id)
    for o in reversed(_orders(db, r.id)):      # opened before and still good: the same page, never a second order for one booking
        if o.user_id == u.id and o.status == "created" and o.amount == f["amount"] and (link := open_link(o.pay_url)) and M.now_ms() - o.at <= pending_ttl_ms(db):
            return {"orderId": o.id, "status": o.status, "payUrl": link, "amount": o.amount, "currency": o.currency, "testMode": o.test_mode, "reused": True, "message": "Continue the payment you already started."}
    return create_order(db, u, kind=KIND, ref_id=r.id, creator_id=s.owner_id, amount=f["amount"], currency="INR", provider=None, description="Booking on LoopVib", note=f"{r.what}, {s.name}"[:200])

def on_paid(db: Session, o: M.Order) -> None:
    """From mark_paid only (service_pay.on_paid), once for each order. Too late, or paid twice: asked back for the person."""
    from .pay_orders import alert
    from .refund_requests import open_for
    x = db.get(R, o.ref_id); s = db.get(S.ShopStore, x.store_id, with_for_update=True, populate_existing=True) if x else None; r = db.get(R, o.ref_id, with_for_update=True, populate_existing=True) if x else None
    if not r or r.state != "pay" or fee_of(r).get("paid") or o.amount != fee_of(r).get("amount"):
        open_for(db, o, "Paid after the booking had ended, or twice"); alert(db, o, "paid, but the booking was over or paid already: refund it")
        db.add(M.Notice(user_id=o.user_id, kind="payment", title="This booking is not open any more", body="Your payment arrived too late. Your money was asked back for you.", route="Payments")); return
    put(r, paid=o.id, paidAt=M.now_ms()); r.state, r.state_at = "yes", M.now_ms(); note(r, "yes", "payment"); db.flush()
    tell(db, r.user_id, f"Booked at {s.name}", f"{r.what}, {BK.when(r.from_at)}. The booking fee is paid.", "ShopBookings", r.id)
    for i in B.people_of(db, s, "orders"): tell(db, i, "A booking is paid", f"{r.what}, {BK.when(r.from_at)}", "ShopBookings", r.id)
    audit(db, "system", "shop.booking.paid", f"{r.id} {o.id}")

def _checking(db: Session, r: R) -> bool:
    """Money may be on its way: a payment nobody knows the end of yet, or a UPI number our staff is looking for."""
    from .pay_direct import NS
    for o in _orders(db, r.id):
        if o.status in ("creating", "unknown", "paid"): return True
        if o.status == "created" and (k := db.get(M.KV, (NS, o.id))) and (k.value or {}).get("state") == "waiting": return True
    return False

def sweep(db: Session) -> int:
    """Every minute, with the switch off too: a place nobody paid for in time is free again. While a payment is being checked it stays kept, at most until the visit."""
    now = M.now_ms(); n = 0
    for i in list(db.scalars(select(R.id).where(R.state == "pay").order_by(R.from_at).limit(2000))):
        x = db.get(R, i)
        if fee_of(x).get("until", 0) > now or (x.from_at > now and _checking(db, x)): continue
        s = db.get(S.ShopStore, x.store_id, with_for_update=True, populate_existing=True); r = db.get(R, i, with_for_update=True, populate_existing=True)
        if r.state != "pay" or fee_of(r).get("until", 0) > now: db.commit(); continue
        if r.from_at > now and not can_pay(db, db.get(M.User, r.user_id) if r.user_id else None): put(r, waived=True); r.state, r.state_at = "yes", now; note(r, "yes", "clock"); tell(db, r.user_id, f"Booked at {s.name}", "Paying is closed now, so no booking fee is asked.", "ShopBookings", r.id)
        else:
            r.state, r.state_at, r.why, r.code = "cancelled", now, "The booking fee was not paid in time. Nothing was charged.", None; ended(db, r, "clock"); note(r, "cancelled", "clock"); TB.on_move(db, r, "cancelled"); tell(db, r.user_id, "Your booking ended", r.why, "ShopBookings", r.id)
            from .shop_wait import serve; serve(db, s)
        n += 1; db.commit()
    return n

def leaving(db: Session, uid: str) -> None:
    """Somebody deletes their account (shop_erase, before the bookings are emptied): tables are free, and a fee goes back as the conditions say; a store that closes gives all of it back."""
    now = M.now_ms(); stores = select(S.ShopStore.id).where(S.ShopStore.owner_id == uid)
    for r in db.scalars(select(R).where(or_(R.user_id == uid, R.store_id.in_(stores)), R.state.in_(BK.LIVE), R.from_at > now)).all():
        if (r.data or {}).get("home"): continue
        r.state = "cancelled"; ended(db, r, "customer" if r.user_id == uid else "store"); TB.on_move(db, r, "cancelled"); r.state_at, r.code, r.why = now, None, None if r.user_id == uid else "The store closed"
    from .models_food import TableTake as K
    for k in db.scalars(select(K).where(K.store_id.in_(stores), K.state.in_(TB.LIVE))).all(): TB.let_go(db, [k])
    from .shop_wait import erase; erase(db, uid); db.flush()


# ---------------------------------------------------------------- as last time
def _last(db: Session, uid: str, sid: str | None = None, most: int = 1) -> list[R]:
    q = select(R).where(R.user_id == uid, R.state.in_(("came", "yes")), *([R.store_id == sid] if sid else [])).order_by(R.from_at.desc()).limit(60); out: dict = {}
    for r in db.scalars(q):
        if r.store_id not in out and not (r.data or {}).get("home"): out[r.store_id] = r
    return list(out.values())[:most]

@router.get("/shop/booking/again")
def mine_again(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    anywhere(db, u, BK.PART); out = []
    for r in _last(db, u.id, most=8):
        try: s = store_for(db, u, r.store_id, BK.PART)
        except HTTPException: continue
        if B.on(db, u, AGAIN, s) and any(x["id"] == (r.data or {}).get("service") for x in BK.offer(s)["services"]) and BK.offer(s)["on"]: out.append({"id": s.id, "name": s.name, "town": s.town, "what": r.what, "people": r.people, "at": r.from_at})
    return {"items": out[:5]}

@router.get("/shop/stores/{sid}/booking/again")
def again(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The same service, people and wishes, at the hour of last time on the next day it is free. null: no visit here yet, or nothing free. Nothing is booked by this."""
    s = store_for(db, u, sid, BK.PART)
    if not B.on(db, u, AGAIN, s): raise HTTPException(404, "Not available")
    r = next(iter(_last(db, u.id, s.id)), None); svc = next((x for x in BK.offer(s)["services"] if r and x["id"] == (r.data or {}).get("service")), None)
    if not svc or not BK.offer(s)["on"]: return {"last": None, "quote": None}
    marks = BK.wish((r.data or {}).get("marks") or []); last = {"at": r.from_at, "people": r.people, "what": r.what, "marks": marks}; at = next_free(db, s, svc["minutes"], r.people, marks, near=_minute(r.from_at))
    return {"last": last, "quote": _out(quote(db, u, s, svc, at, r.people, marks)) if at else None}


# ---------------------------------------------------------------- the store's days
def _day0(d: date) -> int: return int(datetime(d.year, d.month, d.day, tzinfo=B.IST).timestamp() * 1000)

@router.get("/shop/stores/{sid}/booking/days")
def days(sid: str, start: date | None = Query(None, alias="from"), n: int = Query(1, ge=1, le=7, alias="days"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid[:40], "orders")
    if not B.on(db, u, DAYS, s): raise HTTPException(404, "Not available")
    first = start or datetime.now(B.IST).date()
    if abs((first - datetime.now(B.IST).date()).days) > 400: raise HTTPException(422, "Choose a day within a year")
    a = _day0(first); rows = db.scalars(select(R).where(R.store_id == s.id, R.state != "search", R.from_at >= a, R.from_at < a + n * B.DAY).order_by(R.from_at, R.id).limit(1500)).all(); out = []
    for k in range(n):
        d = first + timedelta(days=k); x = _day0(d); mine = [r for r in rows if x <= r.from_at < x + B.DAY]; sd = special(db, s, d); live = [r for r in mine if r.state in (*BK.LIVE, "came")]
        out.append({"day": d.isoformat(), "open": [{"from": i, "until": j} for i, j in spans(s, d, sd)], "notice": (sd or {}).get("notice") or "", "names": (sd or {}).get("names") or [], "bookings": len(live), "people": sum(r.people for r in live), "missed": sum(r.state == "missed" for r in mine), "items": [BK.view(db, r, u, True) for r in mine]})
    return {"store": {"id": s.id, "name": s.name}, "days": out}

def on_page(db: Session, u: M.User, s: S.ShopStore) -> dict:
    """For the store's first page (shop_store_tools.today)."""
    v = BK.offer(s)
    if not v["on"] or not B.on(db, u, DAYS, s) or not B.on(db, u, BK.PART, s): return {}
    now = M.now_ms(); a = _day0(datetime.now(B.IST).date()); live = (R.store_id == s.id, R.state.in_(BK.LIVE)); n, people = db.execute(select(func.count(), func.sum(R.people)).where(R.store_id == s.id, R.state.in_((*BK.LIVE, "came")), R.from_at >= a, R.from_at < a + B.DAY)).one()
    nxt = db.scalar(select(R).where(*live, R.from_at > now).order_by(R.from_at).limit(1)); svc = v["services"][0] if v["services"] else None; free = next_free(db, s, svc["minutes"], max(1, rules(db, s).get("least") or 1)) if svc else None
    return {"booking": {"today": n, "people": int(people or 0), "ask": db.scalar(select(func.count()).select_from(R).where(R.store_id == s.id, R.state == "asked", R.from_at > now)) or 0, "next": {"id": nxt.id, "at": nxt.from_at, "people": nxt.people, "what": nxt.what} if nxt else None, "free": free}}


# ---------------------------------------------------------------- the desk of our staff
ST = S.ShopStore; WORD = {"asked": "Waits for the store", "pay": "Waits for the fee", "yes": "Booked", "no": "Refused", "came": "Came", "missed": "Didn't come", "cancelled": "Called off"}
FEE_WORD = {"wait": "After the store's yes", "due": "Not paid yet", "paid": "Paid", "coming": "Money back is asked", "back": "Paid back", "free": "Nothing to pay", "none": "Not paid"}
@SA.desk("bookings", "Table bookings and visits", area="shop_help", group="Orders", part="shopBookings", busy=lambda db: db.scalar(select(R.id).where(R.state.in_(BK.LIVE), R.from_at > M.now_ms()).limit(1)) is not None)
def desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    """Search: a booking's number, a store, or a day like 2027-01-14. No customer's name, phone or note in the list."""
    now = M.now_ms(); tab = q.tab or "next"; off = int(q.after) if q.after.isdigit() else 0; s = select(R, ST).join(ST, ST.id == R.store_id).where(R.state != "search", R.data["home"].as_string().is_(None))
    s = s.where(R.state.in_(BK.LIVE), R.from_at > now - 12 * B.HOUR).order_by(R.from_at, R.id) if tab == "next" else s.where(R.state == "pay").order_by(R.from_at, R.id) if tab == "pay" else s.where(R.state == "missed").order_by(R.from_at.desc(), R.id) if tab == "missed" else s.where(or_(R.state.not_in(BK.LIVE), R.from_at <= now)).order_by(R.from_at.desc(), R.id)
    if (w := q.where.sql(ST.state_code, ST.district)) is not None: s = s.where(w)
    if q.state: s = s.where(ST.state_code == q.state)
    if q.district: s = s.where(ST.district == q.district)
    if q.q:
        try: x = _day0(date.fromisoformat(q.q)); s = s.where(R.from_at >= x, R.from_at < x + B.DAY)
        except ValueError: s = s.where((R.id == q.q) | (ST.id == q.q) | ST.name.icontains(q.q, autoescape=True))
    rows = db.execute(s.offset(off).limit(q.limit + 1)).all()
    return {"tabs": [["next", "Coming"], ["pay", "Fee not paid"], ["missed", "Didn't come"], ["past", "Past"]], "head": ["Booking", "Store", "For", "When", "People", "State", "Fee"],
            "rows": [{"id": r.id, "cells": [r.id, x.name, r.what, {"at": r.from_at}, r.people, WORD.get(r.state, r.state), {"paise": fee_of(r)["amount"]} if fee_of(r).get("amount") else ""]} for r, x in rows[:q.limit]], "next": str(off + q.limit) if len(rows) > q.limit else None}

@SA.one("bookings")
def desk_one(db: Session, a: M.User, rid: str) -> dict | None:
    r = db.get(R, rid)
    if not r or r.state == "search" or (r.data or {}).get("home"): return None
    s = db.get(ST, r.store_id); d = r.data or {}; f = fee_view(db, r, a, True); t = d.get("terms") or {}; k = TB.named(db, r.id); ru = rules(db, s); facts = [["Store", "", s.name], ["When", "", {"at": r.from_at}], ["People", "", r.people], ["Made", "", {"at": r.at}]]
    if k: facts.append(["Table", k["floor"], k["no"]])
    if f: facts += [["Booking fee", FEE_WORD.get(f["state"], f["state"]), {"paise": f["amount"]}], *([["Less by an offer", f["code"], {"paise": f["off"]}]] if f["off"] else []), *([["GST in it", "", {"paise": f["tax"]}]] if f["tax"] else []), *([["Payment", "", fee_of(r)["paid"]]] if fee_of(r).get("paid") else [])]
    if t.get("cancelUntil"): facts.append(["Calls off in time until", "", {"at": t["cancelUntil"]}])
    if "feeBackUntil" in t: facts.append(["The fee goes back until", "", {"at": t["feeBackUntil"]} if t["feeBackUntil"] else "Only when the store calls it off"])
    if t.get("text"): facts.append(["Conditions it was made with", "", t["text"]])
    if r.why: facts.append(["Why", "", r.why])
    if ru: facts.append(["Rules of the store now", "", f"{ru['least']} to {ru['most']} people, {ru['noticeMin']} minutes before at the latest, call off {ru['cancelHours']} hours before"])
    live = r.state in BK.LIVE and r.from_at > M.now_ms()
    return {"title": f"{r.what}, {s.name}", "tags": [WORD.get(r.state, r.state)], "place": {"state": s.state_code, "district": s.district}, "facts": facts, "table": {"head": ["Step", "When", "By"], "rows": [[WORD.get(x["to"], x["to"]), {"at": x["at"]}, x["by"]] for x in d.get("steps") or []]},
            "actions": [{"key": "cancel", "name": "Call it off", "note": "Both sides are told your reason. A paid fee is asked back"}] if live else []}

@SA.act("bookings")
def desk_act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    x = db.get(R, rid); s = db.get(ST, x.store_id, with_for_update=True, populate_existing=True); r = db.get(R, rid, with_for_update=True, populate_existing=True)
    if a.id == r.user_id or a.id in B.people_of(db, s, "orders", "help"): raise HTTPException(403, "Somebody else must decide about this booking")      # never a judge of their own
    if r.state not in BK.LIVE: raise HTTPException(409, "This booking is over")
    r.state, r.state_at, r.why, r.code = "cancelled", M.now_ms(), reason[:300], None; ended(db, r, "staff"); note(r, "cancelled", "staff"); TB.on_move(db, r, "cancelled")
    for i in (r.user_id, *B.people_of(db, s, "orders")): tell(db, i, "LoopVib called off a booking", f"{r.what}, {BK.when(r.from_at)}: {reason}", "ShopBookings", r.id)
    from .shop_wait import serve; serve(db, s); return {"said": "Called off"}
