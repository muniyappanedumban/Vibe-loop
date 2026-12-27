"""The price of a ride in its parts (vibeloop15, 27 Dec, booking list section 13). It adds to the prices of the page "Lift prices"; it is not a second price list. The fare goes straight to the driver, as before.

  rideFares    for each place and kind: least fare, price for a minute, night, special days, and prices that begin on a day (KV lift/fares: place -> kind -> rows, the newest that has begun counts).
               A request keeps the prices it was made with, and its price in parts once a driver is chosen: lines(o) for the bill and the books.
  rideWaiting  the waiting after the free minutes is really added to the fare when the ride starts. Free minutes and the price are the two numbers of the wait timer; both and the most are said before the yes.
  rideKinds    staff keep a list of vehicle kinds (bike, auto or car, a name, at least so many seats), each with its own prices if wanted.
Own-way drops share a cost and keep their plain price. Empty = not charged."""
from datetime import date
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import lift as F, lift_desks as LD, lift_times as LT, makerchecker as MC, models as M, models_lift as L, shop_admin as SA, shop_base as B
from .city_base import at_of, busy, day_of, field, hours, in_hours, kv, on, part, whole
from .kvutil import kv_lock
from .security import audit
from .shop_times import TIMES, rule

O = L.LiftOrder; KEY, KINDS = "fares", "kinds"; ROWS = 40
for k in ("rideFares", "rideWaiting", "rideKinds"): part(k, [F.MASTER], "money" if k != "rideKinds" else "normal")
TIMES.update({"liftWaitMost": (20, 1, 120, "min", "Most waiting minutes added to the price of a lift", "Lifts")})
NAMES = {"start": "Start", "way": "The way", "time": "Time", "least": "Up to the least fare", "night": "Night", "day": "Special day", "wait": "Waiting"}


# ---------------------------------------------------------------- the kinds of vehicle
def kinds(db: Session, all_: bool = False) -> list[dict]: return [x for x in kv(db, "lift", KINDS).get("items") or [] if all_ or x.get("on")] if on(db, "rideKinds") or all_ else []
def kind_of(db: Session, key: str | None, service: str) -> dict | None:
    """The chosen kind, or 422: an old list on the phone is never guessed."""
    if not key: return None
    x = next((x for x in kinds(db) if x["key"] == key and x["base"] == service), None)
    if not x: raise HTTPException(422, "This kind of vehicle isn't in the list any more. Look again")
    return x
def fits(k: dict | None, v: L.LiftVehicle) -> bool: return not k or v.kind == k["base"] and v.seats >= k["seats"]


# ---------------------------------------------------------------- the prices that count
def row_of(db: Session, service: str, state, district, at: int, kind: str | None = None) -> dict | None:
    """The newest row that has begun: this kind's own first, the closest place first."""
    v = kv(db, "lift", KEY)
    for s in ([f"{service}:{kind}"] if kind else []) + [service]:
        for x in F._near(v, state, district):
            if r := max((r for r in x.get(s) or [] if r["from"] <= at), key=lambda r: r["from"], default=None): return r
    return None
def timed(db: Session, lim: dict, service: str, state, district, mins: int, at: int, kind: str | None = None) -> dict:
    """lift.TIMED: the limits with everything that depends on the time of this ride."""
    if service == "way" or not on(db, "rideFares") or not (r := row_of(db, service, state, district, at, kind)): return lim
    out = {**lim, "plus": True, "mins": mins, "minute": r.get("minute") or 0, "floor": r.get("floor") or 0, "night": 0, "day": 0}
    if r.get("least") is not None: out |= {"start": r["start"], "least": r["least"], "most": r["most"] * (100 + int(lim.get("busy") or 0)) // 100}
    if r.get("night") and in_hours(r["night"]["hours"], at): out["night"] = r["night"]["pct"]
    if d := next((d for d in r.get("days") or [] if d["day"] == day_of(at)), None): out |= {"day": d["pct"], "dayName": d["name"]}
    return out
F.TIMED.append(timed)
def parts(lim: dict, price: int, km: int) -> list[dict]:
    """The agreed price in its parts; the sum is always the price. Between the least and the most the driver chooses the price of a km, so the way takes what is left."""
    if not lim.get("plus"): return [{"key": "start", "amount": min(price, lim["start"])}, {"key": "way", "amount": price - min(price, lim["start"])}]
    pct = lim["night"] + lim["day"]; base = price * 100 // (100 + pct); extra = price - base; night = extra * lim["night"] // pct if pct else 0; time = lim["minute"] * lim["mins"]; way = base - lim["start"] - time; out = []
    if way < 0: out = [("way", base)]      # a package or an offer with its own price
    elif lim["floor"] and base <= lim["floor"] and way > (low := lim["least"] * km): out = [("start", lim["start"]), ("time", time), ("way", low), ("least", way - low)]      # the least fare lifted it
    else: out = [("start", lim["start"]), ("time", time), ("way", way)]
    return [{"key": k, "amount": n} for k, n in [*out, ("night", night), ("day", extra - night)] if n]
def lines(o: O) -> list[dict]:
    """For the bill and the books (shop_money, lift_money.receipt): [{key, name, amount}] whose sum is the fare, or [] when it wasn't kept."""
    ps = LT.kept(o).get("parts") or []; return [{**p, "name": NAMES[p["key"]]} for p in ps] if ps and sum(p["amount"] for p in ps) == o.price else []


# ---------------------------------------------------------------- the ride keeps them
def on_step(db: Session, o: O, old: str) -> None:
    k = LT.kept(o)
    if old == "" and o.service != "way" and on(db, "rideWaiting") and (per := B.setting(db, "liftWaitPaiseMin")): LT._write(o, waits={"free": B.setting(db, "liftFreeWaitMin"), "per": per, "most": rule(db, "liftWaitMost", place={"state": o.state_code, "district": o.district})})
    if old == "asking" and o.state in ("paying", "booked") and k.get("lim") and o.price is not None: LT._write(o, parts=parts(k["lim"], o.price, o.km))
    if old == "here" and o.state == "riding" and (w := k.get("waits")) and o.price is not None:
        here = next((s["at"] for s in reversed(o.steps) if s["to"] == "here"), o.state_at); m = min(w["most"], max(0, (o.state_at - max(LT.start_of(o), here)) // F.MIN - w["free"])); n = m * w["per"] // 100 * 100
        if not n: return
        LT._write(o, parts=[*(k.get("parts") or [{"key": "way", "amount": o.price}]), {"key": "wait", "amount": n, "minutes": m}]); o.price += n
        F.tell(db, o.person_id, "Waiting was added", f"{o.number}: {m} minutes, ₹{n // 100}. The fare is ₹{o.price // 100} now", o.id)
def extra(db: Session, o: O, me: M.User) -> dict:
    k = LT.kept(o); out = {}
    if ls := lines(o): out["fareParts"] = ls
    if w := k.get("waits"): out["waits"] = w
    if k.get("kind"): out["kind"] = k["kind"]["name"]
    return out
F.ON_STEP.insert(0, on_step); F.EXTRA.append(extra)      # before the books: they read the price with the waiting
def before(db: Session, u: M.User, service: str, state, district, at: int) -> dict:
    """For the search: what can be added, said before the yes."""
    out = {}
    if service != "way" and on(db, "rideWaiting") and (per := B.setting(db, "liftWaitPaiseMin")): out["waits"] = {"free": B.setting(db, "liftFreeWaitMin"), "per": per, "most": rule(db, "liftWaitMost", place={"state": state, "district": district})}
    return out


# ---------------------------------------------------------------- the desks
def _rs(p) -> str: return f"₹{LD._rs(p)}" if p else ""
def _paise(v, name: str) -> int | None: return whole(v, name, 0, 10_000_000)
def _kinds_all(db: Session) -> list[tuple[str, str]]: return [(s, LD.KIND[s]) for s in L.SERVICES if s != "way"] + [(f"{x['base']}:{x['key']}", x["name"]) for x in kinds(db, True) if on(db, "rideKinds")]
@SA.desk("ride-fares", "Lift: least fare, time, night", area="shop_money", group="Lift", busy=busy("rideFares"), part="rideFares", quiet=True)
def desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    now = M.now_ms(); v = kv(db, "lift", KEY); out = []
    for k in LD._keys(db, KEY, q):
        for s, n in _kinds_all(db):
            rs = sorted((v.get(k) or {}).get(s) or [], key=lambda r: r["from"]); r = next((r for r in reversed(rs) if r["from"] <= now), None); nx = next((r for r in rs if r["from"] > now), None)
            out.append({"id": f"{s}|{k}", "cells": [LD._place(db, k), n, *([_rs(r.get("floor")), _rs(r.get("minute")), f"{r['night']['pct']} %, {r['night']['hours'][0]} to {r['night']['hours'][1]}" if r.get("night") else "", len(r.get("days") or [])] if r else ["Nothing added", "", "", ""]), {"at": nx["from"]} if nx else ""]})
    return {"head": ["Place", "Kind", "Least fare", "For a minute", "Night", "Special days", "Next change"], "rows": out, "next": None, "note": "This is added to the prices of “Lift prices”. The closest place wins as a whole. A request keeps the prices it was made with. The waiting price is one of the numbers of the wait timer."}
def _form(r: dict) -> list[dict]:
    n = r.get("night") or {"hours": ["", ""], "pct": None}
    return [field("d", "From day", "date", note="Empty: from now"), field("start", "Start", "paise", value=r.get("start"), note="These three empty: as on “Lift prices”"), field("least", "Least for a km", "paise", value=r.get("least")), field("most", "Most for a km", "paise", value=r.get("most")),
            field("floor", "Least fare", "paise", value=r.get("floor"), note="A ride never costs less. Whole rupees"), field("minute", "For a minute", "paise", value=r.get("minute")), field("n1", "Night from", "time", value=n["hours"][0]), field("n2", "Night until", "time", value=n["hours"][1]), field("np", "Night, percent more", "number", value=n["pct"]),
            field("days", "Special days", value="; ".join(f"{d['day']} {d['name']} {d['pct']}" for d in r.get("days") or []), note="Day, name and percent more, like 2027-01-26 Republic Day 20; 2027-11-07 Festival 25")]
def _split(db: Session, rid: str) -> tuple[str, str, dict] | None:
    s, _, k = rid.partition("|"); n = LD._key_of(db, k); return (s, k, n) if n and s in dict(_kinds_all(db)) else None
@SA.one("ride-fares")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    if not (x := _split(db, rid)): return None
    s, k, n = x; now = M.now_ms(); rs = sorted((kv(db, "lift", KEY).get(k) or {}).get(s) or [], key=lambda r: -r["from"]); r = next((r for r in rs if r["from"] <= now), None)
    return {"title": f"{dict(_kinds_all(db))[s]}, {n['name']}", "place": {"state": n["state"], "district": n["district"]}, "tags": [], "table": {"head": ["From", "Start", "Least and most for a km", "Least fare", "Minute", "Night", "Special days"], "rows": [[{"at": r["from"]}, _rs(r.get("start")), f"{_rs(r['least'])} to {_rs(r['most'])}" if r.get("least") is not None else "As on “Lift prices”", _rs(r.get("floor")), _rs(r.get("minute")), f"{r['night']['pct']} %" if r.get("night") else "", ", ".join(d["name"] for d in r.get("days") or [])] for r in rs]},
            "actions": [{"key": "price", "name": "New prices", "fields": _form(r or {})}, *([{"key": "drop", "name": "Take back the change that hasn't begun", "danger": True}] if any(r["from"] > now for r in rs) else []), *([{"key": "same", "name": "Add nothing here", "danger": True}] if rs else [])]}
def read(v: dict, now: int) -> dict:
    at = at_of(v.get("d")) or now; three = [_paise(v.get(x), n) for x, n in (("start", "Start"), ("least", "Least for a km"), ("most", "Most for a km"))]
    if any(x is None for x in three) and any(x is not None for x in three): raise HTTPException(422, "Start, least and most for a km go together: all three or none")
    if three[0] is not None and three[1] > three[2]: raise HTTPException(422, "The least for a km can't be more than the most")
    if at < now and day_of(at) != day_of(now): raise HTTPException(422, "Choose today or a day to come")
    floor, minute_, pct, h = _paise(v.get("floor"), "Least fare"), _paise(v.get("minute"), "For a minute"), whole(v.get("np"), "Night", 1, 100), hours(v.get("n1"), v.get("n2")); days = []
    if floor and floor % 100: raise HTTPException(422, "The least fare is in whole rupees")
    if bool(pct) != bool(h): raise HTTPException(422, "Night needs its hours and its percent")
    for x in str(v.get("days") or "").split(";"):
        if not (w := x.split()): continue
        try: assert len(w) >= 3 and 1 <= int(w[-1]) <= 100; date.fromisoformat(w[0])
        except (AssertionError, ValueError): raise HTTPException(422, "A special day looks like 2027-01-26 Republic Day 20") from None
        days.append({"day": w[0], "name": " ".join(w[1:-1])[:40], "pct": int(w[-1])})
    r = {"from": max(at, now), "floor": floor, "minute": minute_, "night": {"hours": h, "pct": pct} if h else None, "days": days, **(dict(zip(("start", "least", "most"), three)) if three[0] is not None else {})}
    return {k: x for k, x in r.items() if x or k == "from" or k in ("start", "least")}
@SA.act("ride-fares")
def do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict):
    new = read(v, M.now_ms()) if action == "price" else None      # a wrong amount is said now, not to the second person
    if not _split(db, rid): raise HTTPException(404, "Not found")
    if g := MC.gate(db, a, "commission", "shop.ridefare", {"rid": rid, "action": action, "reason": reason, "values": v}, 0, f"lift fare {rid}: {action}. {reason}"): return g
    keep(db, a, rid, action, new); return {"said": "Saved. Requests that are made keep their price"}
def keep(db: Session, a: M.User, rid: str, action: str, new: dict | None) -> None:
    s, k, _ = _split(db, rid); now = M.now_ms(); r = kv_lock(db, "lift", KEY, {}); v = {x: dict(y) for x, y in (r.value or {}).items()}; p = v.setdefault(k, {}); rs = list(p.get(s) or [])
    rs = [] if action == "same" else [x for x in rs if x["from"] <= now] if action == "drop" else [*(x for x in rs if x["from"] != new["from"]), new][-ROWS:]
    p[s] = rs; r.value = v; audit(db, a.handle, "lift.fares", f"{rid}: {action} {new or ''}"[:300]); db.flush()
@MC.register("shop.ridefare")
def _yes(db: Session, p: dict, approver: M.User):
    keep(db, approver, p["rid"], p["action"], read(p["values"], M.now_ms()) if p["action"] == "price" else None); audit(db, approver.handle, f"shop.ride-fares.{p['action']}", f"{p['rid']}: {p['reason']}"); db.commit(); return {"said": "Saved"}
MC.LOOK["shop.ridefare"] = "Shop, Lift: does this place have the least fare, time and night prices as asked?"

@SA.desk("ride-kinds", "Lift: kinds of vehicle", area="config", group="Lift", by_place=False, busy=busy("rideKinds"), part="rideKinds", quiet=True)
def kinds_desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    return {"head": ["Name", "Is a", "Seats at least", "Shown"], "next": None, "note": "A vehicle that has the seats belongs to the kind by itself. Its own prices are on “Lift: least fare, time, night”. None in the list: people choose bike, auto or car, as before.",
            "rows": [{"id": "new", "cells": ["Add one", "", "", ""]}, *({"id": x["key"], "cells": [x["name"], LD.KIND[x["base"]], x["seats"], x["on"]]} for x in kinds(db, True))]}
@SA.one("ride-kinds")
def kind_one(db: Session, a: M.User, rid: str) -> dict | None:
    x = {} if rid == "new" else next((x for x in kinds(db, True) if x["key"] == rid), None)
    return None if x is None else {"title": x.get("name") or "A new kind", "place": {}, "actions": [{"key": "set", "name": "Save", "fields": [field("name", "Name people see", must=True, value=x.get("name")), *([] if x else [field("base", "Is a", "choice", True, choices=[[s, LD.KIND[s]] for s in L.VEHICLES])]), field("seats", "Seats for people, at least", "number", True, value=x.get("seats")), field("on", "Shown to people", "switch", value=x.get("on", False))]}]}
@SA.act("ride-kinds")
def kind_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = kv_lock(db, "lift", KINDS, {}); xs = [dict(x) for x in (r.value or {}).get("items") or []]; name = " ".join(str(v.get("name") or "").split())[:30]; seats = whole(v.get("seats"), "Seats", 1, 12)
    if len(name) < 2 or not seats: raise HTTPException(422, "Give a name and the seats")
    if any(x["name"].lower() == name.lower() and x["key"] != rid for x in xs): raise HTTPException(409, "This name is there already")
    if rid == "new":
        if v.get("base") not in L.VEHICLES: raise HTTPException(422, "Choose bike, auto or car")
        if len(xs) >= 20: raise HTTPException(409, "At most 20 kinds")
        xs.append({"key": M.nid("k")[-10:], "base": v["base"], "name": name, "seats": seats, "on": v.get("on") is True})
    else: next(x for x in xs if x["key"] == rid).update(name=name, seats=seats, on=v.get("on") is True)
    r.value = {"items": xs}; db.flush(); return {"said": "Saved"}
