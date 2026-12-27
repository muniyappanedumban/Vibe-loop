"""More of the sales report (owner 27 Dec, admin list G8 and G4; switch salesSplit, OFF): the same money as sales_report.py, for each day, week, month, quarter or year, by one of: kind, plan, state, city,
zone, group of the creator, or price step; and what the subscriptions look like ahead and behind. The rules are those of sales_report.py: real confirmed orders in rupees, small groups of
buyers go into "Other", kept is LoopVib's own share. Nothing is guessed: a forecast names the renewals it was worked out from, and is empty without them.

  GET /admin/finance/sales/split?by=&each=day|week|month|quarter|year|gstyear&from=&to=&kind=&includeTest=&format=json|csv|xlsx|pdf
  GET /admin/money/plans/outlook?months=&includeTest=&format=      renewals ahead, and the share of plans that ended"""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import BigInteger, cast, func, literal_column, select
from sqlalchemy.orm import Session, aliased
from . import config_resolver as CR, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .price_book import OrderLine
from .sales_report import IST, base
from .security import audit

router = APIRouter(tags=["finance"]); FLAG = "salesSplit"
BASE["features"].setdefault(FLAG, False); META.setdefault(FLAG, ("money", "vibeloop11", "normal", []))
BY = {"kind": "Kind of payment", "plan": "Plan", "state": "State", "city": "City", "zone": "Zone", "slab": "Size of the creator now", "step": "Price step"}
KEYS = ("orders", "collected", "refunded", "kept"); LONGEST = 1100

def need(db: Session) -> None:
    if CR.resolve(db, None, narrow=False)["features"].get(FLAG) is not True: raise HTTPException(404, "Not found")

def ms(d: dt.date) -> int: return int(dt.datetime(d.year, d.month, d.day, tzinfo=IST).timestamp() * 1000)

def begins(col, each: str):
    """The first day (India) of the month, quarter or year a time is in, as the database works it out."""
    t = func.timezone("Asia/Kolkata", func.to_timestamp(cast(col, BigInteger) / 1000.0)); step = literal_column("interval '3 months'")
    x = func.date_trunc("year", t - step) + step if each == "gstyear" else func.date_trunc(each, t); return func.to_char(x, literal_column("'YYYY-MM-DD'"))

def label(day: str, each: str) -> str:
    d = dt.date.fromisoformat(day)
    if each == "day": return f"{d.day} {d:%b %Y}"
    if each == "week": e = d + dt.timedelta(6); return f"{d.day} {d:%b} to {e.day} {e:%b %Y}"      # Monday to Sunday
    if each == "month": return d.strftime("%b %Y")
    if each == "quarter": return f"{d:%b} to {dt.date(d.year, d.month + 2, 1):%b %Y}"
    return str(d.year) if each == "year" else f"Apr {d.year} to Mar {d.year + 1}"

def fold(found: list[tuple[str, int, dict]], few: int) -> dict[str, dict]:
    """(name, buyers, sums): as in sales_report.sales. A small group, or one without a name, goes into Other, and Other takes the next smallest until it is big enough itself."""
    out: dict[str, dict] = {}; other = 0
    for name, who, r in sorted(found, key=lambda x: (x[1] if x[0] else 0, x[1], x[0])):
        away = not name or who < few or 0 < other < few
        if away: other += who
        x = out.setdefault("Other" if away else name, dict.fromkeys(r, 0))
        for k, v in r.items(): x[k] += v
    return out

def _namer(db: Session, by: str):
    """From what the row keeps to the group it belongs to."""
    if by == "kind":
        from .money_pauses import NAMES
        return lambda k: NAMES.get(k, k)
    if by == "plan": names = dict(db.execute(select(M.Plan.id, M.Plan.name)).all()); return lambda k: names.get(k, k)
    if by == "zone": zs = CR.zones(db); return lambda st: (zs.get(k := CR.zone_for("IN", zs, st)) or {}).get("name", k) if st else ""
    if by == "city": return lambda c: " ".join((c or "").split()).title()
    return lambda k: k

def split(db: Session, by: str, each: str, start: int, end: int, kind: str, test: bool) -> list[dict]:
    from . import sales_report as SR
    O = M.Order; w, sold, sums, q = base(kind, test, start, end); at = begins(O.paid_at, each).label("at"); people = func.count(func.distinct(O.user_id))
    if by == "step":      # what one piece cost: a price that goes down with the number has a line for each price that was paid
        got = db.execute(select(at, OrderLine.code, func.max(OrderLine.name), OrderLine.unit_price, func.count(func.distinct(O.id)), func.sum(OrderLine.qty), func.min(OrderLine.qty), func.max(OrderLine.qty), func.sum(OrderLine.unit_price * OrderLine.qty)).join(O, O.id == OrderLine.order_id).where(sold).group_by(at, OrderLine.code, OrderLine.unit_price).order_by(at.desc(), OrderLine.code, OrderLine.unit_price.desc()))
        return [{"from": d, "time": label(d, each), "name": n, "price": int(p), "orders": int(k), "pieces": int(qty), "least": int(lo), "most": int(hi), "listed": int(v)} for d, _, n, p, k, qty, lo, hi, v in got]
    row = lambda r: dict(zip(KEYS, (int(x or 0) for x in r))); name = _namer(db, by); found: dict[str, dict] = {}      # noqa: E731
    def add(d, n, who, r):
        x = found.setdefault(d, {}).setdefault(n, [0, dict.fromkeys(KEYS, 0)]); x[0] += who
        for k, v in r.items(): x[1][k] += v
    if by in ("state", "zone", "city"):
        col = func.coalesce(M.User.city if by == "city" else M.User.state, "")
        for d, k, who, *r in db.execute(q(at, col, people=people).join(M.User, M.User.id == O.user_id).where(w).group_by(at, col)): add(d, name(k), who, row(r))
        out = [(d, n, r) for d, x in found.items() for n, r in fold([(n, a, r) for n, (a, r) in x.items()], SR.FEW).items()]
    else:
        if by == "slab":
            from .follower_counts import counts
            rows = db.execute(q(at, O.creator_id, people=people).where(w, O.creator_id.is_not(None)).group_by(at, O.creator_id)).all(); n_ = counts(db, {r[1] for r in rows}); ss = CR.slabs(db); word = {s["key"]: s.get("name") or s["key"] for s in ss}; name = lambda i: word.get(k := CR.slab_for(n_.get(i, 0), ss), k)      # noqa: E731
        else: col = O.ref_id if by == "plan" else O.kind; rows = db.execute(q(at, col, people=people).where(w, *((O.kind == "subscription",) if by == "plan" else ())).group_by(at, col)).all()
        for d, k, who, *r in rows: add(d, name(k), who, row(r))
        out = [(d, n, r) for d, x in found.items() for n, (_, r) in x.items()]
    return [{"from": d, "time": label(d, each), "name": n, **r} for d, n, r in sorted(sorted(out, key=lambda x: (x[1] == "Other", -x[2]["collected"], x[1])), key=lambda x: x[0], reverse=True)]

NOTE = {"slab": "Only payments that belong to a creator. The size is counted by the followers the creator has today.", "step": "What one piece cost and how many were bought at that price, before any discount. Payments without a price-list line are not here.",
        "zone": "By the state the buyer gave. A zone drawn on the map or set by PIN code can't be told from that.", "city": "As the buyers wrote it themselves.", "plan": "Subscriptions only."}
SMALL = "Fewer than 10 buyers in one place are counted under Other, so nobody's payments can be read from it."

@router.get("/admin/finance/sales/split")
def sales_split(by: Literal["kind", "plan", "state", "city", "zone", "slab", "step"] = "zone", each: Literal["day", "week", "month", "quarter", "year", "gstyear"] = "month", frm: dt.date = Query(alias="from"), to: dt.date = Query(), kind: str = Query("", max_length=20, pattern="^[a-z_]*$"), includeTest: bool = False,
                format: Literal["json", "csv", "xlsx", "pdf"] = "json", a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    need(db)
    if not frm <= to or (to - frm).days > LONGEST: raise HTTPException(422, "Choose the first and the last day, up to 3 years")
    if each == "day" and (to - frm).days > 92: raise HTTPException(422, "Day by day: choose at most 93 days")
    rows = split(db, by, each, ms(frm), ms(to + dt.timedelta(1)), kind, includeTest); step = by == "step"
    note = " ".join(x for x in ("" if step else "Collected is what people paid. Kept is LoopVib's own share after refunds, GST included. Neither is profit.", NOTE.get(by, ""), SMALL if by in ("state", "zone", "city") else "") if x)
    audit(db, a.handle, "finance.sales.view" if format == "json" else "finance.export", f"sales by {by} each {each}, {frm} to {to}, {'test orders too' if includeTest else 'real orders only'}, {kind or 'every kind'}, as {format}"); db.commit()
    keys = ("orders", "pieces", "listed") if step else KEYS; total = {k: sum(r[k] for r in rows) for k in keys}
    if format == "json": return {"unit": "paise", "by": by, "each": each, "choices": [{"key": k, "name": v} for k, v in BY.items()], "rows": rows, "total": total, "note": note}
    from .money_book import as_file
    from .statements import R as rupees
    head = ["Time", "Service", "One piece (₹)", "Orders", "Pieces", "In one order, from", "to", "At list price (₹)"] if step else ["Time", BY[by], "Orders", "Collected (₹)", "Given back (₹)", "LoopVib's share (₹)"]
    body = [[r["time"], r["name"], rupees(r["price"]), r["orders"], r["pieces"], r["least"], r["most"], rupees(r["listed"])] if step else [r["time"], r["name"], r["orders"], *(rupees(r[k]) for k in KEYS[1:])] for r in rows]
    return as_file({"title": f"What was sold by {BY[by].lower()}, {frm} to {to}", "header": head, "rows": body, "total": ["Total", "", "", total["orders"], total["pieces"], "", "", rupees(total["listed"])] if step else ["Total", "", total["orders"], *(rupees(total[k]) for k in KEYS[1:])],
                    "below": [note, *(["With test orders."] if includeTest else [])]}, f"sales-by-{by}-{frm}-{to}", format)


# ---------------------------------------------------------------- subscriptions: what is ahead, and how many ended
def _month(d: dt.date, n: int) -> dt.date: y, m = divmod(d.year * 12 + d.month - 1 + n, 12); return dt.date(y, m + 1, 1)

def outlook(db: Session, months: int, test: bool, now: int | None = None) -> dict:
    """behind: in each month, how many periods were renewed and how many plans ended. ahead: what comes up for renewal. A plan with a stop asked for, and a free trial, is counted apart and never as money."""
    from .routes_subs import SubEvent as E, SubLifecycle as LC
    S, O, PL = M.Subscription, M.Order, M.Plan; now = now or M.now_ms(); today = dt.datetime.fromtimestamp(now / 1000, IST).date(); first = _month(today, 0); one = func.coalesce(O.test_mode, False).is_(False); real = () if test else (one,)
    at = begins(E.at, "month").label("m"); got: dict = {}
    for m, k, n in db.execute(select(at, E.kind, func.count()).join(S, S.id == E.sub_id).outerjoin(O, O.id == S.order_id).where(E.kind.in_(("renewed", "expired", "cancelled", "admin_cancel_now", "trial_ended")), E.at >= ms(_month(first, 1 - months)), E.at <= now, *real).group_by(at, E.kind)): got.setdefault(m, {})[k] = n
    behind = []
    for i in range(months):
        g = got.get((d := _month(first, -i)).isoformat(), {}); kept, over = g.get("renewed", 0), g.get("expired", 0) + g.get("cancelled", 0) + g.get("admin_cancel_now", 0)
        behind.append({"from": d.isoformat(), "time": label(d.isoformat(), "month"), "renewed": kept, "ended": over, "trialsEnded": g.get("trial_ended", 0), "endedBps": round(over * 10_000 / (kept + over)) if kept + over else None})
    kept, over = sum(x["renewed"] for x in behind), sum(x["ended"] for x in behind); rate = kept / (kept + over) if kept + over else None
    due = begins(S.renews_at, "month").label("m"); stop = func.coalesce(LC.cancel_at_period_end, False); trial = func.coalesce(S.order_id, "").like("trial%"); pays = ~stop & ~trial; NP = aliased(PL); price = func.coalesce(NP.prices["IN"].as_integer(), S.price, PL.prices["IN"].as_integer()); ahead = {}
    q = select(due, PL.name, func.count().filter(pays), func.count().filter(stop & ~trial), func.count().filter(trial), func.sum(price).filter(pays), func.count().filter(pays, price.is_(None))).select_from(S).outerjoin(PL, PL.id == S.plan_id).outerjoin(LC, LC.sub_id == S.id).outerjoin(NP, NP.id == LC.pending_plan_id).outerjoin(O, O.id == S.order_id)
    for m, plan, n, st, tr, money, bare in db.execute(q.where(S.status == "active", S.renews_at >= now, S.renews_at < ms(_month(first, months)), *real).group_by(due, PL.name).order_by(due, PL.name)):
        x = ahead.setdefault(m, {"from": m, "time": label(m, "month"), "due": 0, "stopping": 0, "trials": 0, "money": 0, "noPrice": 0, "plans": []}); x["due"] += n; x["stopping"] += st; x["trials"] += tr; x["money"] += int(money or 0); x["noPrice"] += bare; x["plans"].append({"plan": plan or "", "due": n, "money": int(money or 0)})
    from .plan_seats import ahead as places      # what the places for more people cost at that payment (planSeatSteps)
    names = dict(db.execute(select(PL.id, PL.name)).all())
    for s, cost in places(db, select(S).outerjoin(PL, PL.id == S.plan_id).outerjoin(LC, LC.sub_id == S.id).outerjoin(NP, NP.id == LC.pending_plan_id).outerjoin(O, O.id == S.order_id).where(S.status == "active", S.renews_at >= now, S.renews_at < ms(_month(first, months)), pays, price.is_not(None), *real)):
        x = ahead[_month(dt.datetime.fromtimestamp(s.renews_at / 1000, IST).date(), 0).isoformat()]; x["money"] += cost; next(p for p in x["plans"] if p["plan"] == names.get(s.plan_id, ""))["money"] += cost
    rows = [{**x, "likely": None if rate is None else round(x["due"] * rate), "likelyMoney": None if rate is None else round(x["money"] * rate)} for x in ahead.values()]
    return {"unit": "paise", "ahead": rows, "behind": behind, "endedBps": None if rate is None else round((1 - rate) * 10_000), "from": kept + over, "months": months,
            "note": "Ahead: subscriptions whose paid time ends in that month, at the price agreed or the plan's price in India now, with the places bought for more people, before GST rules and offers. A stop asked for and a free trial are never counted as money. " + (f"Likely: the same share as was renewed in the last {months} months, {kept} of {kept + over}." if rate is not None else "No plan has come to its end yet, so there is no likely number.")}

@router.get("/admin/money/plans/outlook")
def plans_outlook(months: int = Query(6, ge=1, le=24), includeTest: bool = False, format: Literal["json", "csv", "xlsx", "pdf"] = "json", a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    need(db); d = outlook(db, months, includeTest)
    if format == "json": return d
    from .money_book import as_file
    from .statements import R as rupees
    pct = lambda b: "" if b is None else f"{b / 100:g}%"      # noqa: E731
    audit(db, a.handle, "finance.export", f"subscriptions ahead and ended, {months} months, {'test too' if includeTest else 'real only'}, as {format}"); db.commit()
    rows = [["Ahead", x["time"], x["due"], x["stopping"], x["trials"], rupees(x["money"]), "" if x["likely"] is None else x["likely"], "" if x["likelyMoney"] is None else rupees(x["likelyMoney"]), "", "", ""] for x in d["ahead"]] + [["Behind", x["time"], "", "", x["trialsEnded"], "", "", "", x["renewed"], x["ended"], pct(x["endedBps"])] for x in d["behind"]]
    return as_file({"title": "Subscriptions: renewals ahead and plans that ended", "header": ["Part", "Month", "Comes up", "Will stop", "Free trials", "If all renew (₹)", "Likely", "Likely (₹)", "Renewed", "Ended", "Share that ended"], "rows": rows,
                    "total": ["Total", "", sum(x["due"] for x in d["ahead"]), sum(x["stopping"] for x in d["ahead"]), "", rupees(sum(x["money"] for x in d["ahead"])), "", "", sum(x["renewed"] for x in d["behind"]), sum(x["ended"] for x in d["behind"]), pct(d["endedBps"])], "below": [d["note"], *(["With test payments."] if includeTest else [])]}, f"subscriptions-{months}-months", format)
