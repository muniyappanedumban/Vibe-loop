"""Desks of the delivery people in the admin (shop_admin.py checks rights, places and reasons, commits and writes the history). Papers themselves are opened and accepted only in Trust & Seals, bank and UPI on the Payout details page."""
import json
from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, shop_drivers as D
from .geo_india import GeoPin
from .kvutil import kv_lock
from .models_shop_drivers import LIVE, WORKS, ShopDriver as SD, ShopJob as SJ

WHEELS = {"two": "Two-wheeler", "three": "Three-wheeler", "four": "Car or van"}
WORK = {"stores": "Stores", "food": "Food", "parcels": "Parcels", "rides": "Rides"}
TABS = (("waiting", "To check"), ("open", "Working"), ("paused", "Paused"), ("refused", "Refused"), ("blocked", "Blocked"), ("draft", "Not sent yet"))
SETS = {"maxKm": "How far from the work place (km)", "atOnce": "Orders at once", "offerSeconds": "Seconds to answer a job", "waitMinutes": "Minutes to wait at the door", "rings": "Rings before going back", "maxHours": "Hours on duty, then off by itself", "sameWayM": "Same way: metres between two doors", "addressDays": "Days the address is kept after a job", "releasesDay": "Jobs a driver may give back in a day"}

def _where(q: SA.Ask, w: list) -> list:
    if (f := q.where.sql(SD.state_code, GeoPin.district_id)) is not None: w.append(f)
    if q.state: w.append(SD.state_code == q.state)
    if q.district: w.append(GeoPin.district_id == q.district)
    return w
def _any(db: Session) -> bool: return db.scalar(select(SD.user_id).where(SD.state != "draft").limit(1)) is not None      # somebody works or waits: staff can always reach them

@SA.desk("drivers", "Drivers", area="shop_drivers", group="Delivery people", part="shopDrivers", busy=_any)
def drivers(db: Session, a: M.User, q: SA.Ask) -> dict:
    tab = q.tab if q.tab in dict(TABS) else "waiting"; off = int(q.after) if q.after.isdigit() else 0; w = _where(q, [SD.state == tab])
    if q.q: w.append(or_(M.User.name.icontains(q.q, autoescape=True), M.User.handle.icontains(q.q, autoescape=True), SD.pin == q.q))
    rows = db.execute(select(SD, M.User).join(M.User, M.User.id == SD.user_id).outerjoin(GeoPin, GeoPin.pin == SD.pin).where(*w).order_by(func.coalesce(SD.sent_at, SD.at), SD.user_id).offset(off).limit(q.limit + 1)).all(); c = D.cfg(db)
    return {"tabs": [{"key": k, "name": n} for k, n in TABS], "head": ["Name", "Vehicle", "Place", "Work", "Sent", "Online"],
            "rows": [{"id": d.user_id, "cells": [u.name, WHEELS.get(d.vehicle, d.vehicle), f"{d.town} {d.pin}".strip(), ", ".join(WORK[x] for x in d.works or []), {"at": d.sent_at} if d.sent_at else "", "yes" if d.on_since else "no"], "on": d.state == "open"} for d, u in rows[:q.limit]],
            "next": str(off + q.limit) if len(rows) > q.limit else None,
            "settings": [*({"key": k, "name": n, "note": f"{D.RANGE[k][0]} to {D.RANGE[k][1]}", "kind": "number", "value": c[k]} for k, n in SETS.items()),
                         *({"key": f"paper_{p}", "name": f"Needs: {D.NAMES[p]}", "note": "Always needed" if p == "driving_licence" else "", "kind": "switch", "value": p in c["papers"], "locked": p == "driving_licence"} for p in D.PAPERS)]}

@SA.save("drivers")
def save(db: Session, a: M.User, v: dict) -> None:
    r = kv_lock(db, "shop", "drivers"); b = {k: x for k, x in v.items() if not k.startswith("paper_")}
    if any(k.startswith("paper_") for k in v): have = D.cfg(db)["papers"]; b["papers"] = [p for p in D.PAPERS if v.get(f"paper_{p}", p in have) is True]
    r.value = {**r.value, **D.check_settings(b)}

@SA.one("drivers")
def driver(db: Session, a: M.User, uid: str) -> dict | None:
    d = db.get(SD, uid); u = db.get(M.User, uid) if d else None
    if not d or not u: return None
    g = db.get(GeoPin, d.pin) if d.pin else None; n = dict(db.execute(select(SJ.state, func.count()).where(SJ.driver_id == uid).group_by(SJ.state)).all()); run = sum(n.get(x, 0) for x in LIVE)
    gave = (r.value.get("gave") or 0) if (r := db.get(M.KV, ("driverday", f"{uid}:{D._day()}"))) else 0
    say = {"missing": "missing", "added": "to check", "accepted": "accepted", "renewing": "a new one to check", "again": "asked for again", "ended": "ended"}
    acts = [(k, t) for k, t in (("open", "Yes, may drive"), ("refuse", "No, not yet"), ("pause", "Pause")) if d.state in D.CAN[k]]
    if d.state in ("waiting", "open", "paused"): acts += [(f"stop_{w}" if w in (d.allowed or []) else f"allow_{w}", f"{'Stop' if w in (d.allowed or []) else 'Allow'}: {WORK[w]}") for w in WORKS if w in (d.works or []) or w in (d.allowed or [])]
    from . import lift, staff_fields
    seen = hasattr(lift, "set_woman") and db.get(M.KV, (lift.WOMAN, uid)) is not None      # "Women only" in Lift: the driver's own word is not enough
    if hasattr(lift, "set_woman") and (seen or lift.is_woman(db, u)): acts.append(("notwoman", "Undo: papers seen, a woman") if seen else ("woman", "Papers seen: a woman"))
    return {"title": f"{u.name} {u.handle}", "tags": [*(["Papers seen: a woman"] if seen else []), dict(TABS)[d.state], *(["Online"] if d.on_since else []), *(["A store's own person"] if d.store_id else [])], "place": {"state": d.state_code, "district": g.district_id if g else None},
            "facts": [*staff_fields.facts(db, a, uid, "driver"), ["Vehicle", "", WHEELS.get(d.vehicle, d.vehicle)], ["Works near", f"up to {d.km} km", f"{d.town} {d.pin}".strip()], ["Wants", "", ", ".join(WORK[x] for x in d.works or [])], ["May do", "", ", ".join(WORK[x] for x in d.allowed or []) or "nothing yet"],
                      ["Brought", "", n.get("delivered", 0)], ["Taken back", "", n.get("came_back", 0)], ["Gave back today", f"at most {D.cfg(db)['releasesDay']} a day, then only through Drivers who need help", gave], ["Running now", "a running job is always finished", run], ["Reason last time", "", d.reason or ""]],
            "table": {"head": ["Paper", "State", "Ends"], "rows": [{"id": p["kind"], "cells": [D.NAMES[p["kind"]], say[p["state"]], {"at": p["until"]} if p["until"] else ""]} for p in D.papers(db, uid, D.cfg(db)["papers"])]}, "actions": [{"key": k, "name": t} for k, t in acts]}

@SA.act("drivers")
def do(db: Session, a: M.User, uid: str, action: str, reason: str, values: dict) -> dict:
    if action in ("woman", "notwoman"):
        from . import lift
        lift.set_woman(db, a, uid, action == "woman"); return {"said": "Saved. They can be offered to women" if action == "woman" else "Taken back"}
    if "_" not in action:
        money = D.decide(db, a, uid, action, reason)
        return {"said": {"open": "They may drive now", "refuse": "Sent back", "pause": "Paused. A running job is finished"}[action] + (f". {money}" if money else "")}
    d = db.get(SD, uid, with_for_update=True, populate_existing=True); how, work = action.split("_", 1); have = set(d.allowed or [])
    if a.id == uid: raise HTTPException(403, "Somebody else must decide this one")
    d.allowed = [w for w in WORKS if w in (have | {work} if how == "allow" else have - {work})]; d.version += 1; return {"said": "Saved"}

@SA.tile
def waiting(db: Session, a: M.User, w: SA.Where) -> dict:
    f = w.sql(SD.state_code, GeoPin.district_id); n = db.scalar(select(func.count()).select_from(SD).outerjoin(GeoPin, GeoPin.pin == SD.pin).where(SD.state == "waiting", *([f] if f is not None else [])))
    return {"name": "Drivers to check", "value": n, "note": "", "desk": "drivers"}


# ---------------------------------------------------------------- a driver needs help
def _open(db: Session) -> list: return [r for r in db.scalars(select(M.KV).where(M.KV.ns == "driverhelp").order_by(M.KV.key)) if not r.value.get("done")]
@SA.desk("driver-help", "Drivers who need help", area="shop_help", group="Delivery people", part="shopDrivers", busy=lambda db: bool(_open(db)))
def helps(db: Session, a: M.User, q: SA.Ask) -> dict:
    rows = sorted(_open(db), key=lambda r: (r.value["kind"] != "accident", r.value["at"])); who = {d.user_id: (d, u, g) for d, u, g in db.execute(select(SD, M.User, GeoPin).join(M.User, M.User.id == SD.user_id).outerjoin(GeoPin, GeoPin.pin == SD.pin).where(SD.user_id.in_({r.key.split(":")[0] for r in rows} or {""})))}
    seen = [(r, *x) for r in rows if (x := who.get(r.key.split(":")[0])) and q.where.covers(x[0].state_code, x[2].district_id if x[2] else None)]
    return {"head": ["What", "Who", "Place", "When"], "rows": [{"id": r.key, "cells": ["Accident" if r.value["kind"] == "accident" else "Something feels wrong", u.name, d.town, {"at": r.value["at"]}]} for r, d, u, g in seen[:q.limit]], "next": None}
@SA.one("driver-help")
def help_one(db: Session, a: M.User, rid: str) -> dict | None:
    r = db.get(M.KV, ("driverhelp", rid)); d = db.get(SD, rid.split(":")[0]) if r else None; u = db.get(M.User, d.user_id) if d else None
    if not u: return None
    g = db.get(GeoPin, d.pin) if d.pin else None; j = db.get(SJ, r.value["job"]) if r.value.get("job") else None; h = json.loads(D.C.decrypt(d.helper_enc)) if d.helper_enc else None
    return {"title": f"{u.name}: {'accident' if r.value['kind'] == 'accident' else 'something feels wrong'}", "tags": ["Done"] if r.value.get("done") else ["Open"], "place": {"state": d.state_code, "district": g.district_id if g else None},
            "facts": [["What they wrote", "", r.value.get("note") or ""], ["Bringing", "", f"{j.from_name} to {j.to_area}" if j else "nothing"], ["Their person", "call only for this", f"{h['name']} {h['phone']}" if h else "not saved"]], "actions": [] if r.value.get("done") else [{"key": "done", "name": "Looked after"}, *([{"key": "release", "name": "Take the job back from them"}] if j and j.driver_id == u.id and j.state == "taken" else [])]}
@SA.act("driver-help")
def help_done(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    r = kv_lock(db, "driverhelp", rid); said = "Done"
    if action == "release":      # the driver has used up their own ones for today
        j = db.scalar(select(SJ).where(SJ.id == r.value.get("job"), SJ.driver_id == rid.split(":")[0]).with_for_update().execution_options(populate_existing=True))
        if not j or j.state != "taken": raise HTTPException(409, "Only a job whose packet is still at the store can be taken back")
        D._step(db, j, "open", "admin"); D._tell(db, rid.split(":")[0], "The job was taken back", f"{j.from_name}: our team gives it to someone else", j.id, "DriverWork"); said = "Taken back. Other drivers can take it now"
    r.value = {**r.value, "done": {"at": M.now_ms(), "what": reason}}; return {"said": said}
