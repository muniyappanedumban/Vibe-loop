"""The money of Lift (owner yes 16 Dec; plan .coord/LIFT_PLAN.md 7 and 8). LoopVib takes only its own fees. The fare and the tip go straight from the person to the driver: never ours, never held, never in our books.

Every amount is a fee rule of the shop's one table (shop_fee_rules, ended and never changed; admin, Shop, Plans and fees, "Lift fees"), so the closest rule wins: person, plan, city, state, kind. None is filled in: no rule = not set.
  lift_person   what a person pays LoopVib before the lift is sure. Not set: that kind isn't offered at all. 0: free
  lift_driver   what a driver pays once an order is done, from the wallet. Not set: nothing is taken
  lift_open     once for each vehicle. Not set: nothing. Somebody who was a driver before the fee began doesn't pay it
Plans are the shop's driver plans; one can be for some vehicles only (what.vehicles). lift_fees has one row for each fee, `once` is the key against taking one twice.

  POST /lift/fees/{id}/pay                  a fee that is still open: {payUrl, orderId, testMode, amount}
  GET  /lift/vehicles/{id}/fee              what opening this vehicle costs: {fee or null, why}
  GET  /lift/orders/{id}/receipt?format=    json or pdf, for the person and the driver, always there
  GET  /lift/driver/money?kind=&day=&format=     a driver's statement: fares, our fees, tips. Always there
  GET|POST /lift-tips/{about}/{id}          a note of a thank-you. about: lift, parcel or shop"""
from typing import Literal
from urllib.parse import quote, urlencode
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_lift as L, models_shop as S, shop_money as MO, shop_papers as PA, shop_pay as SP
from .db import get_db
from .kvutil import insert_once, kv_lock
from .models_shop_drivers import ShopDriver, ShopJob as J
from .ratelimit import write_limit
from .security import audit, current_user

F, TP, LO, V = L.LiftFee, L.LiftTip, L.LiftOrder, L.LiftVehicle; router = APIRouter(tags=["lift-money"]); WRITE = write_limit("lift"); KIND = "lift_fee"
NAMES = {"person": "Lift fee", "driver": "Driver's fee", "open": "Opening a vehicle"}
KEYS = {"person": "lift_person", "driver": "lift_driver", "open": "lift_open"}
from . import lift as _LF  # noqa: E402
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_LF.PARTS.setdefault("liftDriverDesk", ("Driver's papers and earnings", "Lift drivers see how their papers stand and what lifts brought this day, week or month, as Shop drivers do."))      # vibeloop8 UX: the app part; /lift/driver/money stays always there
_BASE["features"].setdefault("liftDriverDesk", False); _META.setdefault("liftDriverDesk", ("core", "vibeloop8", "normal", [_LF.MASTER]))


# ---------------------------------------------------------------- the fees
def _fare_lines(o: LO) -> list[dict]:
    from .city_fare import lines
    return lines(o)
def _account(db: Session, uid: str | None) -> list[str] | None:
    """Kind of account, only when a rule asks for it (fee_more.py)."""
    from .fee_more import accounts
    return accounts(db, db.get(M.User, uid)) if uid else None

def _line(db: Session, kind: str, uid: str | None, service: str, state: str | None, district: str | None, base: int = 0, km: int = 0, plan: str | None = None, at: tuple | None = None) -> dict | None:
    """at: (lat, lng) where the lift begins, for fees of a zone. {amount, gst}, or None: not set, or switched off for these people by a rule (then it isn't taken: 0)."""
    w = {k: v for k, v in {"person": uid, "service": service, "state": state, "city": district, "plan": plan, "account": _account(db, uid), **SP.zone_at(db, *(at or (None, None)))}.items() if v}; now = M.now_ms()
    rs = [r for r in SP.rules(db) if r["kind"] == KEYS[kind]]; l = MO.line(rs, KEYS[kind], w, now, base=base, metres=round(km * 1000))
    if (not l or l.get("notSet") or l["gross"]) and not SP.sold(db, uid, KIND): return {"amount": 0, "gst": 0}      # our fee is not seen, not taken and needs no price while its payment is off: the lift goes on without it
    if l: return None if l.get("notSet") else {"amount": l["gross"], "gst": l["tax"]}
    return {"amount": 0, "gst": 0} if any(MO.fits(r.get("scope"), w) and MO._live(r, now) for r in rs) else None      # a rule is there and says: not for them

def person_fee(db: Session, u: M.User, service: str, price: int | None, state: str | None, district: str | None, at: tuple | None = None, km: float | None = None) -> dict | None:
    from .fee_more import on
    return _line(db, "person", u.id, service, state, district, base=price or 0, km=km if km and on(db) else 0, at=at)      # the distance counts here only with feeMore: before, a price for each km did nothing in this fee

def less(db: Session, u: M.User, f: dict, service: str, state: str | None, district: str | None, code: str | None = None, hold: bool = False, at: tuple | None = None) -> dict:
    """The fee with the best offer or the typed code on it (code_desk): {amount, gst, offer, off}. The GST goes down with it. Never the fare."""
    from .code_desk import lift_off
    off, oid = lift_off(db, u, service, state, district, f["amount"], code, hold, at) if f["amount"] else (0, None); n = f["amount"] - off
    return {"amount": n, "gst": MO.half_up(f["gst"] * n, f["amount"]) if f["amount"] else 0, "offer": oid, "off": off}

def _plan(db: Session, uid: str, vehicle: str | None = None):
    """The driver's plan that runs, if it is for this vehicle."""
    use = SP.plan_now(db, uid, "driver", None); pl = db.get(S.ShopPlan, use.plan_id) if use else None
    return pl if pl and (not (only := (pl.what or {}).get("vehicles")) or not vehicle or vehicle in only) else None

def _opening(db: Session, v: V) -> tuple[F | None, dict | None]:
    """(the row, what it costs now). Nothing to pay: (None, None)."""
    row = db.scalar(select(F).where(F.once == f"open:{v.id}").order_by(F.at.desc()).limit(1))
    if row and row.state == "paid": return row, {"amount": row.amount, "gst": row.gst}
    d = db.get(ShopDriver, v.user_id); w = {"person": v.user_id, "service": v.kind, "state": d.state_code if d else None}; w = {k: x for k, x in w.items() if x}
    r = MO.pick(SP.rules(db), "lift_open", w, M.now_ms())
    if not r or (d and d.decided_at is not None and d.state == "open" and d.decided_at < r.get("from", 0)): return None, None      # already a driver before this fee began
    f = _line(db, "open", v.user_id, v.kind, d.state_code if d else None, None)
    if not f or not f["amount"]: return None, None
    return (row, {"amount": row.amount, "gst": row.gst}) if row and row.state == "due" else (None, f)

def owed(db: Session, uid: str) -> F | None: return db.scalar(select(F).where(F.who_id == uid, F.kind == "driver", F.state == "due").order_by(F.at).limit(1)) if SP.sold(db, uid, KIND) else None      # nobody is kept from working by a fee that can't be paid now

def driver_why(db: Session, uid: str, vehicle: V | None) -> str | None:
    """Why this driver gets no new lift now, or None. What runs is always finished."""
    if no := SP.may_work(db, uid): return no
    if owed(db, uid): return "Pay the fee that is still open first"
    if vehicle:
        row, f = _opening(db, vehicle)
        if f and (not row or row.state != "paid"): return f"Pay the opening amount of ₹{PA.rupees(f['amount'])} for this vehicle first"
        if SP.settings(db)["needPlanDriver"] and not _plan(db, uid, vehicle.kind): return "Your plan isn't for this vehicle"
    return None

def _page(db: Session, u: M.User, f: F, words: str) -> dict:
    from .routes_money import create_order
    had = db.get(M.Order, f.ref) if f.ref else None
    if had and had.status == "created" and had.pay_url and had.amount == f.amount and had.user_id == u.id: return {"payUrl": had.pay_url, "orderId": had.id, "testMode": had.test_mode, "amount": f.amount}
    r = create_order(db, u, kind=KIND, ref_id=f.id, creator_id=None, amount=f.amount, currency="INR", provider=None, description=words, on_created=lambda o: setattr(f, "ref", o.id))
    return {"payUrl": r["payUrl"], "orderId": r["orderId"], "testMode": r["testMode"], "amount": f.amount}

def _row(db: Session, once: str, **v) -> F:
    insert_once(db, F, once=once, **v); return db.scalar(select(F).where(F.once == once).with_for_update().execution_options(populate_existing=True))

def note_offer(db: Session, u: M.User, o: LO, f: dict) -> None:
    """Which offer this lift used, on the fee's own row: so it counts once, and is free again when the fee goes back. Nothing left to pay: the row is done."""
    if f.get("offer"): r = _row(db, f"person:{o.id}", kind="person", who_id=u.id, order_id=o.id, amount=f["amount"], gst=f["gst"], why=f"offer:{f['offer']}:{f['off']}"); r.state = r.state if f["amount"] else "paid"; db.flush()

def start_pay(db: Session, u: M.User, o: LO) -> dict:
    """The person's fee, before the order is sure. The row is there before the payment page is."""
    f = _row(db, f"person:{o.id}", kind="person", who_id=u.id, order_id=o.id, amount=o.fee, gst=o.fee_gst or 0)
    if f.state != "due": raise HTTPException(409, "This fee was paid already")
    return _page(db, u, f, f"LoopVib fee for lift {o.number}")

def _set(f: F, state: str, why: str = "") -> None: f.state, f.state_at, f.why = state, M.now_ms(), (why or f.why)[:300]

def on_paid(db: Session, o: M.Order) -> bool:
    """From the verified payment only (routes_money). True: it isn't kept, it goes back."""
    from . import lift
    if (f := db.get(F, o.ref_id)) and f.kind == "person": lift.locked(db, f.order_id)      # the order first and then the fee, as a cancel and the clock do
    f = db.get(F, o.ref_id, with_for_update=True, populate_existing=True)
    if not f or f.state != "due": SP.start_refund(db, o.id, o.amount, "This fee was paid already"); return False
    f.ref = o.id
    if f.kind == "person" and not lift.paid(db, f.order_id, o.id): _set(f, "back", "The seat was free again before the payment came"); SP.start_refund(db, o.id, o.amount, f.why); return False
    _set(f, "paid"); return False

def returned(db: Session, o: M.Order) -> None:
    """All of the payment went back, by a refund or a dispute."""
    f = db.get(F, o.ref_id, with_for_update=True, populate_existing=True)
    if f and f.state == "paid" and f.ref == o.id: _set(f, "back", "The payment went back")


# ---------------------------------------------------------------- an order moves (lift.ON_STEP, in the same transaction)
def fee_back(db: Session, o: LO, who: str) -> bool:
    """Shown before somebody cancels: does the person's fee go back?"""
    from .cancel_rules import lift_back
    if o.fee and (n := lift_back(db, o, o.fee, who, "cancelled")) is not None: return n == o.fee
    return not (who == "P" and SP.settings(db)["liftKeepFee"])

def _back(db: Session, o: LO) -> str | None:
    """Why the person's fee goes back, or None: it stays. By rule, never by a guess."""
    who = (o.steps or [{}])[-1].get("who")
    if o.state == "ended": return "Nobody could take the lift"
    if o.state == "not_there": return "The driver didn't come" if who == "P" else None      # the person wasn't at the pick up
    if not fee_back(db, o, who): return None
    if who == "P": return "You cancelled the lift"
    return "The driver cancelled" if who == "D" else "LoopVib cancelled the lift"

def on_step(db: Session, o: LO, old: str) -> None:
    from . import cancel_rules as CR
    if o.state in ("paying", "booked") and old == "asking": CR.keep_lift(db, o)
    if o.state in ("cancelled", "ended", "not_there"):
        f = db.scalar(select(F).where(F.once == f"person:{o.id}").with_for_update().execution_options(populate_existing=True))
        if not f: return
        if f.state == "due": _set(f, "ended", "The lift wasn't booked"); return      # a payment that still comes goes back by itself (on_paid)
        if f.state == "paid" and not f.amount: _set(f, "back", "The lift was cancelled") if _back(db, o) else None; return      # an offer paid all of it: nothing to send, the offer is free again
        part = CR.lift_back(db, o, f.amount, (o.steps or [{}])[-1].get("who"), o.state) if f.state == "paid" else None      # the rule of this lift (cancel_rules.py)
        if part is not None and part < f.amount:
            f.why = f"₹{PA.rupees(part)} of ₹{PA.rupees(f.amount)} went back, by the rule of this lift"[:300]
            if part: SP.start_refund(db, f.ref, part, "The lift was cancelled"); db.add(M.Notice(user_id=f.who_id, kind="payment", title="Part of your lift fee goes back", body=f"{f.why}.", route="LiftOrder", params={"id": o.id})) if f.who_id else None
            return
        if f.state == "paid" and (why := "You cancelled the lift" if part is not None else _back(db, o)):
            _set(f, "back", why); SP.start_refund(db, f.ref, f.amount, why)
            db.add(M.Notice(user_id=f.who_id, kind="payment", title="Your lift fee goes back", body=f"{why}. ₹{PA.rupees(f.amount)} goes back the way it was paid.", route="LiftOrder", params={"id": o.id})) if f.who_id else None
    elif o.state == "done" and o.driver_id:
        v = db.get(V, o.vehicle_id) if o.vehicle_id else None; pl = _plan(db, o.driver_id, v.kind if v else None); n = _line(db, "driver", o.driver_id, o.service, o.state_code, o.district, o.price or 0, o.km, pl.id if pl else None, (o.from_lat, o.from_lng))
        if not n or not n["amount"] or not insert_once(db, F, once=f"driver:{o.id}", kind="driver", who_id=o.driver_id, order_id=o.id, vehicle_id=o.vehicle_id, amount=n["amount"], gst=n["gst"]): return
        f = db.scalar(select(F).where(F.once == f"driver:{o.id}")); o.driver_fee = n["amount"]; ls = SP.wallet(db, o.driver_id, "driver")
        if ls and ls[-1]["kind"] == "leave": return      # the wallet is closed: the fee stays open and is paid on a page; no new lift until then
        SP.take(db, o.driver_id, "driver", "fee", n["amount"], n["gst"], f"lift:{o.id}", f"Lift {o.number}", ref=f.id); _set(f, "paid"); f.ref = "wallet"


# ---------------------------------------------------------------- addresses
def _mine(db: Session, u: M.User, oid: str) -> LO:
    o = db.get(LO, oid)
    if not o or u.id not in (o.person_id, o.driver_id): raise HTTPException(404, "Not found")
    return o

@router.get("/lift/vehicles/{vid}/fee")
def vehicle_fee(vid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    v = db.get(V, vid)
    if not v or v.user_id != u.id or v.state == "ended": raise HTTPException(404, "Not found")
    row, f = _opening(db, v)
    return {"fee": {"id": row.id if row else None, "amount": f["amount"], "gst": f["gst"], "paid": bool(row and row.state == "paid")} if f else None, "why": driver_why(db, u.id, v)}

@router.post("/lift/vehicles/{vid}/fee")
def pay_opening(vid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    v = db.get(V, vid, with_for_update=True)
    if not v or v.user_id != u.id or v.state == "ended": raise HTTPException(404, "Not found")
    from . import lift; lift.need(db, u); row, f = _opening(db, v)
    if not f or (row and row.state == "paid"): raise HTTPException(409, "There is nothing to pay for this vehicle")
    if not row:
        row = _row(db, f"open:{v.id}", kind="open", who_id=u.id, vehicle_id=v.id, amount=f["amount"], gst=f["gst"])
        if row.state != "due": row.amount, row.gst = f["amount"], f["gst"]; _set(row, "due", "")      # it went back once, and the vehicle comes again
    return _page(db, u, row, "LoopVib: opening a vehicle")

@router.post("/lift/fees/{fid}/pay")
def pay_fee(fid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Never behind a switch: what is open can always be paid."""
    f = db.get(F, fid, with_for_update=True)
    if not f or f.who_id != u.id: raise HTTPException(404, "Not found")
    if f.kind == "person": raise HTTPException(409, "Open the lift and choose your driver again")
    if f.state != "due": raise HTTPException(409, "This fee was paid already")
    return _page(db, u, f, f"LoopVib: {NAMES[f.kind]}")

def vehicle_refused(db: Session, v: V, why: str) -> None:
    """Staff said no to the vehicle: its opening amount goes back, once."""
    f = db.scalar(select(F).where(F.once == f"open:{v.id}").with_for_update())
    if f and f.state == "paid": _set(f, "back", why); SP.start_refund(db, f.ref, f.amount, why)

STATE = {"due": "Still open", "paid": "Paid", "back": "Goes back", "ended": "Not taken"}
@router.get("/lift/orders/{oid}/receipt")
def receipt(oid: str, format: Literal["json", "pdf"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Each side sees the fare and its own fee. The fare is between the two of them: it is not LoopVib's bill."""
    o = _mine(db, u, oid); person = o.person_id == u.id
    if o.state != "done" and not o.fee and not o.driver_fee: raise HTTPException(404, "There is no receipt yet")
    f = db.scalar(select(F).where(F.once == f"{'person' if person else 'driver'}:{o.id}")); t = _tip(db, "parcel" if o.service == "parcel" else "lift", o.id)
    out = {"number": o.number, "at": o.state_at, "from": o.from_name, "to": o.to_name, "km": o.km, "fare": o.price if o.state == "done" else None, **({"fareParts": ls} if o.state == "done" and (ls := _fare_lines(o)) else {}), "fee": {"amount": f.amount, "gst": f.gst, "state": STATE.get(f.state, f.state)} if f else None, "tip": t.amount if t else None,
           "note": "The fare and any thank-you go straight from the person to the driver. LoopVib's own part is only the fee."}
    if format == "json": return out
    from fastapi.responses import Response
    from .invoice_pdf import render_table
    rows = [["Fare", "To the driver", PA.rupees(out["fare"])] if out["fare"] is not None else None, *(["  " + x["name"], "", PA.rupees(x["amount"])] for x in out.get("fareParts") or []), ["LoopVib fee, GST inside " + PA.rupees(f.gst), STATE.get(f.state, f.state), PA.rupees(f.amount)] if f else None, ["Thank-you", "To the driver" if person else "From the person", PA.rupees(t.amount)] if t else None]
    return Response(render_table({"title": f"Lift {o.number}", "header": ["What", "", "Amount (₹)"], "rows": [r for r in rows if r], "total": ["", "", ""], "above": [PA.day_of(o.state_at), f"{o.from_name} to {o.to_name}, {o.km} km"], "below": [out["note"]]}), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{o.number}.pdf"', "Cache-Control": "no-store"})

def rows(db: Session, a: int, b: int, uid: str | None = None) -> list[dict]:
    """Finished lifts of this time, for a driver or for all (a report)."""
    q = select(LO).where(LO.state == "done", LO.state_at >= a, LO.state_at < b, *([LO.driver_id == uid] if uid else [])).order_by(LO.state_at).limit(20_001); os_ = list(db.scalars(q))
    if len(os_) > 20_000: raise HTTPException(413, "Too much for one report. Choose a shorter time")
    ids = [o.id for o in os_]; fees: dict = {}; tips = dict(db.execute(select(TP.about_id, TP.amount).where(TP.about.in_(("lift", "parcel")), TP.about_id.in_(ids))).all()) if ids else {}
    for f in db.scalars(select(F).where(F.order_id.in_(ids))) if ids else (): fees[(f.order_id, f.kind)] = f
    def own(o, k): f = fees.get((o.id, k)); return (f.amount, f.gst) if f and f.state == "paid" else (0, 0)
    return [{"id": o.id, "at": o.state_at, "number": o.number, "service": o.service, "city": o.district or o.state_code or "", "km": o.km, "fare": o.price, "driverFee": own(o, "driver")[0], "driverGst": own(o, "driver")[1], "personFee": own(o, "person")[0], "personGst": own(o, "person")[1], "tip": tips.get(o.id)} for o in os_]

@router.get("/lift/driver/money")
def driver_money(day: str = Query(..., max_length=10), kind: str = Query("day", max_length=10), format: Literal["json", "csv", "xlsx", "pdf"] = "json", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a, b = PA.period(kind, day); rs = [{k: v for k, v in r.items() if not k.startswith("person")} for r in rows(db, a, b, u.id)]; due = list(db.scalars(select(F).where(F.who_id == u.id, F.kind.in_(("driver", "open")), F.state == "due").order_by(F.at).limit(50)))
    if format != "json": return SP.file("lift_driver", rs, format, f"lifts-{day}")
    return {"items": rs, "fares": sum(r["fare"] or 0 for r in rs), "fees": sum(r["driverFee"] for r in rs), "tips": sum(r["tip"] or 0 for r in rs), "wallet": MO.left(SP.wallet(db, u.id, "driver")), "open": [{"id": f.id, "what": NAMES[f.kind], "amount": f.amount} for f in due]}


# ---------------------------------------------------------------- tips: a note, nothing else
TIPS = "tips"; LATEST = 30 * SP.DAY      # ("lift", "tips") {place: {amounts: [paise], most}}

def tip_rule(db: Session, state: str | None, district: str | None) -> dict | None:
    from . import lift
    v = next(iter(lift._near(lift._kv(db, TIPS), state, district)), None); return v if v and v.get("most") else None

def set_tips(db: Session, a: M.User, place: str, v: dict | None) -> dict:
    """{amounts: up to 5 in paise, most}; None takes the place's own away. The desk asks the rights and commits."""
    import re
    from . import lift
    if not re.fullmatch(r"IN|[A-Z]{2}|[A-Z]{2}:[a-z0-9-]{1,80}", place): raise HTTPException(422, "Unknown place")
    if v is not None:
        most = MO.whole(v.get("most"), "Highest tip", 1, 1_000_000); am = [MO.whole(x, "Amount", 1, most) for x in v.get("amounts") or []]
        if len(am) > 5 or set(v) - {"amounts", "most"}: raise HTTPException(422, "Up to five amounts, and the highest tip")
        v = {"amounts": sorted(set(am)), "most": most}
    r = kv_lock(db, lift.NS, TIPS); now = {**(r.value or {})}; now.pop(place, None); r.value = {**now, place: v} if v else now; audit(db, a.handle, "lift.tips", f"{place}: {v}"); db.flush(); return r.value

def _tip(db: Session, about: str, bid: str) -> TP | None: return db.scalar(select(TP).where(TP.about == about, TP.about_id == bid))

def _asked(db: Session, u: M.User, about: str, bid: str) -> tuple[M.User, dict, str]:
    """The driver, the admin's amounts and the id the tip is kept under. 404 for everything else: off, another's order, not done, too long ago, or the driver hides tips."""
    from . import lift
    no = HTTPException(404, "Not available")
    if about == "shop":      # the part of a shop order that a delivery person brought
        j = db.scalar(select(J).where(J.order_ref == bid)); ok = j and j.buyer_id == u.id and j.state == "delivered" and not j.own_only; did, at = (j.driver_id, j.over_at) if ok else (None, None); sd = db.get(ShopDriver, did) if did else None; place = (sd.state_code if sd else None, None)
    else:
        o = db.get(LO, bid); ok = o and o.person_id == u.id and o.state == "done" and (o.service == "parcel") == (about == "parcel"); did, at, place = (o.driver_id, o.state_at, (o.state_code, o.district)) if ok else (None, None, (None, None))
    d = db.get(M.User, did) if did else None
    if lift._hidden(db, u, d) or (at or 0) < M.now_ms() - LATEST or not lift.on(db, u, "liftTips") or not lift.on(db, d, "liftTips") or not lift.open_at(db, "liftTips", *place): raise no
    if not (r := tip_rule(db, *place)): raise no
    return d, r, bid

def _tip_json(db: Session, about: str, d: M.User, r: dict, bid: str) -> dict:
    from .chat_upi import _vpa
    v, t = _vpa(d), _tip(db, about, bid)
    return {"on": True, "amounts": r["amounts"], "most": r["most"], "driver": {"name": (d.name or "").split(" ")[0]}, "upi": "upi://pay?" + urlencode({"pa": v, "pn": (d.name or "")[:40], "cu": "INR", "tn": "Thank you"}, quote_via=quote) if v else None, "given": {"amount": t.amount, "way": t.way} if t else None}

About = Literal["lift", "parcel", "shop"]
@router.get("/lift-tips/{about}/{bid}")
def tip(about: About, bid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _tip_json(db, about, *_asked(db, u, about, bid))

class TipIn(BaseModel): amount: int = Field(gt=0, le=1_000_000); way: Literal["upi", "cash"]
@router.post("/lift-tips/{about}/{bid}")
def give(about: About, bid: str, b: TipIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The person says what they gave. Nobody checked it, so it is never called paid. One for each; the same again is the same."""
    d, r, i = _asked(db, u, about, bid)
    if b.way == "cash" and not SP.cash_ok(db, u, "driver", b.amount): raise HTTPException(409, "Cash isn't open now")
    if b.amount > r["most"]: raise HTTPException(422, f"At most ₹{PA.rupees(r['most'])}")
    if insert_once(db, TP, about=about, about_id=i, person_id=u.id, driver_id=d.id, amount=b.amount, way=b.way): db.add(M.Notice(user_id=d.id, kind="orders", title="Somebody said thank you", body=f"₹{PA.rupees(b.amount)}, {'by UPI' if b.way == 'upi' else 'in cash'}, as they told us. Look in your own UPI app.", route="LiftWork", params={}))
    db.commit(); return _tip_json(db, about, d, r, i)

def tips_of(db: Session, a: int, b: int) -> dict[str, int]: return {d: int(n) for d, n in db.execute(select(TP.driver_id, func.sum(TP.amount)).where(TP.at >= a, TP.at < b, TP.driver_id.is_not(None)).group_by(TP.driver_id))}


def ready() -> None:
    """Joins lift.py. Called once from main."""
    from . import lift
    if on_step not in lift.ON_STEP: lift.ON_STEP.append(on_step)


def _see(db: Session, o: M.Order):
    """From the payment of a fee to what it was for (order_open.py). The driver said yes before the fee is asked, so nobody is waited for."""
    f = db.get(F, o.ref_id)
    return None if not f else ("LiftOrder", {"id": f.order_id}, None) if f.kind == "person" else ("LiftVehicles", {}, None) if f.kind == "open" else ("LiftWork", {}, None)
try: __import__("app.order_open", fromlist=["SEE"]).SEE[KIND] = _see
except ImportError: pass
