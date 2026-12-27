"""Zones: parent and child, and moving places with a look first (owner 27 Dec, admin list G6). Both switches OFF. It extends the one Zones page and its one list (routes_config: GET/PUT /admin/zones, history).

  zoneParents   the settings of the zones above a zone count in it too, the nearest zone last, so its own setting always wins (config_resolver.with_parents).
                Before this a parent was only written down. Prices with a zone rule keep to the exact zone (price_book).
  zoneMoves     POST /admin/zones/try {zones}   what the list on the page would change, before it is saved. Nothing is written.
Saving stays PUT /admin/zones, and the way back is its history (the last 10 lists). Accounts are only counted, and fewer than LEAST is said as "few"."""
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import config_resolver as R, map_shapes as MS, models as M
from .db import get_db
from .geo_india import GeoDistrict, GeoPin, GeoState, ensure_seed
from .perms import perm

R.BASE["features"].setdefault("zoneMoves", False)
from .feature_registry import META  # noqa: E402
META.setdefault("zoneMoves", ("core", "vibeloop13", "normal", [])); META.setdefault("zoneParents", ("core", "vibeloop13", "normal", []))
router = APIRouter(tags=["zones"]); STAFF = perm("config"); LEAST, MOST, PAIRS = 5, 500, 40

def moves_on(db: Session) -> bool: return R.resolve(db, None, narrow=False)["features"].get("zoneMoves") is True
def _places(zs: dict) -> set[tuple[str, str]]: return {(kind, str(x)) for z in zs.values() for kind in ("states", "districts", "pins") for x in z.get(kind) or []}
def _named(zones, k: str) -> list: return [x.get("name") or x.get("key") or x.get("id") or x.get("feature") for x in zones or [] if isinstance(x, dict) and k in (x.get("zones") or [])]

@router.post("/admin/zones/try")
def look(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not moves_on(db): raise HTTPException(404, "Not found")
    from .routes_config import check_zones
    new = b.get("zones")
    if not isinstance(new, dict) or not new or set(b) != {"zones"}: raise HTTPException(400, "Send the list of zones")
    check_zones(new); old, ls = R.zones(db), R.layers(db); ensure_seed(db); drawn = MS.is_on(ls)

    # places named in one of the two lists: where each belongs now and where it would belong
    named = _places(old) | _places(new); pins = {x for kind, x in named if kind == "pins"}; row = {p.pin: p for p in db.scalars(select(GeoPin).where(GeoPin.pin.in_(pins)))} if pins else {}
    states = {s.code for s in db.scalars(select(GeoState))}; dist = {d.id.lower(): d for d in db.scalars(select(GeoDistrict))}; tails = {k.split(":", 1)[-1] for k in dist} | {d.name.lower() for d in dist.values()}
    moved, unknown = [], []
    from .india_states import codes
    for kind, x in sorted(named):
        if kind == "pins": p = row.get(x); at = ((p.state_code, p.district_id, x) if p else ("", "", x)); known = bool(p)
        elif kind == "districts": at = (x.split(":", 1)[0].upper() if ":" in x else "", x, ""); known = x.lower() in dist or (":" not in x and x.lower() in tails)
        else: at = (x.upper(), "", ""); known = bool(states & {c.upper() for c in codes(x)})
        if not known and (kind, x) in _places(new): unknown.append({"kind": kind, "place": x})
        f, t = R.zone_for("IN", old, *at), R.zone_for("IN", new, *at)
        if f != t: moved.append({"kind": kind, "place": x, "from": f, "to": t})

    # accounts: counted by the place on their profile, the same way the settings find a person's zone
    U = M.User; prof = lambda k: func.coalesce(U.profile[k].as_string(), "").label(f"at_{k}")  # noqa: E731
    groups = db.execute(select(func.coalesce(U.state, "").label("at_state"), prof("district"), prof("pin"), func.count()).where(U.suspended.is_(False)).group_by("at_state", "at_district", "at_pin")).all()
    points = {p.pin: (p.lat, p.lng) for p in db.scalars(select(GeoPin).where(GeoPin.pin.in_({g[2] for g in groups if g[2]}), GeoPin.lat.isnot(None)))} if drawn and (MS.any_shapes(old) or MS.any_shapes(new)) else {}
    pairs: dict[tuple[str, str], int] = {}
    for st, d, pin, n in groups:
        f, t = (R.zone_for("IN", zs, st, d, pin, points.get(pin) if MS.any_shapes(zs) else None) for zs in (old, new))
        if f != t: pairs[f, t] = pairs.get((f, t), 0) + n
    for m in moved: pairs.setdefault((m["from"], m["to"]), 0)
    # a zone that keeps its places but gets another parent: its settings may change too
    deep = R.parents_on(ls)
    up = lambda zs, k: R.parents(zs, k)  # noqa: E731
    again = [k for k in new if deep and k in old and up(old, k) != up(new, k) and (k, k) not in pairs]
    for k in again: pairs[k, k] = sum(n for st, d, pin, n in groups if R.zone_for("IN", new, st, d, pin, points.get(pin) if MS.any_shapes(new) else None) == k)
    layer = lambda zs, k: R.with_parents(ls, zs, k).get(f"zone:{k}") or {}  # noqa: E731
    out = [{"from": f, "to": t, "accounts": n if n >= LEAST or not n else None, "was": layer(old, f), "now": layer(new, t)} for (f, t), n in sorted(pairs.items(), key=lambda x: -x[1])]

    # a zone that goes away: what still names it
    meta = R._meta(db); gone = []
    for k in old:
        if k in new: continue
        gone.append({"zone": k, "settings": f"zone:{k}" in ls, "schedules": _named(meta.get("schedules"), k), "festivals": _named(meta.get("camps"), k),
                     "prices": sum(1 for r in db.scalars(select(M.KV).where(M.KV.ns == "priceRules")) for i in r.value or [] if k in (i.get("zones") or []))})
    return {"moved": moved[:MOST], "movedAll": len(moved), "pairs": out[:PAIRS], "pairsAll": len(out), "unknown": unknown[:MOST], "gone": gone, "parents": deep, "least": LEAST}
