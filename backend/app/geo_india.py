"""ADMIN-2 India location DB: states/UTs, districts, PIN codes.
States/UTs (36, with GST state codes) are fixed facts and are seeded on first use. Districts and PIN codes start with a
few demo rows (demo=true) and are filled by CSV import from the admin; real data replaces the demo rows later.
  GET  /geo/states                       public: [{code, name, kind, gstCode}]
  GET  /geo/states/{code}/districts      public
  GET  /geo/pin/{pin}                    public: {pin, state, district, office}
  GET  /admin/geo/summary                counts per state (config perm)
  POST /admin/geo/import                 {kind: districts|pincodes, csv}  upsert (config perm, audited)
  POST /admin/geo/demo/clear             remove demo districts/PINs (config perm, audited)
CSV columns: districts = state_code,name ; pincodes = pin,state_code,district,office[,latitude,longitude] (office and the point optional;
India Post's All-India Pincode Directory on data.gov.in has them; the point only names a place in /places/reverse, never shown as numbers)."""
import csv, io, re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Boolean, BigInteger, Float, Index, or_, select, func, delete, text
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit
from .perms import perm

from .ratelimit import ip_limit as _ip_limit   # security O3
router = APIRouter()
CFG = perm("config")
PIN = re.compile(r"^[1-9][0-9]{5}$")
MAX_ROWS = 50_000

# (code, name, kind, GST state code)
STATES = [("JK", "Jammu and Kashmir", "ut", "01"), ("HP", "Himachal Pradesh", "state", "02"), ("PB", "Punjab", "state", "03"),
          ("CH", "Chandigarh", "ut", "04"), ("UK", "Uttarakhand", "state", "05"), ("HR", "Haryana", "state", "06"), ("DL", "Delhi", "ut", "07"),
          ("RJ", "Rajasthan", "state", "08"), ("UP", "Uttar Pradesh", "state", "09"), ("BR", "Bihar", "state", "10"), ("SK", "Sikkim", "state", "11"),
          ("AR", "Arunachal Pradesh", "state", "12"), ("NL", "Nagaland", "state", "13"), ("MN", "Manipur", "state", "14"), ("MZ", "Mizoram", "state", "15"),
          ("TR", "Tripura", "state", "16"), ("ML", "Meghalaya", "state", "17"), ("AS", "Assam", "state", "18"), ("WB", "West Bengal", "state", "19"),
          ("JH", "Jharkhand", "state", "20"), ("OD", "Odisha", "state", "21"), ("CG", "Chhattisgarh", "state", "22"), ("MP", "Madhya Pradesh", "state", "23"),
          ("GJ", "Gujarat", "state", "24"), ("DH", "Dadra and Nagar Haveli and Daman and Diu", "ut", "26"), ("MH", "Maharashtra", "state", "27"),
          ("KA", "Karnataka", "state", "29"), ("GA", "Goa", "state", "30"), ("LD", "Lakshadweep", "ut", "31"), ("KL", "Kerala", "state", "32"),
          ("TN", "Tamil Nadu", "state", "33"), ("PY", "Puducherry", "ut", "34"), ("AN", "Andaman and Nicobar Islands", "ut", "35"),
          ("TG", "Telangana", "state", "36"), ("AP", "Andhra Pradesh", "state", "37"), ("LA", "Ladakh", "ut", "38")]
DEMO_PINS = [("636701", "TN", "Dharmapuri", "Dharmapuri H.O"), ("600001", "TN", "Chennai", "Chennai G.P.O"), ("560001", "KA", "Bengaluru Urban", "Bangalore G.P.O"),
             ("400001", "MH", "Mumbai", "Mumbai G.P.O"), ("110001", "DL", "New Delhi", "New Delhi G.P.O"), ("500001", "TG", "Hyderabad", "Hyderabad G.P.O")]


class GeoState(Base):
    __tablename__ = "geo_states"
    code: Mapped[str] = mapped_column(String(4), primary_key=True); name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(6)); gst_code: Mapped[str] = mapped_column(String(2))

class GeoDistrict(Base):
    __tablename__ = "geo_districts"
    id: Mapped[str] = mapped_column(String(90), primary_key=True)  # STATE:slug
    state_code: Mapped[str] = mapped_column(String(4), index=True); name: Mapped[str] = mapped_column(String(80))
    demo: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class GeoPin(Base):
    __tablename__ = "geo_pincodes"
    __table_args__ = (Index("ix_geo_pincodes_lat_lng", "lat", "lng", postgresql_where=text("lat IS NOT NULL")),)   # migration b9d1f3a5c7e0
    pin: Mapped[str] = mapped_column(String(6), primary_key=True)
    state_code: Mapped[str] = mapped_column(String(4), index=True); district_id: Mapped[str] = mapped_column(String(90), index=True)
    office: Mapped[str] = mapped_column(String(120), default=""); demo: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    # Post-office location from India Post's open directory (optional, admin CSV): names a place without a paid maps key (L665). Never shown as numbers.
    lat: Mapped[float | None] = mapped_column(Float, nullable=True); lng: Mapped[float | None] = mapped_column(Float, nullable=True)


def slug(s: str) -> str: return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:80]

def ensure_seed(db: Session):
    if db.scalar(select(func.count()).select_from(GeoState)): return
    # written only where there is nothing: two people opening an address form first at the same moment, or a PIN code that came before the states, was an error
    from sqlalchemy.dialects.postgresql import insert
    put = lambda t, rows: db.execute(insert(t).values(rows).on_conflict_do_nothing())  # noqa: E731
    put(GeoState, [{"code": c, "name": n, "kind": k, "gst_code": g} for c, n, k, g in STATES])
    put(GeoDistrict, [{"id": f"{st}:{slug(dist)}", "state_code": st, "name": dist, "demo": True} for _, st, dist, _ in DEMO_PINS])
    put(GeoPin, [{"pin": pin, "state_code": st, "district_id": f"{st}:{slug(dist)}", "office": office, "demo": True} for pin, st, dist, office in DEMO_PINS])
    db.commit()

def sj(s: GeoState) -> dict: return {"code": s.code, "name": s.name, "kind": s.kind, "gstCode": s.gst_code}

@router.get("/geo/states")
def states(db: Session = Depends(get_db)):
    ensure_seed(db); return [sj(s) for s in db.scalars(select(GeoState).order_by(GeoState.name))]

def _like(q: str) -> str:   # the person's text matched literally: % and _ are not wildcards
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@router.get("/geo/states/{code}/districts")
def districts(code: str, q: str = Query("", max_length=60), db: Session = Depends(get_db)):
    """A state's districts, sorted by name; q narrows them by name (case ignored)."""
    ensure_seed(db)
    if not db.get(GeoState, code.upper()): raise HTTPException(404, "Unknown state")
    w = [GeoDistrict.state_code == code.upper()]
    if q.strip(): w.append(GeoDistrict.name.ilike(_like(q.strip()), escape="\\"))
    return [{"id": d.id, "name": d.name, "demo": d.demo} for d in db.scalars(select(GeoDistrict).where(*w).order_by(GeoDistrict.name))]


@router.get("/geo/districts/{did}/pins", dependencies=[Depends(_ip_limit("geo"))])
def district_pins(did: str, q: str = Query("", max_length=60), after: str = Query("", max_length=6), limit: int = Query(50, ge=1, le=100),
                  db: Session = Depends(get_db)):
    """One district's PIN codes, a page at a time (sorted by PIN; pass the last PIN as after). q: digits match the start of the PIN,
    anything else the post office name. next is the PIN to pass as after, or null at the end."""
    ensure_seed(db)
    if not db.get(GeoDistrict, did): raise HTTPException(404, "Unknown district")
    w = [GeoPin.district_id == did]
    t = q.strip()
    if t.isdigit(): w.append(GeoPin.pin.like(t[:6] + "%"))
    elif t: w.append(GeoPin.office.ilike(_like(t), escape="\\"))
    if after:
        if not after.isdigit(): raise HTTPException(400, "after is a PIN code")
        w.append(GeoPin.pin > after)
    rows = list(db.scalars(select(GeoPin).where(*w).order_by(GeoPin.pin).limit(limit + 1)))
    more = len(rows) > limit; rows = rows[:limit]
    return {"pins": [{"pin": r.pin, "office": r.office, "demo": r.demo} for r in rows], "next": rows[-1].pin if more else None}

@router.get("/geo/pin/{pin}", dependencies=[Depends(_ip_limit("geo"))])
def pin_lookup(pin: str, db: Session = Depends(get_db)):
    if not PIN.match(pin): raise HTTPException(400, "A PIN code is 6 digits and doesn't start with 0")
    ensure_seed(db); p = db.get(GeoPin, pin)
    if not p: raise HTTPException(404, "PIN code not found")
    d = db.get(GeoDistrict, p.district_id); s = db.get(GeoState, p.state_code)
    return {"pin": p.pin, "state": sj(s) if s else None, "district": d.name if d else None, "office": p.office, "demo": p.demo}

@router.get("/admin/geo/summary")
def summary(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    ensure_seed(db)
    dc = dict(db.execute(select(GeoDistrict.state_code, func.count()).group_by(GeoDistrict.state_code)).all())
    pc = dict(db.execute(select(GeoPin.state_code, func.count()).group_by(GeoPin.state_code)).all())
    demo = (db.scalar(select(func.count()).select_from(GeoDistrict).where(GeoDistrict.demo == True)) or 0) + (db.scalar(select(func.count()).select_from(GeoPin).where(GeoPin.demo == True)) or 0)  # noqa: E712
    return {"states": [{**sj(s), "districts": dc.get(s.code, 0), "pincodes": pc.get(s.code, 0)} for s in db.scalars(select(GeoState).order_by(GeoState.name))],
            "totals": {"districts": sum(dc.values()), "pincodes": sum(pc.values()), "demoRows": demo,
                       "pincodesWithLocation": db.scalar(select(func.count()).select_from(GeoPin).where(GeoPin.lat.isnot(None))) or 0}}

def nearest_offices(db: Session, points: list[tuple[float, float]], max_km: float = 15.0) -> dict[tuple[float, float], str]:
    """For each point the nearest imported post office within max_km, as "Office, District" (a NAME, never numbers), in one question. Bounding-box prefilter on
    the lat/lng index, then the great-circle distance; a point is missing when nothing was imported near it."""
    import math
    points = list(dict.fromkeys(points)); out = {}; dlat = max_km / 111.0; wide = lambda lat: max_km / (111.0 * max(0.2, math.cos(math.radians(lat))))  # noqa: E731
    if not points: return out
    rows = db.execute(select(GeoPin.lat, GeoPin.lng, GeoPin.office, GeoDistrict.name).join(GeoDistrict, GeoDistrict.id == GeoPin.district_id, isouter=True)
                      .where(GeoPin.lat.isnot(None), or_(*(GeoPin.lat.between(a - dlat, a + dlat) & GeoPin.lng.between(b - wide(a), b + wide(a)) for a, b in points))).limit(400 * len(points))).all()
    for lat, lng in points:
        best = None
        for la, ln, office, dname in rows:
            if abs(la - lat) > dlat: continue
            a = math.radians(la - lat); b = math.radians(ln - lng)
            h = math.sin(a / 2) ** 2 + math.cos(math.radians(lat)) * math.cos(math.radians(la)) * math.sin(b / 2) ** 2
            km = 2 * 6371 * math.asin(math.sqrt(min(1.0, h)))
            if km <= max_km and (best is None or km < best[0]): best = (km, office, dname)
        if not best: continue
        office = re.sub(r"\s+[BSH]\.?O\.?$", "", (best[1] or "").strip())      # "Jayanagar S.O" → "Jayanagar"
        if name := ", ".join(dict.fromkeys(x for x in (office, (best[2] or "").strip()) if x)): out[(lat, lng)] = name
    return out
def nearest_office(db: Session, lat: float, lng: float, max_km: float = 15.0) -> str | None:
    """L665: the same for one point."""
    return nearest_offices(db, [(lat, lng)], max_km).get((lat, lng))

class ImportIn(BaseModel):
    kind: str = Field(pattern="^(districts|pincodes)$"); csv: str = Field(min_length=3, max_length=3_000_000); check: bool = False      # check: only say what would happen, nothing is saved

@router.post("/admin/geo/import")
def import_csv(b: ImportIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    ensure_seed(db)
    codes = {s for s in db.scalars(select(GeoState.code))}
    rows = [r for r in csv.reader(io.StringIO(b.csv)) if r and any(x.strip() for x in r)]
    if rows and rows[0][0].strip().lower() in ("state_code", "pin"): rows = rows[1:]
    if len(rows) > MAX_ROWS: raise HTTPException(400, f"At most {MAX_ROWS} rows per import")
    added = updated = 0; errors = []
    def one(r: list[str]) -> str:      # what is wrong with this row, or "" when it is taken
        nonlocal added, updated
        if b.kind == "districts":
            if len(r) < 2: return "needs state_code,name"
            st, name = r[0].upper(), r[1]
            if st not in codes: return f"unknown state {st}"
            if not 2 <= len(name) <= 80: return "name is 2–80 characters"
            did = f"{st}:{slug(name)}"; d = db.get(GeoDistrict, did)
            if d: d.name, d.demo = name, False; updated += 1
            else: db.add(GeoDistrict(id=did, state_code=st, name=name)); added += 1
        else:
            if len(r) < 3: return "needs pin,state_code,district[,office]"
            pin, st, dist, office = r[0], r[1].upper(), r[2], (r[3] if len(r) > 3 else "")[:120]
            la = ln = None      # L665: optional latitude,longitude (India Post open directory); a point outside India is dropped, the PIN kept
            if len(r) > 5 and r[4].strip() and r[5].strip():
                try: la, ln = float(r[4]), float(r[5])
                except ValueError: return "latitude/longitude must be numbers"
                if not (6 <= la <= 38 and 68 <= ln <= 98): la = ln = None
            if not PIN.match(pin): return f"bad PIN {pin}"
            if st not in codes: return f"unknown state {st}"
            if not 2 <= len(dist) <= 80: return "district is 2–80 characters"
            did = f"{st}:{slug(dist)}"
            dd = db.get(GeoDistrict, did)
            if not dd: db.add(GeoDistrict(id=did, state_code=st, name=dist)); db.flush()
            elif dd.demo: dd.demo = False  # real data now backs it
            p = db.get(GeoPin, pin)
            if p:
                p.state_code, p.district_id, p.office, p.demo = st, did, office, False
                if la is not None: p.lat, p.lng = la, ln
                updated += 1
            else: db.add(GeoPin(pin=pin, state_code=st, district_id=did, office=office, lat=la, lng=ln)); added += 1
        return ""
    for i, r in enumerate(rows, 1):
        if wrong := one([x.strip() for x in r]):
            errors.append({"row": i, "error": wrong})
            if len(errors) >= 50: break
    if errors and b.check: db.rollback(); return {"kind": b.kind, "added": 0, "updated": 0, "check": True, "errors": errors}
    if errors: db.rollback(); raise HTTPException(400, {"message": "Nothing imported — fix these rows", "errors": errors})
    if b.check: db.rollback(); return {"kind": b.kind, "added": added, "updated": updated, "check": True, "errors": []}
    audit(db, a.handle, "geo.import", f"{b.kind} +{added} ~{updated}"); db.commit()
    return {"kind": b.kind, "added": added, "updated": updated}

@router.post("/admin/geo/demo/clear")
def clear_demo(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    p = db.execute(delete(GeoPin).where(GeoPin.demo == True)).rowcount  # noqa: E712
    used = select(GeoPin.district_id)
    d = db.execute(delete(GeoDistrict).where(GeoDistrict.demo == True, GeoDistrict.id.not_in(used))).rowcount  # noqa: E712
    audit(db, a.handle, "geo.demo.clear", f"pins {p} districts {d}"); db.commit(); return {"pincodes": p, "districts": d}


# ---------------- EM-11: my home region + where a place sits in the zone hierarchy ----------------
from .security import current_user  # noqa: E402

class RegionIn(BaseModel):
    state: str = Field(pattern=r"^[A-Za-z]{2,4}$"); district: str | None = Field(default=None, max_length=90)
    pin: str | None = Field(default=None, pattern=r"^[1-9][0-9]{5}$")

def chain(db: Session, country: str, state: str, district: str, pin: str) -> list[dict]:
    """The zone a place falls in and its parents (most specific first), as config would resolve it."""
    from . import config_resolver as R
    zs = R.zones(db); out, k, seen = [], R.zone_for(country, zs, state, district, pin), set()
    while k and k in zs and k not in seen:
        seen.add(k); z = zs[k]; out.append({"key": k, "name": z.get("name", k), "level": z.get("level", "region")}); k = z.get("parent")
    return out

def where_of(db: Session, u: M.User) -> dict:
    """R184: where a person is for a rollout: the profile state (else the PIN's state) and district. No GPS; what is unknown stays empty.
    lat/lng may only come from a PIN or district centroid, never the device; nothing writes them yet, so the radius rules match nobody."""
    p = u.profile or {}; st = (u.state or "").upper(); city = ""
    if hasattr(u, "_where_place"): return u._where_place
    pr = db.get(GeoPin, p["pin"]) if p.get("pin") else None
    if pr and not st: st = pr.state_code
    did = p.get("district") or (pr.district_id if pr else None)
    d = db.get(GeoDistrict, did) if did else None
    if d: city = d.id
    out = {"country": "IN", "state": st, "city": city, "pin": p.get("pin") or ""}
    if p.get("lat") is not None and p.get("lng") is not None: out["lat"], out["lng"] = float(p["lat"]), float(p["lng"])
    u._where_place = out
    return out

@router.get("/me/region")
def my_region(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = u.profile or {}
    return {"state": u.state or None, "district": p.get("district"), "pin": p.get("pin"), "manual": bool(p.get("regionManual")),
            "zones": chain(db, (p.get("country") or "IN").upper(), u.state or "", p.get("district") or "", p.get("pin") or "")}

@router.put("/me/region")
def set_region(b: RegionIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Manual home region (EM-11-020): no GPS — the person picks state, optional district and PIN. Validated against the
    location DB so a PIN can't contradict the state. Used for local content, support hours, config zones and ZoneLock."""
    ensure_seed(db); st = b.state.upper()
    from .private_account import fresh; fresh(db, u)   # after ensure_seed, which commits
    if not db.get(GeoState, st): raise HTTPException(400, "Unknown state")
    did = None
    if b.district:
        d = db.get(GeoDistrict, b.district) or db.get(GeoDistrict, f"{st}:{slug(b.district)}")
        if not d or d.state_code != st: raise HTTPException(400, "That district isn't in the chosen state")
        did = d.id
    if b.pin:
        pr = db.get(GeoPin, b.pin)
        if not pr or pr.state_code != st: raise HTTPException(400, "That PIN code isn't in the chosen state")
        if did and pr.district_id != did: raise HTTPException(400, "That PIN code isn't in the chosen district")
        did = did or pr.district_id
    u.state = st
    u.profile = {**(u.profile or {}), "district": did, "pin": b.pin, "regionManual": True}
    audit(db, u.handle, "me.region", f"{st} {did or '-'} {b.pin or '-'}"); db.commit()
    return my_region(u, db)

@router.get("/geo/zones-of", dependencies=[Depends(_ip_limit("geo"))])
def zones_of(state: str = "", district: str = "", pin: str = "", country: str = "IN", db: Session = Depends(get_db)):
    return chain(db, country.upper()[:2], state.upper()[:4], district[:90], pin[:6])
