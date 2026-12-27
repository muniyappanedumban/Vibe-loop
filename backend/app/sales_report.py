"""Audit C-72: what was sold, by item and by state. Money collected is not LoopVib's money: `kept` is the platform's own share in the ledger, after
refunds. Real, confirmed orders only; states with few buyers are folded into "Other", and "Other" takes the
smallest state shown until it has enough buyers itself: one person's purchases can't be read from it, nor from the total minus the states.
  GET /admin/finance/sales?months&includeTest&kind=&format=json|csv|xlsx|pdf      kind: one kind of payment only (the joining fee, a plan ...), also by state"""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session
from . import ledger as L, models as M, models_recon as R
from .db import get_db
from .perms import perm
from .price_book import OrderLine
from .security import audit

router = APIRouter(tags=["finance"])
FEW = 10
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def base(kind: str, test: bool, start: int, end: int | None = None):
    """(paid with money, sold in any way, the four sums, a query over them): one meaning of "sold" for every sales report (also sales_split.py)."""
    O = M.Order
    sold = and_(O.status.in_(("paid", "refunded", "chargeback")), O.paid_at >= start, *((O.paid_at < end,) if end else ()), O.currency == "INR", ~O.note.startswith("demo"), *((O.kind == kind,) if kind else ()), *(() if test else (O.test_mode.is_(False),))); w = and_(sold, O.provider != "credits", O.kind != "part")      # sold with service credits: a service sold, but no money, that came with the pack
    back = select(R.Refund.order_id.label("i"), func.sum(R.Refund.amount).label("n")).where(R.Refund.status == "processed", R.Refund.order_id.in_(select(O.id).where(w))).group_by(R.Refund.order_id).subquery()
    kept = select(L.LedgerEntry.order_id.label("i"), func.sum(L.LedgerEntry.net).label("n")).where(L.LedgerEntry.account == "platform", L.LedgerEntry.order_id.in_(select(O.id).where(w))).group_by(L.LedgerEntry.order_id).subquery()
    sums = (func.count(O.id), func.sum(O.amount), func.coalesce(func.sum(back.c.n), 0), func.coalesce(func.sum(kept.c.n), 0))
    def q(*by, people=None): return select(*by, *(() if people is None else (people,)), *sums).select_from(O).outerjoin(back, back.c.i == O.id).outerjoin(kept, kept.c.i == O.id)
    q.back, q.kept = back, kept
    return w, sold, sums, q


@router.get("/admin/finance/sales")
def sales(months: int = Query(3, ge=1, le=36), includeTest: bool = False, kind: str = Query("", max_length=20, pattern="^[a-z_]*$"), format: Literal["json", "csv", "xlsx", "pdf"] = "json", a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    n = dt.datetime.now(IST); y, m = divmod(n.year * 12 + n.month - months, 12); start = int(dt.datetime(y, m + 1, 1, tzinfo=IST).timestamp() * 1000); O = M.Order
    w, sold, sums, q = base(kind, includeTest, start); back, kept = q.back, q.kept
    row = lambda r: {"orders": int(r[0]), "collected": int(r[1] or 0), "refunded": int(r[2]), "kept": int(r[3])}
    from .money_pauses import NAMES
    items = [{"kind": k, "name": NAMES.get(k, k), **row(r)} for k, *r in db.execute(q(O.kind).where(w).group_by(O.kind))]
    plans = dict(db.execute(select(M.Plan.id, M.Plan.name)).all())
    subs = [{"plan": plans.get(i, i), **row(r)} for i, *r in db.execute(q(O.ref_id).where(w, O.kind == "subscription").group_by(O.ref_id))]
    people = func.count(func.distinct(O.user_id)); s = func.coalesce(M.User.state, "")
    found = sorted(((who if st else 0, who, st, row(r)) for st, who, *r in db.execute(select(s, people, *sums).select_from(O).join(M.User, M.User.id == O.user_id).outerjoin(back, back.c.i == O.id).outerjoin(kept, kept.c.i == O.id).where(w).group_by(s))), key=lambda x: x[:3])      # no state first, then the fewest buyers
    states: dict[str, dict] = {}; other = 0
    for _, who, st, r in found:
        fold = not st or who < FEW or 0 < other < FEW
        if fold: other += who
        x = states.setdefault("Other" if fold else st, dict.fromkeys(r, 0))
        for k, v in r.items(): x[k] += v
    services = [{"code": c, "name": nm, "sold": int(k), "listed": int(v)} for c, nm, k, v in db.execute(select(OrderLine.code, func.max(OrderLine.name), func.sum(OrderLine.qty), func.sum(OrderLine.unit_price * OrderLine.qty))
                .join(O, O.id == OrderLine.order_id).where(sold).group_by(OrderLine.code).order_by(OrderLine.code))]      # before any discount
    audit(db, a.handle, "finance.sales.view" if format == "json" else "finance.export", f"sales of {months} months, {'test orders too' if includeTest else 'real orders only'}, {kind or 'every kind'}, as {format}"); db.commit()
    big = lambda xs: sorted(xs, key=lambda x: -x["collected"])
    out = {"unit": "paise", "from": start, "kind": kind, "kinds": [{"key": k, "name": v} for k, v in NAMES.items()], "includesTest": includeTest, "byKind": big(items), "byPlan": big(subs), "services": services, "byState": big([{"state": k, **v} for k, v in states.items()]),
            "note": "Collected is what people paid. Kept is LoopVib's own share after refunds, GST included; the rest is creators' money or ad money not spent yet. Neither is profit."}
    if format == "json": return out
    from .money_book import as_file
    from .statements import R as rupees
    part = lambda name, xs, key: [[name, x[key], x["orders"], rupees(x["collected"]), rupees(x["refunded"]), rupees(x["kept"])] for x in xs]      # noqa: E731
    day = dt.datetime.fromtimestamp(start / 1000, IST).date().isoformat(); t = [sum(x[k] for x in items) for k in ("orders", "collected", "refunded", "kept")]
    return as_file({"title": f"What was sold{', ' + NAMES.get(kind, kind) if kind else ''}, from {day} to {n.date().isoformat()}", "header": ["Part", "What", "Orders", "Collected (₹)", "Given back (₹)", "LoopVib's share (₹)"],
                    "rows": [*part("Kind", out["byKind"], "name"), *part("Plan", out["byPlan"], "plan"), *part("State", out["byState"], "state")], "total": ["Total", "", t[0], *map(rupees, t[1:])],
                    "below": [out["note"], *(["With test orders."] if includeTest else [])]}, f"sales-{kind or 'all'}-from-{day}", format)


# ---------- Everything we collect (owner, 26 Dec): every kind of payment on one page, also the ones nobody paid yet ----------
# Who sets the price, and the admin page for it. `share`: the creator or the store sets it; LoopVib's part is on the page named here.
PRICE_AT = {"subscription": ("LoopVib", "plans"), "membership": ("The creator", "commission"), "product": ("The creator", "commission"), "shop": ("The business", "commission"), "tip": ("The person who gives", "commission"),
            "gift": ("LoopVib", "earn"), "ad_topup": ("LoopVib", "adspricing"), "coaching": ("The creator", "commission"), "service": ("LoopVib", "workpricing"), "ticket": ("The creator", "commission"), "shop_order": ("The store", "shop"),
            "shop_fee": ("LoopVib", "shop"), "shop_wallet": ("The store adds what it needs", "shop"), "shop_banner": ("LoopVib", "shop"), "lift_fee": ("LoopVib", "shop"), "booking": ("The professional", "commission"),
            "brief": ("The business", "commission"), "rji": ("LoopVib", "rjiai"), "myday": ("LoopVib", "myday"), "early": ("LoopVib", "earlyaccess"), "apply_fee": ("The business", "leads"), "join_fee": ("LoopVib", "joinfees"),
            "join_second": ("LoopVib", "joinfees"), "edition_fee": ("LoopVib", "joinfees")}


@router.get("/admin/money/collected")
def collected(months: int = Query(3, ge=1, le=36), includeTest: bool = False, a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    """For each kind: shown or not, paid, given back, our share, the GST in it, its GST rate and where its price is set. Then the priced services, and three checks of the books."""
    from . import gst, money_pauses as MP, price_book as PB, tax_rules as T
    from .journal import JournalEntry as E, JournalLine as JL
    d = sales(months=months, includeTest=includeTest, kind="", format="json", a=a, db=db); got = {x["kind"]: x for x in d["byKind"]}; since = d["from"]; O = M.Order; S = gst.TaxSnapshot
    real = () if includeTest else (O.test_mode.is_(False),); w = (O.paid_at >= since, O.currency == "INR", O.provider != "credits", O.kind != "part", ~O.note.startswith("demo"), *real)
    tax = func.coalesce(func.sum(S.cgst + S.sgst + S.igst), 0)
    taxes = dict(db.execute(select(O.kind, tax).join(S, S.ref == "sale:" + O.id).where(*w).group_by(O.kind)).all())
    for k, n in db.execute(select(O.kind, tax).join(R.Refund, R.Refund.order_id == O.id).join(S, S.ref == "refund:" + R.Refund.id).where(*w).group_by(O.kind)): taxes[k] = taxes.get(k, 0) + n      # credit notes are negative
    wait = dict(db.execute(select(O.kind, func.count()).where(O.status.in_(("created", "creating", "unknown")), O.at >= since, ~O.note.startswith("demo"), *real).group_by(O.kind)).all())
    one = int(gst.settings(db)["rateBps"] or 0) if gst.on(db) else None; none = {"orders": 0, "collected": 0, "refunded": 0, "kept": 0}
    def rate(k): r = T.rate_for(db, k) if one is not None and k in T.CATEGORIES else None; return r if r is not None else one if k in T.CATEGORIES else None
    kinds = [{"kind": k, "name": n, "switch": f"pay_{k}", "on": MP._f(db, None, f"pay_{k}"), "open": MP.shown(db, None, k), **{x: got.get(k, none)[x] for x in none}, "gst": int(taxes.get(k, 0)), "gstBps": rate(k), "waiting": int(wait.get(k, 0)),
              "priceBy": PRICE_AT[k][0], "page": PRICE_AT[k][1]} for k, n in MP.NAMES.items()]
    PB.ensure(db); parts: dict[str, dict] = {}
    sold = {x["code"]: x["sold"] for x in d["services"]}
    for sec, code, name, price, on in db.execute(select(PB.PriceItem.section, PB.PriceItem.code, PB.PriceItem.name, PB.PriceItem.price, PB.PriceItem.active).order_by(PB.PriceItem.order_no)):
        x = parts.setdefault(sec, {"section": sec, "prices": 0, "onSale": 0, "items": []}); x["prices"] += 1; x["onSale"] += bool(on); x["items"].append({"code": code, "name": name, "price": price, "on": bool(on), "sold": sold.get(code, 0)})
    ads = -int(db.scalar(select(func.coalesce(func.sum(JL.amount), 0)).join(E, E.id == JL.entry_id).where(JL.account == "revenue_ads", E.at >= since, *(() if includeTest else (E.test_mode.is_(False),)))) or 0)
    n = lambda q: int(db.scalar(q) or 0)      # noqa: E731
    checks = [{"name": "Paid orders missing in the ledger", "count": n(select(func.count()).select_from(O).where(O.status.in_(("paid", "refunded", "chargeback")), *w, ~select(E.id).where(E.ref == O.id).exists()))},
              {"name": "Refunds missing in the ledger", "count": n(select(func.count()).select_from(R.Refund).join(O, O.id == R.Refund.order_id).where(R.Refund.status == "processed", R.Refund.amount > 0, *w, ~select(E.id).where(E.idem == "refund:" + R.Refund.id).exists()))},
              {"name": "Orders with more given back than paid", "count": n(select(func.count()).select_from(select(O.id).join(R.Refund, R.Refund.order_id == O.id).where(R.Refund.status == "processed", O.status != "voided", *w).group_by(O.id, O.amount).having(func.sum(R.Refund.amount) > O.amount).subquery()))}]
    return {"unit": "paise", "from": since, "main": MP._f(db, None, MP.MAIN), "gstOn": one is not None, "kinds": kinds, "services": sorted(parts.values(), key=lambda x: x["section"]), "adsShown": ads, "checks": checks, "note": d["note"]}
