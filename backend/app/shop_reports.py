"""The rows of the shop's reports, read from the kept records: bills, settlements, money back, wallets, plans. The columns, totals and files are shop_papers.table(). Test payments are left out.
What isn't known stays empty (None), it is never shown as 0. What stores sold is never added to what LoopVib earned."""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_money as MO, shop_papers as PA, shop_pay as SP

MOST = 20_000      # rows read for one report
P, O, SE, U, PL, W, ST = S.ShopOrderPart, S.ShopOrder, S.ShopSettlement, S.ShopPlanUse, S.ShopPlan, S.ShopWalletLine, S.ShopStore

def _all(db: Session, q) -> list:
    out = list(db.execute(q.limit(MOST + 1)))
    if len(out) > MOST: raise HTTPException(413, "Too much for one report. Choose a shorter time")
    return out

def _handle(db: Session, ids) -> dict[str, str]:
    ids = set(ids); return {i: ("Left LoopVib" if gone else n) for i, n, gone in db.execute(select(M.User.id, M.User.name, M.User.handle.like("deleted%")).where(M.User.id.in_(ids)))} if ids else {}

def _part_rows(db: Session, a: int, b: int, store: ST | None, near) -> list:
    """(settlement, part, order, store) of every part delivered in this time."""
    q = select(SE, P, O, ST).join(P, P.id == SE.part_id).join(O, O.id == P.order_id).join(ST, ST.id == SE.store_id).where(SE.at >= a, SE.at < b).order_by(SE.at)
    if store: q = q.where(SE.store_id == store.id)
    if near is not None: q = q.where(near)
    return [r for r in _all(db, q) if not r[0].sums.get("test")]

def _backs(db: Session, a: int, b: int, store: ST | None, near) -> list:
    """(money back, part, order, store). Kept with the part; the row's newest one is never older than the part's last change."""
    q = select(M.KV, P, O, ST).join(P, P.id == M.KV.key).join(O, O.id == P.order_id).join(ST, ST.id == P.store_id).where(M.KV.ns == "shop_back", P.at < b).order_by(P.at)
    if store: q = q.where(P.store_id == store.id)
    if near is not None: q = q.where(near)
    return [(x, p, o, s) for kv, p, o, s in _all(db, q) for x in (kv.value or {}).get("refunds", []) if a <= x["at"] < b]

def _papers(db: Session, a: int, b: int, store: ST | None, near) -> list[dict]:
    q = select(M.KV, P).join(P, P.id == M.KV.key).join(ST, ST.id == P.store_id).where(M.KV.ns == "shop_bill", P.at < b).order_by(P.at)
    if store: q = q.where(P.store_id == store.id)
    if near is not None: q = q.where(near)
    out = [d for kv, p in _all(db, q) for d in (kv.value or {}).get("papers", []) if a <= d["at"] < b and (d["who"] == store.id if store else d["who"] == "loopvib")]
    if store: return out
    more = select(M.KV, ST.id).join(ST, ST.id == func.split_part(M.KV.key, ":", 1)).where(M.KV.ns == "shop_fee_bill").order_by(M.KV.key)      # our invoices to the stores (shop_fee_papers.py)
    if near is not None: more = more.where(near)
    return out + [d for kv, _ in _all(db, more) for d in (kv.value or {}).get("papers", []) if a <= d["at"] < b]

def _group(rows: list[dict], key: tuple, adds: tuple) -> list[dict]:
    out: dict = {}
    for r in rows:
        x = out.setdefault(tuple(r[k] for k in key), {**{k: r[k] for k in key}, **dict.fromkeys(adds, 0)})
        for k in adds: x[k] += r.get(k) or 0
    return list(out.values())

def rows(db: Session, name: str, a: int, b: int, store: ST | None = None, near=None) -> list[dict]:
    """near: a filter on ShopStore's place, for staff of some places only."""
    if name in ("store_sales", "store_fees", "to_stores", "collected", "delivery", "courier", "services"):
        ps = _part_rows(db, a, b, store, near)
        if name == "store_sales":
            out = [{"id": s.id, "store": s.name, "city": s.town, "orders": 1, "sold": x.sums["sold"], "back": 0} for x, p, o, s in ps] + [{"id": s.id, "store": s.name, "city": s.town, "orders": 0, "sold": sum(l["gross"] for l in r["lines"]), "back": sum(l["gross"] for l in r["lines"])} for r, p, o, s in _backs(db, a, b, store, near) if p.state == "delivered"]
            return [{**r, "net": r["sold"] - r["back"]} for r in _group(out, ("id", "store", "city"), ("orders", "sold", "back"))]
        if name == "store_fees": return _group([{"id": s.id, "store": s.name, "sold": x.sums["sold"], "fee": x.sums["fee"] - x.sums["feeTax"], "feeTax": x.sums["feeTax"]} for x, p, o, s in ps], ("id", "store"), ("sold", "fee", "feeTax"))
        if name == "to_stores": return [{"at": x.at, "order": o.number, "comes": x.sums.get("comes"), "store": s.name, **{k: x.sums.get(k) for k in ("sold", "packing", "delivery", "storePays", "fee", "tcs", "tds", "gstByUs", "tookCash", "toStore")}, "state": {"waiting": "Coming", "ready": "Ready", "paid": "Sent", "held": "Held"}[x.state], "reference": x.ref} for x, p, o, s in ps]
        if name == "collected":
            seen: set = set(); out = []
            for x, p, o, s in ps:
                q = p.quote; carry = sum(l["gross"] for l in q["extra"] if l["kind"] not in MO.HOME); fee = 0 if o.id in seen else sum(c["amount"] for c in o.costs or [] if c["key"] == "fee"); seen.add(o.id)
                less = SP.less_sum(q) if o.pay_way == "cash" else 0      # never paid, so never collected
                out.append({"at": x.at, "order": o.number, "store": s.name, "goods": q["goods"] - q["off"] - less, "delivery": carry, "packing": sum(l["gross"] for l in q["extra"] if l["kind"] in MO.HOME), "buyerFee": fee, "total": q["total"] + fee - less, "paidBy": {"cash": "Cash", "upi": "UPI", "cards": "Card or bank"}.get(o.pay_way, o.pay_way), "state": {"back_part": "Part went back", "back_all": "All went back"}.get(o.pay_state, "Paid")})
            return out
        if name == "courier": return [{"at": x.at, "order": o.number, "courier": None, "amount": sum(l["gross"] for l in p.quote["extra"] if l["kind"] == "courier"), "cost": None, "left": None} for x, p, o, s in ps if p.service == "courier"]
        pay = _driver_pay(db, [p.id for _, p, _, _ in ps])
        if name == "delivery":
            out: dict = {}
            for x, p, o, s in ps:
                if p.service == "collect": continue
                r = out.setdefault((s.town, p.service), {"city": s.town, "service": {"quick": "Quick", "standard": "Normal", "courier": "Courier"}[p.service], "jobs": 0, "amount": 0, "stores": 0, "toDriver": 0}); r["jobs"] += 1; r["amount"] += sum(l["gross"] for l in p.quote["extra"] if l["kind"] not in MO.HOME); r["stores"] += sum(l["gross"] for l in p.quote.get("storePays") or [])
                if not p.quote["selfDelivery"]: r["toDriver"] = None if r["toDriver"] is None or pay.get(p.id) is None else r["toDriver"] + pay[p.id]
            return [{**r, "left": None if r["toDriver"] is None else r["amount"] + r["stores"] - r["toDriver"]} for r in out.values()]
        recs = []; seen = set()
        for x, p, o, s in ps:
            m = x.sums; carry = sum(l["gross"] for l in [*p.quote["extra"], *(p.quote.get("storePays") or [])] if l["kind"] not in MO.HOME); tax = sum(l["tax"] for l in [*p.quote["extra"], *(p.quote.get("storePays") or [])] if l["kind"] not in MO.HOME)
            recs.append({"service": "Stores", "sold": m["sold"], "fee": m["fee"] - m["feeTax"], "feeTax": m["feeTax"], "cost": m["gift"]})
            if m["forCarrying"]: recs.append({"service": "Delivery", "fee": carry - tax, "feeTax": tax, "cost": pay.get(p.id)})
            if o.id not in seen and (f := SP._fee(o)): recs.append({"service": "Buyers' fee", "fee": f["amount"] - (f.get("tax") or 0), "feeTax": f.get("tax") or 0})
            seen.add(o.id)
        recs += [{"service": "Plans and opening", "fee": r["amount"] - r["tax"], "feeTax": r["tax"], "back": r.get("back")} for n in ("plans", "opening") for r in rows(db, n, a, b, store, near)]
        return PA.by_service(recs)
    if name == "gst": return PA.gst_rows(_papers(db, a, b, store, near))
    if name == "money_back":
        return [{"at": x["at"], "order": o.number, "store": s.name, "why": x["why"], "amount": x["gross"] + (x.get("buyerFee") or 0) - (x.get("kept") or 0), "tax": x["tax"], "paidBy": s.name if p.state == "delivered" else "Nobody: it wasn't delivered", "state": "Asked for" if x["state"] == "asked" else "Paid back" if x.get("paid") else "By hand"} for x, p, o, s in _backs(db, a, b, store, near) if x["state"] != "nothing was paid"]
    if name == "cash_book":
        if not store: raise HTTPException(422, "Choose a store")
        from .shop_pay import cash_rows
        say = {"cash_in": "Cash in", "cash_out": "Cash out", "we_owe": "We owe", "owes_us": "Owes us", "we_paid": "We paid", "paid_us": "Paid us"}
        return [{"at": x["at"], "what": " · ".join(y for y in (say[x["kind"]], x["note"]) if y), "who": x["who"], "in": x["amount"] if MO.CASH[x["kind"]] > 0 else None, "out": x["amount"] if MO.CASH[x["kind"]] < 0 else None} for x in cash_rows(db, store.id, b) if x["at"] >= a]
    if name in ("plans", "opening"):
        q = select(U, PL, M.KV, M.Order.test_mode).join(PL, PL.id == U.plan_id).join(M.KV, (M.KV.ns == "shop_paid") & (M.KV.key == U.id)).outerjoin(M.Order, M.Order.id == U.pay_order_id).where(U.from_at >= a, U.from_at < b, U.state != "waiting").order_by(U.from_at)
        if store: q = q.where(U.store_id == store.id)
        if near is not None: q = q.join(ST, ST.id == U.store_id).where(near)
        got = [r for r in _all(db, q) if not r[3]]; who = _handle(db, [u.owner_id for u, *_ in got]); out = []
        for u, pl, kv, _ in got:
            v = kv.value or {}; mine = [l for l in v.get("lines") or [] if (l["kind"] == "plan") == (name == "plans")]; n, t = sum(l["gross"] for l in mine), sum(l["tax"] for l in mine)
            if name == "plans": out.append({"at": u.from_at, "who": who.get(u.owner_id, ""), "plan": pl.name, "until": u.until_at, "amount": n, "tax": t})
            else: out += [{"at": u.from_at, "who": who.get(u.owner_id, ""), "what": PA.FEES[l["kind"]], "amount": l["gross"], "tax": l["tax"], "back": l["gross"] if v.get("back") else 0} for l in mine if l["gross"]]
        return out
    if name == "driver_deductions":
        ls = [x for x, in _all(db, select(W).where(W.side == "driver", W.kind.in_(("fee", "penalty", "late_renewal", "self_delivery")), W.at >= a, W.at < b).order_by(W.at))]
        back = {}
        for x in db.scalars(select(W).where(W.side == "driver", W.kind == "give_back", W.owner_id.in_({x.owner_id for x in ls}))) if ls else (): back[(x.owner_id, x.ref)] = back.get((x.owner_id, x.ref), 0) + x.amount
        who = _handle(db, [*[x.owner_id for x in ls], *[x.by for x in ls if x.by != "system"]])
        return [{"at": x.at, "driver": who.get(x.owner_id, ""), "why": x.why, "amount": -x.amount, "decidedBy": "The plan's rules" if x.by == "system" else who.get(x.by, ""), "givenBack": back.get((x.owner_id, x.key.split(":", 1)[1]), 0)} for x in ls]
    if name == "driver_earnings":
        from .models_shop_drivers import ShopJob as J
        js = _all(db, select(J.driver_id, J.pay_paise).where(J.state == "delivered", J.over_at >= a, J.over_at < b, J.driver_id.is_not(None))); who = _handle(db, {d for d, *_ in js}); from .lift_money import tips_of; tips = tips_of(db, a, b); out = {}; from .shop_pay import cash_with; held = cash_with(db)
        for d, n in js:
            r = out.setdefault(d, {"driver": who.get(d, ""), "vehicle": None, "jobs": 0, "earned": 0, "tips": tips.get(d), "cash": held.get(d, 0)}); r["jobs"] += 1; r["earned"] = None if n is None or r["earned"] is None else r["earned"] + n
        return list(out.values())
    if name == "to_drivers":
        from .shop_pay import driver_rows
        js = driver_rows(db, None, a, b); who = _handle(db, {j["driver"] for j in js}); return [{**j, "driver": who.get(j["driver"], "")} for j in js]
    if name == "printing":
        q = select(S.ShopPrint, ST).join(ST, ST.id == S.ShopPrint.store_id).where(S.ShopPrint.state == "collected", S.ShopPrint.state_at >= a, S.ShopPrint.state_at < b)
        if near is not None: q = q.where(near)
        return _group([{"id": s.id, "store": s.name, "pages": sum((f.get("pages") or 0) * (f.get("copies") or 1) for f in x.files or []), "sold": x.total, "fee": None, "feeTax": None} for x, s in _all(db, q)], ("id", "store"), ("pages", "sold", "fee", "feeTax"))
    if name in ("lifts", "lift_driver"):
        from .lift_money import rows as lifts; return lifts(db, a, b)
    if name == "pickups":
        from .shop_pickup import report; return report(db, a, b, store, near)
    if name == "rides": return []      # opening the NXA Ride app isn't counted anywhere
    raise HTTPException(404, "No such report")

def _driver_pay(db: Session, parts: list[str]) -> dict[str, int | None]:
    from .models_shop_drivers import ShopJob as J
    return dict(db.execute(select(J.order_ref, J.pay_paise).where(J.order_ref.in_(parts))).all()) if parts else {}
