"""All bookings in one list for staff (owner 27 Dec, spec 2, 3 and 20; switch bookingDesk OFF, staff only).
It only reads. Orders, tables, visits, home helpers, lifts, parcels, travel and orders in our own apps stay in their own tables with their own steps; here each is
shown in the same columns and with one of the 15 common words. What can be done with one is done at its own desk, which the row opens.

  GET /admin/bookings          q (number, customer, store, driver) · kind · word · from, to (days) · by made|begins · state · district · zone · later · sort · down · after · limit
  GET /admin/bookings.csv      the same rows as a file, up to 5,000 (the right to export is asked)
  GET /admin/bookings/one      kind, id: the steps, and links to payment, money back and its own desk
  GET /admin/bookings/numbers  the first page: counted from the rows, "None yet" where there is nothing
  GET /admin/bookings/words    the 15 words, and which own step stands under which

A kind is only shown to staff with the right of its own desk; staff of some places see those places. Never a door, a phone number or a code.
When a booking is made its drawn zone is kept once (shop_orders.zone_id, or KV order_zone for the others) while the switch is on; a zone drawn later never moves an old booking."""
import dataclasses, datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import BigInteger, Boolean, String, and_, case, cast, exists, func, literal, null, or_, select, union_all
from sqlalchemy.orm import Session, aliased
from . import config_resolver as R, models as M, models_lift as L, models_shop as S, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models_mobility import TravelRequest as TQ
from .models_onetap import OneTapOrder as OT
from .models_shop_drivers import ShopDriver as DR, ShopJob as J
from .perms import perm, user_perms
from .security import audit

router = APIRouter(tags=["bookings-all"]); FLAG = "bookingDesk"
BASE["features"].setdefault(FLAG, False); META.setdefault(FLAG, ("core", "vibeloop15", "normal", []))
P, O, ST, BK, LO = S.ShopOrderPart, S.ShopOrder, S.ShopStore, S.ShopBooking, L.LiftOrder
IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); DAY = 86_400_000; ZONE_NS = "order_zone"; MOST = 5000

def live(db: Session, key: str = FLAG) -> bool: return R.resolve(db, None, narrow=False)["features"].get(key) is True
def need(db: Session, key: str = FLAG) -> None:
    if not live(db, key): raise HTTPException(404, "Not found")

# ---------------------------------------------------------------- the common words, and which own step stands under which
WORDS = {"draft": "Not finished yet", "pending": "Waiting for an answer", "confirmed": "Confirmed", "accepted": "Accepted", "rejected": "Not possible", "preparing": "Being prepared", "ready": "Ready for pickup", "assigned": "Driver found",
         "transit": "On the way", "completed": "Completed", "cancelled": "Cancelled", "refund_pending": "Money back is waiting", "refunded": "Money went back", "failed": "Didn't work", "expired": "Time was over"}
OVER = ("rejected", "completed", "cancelled", "refunded", "failed", "expired")
ORDER = {"placed": "pending", "accepted": "accepted", "preparing": "preparing", "packed": "ready", "picked_up": "transit", "delivered": "completed", "refused": "rejected", "cancelled": "cancelled", "came_back": "failed"}
BOOK = {"asked": "pending", "search": "pending", "yes": "confirmed", "no": "rejected", "came": "completed", "missed": "failed", "cancelled": "cancelled"}
RIDE = {"asking": "pending", "paying": "draft", "booked": "assigned", "here": "assigned", "riding": "transit", "done": "completed", "cancelled": "cancelled", "ended": "expired", "not_there": "failed"}
PARCEL = {"booked": "confirmed", "way": "transit", "counter": "transit", "sent": "transit", "got": "completed", "back": "failed", "cancelled": "cancelled"}
TRAVEL = {"asked": "pending", "yes": "confirmed", "no": "rejected", "out": "transit", "done": "completed", "missed": "failed", "cancelled": "cancelled"}
OWNAPP = {"link": "draft", "unknown": "pending", "asked": "pending", "placed": "accepted", "accepted": "accepted", "running": "transit", "done": "completed", "delivered": "completed", "completed": "completed", "cancelled": "cancelled", "failed": "failed", "refused": "rejected"}

@dataclasses.dataclass(frozen=True)
class Kind: name: str; area: str; desk: str; words: dict; by_place: bool = True
KINDS = {"food": Kind("Food order", "shop_help", "orders", ORDER), "pickup": Kind("Pickup at the store", "shop_help", "orders", ORDER), "shop": Kind("Shop order", "shop_help", "orders", ORDER),
         "table": Kind("Table", "shop_stores", "", BOOK), "visit": Kind("Visit at a store", "shop_stores", "", BOOK), "home": Kind("Home helper", "shop_help", "home-visits", BOOK),
         "ride": Kind("Ride", "shop_help", "lift-now", RIDE), "parcel": Kind("Parcel with a driver", "shop_help", "lift-now", RIDE), "post": Kind("Parcel by courier or post", "shop_drivers", "parcels", PARCEL),
         "travel": Kind("Travel", "config", "", TRAVEL, False), "ownapp": Kind("Order in our own app", "support", "", OWNAPP, False)}

def cooks():
    from .shop_orders import COOKS
    return ST.kind.op("~*")(COOKS.pattern)
def _homes():
    from .home_services import PART
    return ST.kind.in_(PART)
def _of(col, words: dict): return case(words, value=col, else_="pending")
def _t(x=None): return cast(null() if x is None else x, String)
def _n(x=None): return cast(null() if x is None else x, BigInteger)

def _row(kind, id, number, own, word, person, store, driver, at, begins, later, amount, st, di, zone, service):
    return [_t(kind if not isinstance(kind, str) else literal(kind)).label("kind"), _t(id).label("id"), _t(number).label("number"), _t(own).label("own"), _t(word).label("word"), _t(person).label("person"), _t(store).label("store"), _t(driver).label("driver"),
            _n(at).label("at"), _n(begins).label("begins"), cast(later, Boolean).label("later"), _n(amount).label("amount"), _t(st).label("state"), _t(di).label("district"), _t(zone).label("zone"), _t(service).label("service")]

def _zone(ref):
    k = aliased(M.KV); return select(k.value["zone"].as_string()).where(k.ns == ZONE_NS, k.key == ref).scalar_subquery()

def _selects() -> dict[str, object]:
    """One reading for each table; the names of KINDS that come out of it."""
    paid_back = exists().where(L.LiftFee.order_id == LO.id, L.LiftFee.kind == "person", L.LiftFee.state == "back")
    late = P.steps[-1]["who"].as_string() == "T"
    word = case((O.pay_state == "waiting", "draft"), (O.pay_state == "failed", "failed"), (O.pay_state == "back_all", "refunded"), ((P.state.in_(("cancelled", "refused", "came_back"))) & (O.pay_state == "paid"), "refund_pending"),
                ((P.state == "cancelled") & late, "expired"), ((P.state == "packed") & J.driver_id.is_not(None), "assigned"), else_=_of(P.state, ORDER))
    orders = select(*_row(case((P.service == "collect", "pickup"), (cooks(), "food"), else_="shop"), P.id, O.number, P.state, word, O.buyer_id, P.store_id, J.driver_id, P.at, func.coalesce(O.later_at, P.at), O.later_at.is_not(None), P.total,
                    ST.state_code, ST.district, O.zone_id, P.service)).join(O, O.id == P.order_id).join(ST, ST.id == P.store_id).outerjoin(J, J.order_ref == P.id).where(O.way != "outside")
    books = select(*_row(case((_homes(), "home"), (cooks(), "table"), else_="visit"), BK.id, func.upper(func.right(BK.id, 8)), BK.state, _of(BK.state, BOOK), BK.user_id, BK.store_id, None, BK.at, BK.from_at, literal(True), None,
                   ST.state_code, ST.district, _zone(BK.id), None)).join(ST, ST.id == BK.store_id)
    rides = select(*_row(case((LO.service == "parcel", "parcel"), else_="ride"), LO.id, LO.number, LO.state, case((LO.state.in_(("cancelled", "ended")) & paid_back, "refunded"), else_=_of(LO.state, RIDE)), LO.person_id, None, LO.driver_id, LO.at, LO.begin_at, LO.later_at.is_not(None),
                   LO.price, LO.state_code, LO.district, _zone(LO.id), LO.service))
    v = M.KV.value; post = select(*_row("post", M.KV.key, func.split_part(M.KV.key, ":", 2), v["state"].as_string(), _of(v["state"].as_string(), PARCEL), func.split_part(M.KV.key, ":", 1), None, None, cast(v["at"].as_string(), BigInteger), cast(v["at"].as_string(), BigInteger), literal(False),
                   cast(v["price"].as_string(), BigInteger), v["place"][0].as_string(), v["place"][1].as_string(), _zone(M.KV.key), v["way"].as_string())).where(M.KV.ns == "shopparcel", v["state"].as_string().is_not(None))
    travel = select(*_row("travel", TQ.id, TQ.number, TQ.state, _of(TQ.state, TRAVEL), TQ.user_id, None, None, TQ.at, TQ.from_at, literal(True), TQ.total_paise, None, None, None, TQ.kind))
    own = select(*_row("ownapp", OT.id, func.upper(func.right(OT.id, 8)), OT.state, _of(OT.state, OWNAPP), OT.user_id, None, None, OT.at, OT.at, literal(False), OT.total_minor, None, None, None, OT.app))
    return {"food pickup shop": orders, "table visit home": books, "ride parcel": rides, "post": post, "travel": travel, "ownapp": own}

def table_of(kinds: list[str]):
    """The rows of these kinds as one table to ask from."""
    got = [q for names, q in _selects().items() if set(names.split()) & set(kinds)]; return union_all(*got).subquery("bookings") if got else None

def kinds_for(db: Session, a: M.User, w: SA.Where, area: str | None = None) -> list[str]:
    mine = None if a.role == "owner" else user_perms(db, a)
    return [k for k, x in KINDS.items() if (mine is None or f"{area or x.area}.read" in mine) and (x.by_place or w.all)]

def near(t, w: SA.Where, state: str = "", district: str = "", zone: str = "") -> list:
    return [x for x in (w.sql(t.c.state, t.c.district), t.c.state == state if state else None, t.c.district == district if district else None, t.c.zone == zone if zone else None) if x is not None]

def day_ms(d: str, after: int = 0) -> int:
    try: x = dt.date.fromisoformat(d) + dt.timedelta(after)
    except ValueError: raise HTTPException(422, "Give the day as 2026-12-27")
    return int(dt.datetime(x.year, x.month, x.day, tzinfo=IST).timestamp() * 1000)

@dataclasses.dataclass
class Find: q: str = ""; kind: str = ""; word: str = ""; frm: str = ""; to: str = ""; by: str = "made"; state: str = ""; district: str = ""; zone: str = ""; later: bool = False; sort: str = "at"; down: bool = True; store: str = ""

def _find(q: str = Query("", max_length=80), kind: str = Query("", max_length=80), word: str = Query("", max_length=20), frm: str = Query("", alias="from", max_length=10), to: str = Query("", max_length=10), by: Literal["made", "begins"] = "made", state: str = Query("", max_length=4),
          district: str = Query("", max_length=90), zone: str = Query("", max_length=60), later: bool = False, sort: Literal["at", "begins", "amount", "word", "kind"] = "at", down: bool = True, store: str = Query("", max_length=40)) -> Find:
    return Find(q.strip(), kind, word, frm, to, by, state, district, zone, later, sort, down, store)

def query(db: Session, a: M.User, f: Find):
    """(table, filters) for this person: refused outside their places, empty without a right."""
    w = SA.where_of(db, a)
    if (f.state or f.district) and not (w.covers(f.state or f.district.split(":")[0], f.district or None) or (not f.district and any(x.startswith(f.state + ":") for x in w.districts))): raise HTTPException(403, "Your access doesn't cover this place")
    asked = [x for x in f.kind.split(",") if x]
    if bad := [x for x in asked if x not in KINDS]: raise HTTPException(422, f"Unknown kind: {bad[0][:20]}")
    if f.word and f.word not in (*WORDS, "open", "over"): raise HTTPException(422, "Unknown state")
    mine = kinds_for(db, a, w); want = [k for k in asked or mine if k in mine]; t = table_of(want)
    if t is None: return None, []
    c = [t.c.kind.in_(want), *near(t, w, f.state, f.district, f.zone)]; col = t.c.begins if f.by == "begins" else t.c.at
    if f.word: c.append(t.c.word.in_(OVER) if f.word == "over" else t.c.word.not_in(OVER) if f.word == "open" else t.c.word == f.word)
    if f.frm: c.append(col >= day_ms(f.frm))
    if f.to: c.append(col < day_ms(f.to, 1))
    if f.later: c.append(t.c.later.is_(True))
    if f.store: c.append(t.c.store == f.store)
    if f.q:
        who = select(M.User.id).where(or_(M.User.name.icontains(f.q, autoescape=True), M.User.handle.icontains(f.q.lstrip("@"), autoescape=True))); shops = select(ST.id).where(ST.name.icontains(f.q, autoescape=True))
        c.append(or_(t.c.number.icontains(f.q, autoescape=True), t.c.person.in_(who), t.c.driver.in_(who), t.c.store.in_(shops)))
    return t, c

HEAD = [["kind", "Kind"], ["number", "Number"], ["word", "State"], ["person", "Customer"], ["store", "Store"], ["driver", "Driver"], ["at", "Made"], ["begins", "For"], ["amount", "Price"], ["place", "Place"]]

def _names(db: Session, rs) -> tuple[dict, dict, dict, dict]:
    us = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_({i for r in rs for i in (r.person, r.driver) if i})))} if rs else {}
    ss = dict(db.execute(select(ST.id, ST.name).where(ST.id.in_({r.store for r in rs if r.store}))).all()) if rs else {}
    places = {d: (SA._names(db, d) or {}).get("name", d) for d in {r.district or r.state for r in rs if r.district or r.state}}; return us, ss, places, R.zones(db)

def _out(r, names) -> dict:
    us, ss, places, zs = names
    return {"kind": r.kind, "kindName": KINDS[r.kind].name, "id": r.id, "number": r.number, "word": r.word, "wordName": WORDS[r.word], "own": r.own, "person": SA.person(us.get(r.person), "Left LoopVib") if r.person else None, "store": {"id": r.store, "name": ss.get(r.store, "")} if r.store else None,
            "driver": SA.person(us.get(r.driver), "Left LoopVib") if r.driver else None, "at": r.at, "begins": r.begins, "later": r.later, "amount": r.amount, "place": places.get(r.district or r.state) if r.district or r.state else None, "zone": (zs.get(r.zone) or {}).get("name", r.zone) if r.zone else None, "service": r.service}

def _any(a: M.User = Depends(perm()), db: Session = Depends(get_db)) -> M.User:
    """Staff with the right of at least one of the desks, whether the switch is on or not."""
    if a.role != "owner" and not user_perms(db, a) & {f"{x.area}.read" for x in KINDS.values()}: raise HTTPException(403, "None of the bookings are part of your work")
    return a
STAFF = _any
@router.get("/admin/bookings")
def rows(f: Find = Depends(_find), after: int = Query(0, ge=0, le=100_000), limit: int = Query(50, ge=1, le=100), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    need(db); w = SA.where_of(db, a); mine = kinds_for(db, a, w)
    if not mine: raise HTTPException(403, "None of the bookings are part of your work")
    t, c = query(db, a, f); got = []; n = 0
    if t is not None:
        col = t.c[f.sort]; got = db.execute(select(t).where(*c).order_by((col.desc() if f.down else col.asc()).nulls_last(), t.c.at.desc(), t.c.id).offset(after).limit(limit + 1)).all(); n = db.scalar(select(func.count()).select_from(t).where(*c))
    names = _names(db, got[:limit]); mine_p = user_perms(db, a) if a.role != "owner" else None
    return {"rows": [_out(r, names) for r in got[:limit]], "next": after + limit if len(got) > limit else None, "count": n, "head": HEAD, "kinds": [{"key": k, "name": KINDS[k].name} for k in mine], "words": [{"key": k, "name": v} for k, v in WORDS.items()],
            "zones": [{"key": k, "name": z.get("name") or k} for k, z in R.zones(db).items() if z.get("shapes")] if w.all else [], "canExport": mine_p is None or any(f"{KINDS[k].area}.export" in mine_p for k in mine)}

@router.get("/admin/bookings.csv")
def file(f: Find = Depends(_find), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    need(db); w = SA.where_of(db, a); mine = kinds_for(db, a, w); have = user_perms(db, a) if a.role != "owner" else None
    ok = [k for k in mine if have is None or f"{KINDS[k].area}.export" in have]; asked = [x for x in f.kind.split(",") if x]
    if not ok or any(k in mine and k not in ok for k in asked): raise HTTPException(403, "Your role doesn't include taking this list out")
    from .csv_safe import sheet
    f.kind = ",".join(asked or ok); t, c = query(db, a, f); got = db.execute(select(t).where(*c).order_by(t.c.at.desc(), t.c.id).limit(MOST)).all() if t is not None else []; names = _names(db, got)
    when = lambda x: f"{dt.datetime.fromtimestamp(x / 1000, IST):%Y-%m-%d %H:%M}" if x else ""; who = lambda x: x["name"] if isinstance(x, dict) else x or ""      # noqa: E731
    lines = [[h for _, h in HEAD] + ["Zone"], *[[o["kindName"], o["number"], o["wordName"], who(o["person"]), who(o["store"]), who(o["driver"]), when(o["at"]), when(o["begins"]), "" if o["amount"] is None else f"{o['amount'] / 100:.2f}", o["place"] or "", o["zone"] or ""] for o in (_out(r, names) for r in got)]]
    audit(db, a.handle, "bookings.file", f"{len(got)} lines"); db.commit()
    return Response("﻿" + sheet(lines), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="bookings.csv"', "Cache-Control": "no-store"})

def _steps(db: Session, r) -> list[dict]:
    """The steps without a person's words: what changed and when."""
    m = {"orders": P, "lift-now": LO}.get(KINDS[r.kind].desk)
    if m: x = db.get(m, r.id); return [{"to": s.get("to"), "word": WORDS[KINDS[r.kind].words.get(s.get("to"), "pending")], "at": s.get("at")} for s in x.steps or []]
    x = db.get({"travel": TQ}.get(r.kind, BK), r.id) if r.kind in ("travel", "table", "visit", "home") else None
    return [{"to": s.get("to"), "word": WORDS[KINDS[r.kind].words.get(s.get("to"), "pending")], "at": s.get("at")} for s in getattr(x, "steps", None) or []]

def pay_ref(db: Session, kind: str, id: str) -> str | None:
    """The payment this booking was paid with, if it was paid online."""
    if kind in ("food", "pickup", "shop"): p = db.get(P, id); o = db.get(O, p.order_id) if p else None; return o.pay_order_id if o else None
    if kind in ("ride", "parcel"): o = db.get(LO, id); return o.pay_id if o else None

@router.get("/admin/bookings/one")
def one(kind: str = Query(max_length=10), id: str = Query(max_length=90), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    need(db); w = SA.where_of(db, a)
    if kind not in kinds_for(db, a, w): raise HTTPException(404, "Not found")
    t = table_of([kind]); r = db.execute(select(t).where(t.c.kind == kind, t.c.id == id, *near(t, w))).first()
    if not r: raise HTTPException(404, "Not found")
    x = _out(r, _names(db, [r])); have = user_perms(db, a) if a.role != "owner" else None; desk = KINDS[kind].desk; steps = _steps(db, r) or [{"to": "made", "word": "Made", "at": r.at}]
    out = {**x, "steps": steps, "links": [{"name": "Open its own desk", "href": f"#/shop?desk={desk}&open={id}"}] if desk else [{"name": "Open travel", "href": "#/travel"}] if kind == "travel" else []}
    if r.person and (have is None or "users.read" in have): out["links"].append({"name": "Open the customer", "href": f"#/users?open={r.person}"})
    if r.store and (have is None or "shop_stores.read" in have): out["links"].append({"name": "Open the store", "href": f"#/shop?desk={'home-helpers' if kind == 'home' else 'sellers'}&open={r.store}"})
    if (ref := pay_ref(db, kind, id)) and (have is None or have & {"finance.read", "shop_money.read"}) and (o := db.get(M.Order, ref)):
        from .models_recon import Refund
        out["payment"] = {"id": o.id, "status": o.status, "amount": o.amount, "at": o.at, "test": o.test_mode}
        out["back"] = [{"id": y.id, "amount": y.amount, "status": y.status, "at": y.at} for y in db.scalars(select(Refund).where(Refund.order_id == o.id).order_by(Refund.at))]
        if have is None or "finance.read" in have: out["links"].append({"name": "Open the payment", "href": "#/txmon"})
    return out

@router.get("/admin/bookings/words")
def words(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    need(db); return {"words": [{"key": k, "name": v, "from": [f"{x.name}: {s}" for x in KINDS.values() for s, y in x.words.items() if y == k]} for k, v in WORDS.items()]}


# ---------------------------------------------------------------- the first page: counted, never made up
def _real(): return M.Order.test_mode.is_(False)
def numbers_of(db: Session, w: SA.Where, have: set | None) -> list[dict]:
    """Groups of numbers this person may see. A number is None when nothing was ever recorded there."""
    can = lambda *r: have is None or bool(have & {f"{x}.read" for x in r}); now = M.now_ms(); today = day_ms(dt.datetime.now(IST).date().isoformat()); out = []      # noqa: E731
    def group(name: str, items: list) -> None: out.append({"name": name, "items": [{"name": n, "value": v, "kind": k, "href": h} for n, v, k, h in items]})
    def count(q): return db.scalar(q) or 0
    if can("users") and w.all: n = count(select(func.count()).select_from(M.User).where(M.User.handle.not_like("deleted%"))); group("People", [("Customers", n or None, "count", "#/users"), ("Joined today", count(select(func.count()).select_from(M.User).where(M.User.created_at >= today)) if n else None, "count", "#/users")])
    if can("shop_stores"):
        f = [x for x in (w.sql(ST.state_code, ST.district),) if x is not None]; food_ = cooks().label("food"); by = {(c, s): n for c, s, n in db.execute(select(food_, ST.state, func.count()).where(*f, ST.state != "draft").group_by(food_, ST.state))}
        for food, name in ((True, "Restaurants"), (False, "Other stores and vendors")):
            any_ = any(k[0] is food for k in by); g = lambda s: by.get((food, s), 0) if any_ else None      # noqa: B023, E731
            group(name, [("Open", g("open"), "count", "#/shop?desk=sellers"), ("Waiting for a check", g("waiting"), "count", "#/shop?desk=sellers"), ("Blocked", g("blocked"), "count", "#/shop?desk=sellers")])
    if can("shop_drivers"):
        f = [DR.state_code.in_({*w.states, *(d.split(":")[0] for d in w.districts)})] if not w.all else []; by = dict(db.execute(select(DR.state, func.count()).where(*f, DR.state != "draft").group_by(DR.state)).all()); any_ = bool(by)
        group("Drivers", [("Allowed", by.get("open", 0) if any_ else None, "count", "#/shop?desk=drivers"), ("Waiting for a check", by.get("waiting", 0) if any_ else None, "count", "#/shop?desk=drivers"), ("On duty now", count(select(func.count()).select_from(DR).where(*f, DR.state == "open", DR.on_since.is_not(None))) if any_ else None, "count", "#/shop?desk=drivers")])
    kinds = [k for k, x in KINDS.items() if can(x.area) and (x.by_place or w.all)]
    if (t := table_of(kinds)) is not None:
        by = {k: (n, op, td, ps) for k, n, op, td, ps in db.execute(select(t.c.kind, func.count(), func.count().filter(t.c.word.not_in(OVER)), func.count().filter(t.c.at >= today), func.count().filter(t.c.later.is_(True), t.c.begins > now, t.c.word.not_in(OVER))).where(t.c.kind.in_(kinds), *near(t, w)).group_by(t.c.kind))}
        group("Bookings, open now", [(KINDS[k].name, by[k][1] if k in by else None, "count", f"#/bookall?kind={k}&word=open") for k in kinds]); group("Bookings made today", [(KINDS[k].name, by[k][2] if k in by else None, "count", f"#/bookall?kind={k}") for k in kinds])
        group("Booked for later", [("Still to come", sum(x[3] for x in by.values()) if by else None, "count", "#/bookall?later=1&by=begins")])
    if can("shop_money", "finance") and w.all:
        since = today - 30 * DAY; o = M.Order; tot = lambda *c: (lambda r: r[0] if r[1] else None)(db.execute(select(func.coalesce(func.sum(o.amount), 0), func.count()).where(o.status == "paid", _real(), o.paid_at >= since, *c)).one())      # noqa: E731
        from .models_recon import Refund as RF
        plan = lambda what: _plan_money(db, since, what)      # noqa: E731
        fees = db.execute(select(func.coalesce(func.sum(L.LiftFee.amount), 0), func.count()).where(L.LiftFee.state == "paid", L.LiftFee.kind.in_(("person", "driver")), L.LiftFee.state_at >= since)).one()
        se = dict(db.execute(select(S.ShopSettlement.state, func.count()).group_by(S.ShopSettlement.state)).all()); bad = db.execute(select(func.count()).select_from(o).where(o.status == "failed", _real(), o.at >= since)).scalar(); tried = count(select(func.count()).select_from(o).where(_real(), o.at >= since))
        back = db.execute(select(func.coalesce(func.sum(RF.amount), 0), func.count()).join(o, o.id == RF.order_id).where(_real(), RF.at >= since)).one()
        group("Money, last 30 days", [("Paid online", tot(), "money", "#/shop?desk=collected"), ("Fees on rides", fees[0] if fees[1] else None, "money", "#/shop?desk=lift-money"), ("Joining and opening", plan("opening"), "money", "#/shop?desk=reports"), ("Plans of stores", plan("plan"), "money", "#/shop?desk=plans"),
                                      ("Money back asked", back[0] if back[1] else None, "money", "#/shop?desk=cash-back"), ("Payments that failed", bad if tried else None, "count", "#/txmon"), ("Settlements waiting", (se.get("waiting", 0) + se.get("ready", 0) + se.get("held", 0)) if se else None, "count", "#/shop?desk=to-stores")])
    if can("shop_money"):
        f = [x for x in (w.sql(ST.state_code, ST.district),) if x is not None]; q = select(func.count(), func.count().filter(S.ShopOffer.state == "live", or_(S.ShopOffer.until_at.is_(None), S.ShopOffer.until_at > now))).select_from(S.ShopOffer).outerjoin(ST, ST.id == S.ShopOffer.store_id).where(*f)
        n, on_ = db.execute(q).one(); group("Offers", [("Running now", on_ if n else None, "count", "#/shop?desk=offers")])
    return out

def _plan_money(db: Session, since: int, what: str) -> int | None:
    """What stores paid for plans, or to open, by the lines kept with each payment."""
    got = [l["gross"] for v, in db.execute(select(M.KV.value).join(S.ShopPlanUse, S.ShopPlanUse.id == M.KV.key).outerjoin(M.Order, M.Order.id == S.ShopPlanUse.pay_order_id).where(M.KV.ns == "shop_paid", S.ShopPlanUse.from_at >= since, S.ShopPlanUse.state != "waiting", or_(M.Order.id.is_(None), _real())).limit(20_000)) for l in (v or {}).get("lines") or [] if (l.get("kind") == "plan") == (what == "plan")]
    return sum(got) if got else None

def by_zone(db: Session, a: M.User, w: SA.Where, since: int, until: int | None = None) -> list[dict]:
    """Results in each drawn zone; bookings outside every zone are one line."""
    kinds = kinds_for(db, a, w); t = table_of(kinds)
    if t is None: return []
    zs = R.zones(db); q = select(t.c.zone, func.count(), func.count().filter(t.c.word == "completed"), func.count().filter(t.c.word.in_(("cancelled", "refunded", "refund_pending", "rejected"))), func.count().filter(t.c.word.in_(("expired", "failed")))).where(t.c.kind.in_(kinds), t.c.at >= since, *([t.c.at < until] if until else []), *near(t, w)).group_by(t.c.zone).order_by(func.count().desc()).limit(200)
    return [{"zone": (zs.get(z) or {}).get("name", z) if z else "Outside the drawn zones", "all": n, "done": d, "off": c, "lost": x} for z, n, d, c, x in db.execute(q)]

@router.get("/admin/bookings/numbers")
def numbers(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    need(db); w = SA.where_of(db, a); have = user_perms(db, a) if a.role != "owner" else None; now = M.now_ms()
    return {"groups": numbers_of(db, w, have), "zones": by_zone(db, a, w, now - 30 * DAY), "asOf": now, "place": "All India" if w.all else ", ".join((SA._names(db, k) or {}).get("name", k) for k in (*w.states, *w.districts))}


# ---------------------------------------------------------------- the zone of a booking, kept once
def stamp(db: Session, since_ms: int = 3_600_000) -> int:
    """New bookings of the last hour get the drawn zone of their place. Runs with the shop's clock. The caller commits."""
    from . import map_shapes as MS
    zs = {k: z for k, z in R.zones(db).items() if z.get("shapes")}; since = M.now_ms() - since_ms; n = 0
    if not zs: return 0
    pick = lambda lat, lng: MS.pick(zs, lat, lng) if lat is not None and lng is not None else None      # noqa: E731
    for o in db.scalars(select(O).where(O.at >= since, O.zone_id.is_(None), O.way != "outside").order_by(O.at.desc()).limit(500).with_for_update(skip_locked=True)):
        p = o.place or {}; lat, lng = p.get("lat"), p.get("lng")
        if lat is None: lat, lng = db.execute(select(ST.lat, ST.lng).join(P, P.store_id == ST.id).where(P.order_id == o.id).limit(1)).first() or (None, None)      # collected at the store
        if z := pick(lat, lng): o.zone_id = z; n += 1
    k = aliased(M.KV); none = lambda col: ~exists().where(k.ns == ZONE_NS, k.key == col)      # noqa: E731
    new = [(i, x, y, "lift") for i, x, y in db.execute(select(LO.id, LO.from_lat, LO.from_lng).where(LO.at >= since, none(LO.id)).limit(500))] + [(i, x, y, "book") for i, x, y in db.execute(select(BK.id, ST.lat, ST.lng).join(ST, ST.id == BK.store_id).where(BK.at >= since, none(BK.id)).limit(500))]
    from sqlalchemy.dialects.postgresql import insert
    for i, lat, lng, what in new:
        if z := pick(lat, lng): n += db.scalar(insert(M.KV).values(ns=ZONE_NS, key=i, value={"zone": z, "at": M.now_ms(), "kind": what}).on_conflict_do_nothing().returning(M.KV.key)) is not None
    return n

def sweep(db: Session) -> None:
    if live(db): stamp(db); db.commit()
