"""Zones that decide (vibeloop15, 27 Dec, booking list sections 9 and 49). It extends the ONE zone table (GET/PUT /admin/zones, KV appcfg/zones); there is no second one, and nothing is asked of a map service.

  zoneRules   a zone can be on or off and can name its services, kinds of vehicle and hours. A field that isn't there comes from the zone it is part of; nowhere set = no limit.
              Two desks: "zones" (settings, stores and drivers of each, side by side) and "place-check" (one PIN code or point: every service with the reason).
  zoneClosed  "not here" areas and closures with dates. They live in the list of map_guard (KV map_guard/areas) with kind "closed": a circle or a whole zone, for some or all services, from and until.
why() is the one answer for all of them. A running order or ride is never stopped by it: it is asked when something new is shown, searched or ordered."""
import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import config_resolver as R, lift as F, map_guard as G, map_shapes as MS, models as M, models_lift as L, models_shop as S, shop_admin as SA, shop_base as B, shop_drivers as D, shop_orders as OR, shop_view as SV
from .city_base import DAY, at_of, busy, field, hours, in_hours, ist, on, part
from .db import get_db
from .kvutil import kv_lock
from .models_shop_drivers import ShopDriver, ShopJob
from .perms import perm
from .security import audit

router = APIRouter(tags=["city-zones"]); STAFF = perm("config.read")
part("zoneRules", []); part("zoneClosed", [])
RIDES = {"bike": "Bike lift", "auto": "Auto lift", "car": "Car lift", "way": "Own-way drop", "parcel": "Parcels"}; SHOP = {"quick": "Quick delivery", "standard": "Normal delivery", "courier": "Courier", "collect": "Collect from the store"}
SERVICES = {**RIDES, **SHOP}; VEHICLES = {"two": "Two-wheeler", "three": "Auto", "four": "Car or van", "truck": "Mini truck"}; OF = {"bike": "two", "auto": "three", "car": "four"}; ENDS = {"both": "Pick up and drop", "from": "Pick up only", "to": "Drop only"}
EXTRA = ("on", "services", "vehicles", "hours")


# ---------------------------------------------------------------- the table
def check_zone(k: str, z: dict) -> None:
    """routes_config.put_zones asks this for the four fields; the rest is checked there."""
    if "on" in z and not isinstance(z["on"], bool): raise HTTPException(400, f"Zone {k}: on is true or false")
    for f, have in (("services", SERVICES), ("vehicles", VEHICLES)):
        if f in z and (not isinstance(z[f], list) or set(map(str, z[f])) - set(have)): raise HTTPException(400, f"Zone {k}: {f} is a list of {', '.join(have)}")
    if "hours" in z and (not isinstance(z["hours"], list) or len(z["hours"]) != 2 or not hours(*z["hours"])): raise HTTPException(400, f"Zone {k}: hours are a start and an end")
def chain(zs: dict, k: str | None) -> list[tuple[str, dict]]:
    """The zone and what it is part of, the closest first."""
    out, seen = [], set()
    while k and k in zs and k not in seen: seen.add(k); out.append((k, zs[k])); k = zs[k].get("parent")
    return out
def zone_at(db: Session, lat=None, lng=None, state: str = "", district: str = "", pin: str = "", zs: dict | None = None) -> str | None:
    """The zone of a place: a drawn area first (the smallest), then its PIN code, district, state."""
    zs = R.zones(db) if zs is None else zs; pt = (lat, lng) if lat is not None and lng is not None and MS.in_india(lat, lng) else None
    k = R.zone_for("IN", zs, state or "", district or "", str(pin or ""), pt); return k if k in zs else None
def own(ch: list[tuple[str, dict]], f: str): return next((z[f] for _, z in ch if f in z and z[f] is not None), None)

def _closures(db: Session) -> list[dict]: return [x for x in G.every(db) if x.get("kind") == "closed" and x.get("on", True)]
def _hits(db: Session, x: dict, lat, lng, ks: set[str]) -> bool:
    if x.get("zone"): return x["zone"] in ks
    return lat is not None and lng is not None and G.km(lat, lng, x["lat"], x["lng"]) <= x["km"]
def _day(ms: int) -> str: t = ist(ms); return f"{t.day} {t:%B}" + (f", {t:%H:%M}" if t.hour or t.minute else "")

def why(db: Session, service: str, lat=None, lng=None, state: str = "", district: str = "", pin: str = "", at: int | None = None, end: str = "from", zs: dict | None = None) -> tuple[str, str] | None:
    """None: nothing of the zones is against it. Else (what a person reads, what staff read)."""
    at = at or M.now_ms(); rules, closed = on(db, "zoneRules"), on(db, "zoneClosed")
    if not rules and not closed: return None
    if lat is None and pin and (p := MS.pin_point(db, str(pin))): lat, lng = p
    zs = R.zones(db) if zs is None else zs; k = zone_at(db, lat, lng, state, district, pin, zs); ch = chain(zs, k); names = {k_: z.get("name") or k_ for k_, z in ch}; what = SERVICES[service]
    if closed:
        for x in _closures(db):
            if x.get("from") and at < x["from"] or x.get("until") and at >= x["until"] or x.get("services") and service not in x["services"] or x.get("what", "both") not in ("both", end) or not _hits(db, x, lat, lng, set(names)): continue
            till = f" until {_day(x['until'])}" if x.get("until") else ""; note = f": {x['note']}" if x.get("note") else ""
            return f"{what} isn't available at this place{till}{note}", f"“Not here” area {x['name']}{till}"
    if rules:
        if off := next((k_ for k_, z in ch if z.get("on") is False), None): return f"{what} isn't available in this area yet", f"Zone {names[off]} is switched off"
        if (have := own(ch, "services")) is not None and service not in have: return f"{what} isn't available in this area", f"Zone {names[k]} doesn't have this service"
        if service in OF and (v := own(ch, "vehicles")) is not None and OF[service] not in v: return f"{what} isn't available in this area", f"Zone {names[k]} doesn't allow this kind of vehicle"
        if (h := own(ch, "hours")) and not in_hours(h, at): return f"{what} is open from {h[0]} to {h[1]} in this area", f"Outside the hours of zone {names[k]}, {h[0]} to {h[1]}"
    return None


# ---------------------------------------------------------------- rides, parcels, the shop
def ride_guard(db: Session, service: str, a, b, at: int) -> str | None:
    """lift.GUARD: both ends of the way."""
    zs = None
    for p, end in ((a, "from"), (b, "to")):
        if p is None: continue
        if x := why(db, service, p.lat, p.lng, *[y or "" for y in F.where(db, p.lat, p.lng)], at=at, end=end, zs=zs): return x[0]
    return None
def free_filter(db: Session, rows: list, a, service: str, begin: int, end: int) -> list:
    """lift.FREE: for a parcel only the kinds of vehicle this area allows."""
    if service != "parcel" or not on(db, "zoneRules"): return rows
    v = own(chain(zs := R.zones(db), zone_at(db, a.lat, a.lng, *[y or "" for y in F.where(db, a.lat, a.lng)], zs=zs)), "vehicles")
    return rows if v is None else [r for r in rows if OF.get(r[2].kind) in v]
F.GUARD.append(ride_guard); F.FREE.append(free_filter)

def shop_way(db: Session, s: S.ShopStore, way: str, at: dict, ms: int) -> str | None:
    """shop_view.WAY_GUARD: the store's place, and for a delivery the buyer's."""
    if way not in SHOP: return None
    if x := why(db, way, s.lat, s.lng, s.state_code or "", s.district or "", s.pin or "", ms, "from"): return x[0]
    if way != "collect" and (at.get("lat") is not None or at.get("pin")) and (x := why(db, way, at.get("lat"), at.get("lng"), at.get("state") or "", at.get("district") or "", at.get("pin") or "", ms, "to")): return x[0]
    return None
def job_fits(db: Session, d: ShopDriver, j: ShopJob) -> bool:
    """shop_drivers.FITS: a kind of vehicle this area doesn't allow isn't offered its jobs."""
    if not on(db, "zoneRules"): return True
    v = own(chain(zs := R.zones(db), zone_at(db, j.from_lat, j.from_lng, pin=j.from_pin or "", zs=zs)), "vehicles"); return v is None or d.vehicle in v
SV.WAY_GUARD.append(shop_way); D.FITS.append(job_fits)

def stamp(db: Session, o: S.ShopOrder, p, frm: str, to: str) -> None:
    """shop_orders.ON_MOVE: the zone of the address, written once when the order is placed. A zone drawn later never moves an old order."""
    if frm == "" and o.zone_id is None and on(db, "zoneRules") and (x := o.place or {}): o.zone_id = (zone_at(db, x.get("lat"), x.get("lng"), x.get("state") or "", x.get("district") or "", x.get("pin") or "") or "")[:60] or None
OR.ON_MOVE.append(stamp)


# ---------------------------------------------------------------- one place, every service
def place_of(db: Session, text: str) -> dict | None:
    """"11.66, 78.14", a PIN code, or an address with a PIN code in it. Nothing is sent anywhere and nothing is kept."""
    from .geo_india import GeoPin
    if m := re.fullmatch(r"\s*(-?\d{1,2}(?:\.\d+)?)(?:\s*,\s*|\s+)(\d{2,3}(?:\.\d+)?)\s*", text):
        lat, lng = float(m[1]), float(m[2])
        if not MS.in_india(lat, lng): return None
        st, di = F.where(db, lat, lng); return {"lat": lat, "lng": lng, "state": st or "", "district": di or "", "pin": "", "how": "This exact point"}
    if m := re.search(r"(?<!\d)([1-9]\d{5})(?!\d)", text.replace(" ", "") if re.fullmatch(r"\s*[1-9]\d{2} ?\d{3}\s*", text) else text):
        g = db.get(GeoPin, m[1])
        if g: return {"lat": g.lat, "lng": g.lng, "state": g.state_code, "district": g.district_id, "pin": m[1], "how": f"The post office of PIN code {m[1]}. A house at its edge can be in another zone"}
    return None
def check(db: Session, p: dict, at: int | None = None, a: M.User | None = None) -> list[dict]:
    """Every service at this place, with the first thing that is against it, in plain words. It asks the same questions as the app does."""
    at = at or M.now_ms(); out = []; pt = F.Pt(lat=p["lat"], lng=p["lng"]) if p["lat"] is not None else None
    for s in SERVICES:
        kind = "rides" if s in RIDES else "shop"; no = None
        if s in RIDES:
            k = F.SWITCH[s]
            if not on(db, F.MASTER) or not on(db, k): no = "Switched off for everyone"
            elif not F.open_at(db, k, p["state"] or None, p["district"] or None): no = "Not opened in this place, page “Lift places”"
            elif not F.paper_ok(db, s, p["state"] or None): no = "The state's permission paper isn't in or isn't checked"
            elif not F.limits(db, s, p["state"] or None, p["district"] or None): no = "No price is set for this place"
            elif pt and on(db, "mapGuard") and not G.inside(db, pt.lat, pt.lng): no = "Outside the service areas"
        else:
            k = B.PART_OF[s]
            if not SA.live(db, k): no = "Switched off for everyone"
            elif not SA.open_at(db, k, p["state"] or None, p["district"] or None): no = "Not opened in this place, page “Places”"
        if not no and (x := why(db, s, p["lat"], p["lng"], p["state"], p["district"], p["pin"], at, "from") or why(db, s, p["lat"], p["lng"], p["state"], p["district"], p["pin"], at, "to")): no = x[1]
        out.append({"service": s, "name": SERVICES[s], "kind": kind, "ok": no is None, "why": no or ("Open here. A store, a driver near and their hours decide the rest" if s != "collect" else "Open here. The store's own hours decide the rest")})
    return out
def need(db: Session, *ks: str) -> None:
    if not any(on(db, k) for k in ks): raise HTTPException(404, "Not found")
@router.get("/admin/zones/check")
def check_place(place: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """place: "lat, lng", a PIN code, or an address with its PIN code."""
    need(db, "zoneRules", "zoneClosed"); p = place_of(db, place[:300])
    if not p: raise HTTPException(422, "Give a PIN code we know, or a point like 11.66, 78.14")
    if not SA.where_of(db, a).covers(p["state"], p["district"]): raise HTTPException(403, "Your access doesn't cover this place")
    k = zone_at(db, p["lat"], p["lng"], p["state"], p["district"], p["pin"]); return {**p, "zone": k, "zoneName": (R.zones(db).get(k) or {}).get("name") if k else None, "services": check(db, p)}


# ---------------------------------------------------------------- who is in a zone; two zones side by side
def members(db: Session, zs: dict, w: SA.Where) -> tuple[dict[str, list], dict[str, list]]:
    """zone -> its open stores, zone -> its delivery people (by their own work place, never where they are). A row counts for its zone and for all it is part of."""
    st: dict = {}; dr: dict = {}; memo: dict = {}
    def put(d: dict, x, *q) -> None:
        if q not in memo: memo[q] = [k for k, _ in chain(zs, zone_at(db, *q, zs=zs))]
        for k in memo[q]: d.setdefault(k, []).append(x)
    f = w.sql(S.ShopStore.state_code, S.ShopStore.district)
    for x in db.scalars(select(S.ShopStore).where(S.ShopStore.state == "open", *([] if f is None else [f])).order_by(S.ShopStore.name).limit(20_000)): put(st, x, x.lat, x.lng, x.state_code or "", x.district or "", x.pin or "")
    f = w.sql(ShopDriver.state_code, ShopDriver.state_code)
    for x in db.scalars(select(ShopDriver).where(ShopDriver.state == "open", *([] if f is None else [f])).order_by(ShopDriver.user_id).limit(20_000)): put(dr, x, x.lat, x.lng, x.state_code or "", "", x.pin or "")
    return st, dr
def numbers(db: Session, zs: dict, w: SA.Where, days: int = 30) -> dict[str, dict]:
    """What is counted for each zone: stores, drivers, orders and rides of these days. Money isn't in it."""
    since = M.now_ms() - days * DAY; st, dr = members(db, zs, w); out = {k: {"stores": len(st.get(k, [])), "drivers": len(dr.get(k, [])), "duty": sum(1 for x in dr.get(k, []) if x.on_since), "orders": 0, "rides": 0, "done": 0, "nobody": 0} for k in zs}; memo: dict = {}
    for z, n in db.execute(select(S.ShopOrder.zone_id, func.count()).where(S.ShopOrder.at >= since, S.ShopOrder.zone_id.isnot(None)).group_by(S.ShopOrder.zone_id)):
        for k, _ in chain(zs, z): out[k]["orders"] += n
    O = L.LiftOrder
    for lat, lng, sc, di, state, n in db.execute(select(O.from_lat, O.from_lng, O.state_code, O.district, O.state, func.count()).where(O.at >= since).group_by(O.from_lat, O.from_lng, O.state_code, O.district, O.state).limit(50_000)):
        if (q := (lat, lng, sc or "", di or "")) not in memo: memo[q] = [k for k, _ in chain(zs, zone_at(db, *q, zs=zs))]
        for k in memo[q]: out[k]["rides"] += n; out[k]["done"] += n if state == "done" else 0; out[k]["nobody"] += n if state == "ended" else 0
    return out
def said(z: dict, zs: dict, k: str) -> tuple[str, str, str, str]:
    ch = chain(zs, k); s, v, h = own(ch, "services"), own(ch, "vehicles"), own(ch, "hours")
    return ("Off" if any(x.get("on") is False for _, x in ch) else "On"), "All" if s is None else ", ".join(SERVICES[x] for x in SERVICES if x in s) or "None", "All" if v is None else ", ".join(VEHICLES[x] for x in VEHICLES if x in v) or "None", f"{h[0]} to {h[1]}" if h else "All day"
@router.get("/admin/zones/compare")
def compare(a_: str, b_: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Two zones: the same questions, the same days."""
    need(db, "zoneRules"); zs = R.zones(db); w = SA.where_of(db, a)
    if not w.all: raise HTTPException(403, "Zones are compared by staff for all of India")
    if a_ not in zs or b_ not in zs or a_ == b_: raise HTTPException(404, "Choose two zones of the list")
    n = numbers(db, zs, w); return {"days": 30, "zones": [{"zone": k, "name": zs[k].get("name") or k, **dict(zip(("on", "services", "vehicles", "hours"), said(zs[k], zs, k))), **n[k]} for k in (a_, b_)]}

COLS = [("stores", "Stores"), ("drivers", "Drivers"), ("duty", "On duty now"), ("orders", "Shop orders, 30 days"), ("rides", "Rides asked, 30 days"), ("done", "Rides finished"), ("nobody", "Nobody took it")]
@SA.desk("zones", "Zones: services and hours", area="config", group="Places", by_place=False, busy=busy("zoneRules"), part="zoneRules", quiet=True)
def zones_desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    zs = R.zones(db); ws = [w.strip().lower() for w in q.q.split(",") if w.strip()]; ks = [k for k in zs if not ws or any(w in k.lower() or w in (zs[k].get("name") or "").lower() for w in ws)]; tabs = [["", "Settings"], ["side", "Side by side"]]
    if q.tab == "side":
        n = numbers(db, zs, q.where); return {"tabs": tabs, "head": ["Zone", *[x for _, x in COLS]], "rows": [{"id": k, "cells": [zs[k].get("name") or k, *[n[k][c] for c, _ in COLS]]} for k in ks], "next": None, "note": "Search with a comma, like “salem, erode”, to put two zones beside each other. A small zone counts in the bigger one it is part of. Orders count from the day this switch went on."}
    return {"tabs": tabs, "head": ["Zone", "Is", "Services", "Vehicles", "Hours"], "rows": [{"id": k, "cells": [zs[k].get("name") or k, *said(zs[k], zs, k)]} for k in ks], "next": None, "note": "The areas themselves are drawn on the page “Zones”. What a zone doesn't say comes from the zone it is part of."}
@SA.one("zones")
def zone_one(db: Session, a: M.User, rid: str) -> dict | None:
    zs = R.zones(db); z = zs.get(rid)
    if z is None: return None
    st, dr = members(db, zs, SA.Where()); people = SA._may(db, a, "shop_drivers"); shops = SA._may(db, a, "shop_stores"); us = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_([d.user_id for d in dr.get(rid, [])[:100]])))} if people else {}; h = z.get("hours") or ["", ""]; sv, ve = z.get("services"), z.get("vehicles")
    rows = [*(["Store", x.name, x.town or x.pin or ""] for x in (st.get(rid, [])[:100] if shops else [])), *(["Driver", SA.person(us.get(x.user_id)), x.town or x.pin or ""] for x in (dr.get(rid, [])[:100] if people else []))]
    return {"title": z.get("name") or rid, "tags": [said(z, zs, rid)[0]], "place": {}, "facts": [["Stores", "" if shops else "Names need the right “Stores”", len(st.get(rid, []))], ["Drivers", "By their own work place, never where they are now" if people else "Names need the right “Delivery people”", len(dr.get(rid, []))], ["Part of", "What isn't set here comes from there", zs.get(z.get("parent"), {}).get("name") or "Nothing"]],
            **({"table": {"head": ["What", "Name", "Place"], "rows": rows}} if rows else {}),
            "actions": [{"key": "set", "name": "Change", "fields": [field("on", "This zone is on", "switch", value=z.get("on") is not False, note="Off: nothing new can be asked for here. What runs is finished"), field("own", "This zone has its own services", "switch", value=sv is not None, note="Off: the services come from the zone it is part of"), *[field(f"s_{s}", n, "switch", value=sv is None or s in sv) for s, n in SERVICES.items()],
                          field("ownv", "This zone has its own kinds of vehicle", "switch", value=ve is not None), *[field(f"v_{v}", n, "switch", value=ve is None or v in ve) for v, n in VEHICLES.items()], field("from", "Open from", "time", note="Empty: all day, or as the zone it is part of", value=h[0]), field("to", "Open until", "time", value=h[1])]}]}
@SA.act("zones")
def zone_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    from .routes_config import keep_zones
    kv_lock(db, "appcfg", "zones", {}); zs = {k: dict(z) for k, z in R.zones(db).items()}
    if rid not in zs: raise HTTPException(404, "Not found")
    z = zs[rid]; yes = lambda k: v.get(k) is True      # noqa: E731
    new = {"on": None if yes("on") else False, "services": [s for s in SERVICES if yes(f"s_{s}")] if yes("own") else None, "vehicles": [x for x in VEHICLES if yes(f"v_{x}")] if yes("ownv") else None, "hours": hours(v.get("from"), v.get("to"))}
    for k, x in new.items(): z.pop(k, None) if x is None else z.__setitem__(k, x)
    check_zone(rid, z); now = R.zones(db)
    if not (new["on"] is False and {**now[rid], "on": False} == z):      # switching a zone off is never held up
        from . import config_approval as CA
        if CA.gate(db, a, CA.ZONES, CA.zones_of(now), CA.zones_of(zs), reason): return {"said": "Sent to a second person. Nothing has changed yet"}
    keep_zones(db, a, zs); return {"said": "Saved. The zones before this are kept under “Earlier versions”"}

@SA.desk("place-check", "Check one place", area="shop_help", group="Places", busy=lambda db: on(db, "zoneRules") or on(db, "zoneClosed"), part="zoneRules", quiet=True)
def check_desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    out = {"head": ["Service", "Here", "Why"], "next": None, "rows": [], "note": "Search a PIN code, an address with its PIN code, or a point like 11.66, 78.14. Nothing is sent to a map service."}
    if not q.q: return out
    p = place_of(db, q.q)
    if not p: return {**out, "note": "We don't know this place. Give a PIN code of India or a point like 11.66, 78.14."}
    if not q.where.covers(p["state"], p["district"]): raise HTTPException(403, "Your access doesn't cover this place")
    k = zone_at(db, p["lat"], p["lng"], p["state"], p["district"], p["pin"]); return {**out, "note": f"{p['how']}. Zone: {(R.zones(db).get(k) or {}).get('name') or k if k else 'none'}.", "rows": [{"id": x["service"], "cells": [x["name"], "Yes" if x["ok"] else "No", x["why"]]} for x in check(db, p)]}


# ---------------------------------------------------------------- "not here", with dates
def _all(db: Session) -> list[dict]: return [x for x in G.every(db) if x.get("kind") == "closed"]
def _state(x: dict) -> str: n = M.now_ms(); return "Off" if not x.get("on", True) else "Over" if x.get("until") and x["until"] <= n else "Planned" if x.get("from") and x["from"] > n else "Closed now"
@SA.desk("closures", "Not here, and closed days", area="config", group="Places", by_place=False, busy=busy("zoneClosed"), part="zoneClosed", quiet=True)
def closures(db: Session, a: M.User, q: SA.Ask) -> dict:
    zs = R.zones(db)
    return {"head": ["Name", "Where", "Services", "From", "Until", "Is"], "next": None, "note": "Here nothing new can be asked for. A ride or an order that runs is finished. A flood, a festival, a blocked road: give the dates and it opens by itself.",
            "rows": [{"id": "new", "cells": ["Add one", "", "", "", "", ""]}] * (not q.q) + [{"id": x["id"], "cells": [x["name"], (zs.get(x["zone"]) or {}).get("name") or x["zone"] if x.get("zone") else f"{x['km']} km around {x['lat']:.3f}, {x['lng']:.3f}", ", ".join(SERVICES[s] for s in x["services"]) if x.get("services") else "All", {"at": x["from"]} if x.get("from") else "Now", {"at": x["until"]} if x.get("until") else "Until you end it", _state(x)]} for x in _all(db) if q.q.lower() in x["name"].lower()]}
def _form(db: Session, x: dict) -> list[dict]:
    d = lambda ms: (f"{ist(ms):%Y-%m-%d}", f"{ist(ms):%H:%M}") if ms else ("", ""); (f1, f2), (u1, u2) = d(x.get("from")), d(x.get("until")); sv = x.get("services") or []      # noqa: E731
    return [field("name", "Name", must=True, value=x.get("name"), note="For staff"), field("note", "Words for people", value=x.get("note"), note="For example: the road is under water"), field("zone", "A whole zone", "choice", value=x.get("zone"), choices=[[k, z.get("name") or k] for k, z in R.zones(db).items()], note="Or a circle below"),
            field("point", "Middle of a circle", value=f"{x['lat']}, {x['lng']}" if x.get("lat") is not None else None, note="A PIN code or a point like 11.66, 78.14"), field("km", "Kilometres around it", value=str(x["km"]) if x.get("km") else None), field("what", "For", "choice", value=x.get("what", "both"), choices=[[k, n] for k, n in ENDS.items()]),
            field("d1", "From day", "date", value=f1), field("t1", "From time", "time", value=f2), field("d2", "Until day", "date", value=u1, note="Empty: until you end it"), field("t2", "Until time", "time", value=u2), *[field(f"s_{s}", n, "switch", value=s in sv, note="None chosen: all services" if i == 0 else "") for i, (s, n) in enumerate(SERVICES.items())]]
@SA.one("closures")
def closure(db: Session, a: M.User, rid: str) -> dict | None:
    if rid == "new": return {"title": "A new “not here”", "place": {}, "actions": [{"key": "add", "name": "Add it", "fields": _form(db, {})}]}
    x = next((x for x in _all(db) if x["id"] == rid), None)
    return x and {"title": x["name"], "tags": [_state(x)], "place": {}, "facts": [["Words for people", "", x.get("note") or "None"], ["Added by", "", x.get("by") or ""]], "actions": [{"key": "change", "name": "Change", "fields": _form(db, x)}, {"key": "end", "name": "End it now"} if x.get("on", True) and _state(x) != "Over" else {"key": "gone", "name": "Take it off the list", "danger": True}]}
@SA.act("closures")
def closure_do(db: Session, a: M.User, rid: str, action: str, reason: str, v: dict) -> dict:
    r = kv_lock(db, G.NS, G.KEY, {}); val = dict(r.value or {}); xs = [dict(x) for x in val.get("areas") or []]; x = next((x for x in xs if x.get("kind") == "closed" and x.get("id") == rid), None)
    if rid != "new" and x is None: raise HTTPException(404, "Not found")
    if action == "end": x["on"] = False
    elif action == "gone": xs.remove(x)
    else:
        name = str(v.get("name") or "").strip()[:80]; zone = str(v.get("zone") or ""); a1, a2 = at_of(v.get("d1"), v.get("t1")), at_of(v.get("d2"), v.get("t2"), end=True)
        if len(name) < 2: raise HTTPException(422, "Give it a name")
        if a2 and a2 <= (a1 or M.now_ms()): raise HTTPException(422, "The end must be after the start and after now")
        new = {"kind": "closed", "id": rid if x else M.nid("nh"), "name": name, "note": str(v.get("note") or "").strip()[:160], "on": True, "from": a1, "until": a2, "what": v.get("what") if v.get("what") in ENDS else "both", "services": [s for s in SERVICES if v.get(f"s_{s}") is True], "by": a.handle, "at": M.now_ms()}
        if zone:
            if zone not in R.zones(db): raise HTTPException(422, "Choose a zone of the list")
            new["zone"] = zone
        else:
            p = place_of(db, str(v.get("point") or ""))
            try: km = float(str(v.get("km") or "").replace(",", "."))
            except ValueError: km = 0
            if not p or p["lat"] is None or not 0 < km <= 500: raise HTTPException(422, "Choose a zone, or give a PIN code or a point and the kilometres around it (up to 500)")
            new |= {"lat": p["lat"], "lng": p["lng"], "km": km}
        if x: xs[xs.index(x)] = new
        else: xs.append(new)
    if len(xs) > 200: raise HTTPException(409, "The list is full. Take old ones off first")
    r.value = {**val, "areas": xs}; audit(db, a.handle, "map_guard.closed", f"{rid}: {action}"); db.flush(); return {"said": {"end": "It is open again", "gone": "Taken off"}.get(action, "Saved")}
