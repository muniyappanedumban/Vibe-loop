"""The five Lift desks of the admin (owner 16 Dec, "OK all" with tips; plan .coord/LIFT_PLAN.md). They only show and call what others wrote: lift.py (vibeloop4), lift_money.py (vibeloop5), lift_permits.py.

  lift-now       what runs, what is late or went wrong, finding one by its number; staff can cancel, finish or allow the code again
  lift-places    which part is open for all of India, a state or a city. A paid lift waits for the state's paper ("Before we go live")
  lift-prices    start, least and most for each kind and place; tips: the amounts offered and the highest one
  lift-vehicles  vehicles to check
  lift-money     LoopVib's own fees. Fares and tips are never ours and aren't here
The fees themselves are rules on "Plans and fees". Nothing is filled in: empty = that part stays off. Prices and tips need a second person when the money check asks for one."""
from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import lift as F, makerchecker as MC, models as M, models_lift as L, shop_admin as SA
from .geo_india import GeoDistrict, GeoState, ensure_seed
from .kvutil import kv_lock
from .models_shop_drivers import ShopDriver as SD
from .security import audit

O, V, FEE = L.LiftOrder, L.LiftVehicle, L.LiftFee
KIND = {s: F.PARTS[k][0] for s, k in F.SWITCH.items()}; DAY = 86_400_000
STATE = {"asking": "Asking drivers", "paying": "Paying our fee", "booked": "Booked", "here": "Driver is there", "riding": "On the way", "done": "Done", "cancelled": "Cancelled", "ended": "Nobody took it", "not_there": "Somebody didn't come"}
WHO = {"P": "The person", "D": "The driver", "M": "The payment", "T": "The time was over", "A": "Staff"}
VTAB = [["waiting", "To check"], ["open", "Allowed"], ["paused", "Paused"], ["refused", "Sent back"]]
def _f(key, name, kind="text", must=False, note="", value=None, **kw) -> dict: return {"key": key, "name": name, "kind": kind, "must": must, "note": note, "value": value, **kw}
def _off(q: SA.Ask) -> int: return int(q.after) if q.after.isdigit() else 0
def _page(rows: list, q: SA.Ask, off: int) -> str | None: return str(off + q.limit) if len(rows) > q.limit else None
def _name(u: M.User | None) -> dict | str: return SA.person(u)
def _place(db: Session, k: str) -> str: return (SA._names(db, k) or {"name": k})["name"]
def _people(db: Session, ids) -> dict: ids = {i for i in ids if i}; return {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}


# ---------------------------------------------------------------- what runs now
def _late(o: O, now: int) -> bool: return o.state in ("booked", "here") and now > o.begin_at + 15 * F.MIN or o.state == "riding" and now > o.end_at + 30 * F.MIN
def _help(db: Session) -> list[str]:
    """Lifts where the person said "not OK" (liftCheck) and nobody of the staff has answered yet."""
    return list(db.scalars(select(M.KV.key).where(M.KV.ns == "lift_check", M.KV.value["open"].as_string() == "true").limit(500)))
@SA.desk("lift-now", "Lifts and parcels", area="shop_help", group="Lift", busy=lambda db: True)
def now_(db: Session, a: M.User, q: SA.Ask) -> dict:
    off, now, sos = _off(q), M.now_ms(), _help(db); w = [x for x in (q.where.sql(O.state_code, O.district),) if x is not None] + ([O.state_code == q.state] if q.state else []) + ([O.district == q.district] if q.district else []); order = (O.begin_at, O.id)
    if q.q:      # one that somebody calls about: also a finished one
        w.append(or_(O.number.icontains(q.q, autoescape=True), O.person_id.in_(p := select(M.User.id).where(or_(M.User.name.icontains(q.q, autoescape=True), M.User.handle.icontains(q.q, autoescape=True)))), O.driver_id.in_(p))); order = (O.at.desc(), O.id)
    elif q.tab == "bad": w.append(or_((O.state.in_(("booked", "here"))) & (O.begin_at < now - 15 * F.MIN), (O.state == "riding") & (O.end_at < now - 30 * F.MIN), O.tries > 2, O.id.in_(sos), (O.state == "not_there") & (O.state_at > now - 7 * DAY))); order = (O.begin_at.desc(), O.id)
    else: w.append(O.state.not_in(L.OVER))
    rows = list(db.scalars(select(O).where(*w).order_by(*order).offset(off).limit(q.limit + 1))); us = _people(db, [i for o in rows for i in (o.person_id, o.driver_id)])
    return {"tabs": [["", "Now"], ["bad", "Late or a problem"]], "head": ["Number", "Kind", "Person", "Driver", "Way", "Begins", "State"], "next": _page(rows, q, off), "note": "Search finds finished ones too. The door, the codes and the chat are never shown here.",
            "rows": [{"id": o.id, "cells": [o.number, KIND.get(o.service, o.service), _name(us.get(o.person_id)), _name(us.get(o.driver_id)) if o.driver_id else "Nobody yet", f"{o.from_name} to {o.to_name}", {"at": o.begin_at}, STATE[o.state] + (", late" if _late(o, now) else "") + (", asked for help" if o.id in sos else "")]} for o in rows[:q.limit]]}

@SA.one("lift-now")
def now_one(db: Session, a: M.User, rid: str) -> dict | None:
    o = db.get(O, rid)
    if not o: return None
    chk = db.get(M.KV, ("lift_check", o.id)); chk = (chk.value or {}) if chk else {}; us = _people(db, (o.person_id, o.driver_id)); can = lambda to: "A" in F.MOVES.get((o.state, to), "")
    return {"title": f"{o.number}, {KIND.get(o.service, o.service)}", "tags": [STATE[o.state], *(["Late"] if _late(o, M.now_ms()) else []), *(["Asked for help"] if chk.get("open") else [])], "place": {"state": o.state_code, "district": o.district},
            "facts": [*([["Said they aren't OK", "They were shown 112", {"at": chk["help"][-1]}]] if chk.get("help") else []), ["Person", "", _name(us.get(o.person_id))], ["Driver", "", _name(us.get(o.driver_id)) if o.driver_id else "Nobody yet"], ["Way", f"{o.km} km", f"{o.from_name} to {o.to_name}"], ["Begins", "", {"at": o.begin_at}], ["Seats", "", o.seats], ["Fare", "From the person to the driver, never through us", {"paise": o.price} if o.price is not None else "Not agreed yet"],
                      ["Our fee from the person", "", {"paise": o.fee} if o.fee is not None else "None"], ["Wrong codes", "", o.tries], *([["Why", "", o.why]] if o.why else [])],
            "table": {"head": ["When", "What", "Who"], "rows": [[{"at": s["at"]}, STATE.get(s["to"], s["to"]), WHO.get(s.get("who"), "")] for s in o.steps or []]},
            "actions": [*([{"key": "helped", "name": "I have talked to them"}] if chk.get("open") else []), *([{"key": "codes", "name": "Let them try the code again"}] if o.tries and o.state in ("here", "riding") else []), *([{"key": "done", "name": "They have arrived"}] if can("done") else []), *([{"key": "cancelled", "name": "Cancel it, tell both", "danger": True}] if can("cancelled") else [])]}

@SA.act("lift-now")
def now_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    o = F.locked(db, rid)
    if not o: raise HTTPException(404, "Not found")
    if a.id in (o.person_id, o.driver_id): raise HTTPException(403, "Somebody else must decide about your own lift")
    if action == "helped":
        r = kv_lock(db, "lift_check", o.id, {})
        if not (r.value or {}).get("open"): raise HTTPException(409, "Somebody has done this already")
        r.value = {**r.value, "open": False}; return {"said": "Done"}
    if action == "codes": o.tries = 0; return {"said": "They can try again"}
    F.move(db, o, action, "A", a.id, reason if action == "cancelled" else ""); return {"said": "Done. Both were told"}


# ---------------------------------------------------------------- where it is open
def _keys(db: Session, box: str, q: SA.Ask) -> list[str]:
    """All of India, every place with an own value, or the places with these letters."""
    ensure_seed(db)
    if q.q: ks = [*db.scalars(select(GeoState.code).where(GeoState.name.icontains(q.q, autoescape=True)).order_by(GeoState.name).limit(10)), *db.scalars(select(GeoDistrict.id).where(GeoDistrict.name.icontains(q.q, autoescape=True)).order_by(GeoDistrict.name).limit(40))]
    else: ks = ["IN", *sorted(k for k in F._kv(db, box) if k != "IN")]
    return [k for k in ks if (q.where.all or k != "IN" and q.where.covers(k[:2], k if ":" in k else None)) and (not q.state or k[:2] == q.state)]
def _at(k: str) -> tuple[str | None, str | None]: return (None if k == "IN" else k[:2], k if ":" in k else None)
def _key_of(db: Session, k: str) -> dict | None: return SA._names(db, k) if SA.KEY.match(k) and not k.startswith("store:") else None
def _part(db: Session, p: str, k: str):
    st, di = _at(k); s = next((s for s, x in F.SWITCH.items() if x == p), None)
    if s in L.VEHICLES and not F.paper_ok(db, s, st): return "State by state" if k == "IN" else "Waits for the paper"
    return F.open_at(db, p, st, di)
@SA.desk("lift-places", "Lift places", area="config", group="Lift", busy=lambda db: True)
def places(db: Session, a: M.User, q: SA.Ask) -> dict:
    return {"head": ["Place", *(n for n, _ in F.PARTS.values())], "rows": [{"id": k, "cells": [_place(db, k), *(_part(db, p, k) for p in F.PARTS)]} for k in _keys(db, F.AREA, q)], "next": None,
            "note": "Search a state or a city to give it its own values. A city follows its state. Open here is not enough: the part's own switch on the Features page must be on too."}
@SA.one("lift-places")
def place(db: Session, a: M.User, rid: str) -> dict | None:
    n = _key_of(db, rid)
    if not n: return None
    own = F._kv(db, F.AREA).get(rid) or {}; say = {True: "Open", False: "Closed"}
    return {"title": n["name"], "tags": [], "place": {"state": n["state"], "district": n["district"]}, "facts": [[x, line, say.get(y := _part(db, p, rid), y) + ("" if p in own else ", as around it")] for p, (x, line) in F.PARTS.items()],
            "actions": [{"key": "area", "name": "Change", "fields": [_f(p, x, "choice", choices=[["same", "As around it"], ["yes", "Open"], ["no", "Closed"]], value={True: "yes", False: "no"}.get(own.get(p), "same")) for p, (x, _) in F.PARTS.items()]}]}
@SA.act("lift-places")
def place_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    own = F._kv(db, F.AREA).get(rid) or {}; say = {"yes": True, "no": False, "same": None}
    if any(v.get(p) not in (*say, None) for p in F.PARTS): raise HTTPException(422, "Open, closed, or as around it")
    new = {p: say[v[p]] for p in F.PARTS if v.get(p) is not None and say[v[p]] != own.get(p)}
    if not new: raise HTTPException(422, "Nothing was changed")
    F.set_area(db, a, rid, new); return {"said": "Saved"}


# ---------------------------------------------------------------- prices and tips
def _money():
    m = F.money()
    return m if m and hasattr(m, "set_tips") else None
def _tips(db: Session, k: str) -> dict | None: return F._kv(db, "tips").get(k)
def _rs(p: int) -> str: return f"{p // 100}" + (f".{p % 100:02d}" if p % 100 else "")
@SA.desk("lift-prices", "Lift prices and tips", area="shop_money", group="Lift", busy=lambda db: True)
def prices(db: Session, a: M.User, q: SA.Ask) -> dict:
    base = {"tabs": [["", "Prices"], ["tips", "Tips"]], "next": None}
    if q.tab == "tips":
        return {**base, "head": ["Place", "Amounts people see", "Highest tip"], "rows": [{"id": f"tips|{k}", "cells": [_place(db, k), ", ".join(f"₹{_rs(x)}" for x in t["amounts"]) or "Only their own amount" if (t := _tips(db, k)) else "Not set" if k == "IN" else "As around it", {"paise": t["most"]} if t else ""]} for k in _keys(db, "tips", q)],
                "note": "Never a must and never chosen beforehand. All of it goes straight to the driver, no fee of ours. It changes no order, no stars and no driver's place in the list. Without a highest tip, tips are off."}
    near = lambda k, s: F.limits(db, s, *_at(k))      # noqa: E731
    return {**base, "head": ["Place", "Kind", "Start", "Least for a km", "Most for a km"], "rows": [{"id": f"{s}|{k}", "cells": [_place(db, k), KIND[s], *([{"paise": x[y]} for y in ("start", "least", "most")] if (x := near(k, s)) else ["Not set"] * 3)]} for k in _keys(db, F.PRICES, q) for s in L.SERVICES],
            "note": "Search a state or a city to give it its own price. Not set = that kind isn't offered. Our fees for the person, the driver and the vehicle are rules on “Plans and fees”."}
@SA.one("lift-prices")
def price(db: Session, a: M.User, rid: str) -> dict | None:
    s, _, k = rid.partition("|"); n = _key_of(db, k)
    if not n or s not in (*L.SERVICES, "tips"): return None
    out = {"tags": [], "place": {"state": n["state"], "district": n["district"]}}; gone = [{"key": "same", "name": "Take the own value away", "danger": True}]
    if s == "tips":
        t = _tips(db, k); m = _money()
        return {**out, "title": f"Tips, {n['name']}", "facts": [["Amounts people see", "", ", ".join(f"₹{_rs(x)}" for x in t["amounts"]) if t else "Not set here"], ["Highest tip", "", {"paise": t["most"]} if t else "Not set here"]],
                "actions": [{"key": "tips", "name": "Change", "fields": [_f("amounts", "Amounts in rupees", note="Up to five, with a comma. Empty: only their own amount", value=", ".join(_rs(x) for x in t["amounts"]) if t else None), _f("most", "Highest tip", "paise", True, value=t["most"] if t else None)]}, *(gone if t else [])] if m else []}
    x = (F._kv(db, F.PRICES).get(k) or {}).get(s); now = x or F.limits(db, s, *_at(k))
    return {**out, "title": f"{KIND[s]}, {n['name']}", "facts": [[w, "Own value" if x else "As around it", {"paise": now[y]} if now else "Not set"] for y, w in (("start", "Start"), ("least", "Least for a km"), ("most", "Most for a km"))],
            "actions": [{"key": "price", "name": "Change", "fields": [_f("start", "Start", "paise", True, "0 is allowed", (x or {}).get("start")), _f("least", "Least for a km", "paise", True, value=(x or {}).get("least")), _f("most", "Most for a km", "paise", True, value=(x or {}).get("most"))]}, *(gone if x else [])]}
def _paise(v) -> int:
    if isinstance(v, bool) or not isinstance(v, int) and not (isinstance(v, str) and v.isdigit()): raise HTTPException(422, "Fill in every amount")
    return int(v)
@SA.act("lift-prices")
def price_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict):
    s, _, k = rid.partition("|")
    if s == "tips":
        if not (m := _money()): raise HTTPException(409, "Tips aren't there yet")
        new = None
        if action == "tips":
            try: am = [round(float(x) * 100) for x in str(v.get("amounts") or "").replace("₹", "").split(",") if x.strip()]
            except (ValueError, OverflowError): raise HTTPException(422, "Amounts like 10, 20, 50")
            new = {"amounts": am, "most": _paise(v.get("most"))}
        what = lambda: m.set_tips(db, a, k, new)      # noqa: E731
    else: new = {x: _paise(v.get(x)) for x in ("start", "least", "most")} if action == "price" else None; what = lambda: F.set_prices(db, a, k, s, new)      # noqa: E731
    with db.begin_nested() as t: what(); t.rollback()      # a wrong amount is said now, not to the second person
    if (g := MC.gate(db, a, "commission", "shop.liftprice", {"rid": rid, "action": action, "reason": reason, "values": v}, 0, f"lift price {rid}: {action}. {reason}")): return g
    what(); return {"said": "Saved"}
@MC.register("shop.liftprice")
def _yes(db: Session, p: dict, approver: M.User):
    out = price_do(db, approver, p["rid"], p["action"], p["reason"], p["values"]); audit(db, approver.handle, f"shop.lift-prices.{p['action']}", f"{p['rid']}: {p['reason']}"); db.commit(); return out
MC.LOOK["shop.liftprice"] = "Shop, Lift prices and tips: does this place have the price or tips as asked?"


# ---------------------------------------------------------------- vehicles to check
def _vehicles(q: SA.Ask) -> list:
    f = q.where.sql(SD.state_code, SD.state_code); w = [] if f is None else [f]      # a driver is known by state; a place by city sees only drivers of states it has whole
    return w + ([SD.state_code == q.state] if q.state else [])
@SA.desk("lift-vehicles", "Lift vehicles", area="shop_drivers", group="Lift", busy=lambda db: True)
def vehicles(db: Session, a: M.User, q: SA.Ask) -> dict:
    tab = q.tab if q.tab in dict(VTAB) else "waiting"; off = _off(q); w = _vehicles(q) + ([or_(M.User.name.icontains(q.q, autoescape=True), M.User.handle.icontains(q.q, autoescape=True))] if q.q else [])
    rows = db.execute(select(V, M.User, SD).join(M.User, M.User.id == V.user_id).outerjoin(SD, SD.user_id == V.user_id).where(V.state == tab, *w).order_by(V.sent_at, V.id).offset(off).limit(q.limit + 1)).all(); paid = _opened(db, [v.id for v, _, _ in rows])
    return {"tabs": VTAB, "head": ["Driver", "Vehicle", "Place", "Their papers", "Opening fee", "Sent"], "next": _page(rows, q, off), "note": "Licence and other papers are checked once, on “Drivers”. Here: is this the vehicle of those papers, and is it fit for people?",
            "rows": [{"id": v.id, "cells": [_name(u), f"{KIND[v.kind].replace(' lift', '')}, {v.name}", d.town if d else "", _papers(d), paid.get(v.id, "Not paid"), {"at": v.sent_at} if v.sent_at else ""]} for v, u, d in rows[:q.limit]]}
def _papers(d: SD | None) -> str: return dict(open="Accepted", waiting="To check", refused="Sent back", paused="Paused", blocked="Blocked").get(d.state if d else "", "Not sent yet")
def _opened(db: Session, ids: list[str]) -> dict[str, str]: return {f.vehicle_id: {"paid": "Paid", "back": "Went back"}.get(f.state, "Not paid") for f in db.scalars(select(FEE).where(FEE.kind == "open", FEE.vehicle_id.in_(ids)).order_by(FEE.at))} if ids else {}
@SA.one("lift-vehicles")
def vehicle(db: Session, a: M.User, rid: str) -> dict | None:
    v = db.get(V, rid)
    if not v or v.state in ("draft", "ended"): return None
    from . import crypto_store as C
    d = db.get(SD, v.user_id); u = db.get(M.User, v.user_id); acts = [("open", "Yes, allow it", False), ("refused", "Send it back", True)] if v.state == "waiting" else [("paused", "Pause it", True)] if v.state == "open" else [("open", "Allow it again", False)] if v.state == "paused" else []
    return {"title": f"{v.name}, {u.name} {u.handle}" if u else v.name, "tags": [dict(VTAB)[v.state]], "place": {"state": d.state_code if d else None, "district": None}, "pictures": [p for p in v.photos or [] if isinstance(p, str)],
            "facts": [["Vehicle", v.colour, KIND[v.kind].replace(" lift", "")], ["Number plate", "Compare it with the vehicle paper", C.decrypt(v.plate_enc) if v.plate_enc else "Not given"], ["Seats for people", "", v.seats], ["Helmets", "", v.helmets], ["Wants to do", "", ", ".join(KIND.get(x, x) for x in v.works or [])],
                      ["Driver's papers", "Page “Drivers”", _papers(d)], ["Opening fee", "", _opened(db, [v.id]).get(v.id, "Not paid")], *([["Reason last time", "", v.reason]] if v.reason else [])],
            "actions": [{"key": k, "name": n, "danger": x} for k, n, x in acts]}
@SA.act("lift-vehicles")
def vehicle_do(db: Session, a: M.User, rid: str, action: str, reason: str, _v: dict) -> dict:
    v = db.get(V, rid); d = db.get(SD, v.user_id) if v else None
    if action == "open" and (not d or d.state != "open"): raise HTTPException(409, "Accept the driver's papers first, on “Drivers”")
    v = F.decide_vehicle(db, a, rid, action, reason); m = F.money()
    if action == "refused" and m and hasattr(m, "vehicle_refused"): m.vehicle_refused(db, v, reason)      # the opening amount goes back, once
    return {"said": dict(open="Allowed", refused="Sent back", paused="Paused. A running lift is finished")[action]}
@SA.tile
def _wait(db: Session, a: M.User, w: SA.Where) -> dict | None:
    f = w.sql(SD.state_code, SD.state_code); n = db.scalar(select(func.count()).select_from(V).outerjoin(SD, SD.user_id == V.user_id).where(V.state == "waiting", *([] if f is None else [f])))
    return {"name": "Lift vehicles to check", "value": n, "note": "", "desk": "lift-vehicles"} if n else None


# ---------------------------------------------------------------- our own fees
WHAT = {"person": "From the person", "driver": "From the driver", "open": "Opening a vehicle"}; IS = {"due": "Still open", "paid": "Paid", "back": "Went back", "ended": "Not taken"}
@SA.desk("lift-money", "Lift money", area="shop_money", group="Lift", by_place=False, busy=lambda db: True)
def money(db: Session, a: M.User, q: SA.Ask) -> dict:
    days = {"week": 7, "year": 365}.get(q.tab, 31); since = M.now_ms() - days * DAY; off = _off(q); w = [FEE.at > since, *([or_(O.number.icontains(q.q, autoescape=True), M.User.handle.icontains(q.q, autoescape=True))] if q.q else [])]
    rows = db.execute(select(FEE, O.number, M.User).outerjoin(O, O.id == FEE.order_id).outerjoin(M.User, M.User.id == FEE.who_id).where(*w).order_by(FEE.at.desc(), FEE.id).offset(off).limit(q.limit + 1)).all()
    sums = {k: (int(n), int(g)) for k, n, g in db.execute(select(FEE.kind, func.sum(FEE.amount), func.sum(FEE.gst)).where(FEE.at > since, FEE.state == "paid").group_by(FEE.kind))}; total, gst = sum(x for x, _ in sums.values()), sum(g for _, g in sums.values())
    return {"tabs": [["", "31 days"], ["week", "7 days"], ["year", "A year"]], "head": ["Number", "For", "From", "Amount", "GST in it", "State", "When"], "next": _page(rows, q, off),
            "note": f"Paid in this time: ₹{_rs(total)}, GST in it ₹{_rs(gst)}" + "".join(f". {WHAT[k]}: ₹{_rs(n)}" for k, (n, _) in sums.items()) + ". Only LoopVib's own fees. Fares and tips go straight to the driver. Download gives the list as a file.",
            "rows": [{"id": f.id, "cells": [n or "", WHAT.get(f.kind, f.kind), _name(u), {"paise": f.amount}, {"paise": f.gst}, IS.get(f.state, f.state), {"at": f.at}]} for f, n, u in rows[:q.limit]]}
