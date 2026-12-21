"""Zone heat (vibeloop6, 20 Dec, owner audit AUDIT20_vl6 Z-03 Z-04 H-01..03 B-01 D-01; switch zoneHeat OFF, staff only).
Extends map_shapes (the admin's drawn zones) and reads what Lift and the shop already keep; nothing about a person is shown.

  zone_of(db, lat, lng)   the drawn zone a point falls in (None outside every zone or outside India). One helper for every part.
  order zone              a new Lift order gets its zone written once (KV ns "order_zone", key = order id) through lift.ON_STEP;
                          shop jobs get theirs the first time the heat reads them. A zone drawn later never moves an old order.
  GET /admin/heat?kind=&span=live|day|week   counts per zone (or a ~5 km square outside every zone), with "asOf" and the window.
                          Kinds: lift_asks, lift_unmet (ended with nobody), lift_cancelled, lift_done, parcels, shop_jobs,
                          shop_waiting (jobs with no driver yet), drivers_on (delivery people on duty, by their own work place: never where they are).
                          A cell under the admin's heatLeast (default 5) says "few" and no number, so nobody is singled out.
  GET /admin/heat/balance  suggestions only, nothing moves: zones where asks went unmet while nearby zones had drivers on duty.
  GET /admin/heat/kinds    the kinds with their plain names, for the admin page."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import config_resolver as R, map_shapes as MS, models as M, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .perms import perm

router = APIRouter(tags=["zone-heat"]); NS = "order_zone"
BASE["features"].setdefault("zoneHeat", False); META.setdefault("zoneHeat", ("core", "vibeloop6", "normal", []))
B.NUMBERS.setdefault("heatLeast", (5, 2, 100, "Zone heat: a square or zone with fewer than this many is shown as \"few\", without a number"))
STAFF = perm("config.read"); HOUR = 3_600_000; SPANS = {"live": HOUR, "day": 24 * HOUR, "week": 7 * 24 * HOUR}; CELL = 0.05
KINDS = {"lift_asks": "Lift requests", "lift_unmet": "Lift requests nobody took", "lift_cancelled": "Lifts cancelled", "lift_done": "Lifts finished",
         "parcels": "Parcels sent with Lift", "shop_jobs": "Shop deliveries", "shop_waiting": "Shop deliveries waiting for a driver", "drivers_on": "Delivery people on duty"}
# Next phase #41 Abuse radar (owner 21 Dec; features.abuseRadar OFF, staff only): reports on PUBLIC posts that carry a place, by zone.
# Never chats, never private or followers-only posts, never who reported or who was reported; the same "few" rule as above.
RADAR = {"reports": "Reports on public posts", "reports_open": "Reports on public posts still open"}


def radar_on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "abuseRadar") is True


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "zoneHeat") is True


def zone_of(db: Session, lat, lng) -> str | None:
    if lat is None or lng is None or not MS.in_india(lat, lng): return None
    return MS.pick(R.zones(db), lat, lng)


def _cell(db: Session, zs: dict, lat, lng) -> str | None:
    if lat is None or lng is None or not MS.in_india(lat, lng): return None
    return MS.pick(zs, lat, lng) or f"sq:{round(lat / CELL) * CELL:.2f},{round(lng / CELL) * CELL:.2f}"


def stamp_lift(db: Session, o, old: str) -> None:
    """lift.ON_STEP: on a new order (old == "") its zone is written once."""
    if old != "" or not on(db): return
    if z := zone_of(db, o.from_lat, o.from_lng): kv_put(db, NS, o.id, {"zone": z, "at": M.now_ms(), "kind": "lift"})


def _stamped(db: Session, ids: list[str]) -> dict:
    if not ids: return {}
    return {k.key: (k.value or {}).get("zone") for k in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ids)))}


def _rows(db: Session, kind: str, since: int):
    """(id, lat, lng) for one kind since the time."""
    from .models_lift import LiftOrder as O
    from .models_shop_drivers import ShopJob as J
    lift = {"lift_asks": None, "lift_unmet": ("ended",), "lift_cancelled": ("cancelled",), "lift_done": ("done",)}
    if kind in lift:
        q = select(O.id, O.from_lat, O.from_lng).where(O.at >= since, O.service != "parcel")
        if lift[kind]: q = q.where(O.state.in_(lift[kind]))
        return db.execute(q).all()
    if kind == "parcels": return db.execute(select(O.id, O.from_lat, O.from_lng).where(O.at >= since, O.service == "parcel")).all()
    if kind in ("shop_jobs", "shop_waiting"):
        q = select(J.id, J.from_lat, J.from_lng).where(J.at >= since)
        if kind == "shop_waiting": q = q.where(J.state == "open", J.driver_id.is_(None))
        return db.execute(q).all()
    if kind == "drivers_on":
        from .models_shop_drivers import ShopDriver as D
        return [(None, lat, lng) for lat, lng in db.execute(select(D.lat, D.lng).where(D.state == "open", D.on_since.isnot(None)))]
    if kind in RADAR:
        rs = db.execute(select(M.Report.target).where(M.Report.at >= since, *([M.Report.status == "open"] if kind == "reports_open" else []))).scalars().all()
        ids = list({t.removeprefix("post:") for t in rs if t and (":" not in t or t.startswith("post:"))})
        if not ids: return []
        pts = {i: (lat, lng) for i, lat, lng in db.execute(select(M.Post.id, M.Post.lat, M.Post.lng).where(M.Post.id.in_(ids), M.Post.audience == "public", M.Post.lat.isnot(None)))}
        return [(None, *pts[t.removeprefix("post:")]) for t in rs if t and t.removeprefix("post:") in pts]
    raise HTTPException(422, "Unknown kind")


def heat(db: Session, kind: str, span: str) -> dict:
    if span not in SPANS: raise HTTPException(422, "span is live, day or week")
    now = M.now_ms(); zs = R.zones(db); rows = _rows(db, kind, now - SPANS[span])
    have = _stamped(db, [r[0] for r in rows if r[0]]); counts: dict[str, int] = {}
    for oid, lat, lng in rows:
        c = have.get(oid) if oid else None
        if c is None:
            c = _cell(db, zs, lat, lng)
            if oid and c and not c.startswith("sq:"): kv_put(db, NS, oid, {"zone": c, "at": now, "kind": kind.split("_")[0]})      # the first time a shop job is seen: its zone is kept from now
        if c: counts[c] = counts.get(c, 0) + 1
    db.commit()
    least = int(B.setting(db, "heatLeast")); cells = []
    for c, n in sorted(counts.items(), key=lambda x: -x[1]):
        z = c if not c.startswith("sq:") else None
        cell = {"zone": z, "name": (zs.get(z) or {}).get("name") if z else None}
        if z is None: lat, lng = c[3:].split(","); cell |= {"lat": float(lat), "lng": float(lng), "km": 5}
        cells.append(cell | ({"count": n} if n >= least else {"few": True}))
    return {"kind": kind, "name": {**KINDS, **RADAR}[kind], "span": span, "from": now - SPANS[span], "asOf": now, "least": least, "cells": cells,
            "note": "Counts by the drawn zones; outside them by squares of about 5 km. Delivery people by their own work place, never where they are now."}


def balance(db: Session) -> list[dict]:
    """Suggestions only: a zone whose lift asks went unmet in the last hour, and zones near it with delivery people on duty."""
    unmet = {c["zone"] or f'{c.get("lat")},{c.get("lng")}': c for c in heat(db, "lift_unmet", "live")["cells"]}
    on_duty = heat(db, "drivers_on", "live")["cells"]; out = []
    for key, c in unmet.items():
        if not c.get("count"): continue
        near = [d for d in on_duty if d.get("count") and d.get("zone") != c.get("zone")]
        out.append({"zone": c.get("zone"), "name": c.get("name") or "Area without a zone", "unmet": c["count"],
                    "line": f"{c['count']} lift requests went unmet in the last hour" + (f"; {len(near)} other area(s) have delivery people on duty. Ask them to work here, or raise the area's busy-hour price." if near else ". No other area has delivery people on duty."),
                    "nearby": [d.get("name") or "Area without a zone" for d in near[:3]]})
    return sorted(out, key=lambda x: -x["unmet"])


@router.get("/admin/heat/kinds")
def kinds(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    return [{"id": k, "name": v} for k, v in {**KINDS, **(RADAR if radar_on(db) else {})}.items()]


@router.get("/admin/heat")
def get_heat(kind: str = "lift_asks", span: str = "day", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    if kind not in KINDS and not (kind in RADAR and radar_on(db)): raise HTTPException(422, "Unknown kind")
    return heat(db, kind, span)


@router.get("/admin/heat/balance")
def get_balance(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    return {"asOf": M.now_ms(), "suggestions": balance(db), "note": "Suggestions only. Nothing is moved and nobody is told by this page."}


from . import lift as _F  # noqa: E402
_F.ON_STEP.append(stamp_lift)
