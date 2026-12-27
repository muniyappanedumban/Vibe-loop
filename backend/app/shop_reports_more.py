"""More reports for the staff's Reports desk (owner 27 Dec, spec 53; switch bookingReports, OFF): who joined, tables, food, takeaway, bookings for later, rides, zones,
offers, payments, how stores and drivers did, and narrowing a report by state, district and service.

They are read from the kept rows, through the same address, files and rights as the reports before (shop_pay_desks.report). The bookings come from bookings_all.table_of, so a word means the
same here as in the list of all bookings. Orders and rides paid with a test payment are left out. What was never recorded stays empty, it is never shown as 0."""
import dataclasses
from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select, union_all
from sqlalchemy.orm import Session
from . import bookings_all as BA, config_resolver as R, models as M, models_lift as L, models_shop as S, shop_admin as SA
from .config_resolver import BASE
from .feature_registry import META
from .models_shop_drivers import ShopDriver as DR, ShopJob as J
from .shop_reports import _all as _read, _handle

FLAG = "bookingReports"; BASE["features"].setdefault(FLAG, False); META.setdefault(FLAG, ("money", "vibeloop11", "normal", []))
P, O, ST, BK, LO, AN = S.ShopOrderPart, S.ShopOrder, S.ShopStore, S.ShopBooking, L.LiftOrder, L.LiftAnswer
def _all(db, q): return _read(db, q.execution_options(everywhere=True))      # the place is the store's or the ride's, asked for in each query. Without this a test payment of a buyer from another state would be hidden and its order counted
MIN = 60_000; PAID_NOT = ("waiting", "failed")

def _t(k, n): return (k, n, "text")
def _c(k, n): return (k, n, "count")
def _m(k, n): return (k, n, "money")
ENDS = [_c("made", "All"), _c("done", "Completed"), _c("rejected", "Not possible"), _c("off", "Cancelled"), _c("back", "Money back"), _c("lost", "Missed, failed or time over"), _c("open", "Still open")]
KINDS = {"tables": ("table",), "food_orders": ("food",), "takeaway": ("pickup",), "booked_later": ("food", "pickup", "shop", "ride", "parcel"), "ride_bookings": ("ride", "parcel"), "zones": tuple(k for k, x in BA.KINDS.items() if x.by_place)}
MORE: dict[str, tuple[str, list[tuple[str, str, str]]]] = {
    "joined": ("Who joined", [_t("who", "Who"), _t("place", "Place"), _c("asked", "Asked in this time"), _c("yes", "Allowed"), _c("no", "Refused"), _c("blocked", "Blocked"), _c("wait", "Asked and still waiting")]),
    "tables": ("Table bookings", [_t("place", "Place"), *ENDS, _c("people", "People who came")]),
    "food_orders": ("Food orders", [_t("place", "Place"), _t("service", "How"), *ENDS, _m("price", "Price of the completed ones")]),
    "takeaway": ("Collected by the customer", [_t("place", "Place"), *ENDS, _m("price", "Price of the completed ones")]),
    "booked_later": ("Booked for later, by the day it is for", [_t("kind", "Kind"), _t("place", "Place"), *ENDS, _m("price", "Price of the completed ones")]),
    "ride_bookings": ("Ride bookings", [_t("place", "Place"), _t("service", "How"), *ENDS, _m("price", "Fares of the completed ones, to the drivers")]),
    "zones": ("Zones", [_t("zone", "Zone"), _t("kind", "Kind"), *ENDS, ("rate", "Completed, of those that ended", "rate"), _m("price", "Price of the completed ones")]),
    "offers_used": ("Offers and codes used", [_t("offer", "Offer"), _t("code", "Code"), _t("payer", "Who pays for it"), _c("used", "Orders or rides"), _c("people", "People"), _m("off", "Given away"), _m("sold", "Paid for these orders")]),
    "payments": ("Payments: done and failed", [_t("what", "For"), _t("by", "Through"), _c("tried", "Started"), _c("paid", "Paid"), _c("failed", "Failed"), _c("over", "Not finished in time or taken back"), _c("open", "Still open"), ("rate", "Paid, of those that ended", "rate"), _m("amount", "Amount paid")]),
    "store_work": ("How stores did", [_t("store", "Store"), _t("place", "Place"), _c("orders", "Orders"), _t("answer", "Minutes to answer, about"), _t("pack", "Minutes to pack, about"), _c("done", "Completed"), _c("rejected", "Said no"), _c("silent", "Never answered"), _c("off", "Cancelled later"), _c("problems", "Problems told"), _t("stars", "Stars of this time"), _c("starsN", "People who gave stars")]),
    "driver_work": ("How drivers did", [_t("driver", "Driver"), _t("work", "Work"), _c("asked", "Asked"), _c("answered", "Answered"), _t("answer", "Minutes to answer, about"), _c("done", "Completed"), _c("late", "After the promised time"), _c("lost", "Not completed"), _t("minutes", "Minutes for one, about"), _t("stars", "Stars of this time"), _c("starsN", "People who gave stars")])}
ALL_INDIA = ("payments",)                                                                                 # only for staff of all India
NO_PLACE = (*ALL_INDIA, "driver_earnings", "driver_deductions", "to_drivers", "rides")                    # these rows have no place
BY_ORDER = ("store_sales", "store_fees", "to_stores", "collected", "delivery", "courier", "money_back")   # the reports before that are read order by order
SERVICES = {"quick": "Quick", "standard": "Normal", "courier": "Courier", "collect": "Collected", "bike": "Bike", "auto": "Auto", "car": "Car", "way": "Own-way drop", "parcel": "Parcel"}
LIFTS = L.SERVICES
SERVICE_OF = {**{k: S.SERVICES for k in (*BY_ORDER, "store_work", "offers_used")}, "food_orders": S.SERVICES[:3], "lifts": LIFTS, "ride_bookings": LIFTS, "booked_later": (*S.SERVICES, *LIFTS), "zones": (*S.SERVICES, *LIFTS)}

def on(db: Session) -> bool: return BA.live(db, "bookingReports")

@dataclasses.dataclass(frozen=True)
class Pick:
    """Where a report looks: the staff member's own places, and what was chosen on the page."""
    where: SA.Where = SA.Where(); state: str = ""; district: str = ""; service: str = ""
    @property
    def any(self) -> bool: return bool(self.state or self.district or self.service)
    def sql(self, state_col, district_col):
        got = [x for x in (self.where.sql(state_col, district_col), state_col == self.state if self.state else None, district_col == self.district if self.district else None) if x is not None]
        return and_(*got) if got else None
    def f(self, state_col, district_col) -> list: x = self.sql(state_col, district_col); return [] if x is None else [x]

def check(db: Session, name: str, q: Pick) -> None:
    """Refuses what can't be asked, so nobody reads a whole report as if it was narrowed."""
    w, state = q.where, q.state or q.district.split(":")[0]
    if name in ALL_INDIA and not w.all: raise HTTPException(403, "This report is about all of India, and your access covers some places only")
    if not q.any: return
    if (state or q.district) and name in NO_PLACE: raise HTTPException(422, "This report can't be narrowed by place: its lines have no place")
    if q.state and q.district and not q.district.startswith(q.state + ":"): raise HTTPException(422, "This district is in another state")
    if (state or q.district) and not (w.covers(state, q.district or None) or (not q.district and any(x.startswith(state + ":") for x in w.districts))): raise HTTPException(403, "Your access doesn't cover this place")
    if q.service and q.service not in SERVICE_OF.get(name, ()): raise HTTPException(422, "This report can't be narrowed by this service")

def near_of(name: str, q: Pick):
    """The filter for the reports before (shop_reports.rows)."""
    got = q.f(ST.state_code, ST.district) + ([P.service == q.service] if q.service and name in BY_ORDER else []); return and_(*got) if got else None

def lifts_near(rows: list[dict], q: Pick) -> list[dict]:
    """The Lifts report before keeps the district, or the state when there is none, in one column."""
    at = lambda c: (not q.state or c == q.state or c.startswith(q.state + ":")) and (not q.district or c == q.district)      # noqa: E731
    return [r for r in rows if at(r["city"]) and (not q.service or r["service"] == q.service)]

def said(db: Session, q: Pick) -> list[str]:
    place = (SA._names(db, q.district or q.state) or {}).get("name", q.district or q.state) if q.district or q.state else ""
    return [", ".join(x for x in (place, SERVICES.get(q.service, "")) if x)] if q.any else []

# ---- small helpers
def _place(db: Session, keys) -> dict: return {k: (SA._names(db, k) or {}).get("name", k) for k in {k for k in keys if k}}
def _mid(ms: list[int]) -> str | None: return str(round(sum(ms) / len(ms) / MIN)) if ms else None
def _whole(n) -> int | None: return None if n is None else int(n)      # a sum of big numbers comes back as a decimal
def _stars(total, n) -> str | None: return f"{total / n:.1f}" if n else None
def _first(steps, *to) -> int | None: return next((x["at"] for x in steps or [] if x.get("to") in to and x.get("at")), None)
def _test(col): return select(M.Order.id).where(M.Order.id == col, M.Order.test_mode.is_(True)).exists()
def _tests():
    """The bookings paid with a test payment."""
    return union_all(select(P.id).join(O, O.id == P.order_id).where(_test(O.pay_order_id)), select(LO.id).where(_test(LO.pay_id)))

def _ended(t) -> list:
    n = lambda *w: func.count().filter(t.c.word.in_(w))      # noqa: E731
    return [func.count().label("made"), n("completed").label("done"), n("rejected").label("rejected"), n("cancelled").label("off"), n("refunded", "refund_pending").label("back"), n("failed", "expired").label("lost"), func.count().filter(t.c.word.not_in((*BA.OVER, "refund_pending"))).label("open"),
            func.sum(t.c.amount).filter(t.c.word == "completed").label("price")]

def _bookings(db: Session, name: str, a: int, b: int, q: Pick) -> list[dict]:
    t = BA.table_of(list(KINDS[name])); at = t.c.begins if name == "booked_later" else t.c.at; spot = func.coalesce(t.c.district, t.c.state)
    by = {"zones": [t.c.zone, t.c.kind], "booked_later": [t.c.kind, spot]}.get(name, [spot, t.c.service] if name in ("food_orders", "ride_bookings") else [spot])
    c = [t.c.kind.in_(KINDS[name]), at >= a, at < b, t.c.id.not_in(_tests()), *q.f(t.c.state, t.c.district), *([t.c.service == q.service] if q.service else []), *([t.c.later.is_(True)] if name == "booked_later" else [])]
    got = db.execute(select(*(x.label(f"k{i}") for i, x in enumerate(by)), *_ended(t)).where(*c).group_by(*by).order_by(*by).execution_options(everywhere=True)).all(); zs = R.zones(db)
    where = {"zones": None, "booked_later": 1}.get(name, 0); places = _place(db, {r[where] for r in got}) if where is not None else {}; out = []
    for r in got:
        ended = r.made - r.open; x = {"made": r.made, "done": r.done, "rejected": r.rejected, "off": r.off, "back": r.back, "lost": r.lost, "open": r.open, "price": _whole(r.price), "rate": round(r.done * 10_000 / ended) if ended else None}
        if where is not None: x["place"] = places.get(r[where]) or "Place not noted"
        if name == "zones": x |= {"zone": (zs.get(r[0]) or {}).get("name", r[0]) if r[0] else "Outside the drawn zones", "kind": BA.KINDS[r[1]].name}
        if name == "booked_later": x["kind"] = BA.KINDS[r[0]].name
        if len(by) == 2 and by[1] is t.c.service: x["service"] = SERVICES.get(r[1], r[1] or "")
        out.append({**x, "_at": r[0]})
    if name == "tables":
        s = func.coalesce(func.nullif(ST.district, ""), ST.state_code); came = dict(db.execute(select(s, func.sum(BK.people)).join(ST, ST.id == BK.store_id).where(BA.cooks(), BK.state == "came", BK.at >= a, BK.at < b, *q.f(ST.state_code, ST.district)).group_by(s)).all())
        for x in out: x["people"] = _whole(came.get(x["_at"] or "", 0))
    return out

def _joined(db: Session, a: int, b: int, q: Pick) -> list[dict]:
    """By the day they asked and the day of the newest decision. A driver has a state, no district."""
    from .home_services import PART
    from sqlalchemy import case
    out: dict = {}
    def add(who, col_state, spot, sent, decided, filters):
        here = lambda c, lo=a, hi=b: and_(c >= lo, c < hi)      # noqa: E731
        q_ = select(who, spot, func.count().filter(here(sent)), func.count().filter(here(decided), col_state.in_(("open", "paused"))), func.count().filter(here(decided), col_state == "refused"), func.count().filter(here(decided), col_state == "blocked"), func.count().filter(here(sent), col_state == "waiting"))
        for w, s, *n in db.execute(q_.where(or_(here(sent), here(decided)), col_state != "draft", *filters).group_by(who, spot)):
            r = out.setdefault((w, s), [0] * 5); out[(w, s)] = [x + y for x, y in zip(r, n)]
    kind = case((ST.kind.in_(PART), "Home helpers"), (BA.cooks(), "Restaurants"), else_="Stores and vendors").label("who")
    add(kind, ST.state, func.coalesce(func.nullif(ST.district, ""), ST.state_code).label("spot"), ST.sent_at, ST.decided_at, q.f(ST.state_code, ST.district))
    if not q.district:
        from sqlalchemy import literal
        f = [] if q.where.all else [DR.state_code.in_({*q.where.states, *(d.split(":")[0] for d in q.where.districts)})]
        add(literal("Drivers").label("who"), DR.state, DR.state_code.label("spot"), DR.sent_at, DR.decided_at, [*f, *([DR.state_code == q.state] if q.state else [])])
    names = _place(db, {s for _, s in out})
    return [{"who": w, "place": names.get(s) or "Place not noted", "asked": n[0], "yes": n[1], "no": n[2], "blocked": n[3], "wait": n[4]} for (w, s), n in sorted(out.items(), key=lambda x: (x[0][0], x[0][1] or ""))]

def _offers(db: Session, a: int, b: int, q: Pick) -> list[dict]:
    from .code_desk import BACK
    use: dict = {}
    def add(i, ref, who, off, sold): r = use.setdefault(i, {"refs": set(), "who": set(), "off": 0, "sold": 0}); r["refs"].add(ref); r["who"].add(who); r["off"] += off; r["sold"] += sold or 0
    for k in ("offer", "offer2"):      # two on one part (shopTwoOffers): each with its own sum
        which = P.quote[k]["id"].as_string()
        for i, p, buyer in _all(db, select(which, P, O.buyer_id).join(O, O.id == P.order_id).join(ST, ST.id == P.store_id).where(which.is_not(None), P.at >= a, P.at < b, P.state.not_in(("refused", "cancelled")), O.pay_state.not_in(PAID_NOT), ~_test(O.pay_order_id), *q.f(ST.state_code, ST.district), *([P.service == q.service] if q.service else []))):
            add(i, p.order_id, buyer, (p.quote[k].get("off") or p.quote.get("off") or 0) + (p.quote.get("freeDelivery") or 0), p.total)
    if not q.service:
        F = L.LiftFee
        for f, o in _all(db, select(F, LO).join(LO, LO.id == F.order_id).where(F.why.like("offer:%"), F.state.not_in(BACK), F.at >= a, F.at < b, ~_test(LO.pay_id), *q.f(LO.state_code, LO.district))):
            _, i, n = (f.why.split(":") + ["", ""])[:3]
            if n.isdigit(): add(i, o.id, o.person_id, int(n), f.amount)
    of = {x.id: x for x in db.scalars(select(S.ShopOffer).where(S.ShopOffer.id.in_(list(use))))} if use else {}; shops = dict(db.execute(select(ST.id, ST.name).where(ST.id.in_({x.store_id for x in of.values() if x.store_id}))).all()) if of else {}
    return [{"offer": of[i].name if i in of else "", "code": (of[i].code or "No code needed") if i in of else "", "payer": "" if i not in of else shops.get(of[i].store_id, "") if of[i].store_id else "LoopVib", "used": len(r["refs"]), "people": len(r["who"] - {None}), "off": r["off"], "sold": r["sold"]} for i, r in sorted(use.items(), key=lambda x: -len(x[1]["refs"]))]

def _payments(db: Session, a: int, b: int) -> list[dict]:
    from .company_account import LINES
    o = M.Order; n = lambda *w: func.count().filter(o.status.in_(w)); word = {**LINES, "shop_order": "Shop orders", "tip": "Tips", "product": "Products", "gift": "Gifts", "membership": "Memberships", "ticket": "Tickets"}      # noqa: E731
    OVER = ("expired", "voided"); open_ = ("created", "creating", "unknown"); paid = o.status.not_in(("failed", *OVER, *open_)) & o.paid_at.is_not(None)
    got = db.execute(select(o.kind, o.provider, func.count(), func.count().filter(paid), n("failed"), n(*OVER), n(*open_), func.sum(o.amount).filter(paid)).where(o.at >= a, o.at < b, o.test_mode.is_(False), o.currency == "INR").group_by(o.kind, o.provider).order_by(o.kind, o.provider))
    return [{"what": word.get(k, k.replace("_", " ").capitalize()), "by": pr.replace("_", " ").capitalize(), "tried": t, "paid": p, "failed": f, "over": v, "open": w, "rate": round(p * 10_000 / (p + f + v)) if p + f + v else None, "amount": _whole(m)} for k, pr, t, p, f, v, w, m in got]

def _store_work(db: Session, a: int, b: int, q: Pick) -> list[dict]:
    got = _all(db, select(P, ST).join(O, O.id == P.order_id).join(ST, ST.id == P.store_id).where(P.at >= a, P.at < b, O.way != "outside", O.pay_state.not_in(PAID_NOT), ~_test(O.pay_order_id), *q.f(ST.state_code, ST.district), *([P.service == q.service] if q.service else [])))
    out: dict = {}
    for p, s in got:
        r = out.setdefault(s.id, {"store": s.name, "_p": s.district or s.state_code, "orders": 0, "done": 0, "rejected": 0, "silent": 0, "off": 0, "_a": [], "_k": []}); r["orders"] += 1; st = p.steps or []
        begun, yes, no, pack = _first(st, "placed") or p.at, _first(st, "accepted"), _first(st, "refused"), _first(st, "packed")
        if yes or no: r["_a"].append(max(0, (yes or no) - begun))
        if yes and pack: r["_k"].append(max(0, pack - yes))
        r["done"] += p.state == "delivered"; r["rejected"] += p.state == "refused"; silent = p.state == "cancelled" and not yes and bool(st) and st[-1].get("who") == "T"; r["silent"] += silent; r["off"] += p.state in ("cancelled", "came_back") and not silent
    if not out: return []
    ids = list(out); names = _place(db, {r["_p"] for r in out.values()}); Q, V, I = S.ShopProblem, M.Review, S.ShopItem
    bad = dict(db.execute(select(P.store_id, func.count()).join(Q, Q.part_id == P.id).where(P.store_id.in_(ids), P.at >= a, P.at < b, *([P.service == q.service] if q.service else [])).group_by(P.store_id)).all())
    stars = {i: (t, n) for i, t, n in db.execute(select(I.store_id, func.sum(V.rating), func.count()).join(V, (V.target_id == I.product_id) & (V.type == "product")).where(I.store_id.in_(ids), V.status == "visible", V.at >= a, V.at < b).group_by(I.store_id))}
    return [{**{k: v for k, v in r.items() if k[0] != "_"}, "place": names.get(r["_p"]) or "Place not noted", "answer": _mid(r["_a"]), "pack": _mid(r["_k"]), "problems": bad.get(i, 0), "stars": _stars(*stars.get(i, (0, 0))), "starsN": stars.get(i, (0, 0))[1]} for i, r in sorted(out.items(), key=lambda x: (-x[1]["orders"], x[1]["store"]))]

def _driver_work(db: Session, a: int, b: int, q: Pick) -> list[dict]:
    """Deliveries for stores, and rides and parcels of people, each on its own line. A delivery is given, not asked, so there "Asked" stays empty."""
    out: dict = {}
    def line(d, work): return out.setdefault((work, d), {"asked": None, "answered": None, "done": 0, "late": None, "lost": 0, "_a": [], "_t": [], "_s": (0, 0)})
    for j in (x for x, in _all(db, select(J).outerjoin(ST, ST.id == J.store_id).where(J.driver_id.is_not(None), J.state.in_(("delivered", "came_back", "cancelled")), J.over_at >= a, J.over_at < b, *q.f(ST.state_code, ST.district)))):
        r = line(j.driver_id, "Deliveries"); ok = j.state == "delivered"; r["done"] += ok; r["lost"] += not ok; t = _first(reversed(j.steps or []), "taken")
        if ok and t and j.over_at: r["_t"].append(max(0, j.over_at - t))
        if ok and j.due_at: r["late"] = (r["late"] or 0) + (j.over_at > j.due_at)
    near = q.f(LO.state_code, LO.district)
    for o in (x for x, in _all(db, select(LO).where(LO.driver_id.is_not(None), LO.state.in_(L.OVER), LO.state_at >= a, LO.state_at < b, ~_test(LO.pay_id), *near))):
        r = line(o.driver_id, "Rides and parcels"); ok = o.state == "done"; r["done"] += ok; r["lost"] += not ok; t = _first(o.steps, "riding")
        if ok and t: r["_t"].append(max(0, o.state_at - t))
    for d, at, said_ in _all(db, select(AN.driver_id, AN.at, AN.answered_at).join(LO, LO.id == AN.order_id).where(AN.at >= a, AN.at < b, *near)):
        r = line(d, "Rides and parcels"); r["asked"] = (r["asked"] or 0) + 1; r["answered"] = (r["answered"] or 0) + bool(said_)
        if said_: r["_a"].append(max(0, said_ - at))
    X = L.LiftStar
    for d, t, n in db.execute(select(X.about_id, func.sum(X.stars), func.count()).join(LO, (LO.id == X.order_id) & (LO.driver_id == X.about_id)).where(X.at >= a, X.at < b, *near).group_by(X.about_id)): line(d, "Rides and parcels")["_s"] = (t, n)
    who = _handle(db, {d for _, d in out})
    return [{"driver": who.get(d, ""), "work": w, **{k: v for k, v in r.items() if k[0] != "_"}, "answer": _mid(r["_a"]), "minutes": _mid(r["_t"]), "stars": _stars(*r["_s"]), "starsN": r["_s"][1] if w != "Deliveries" else None} for (w, d), r in sorted(out.items(), key=lambda x: (x[0][0], -x[1]["done"], x[0][1]))]

def rows(db: Session, name: str, a: int, b: int, q: Pick) -> list[dict]:
    if name in KINDS: return _bookings(db, name, a, b, q)
    if name == "joined": return _joined(db, a, b, q)
    if name == "offers_used": return _offers(db, a, b, q)
    if name == "payments": return _payments(db, a, b)
    if name == "store_work": return _store_work(db, a, b, q)
    if name == "driver_work": return _driver_work(db, a, b, q)
    raise HTTPException(404, "No such report")
