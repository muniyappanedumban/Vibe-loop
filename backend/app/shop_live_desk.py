"""Shop admin desk "Live map" (owner yes 16 Dec, SHOP_PLAN "14:15" part 3): what the live map before ordering shows in each district, who sees what, and its numbers.
Only counts are here, also for staff: no name, no dot, no place of one person, and people who look are said from five on. The numbers are shop_live's own and are kept by "All times in one place"."""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_live as L, shop_times as T
from .geo_india import GeoPin, ensure_seed
from .models_shop_drivers import LIVE, ShopDriver as D, ShopJob

T._join()      # shop_live's numbers join the list of times
SIDES = {"liveDrivers": "Buyers see free delivery people", "liveStores": "Stores see how many people look", "liveJobs": "Delivery people see how many people look",
         "liveTellBuyers": "Alerts for buyers", "liveTellStores": "Alerts for stores", "liveTellDrivers": "Alerts for delivery people"}
REST = ["liveAgainS", "liveDays", "liveLeast", "livePeople", "liveTellMost"]
SIDES = {k: n for k, n in SIDES.items() if k in T.TIMES}; REST = [k for k in REST if k in T.TIMES]      # only what the server asks
ST = S.ShopStore

def _rows(db: Session, w: SA.Where) -> dict[str, dict]:
    """district -> open stores, delivery people on duty who are free, and who have a job."""
    ensure_seed(db); out: dict[str, dict] = {}; f = w.sql(ST.state_code, ST.district)
    for d, n in db.execute(select(ST.district, func.count()).where(ST.state == "open", ST.district != "", *([] if f is None else [f])).group_by(ST.district)).all(): out[d] = {"stores": n, "free": 0, "busy": 0}
    job = select(ShopJob.id).where(ShopJob.driver_id == D.user_id, ShopJob.state.in_(LIVE)).exists()
    for d, has, n in db.execute(select(GeoPin.district_id, job, func.count()).join(D, D.pin == GeoPin.pin).where(D.state == "open", D.on_since.is_not(None), D.store_id.is_(None)).group_by(GeoPin.district_id, job)).all():
        if d and w.covers(d.split(":")[0], d): out.setdefault(d, {"stores": 0, "free": 0, "busy": 0})["busy" if has else "free"] = n
    return out
def _usual(t: dict) -> str: return f"{t['from']} to {t['to']} {t['unit']}s" if t["from"] else "Too few orders yet"
def _looking(db: Session, d: str) -> str:
    """The busiest place next to an open store, this hour. Never a number below five."""
    at = {(round(y, 2), round(x, 2)): (y, x) for y, x in db.execute(select(ST.lat, ST.lng).where(ST.state == "open", ST.district == d, ST.lat.is_not(None), ST.lng.is_not(None)).limit(300)).all()}
    n = [p for y, x in at.values() if (p := L.people(db, y, x))]; return str(max(n)) if n else "Fewer than can be said"

@SA.desk("live-map", "Live map", area="shop_drivers", group="Delivery people", busy=lambda db: True)
def read(db: Session, a: M.User, q: SA.Ask) -> dict:
    have = _rows(db, q.where); off = int(q.after) if q.after.isdigit() else 0
    rows = [(n, k, v) for k, v in have.items() if (not q.state or k.split(":")[0] == q.state) and (not q.district or k == q.district) and q.q.lower() in (n := (SA._names(db, k) or {}).get("name", k)).lower()]
    rows.sort(key=lambda r: (-r[2]["stores"], r[0])); page = rows[off:off + q.limit]
    first = [] if q.q or off or q.state or not q.where.all else [{"id": "rules", "cells": ["Who sees what, and its numbers", "", "", ""]}]
    return {"note": "The map before ordering. Only counts: no names and no exact places, also here." + ("" if SA.live(db, "shopLiveMap") else " It is off: nobody sees it."), "head": ["Place", "Open stores", "Delivery people free, busy", "Usual time, Quick"],
            "rows": first + [{"id": k, "cells": [n, v["stores"], f"{v['free']}, {v['busy']}", _usual(L.times(db, k)[0])]} for n, k, v in page], "next": str(off + q.limit) if len(rows) > off + q.limit else None}

@SA.one("live-map")
def one(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "rules":
        now = {k: T.everyone(db, k) for k in (*SIDES, *REST)}
        return {"title": "Who sees what, and its numbers", "place": {}, "facts": [*([n, "", "Yes" if now[k] else "No"] for k, n in SIDES.items()), *([T.TIMES[k][4], "", now[k]] for k in REST), ["Own values for a place or a store", "", "Page “All times in one place”"]],
                "actions": [{"key": "set", "name": "Change", "fields": [*({"key": k, "name": n, "kind": "switch", "value": bool(now[k])} for k, n in SIDES.items()),
                                                                          *({"key": k, "name": T.TIMES[k][4], "kind": "number", "value": now[k], "must": True, "note": f"{T.TIMES[k][1]} to {T.TIMES[k][2]}"} for k in REST)]}]}
    names = SA._names(db, rid) if ":" in rid and not rid.startswith("store:") else None
    if not names: return None
    v = _rows(db, SA.Where(districts=(rid,))).get(rid, {"stores": 0, "free": 0, "busy": 0})
    return {"title": names.get("name", rid), "place": {"state": rid.split(":")[0], "district": rid}, "facts": [["Open stores", "", v["stores"]], ["Delivery people free, busy", "On duty, for any store", f"{v['free']}, {v['busy']}"], ["People looking", "This hour, at the busiest store", _looking(db, rid)], ["Looked but could not order", "No free delivery person, or nothing open", n if (n := L.could_not(db, rid)) else "Fewer than can be said"]],
            "table": {"head": ["Way", "Usual time", "From so many orders"], "rows": [[t["name"], _usual(t), t["n"] or ""] for t in L.times(db, rid)]}}

@SA.act("live-map")
def act(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    if rid != "rules" or action != "set": raise HTTPException(404, "Not found")
    if not SA._may(db, a, "config", True) or not SA.where_of(db, a).all: raise HTTPException(403, "This is set by staff who look after the switches for all of India")
    for k in (*SIDES, *REST):
        if k in v: T.act_set(db, k, int(v[k]) if isinstance(v[k], bool) else v[k])
    return {"said": "Saved"}
