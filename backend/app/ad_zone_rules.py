"""R170 (c): named advertising zones on the ONE engine (features.adZones, OFF). Design: .coord/R170_ENGINE_DESIGN_vibeloop3bg.md.

A zone is an admin-made place with its own rules, kept in KV ad_zone/<id> ("z_<slug>"; tab vibeloop4's products name them in product.zones):
  {name, on, area: {states, districts, pins, excludeStates, excludeDistricts, excludePins}  (the promotions Zone model: what ZoneLock already uses),
   from, to (ms, optional), advertisers [], products [], placements [] (empty = any), mode "free"|"paid", dailyImpressions (0 = no cap), note}
  GET/PUT/DELETE? no delete: a zone is switched off (on=false), never removed (nothing is lost; the owner's rule "no deletes").
  GET /admin/adzones · PUT /admin/adzones/{id} {…, reason}   config perm, audited. A new zone is saved OFF; staff switch it on with a reason.
Delivery (eligible → allowed(db, u, c, place, now)):
  - a campaign that names zones (targeting.zones: [ids]) is shown only to people inside one of them that is on and in its dates;
  - inside a zone that is on, the zone's own lists override the global ones: an advertiser, product or placement it doesn't list is not shown
    there (empty list = no limit); a zone's daily cap stops the campaigns that name it once reached;
  - where we don't know the place of a person, a campaign that names zones is not shown (fail closed, as ZoneLock).
The place is the account's state / district / PIN (self-declared, as ZoneLock says): never GPS here. Examples (Bengaluru, Coimbatore,
Dharmapuri, Chennai) are only ever drafts made by staff: nothing in code switches a zone on. Prices per zone: `mode` and the zone's own rates
are kept with the zone for RevenueControl (price_book stays the one place prices are charged from)."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["ad-zones"])
STAFF = perm("config")
NS, COUNT = "ad_zone", "ad_zone_day"
ID = re.compile(r"^z_[a-z0-9][a-z0-9_-]{1,40}$")


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "adZones") is True


def zones(db: Session) -> dict[str, dict]:
    """Every zone, read once per request."""
    if "adzones" not in db.info:
        db.info["adzones"] = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if isinstance(r.value, dict)}
    return db.info["adzones"]


def live(z: dict, now: int) -> bool:
    return bool(z.get("on")) and (not z.get("from") or z["from"] <= now) and (not z.get("to") or now < z["to"])


def inside(u: M.User, z: dict) -> bool:
    from .ad_zones import where
    from .promotions import _zone_ok, district_of
    country, state, pin = where(u); area = {**(z.get("area") or {}), "strict": True}
    if not (area.get("states") or area.get("districts") or area.get("pins")): return False      # a zone with no area holds nobody
    return _zone_ok(area, set(), country, state, pin, district_of(u))


def viewer_zones(db: Session, u: M.User, now: int) -> list[str]:
    k = ("adzones_of", u.id)
    if k not in db.info: db.info[k] = [i for i, z in zones(db).items() if live(z, now) and inside(u, z)]
    return db.info[k]


def _day(now: int) -> str:
    import datetime as dt
    return dt.datetime.fromtimestamp(now / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")


def shown_today(db: Session, zid: str, now: int) -> int:
    r = db.get(M.KV, (COUNT, f"{zid}:{_day(now)}")); return int((r.value or {}).get("n", 0)) if r and isinstance(r.value, dict) else 0


def count_impression(db: Session, c: A.Campaign, now: int) -> None:
    """One more impression for each zone the campaign names (atomic, in the event's transaction)."""
    for zid in (c.targeting or {}).get("zones") or []:
        db.execute(text("""INSERT INTO kv (ns, key, value) VALUES (:ns, :k, CAST('{"n": 1}' AS JSON))
            ON CONFLICT (ns, key) DO UPDATE SET value = CAST(jsonb_build_object('n', COALESCE((kv.value->>'n')::bigint, 0) + 1) AS JSON)"""),
                   {"ns": COUNT, "k": f"{zid}:{_day(now)}"})


def allowed(db: Session, u: M.User, c: A.Campaign, place: str, now: int) -> bool:
    if not on(db): return True
    zs = zones(db); mine = viewer_zones(db, u, now); named = (c.targeting or {}).get("zones") or []
    if named:
        ok = [z for z in named if z in mine]
        if not ok: return False      # named zones, and the person isn't in one of them that is on now (or we don't know where they are)
        if all(zs[z].get("dailyImpressions") and shown_today(db, z, now) >= int(zs[z]["dailyImpressions"]) for z in ok): return False
    from .ad_pools import product_of
    pid = product_of(db, c.id)
    for zid in mine:      # inside a zone, its own lists win over the global ones
        z = zs[zid]
        if z.get("advertisers") and c.advertiser_id not in z["advertisers"]: return False
        if z.get("placements") and place not in z["placements"]: return False
        if z.get("products") and pid not in z["products"]: return False
    return True


def clean_targeting(db: Session, t: dict) -> dict:
    """targeting.zones: known zone ids only (they may be off: staff switch them on), at most 20."""
    z = t.get("zones")
    if z is None: return t
    if not isinstance(z, list) or len(z) > 20 or any(not isinstance(x, str) or not ID.match(x) for x in z): raise HTTPException(400, "zones: a list of zone ids")
    if not on(db): raise HTTPException(400, "Zones aren't available yet")
    unknown = [x for x in z if x not in zones(db)]
    if unknown: raise HTTPException(400, f"Unknown zone: {unknown[0]}")
    return {**t, "zones": sorted(set(z))}


class ZoneIn(BaseModel):
    name: str = Field(min_length=2, max_length=80); on: bool = False; area: dict = Field(default_factory=dict)
    start: int | None = Field(default=None, alias="from"); end: int | None = Field(default=None, alias="to")
    advertisers: list[str] = Field(default_factory=list, max_length=500); products: list[str] = Field(default_factory=list, max_length=100)
    placements: list[str] = Field(default_factory=list, max_length=10); mode: str = Field(default="paid", pattern="^(free|paid)$")
    dailyImpressions: int = Field(default=0, ge=0, le=10**9); note: str = Field(default="", max_length=300); reason: str = Field(min_length=10, max_length=300)
    model_config = {"populate_by_name": True}


@router.get("/admin/adzones")
def list_zones(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    import time
    now = int(time.time() * 1000)
    return {"on": on(db), "zones": [{"id": i, **z, "shownToday": shown_today(db, i, now)} for i, z in sorted(zones(db).items())]}


@router.put("/admin/adzones/{zid}")
def put_zone(zid: str, b: ZoneIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    if not ID.match(zid): raise HTTPException(400, "A zone id is z_ and lower-case letters, digits, - or _")
    from .promotions import Zone
    from .ads_auction import PLACEMENTS
    try: area = Zone(**{**b.area, "strict": True}).model_dump()
    except ValidationError as e: raise HTTPException(400, f"area: {e.errors()[0]['msg']}")
    if not (area["states"] or area["districts"] or area["pins"]): raise HTTPException(400, "A zone needs states, districts or PINs")
    if any(p not in PLACEMENTS or p.startswith("hush_") for p in b.placements): raise HTTPException(400, "Zones hold public Glow placements only")
    if b.start and b.end and b.end <= b.start: raise HTTPException(400, "to must be after from")
    was = db.get(M.KV, (NS, zid))
    v = {"name": b.name.strip(), "on": b.on, "area": area, "from": b.start, "to": b.end, "advertisers": sorted(set(b.advertisers)), "products": sorted(set(b.products)),
         "placements": sorted(set(b.placements)), "mode": b.mode, "dailyImpressions": b.dailyImpressions, "note": b.note.strip(), "by": a.handle, "at": __import__("time").time_ns() // 1_000_000}
    db.merge(M.KV(ns=NS, key=zid, value=v)); db.info.pop("adzones", None)
    audit(db, a.handle, "adzones.put", f"{zid} {'new' if not was else 'changed'} on={b.on}: {b.reason}"[:500]); db.commit()
    return {"id": zid, **v}
