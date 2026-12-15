"""Local guide (owner yes 14 Dec 2026, all of India), OFF: what staff wrote for a state or a district, with its source and the day they checked it: sights, food to try, tickets, timings,
gate hours, permits, safety and where to book. Nothing is made up: a line without a source can't be saved, a draft is shown to nobody, and an old price or timing is left out until staff
check it again. The place a person gives is used for this answer only. Places for every town come from the map (travel.py); this file holds only what a map can't know."""
import json, math, pathlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from . import travel as T
from .db import get_db
from .geo_india import GeoDistrict, GeoPin, GeoState
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["travel"]); KEY, NS, DAY = "travelLocal", "tripLocal", 86_400_000
READ = perm("config"); WRITE = perm("config")      # as travel.py; named here so the static guard check sees them
GROUPS = {"see": "See", "food": "Eat and buy", "ride": "Get around", "rule": "Rules and permits", "book": "Book", "safe": "Stay safe", "pack": "Wear and carry", "rail": "Railway retiring rooms"}
Group = Literal["see", "food", "ride", "rule", "book", "safe", "pack", "rail"]
RAIL, RAIL_NOTE = "travelRetiring", "Please confirm with the station before you go."      # its own switch: where the rooms are, never a price, a time or a free room
FRESH = 90            # days a price, a timing or a gate hour may be shown after staff checked it
MOST = 200            # lines in one area
STARTER = pathlib.Path(__file__).parent / "data" / "trip_local_starter.json"
TIME = r"^([01]\d|2[0-3]):[0-5]\d$"


class FactIn(BaseModel):
    group: Group; title: str = Field(min_length=2, max_length=80); text: str = Field("", max_length=400); town: str = Field("", max_length=60)
    low: int | None = Field(None, ge=0, le=1_000_000); high: int | None = Field(None, ge=0, le=1_000_000); unit: str = Field("", max_length=30)
    opens: str | None = Field(None, pattern=TIME); closes: str | None = Field(None, pattern=TIME); gate: bool = False      # gate: a road that is shut outside these hours
    months: list[int] = Field(default_factory=list, max_length=12); url: str = Field(max_length=300, pattern=r"^https://[^\s/]+\.[^\s]+$"); source: str = Field(min_length=2, max_length=60)
    lat: float | None = Field(None, ge=6, le=38); lng: float | None = Field(None, ge=68, le=98)
    @model_validator(mode="after")
    def whole(self):
        if (self.opens is None) != (self.closes is None): raise ValueError("Give both times or none")
        if self.gate and not self.opens: raise ValueError("A gate needs its opening and closing time")
        if self.high is not None and (self.low is None or self.high < self.low): raise ValueError("The higher price must not be under the lower one")
        if (self.lat is None) != (self.lng is None): raise ValueError("Give both map numbers or none")
        if self.group == "rail" and (self.low is not None or self.opens or not self.town.strip()): raise ValueError("Retiring rooms: name the station as the town, and give no price or times")
        if any(m < 1 or m > 12 for m in self.months): raise ValueError("Months are 1 to 12")
        self.months = sorted(set(self.months)); return self


def _area(db: Session, state: str, district: str) -> tuple[str, str]:
    """The key and the name of a real state or district. Demo rows are refused."""
    if district:
        d = db.get(GeoDistrict, district)
        if d is None or d.demo: raise HTTPException(404, "District not found")
        return d.id[:80], d.name
    s = db.get(GeoState, state.upper())
    if s is None: raise HTTPException(404, "State not found")
    return s.code, s.name

def _rows(db: Session, key: str) -> list[dict]:
    r = db.get(M.KV, (NS, key)); v = (r.value or {}).get("items") if r else None; return v if isinstance(v, list) else []

def _timed(f: dict) -> bool: return f.get("low") is not None or bool(f.get("opens"))
def stale(f: dict, now: int) -> bool: return _timed(f) and now - (f.get("checked") or 0) > FRESH * DAY

def shown(f: dict, now: int) -> dict:
    """One line for people. An old price or timing is taken out and said so, never shown as if it still held."""
    o = {k: f.get(k) for k in ("id", "group", "title", "text", "town", "low", "high", "unit", "opens", "closes", "gate", "months", "url", "source", "lat", "lng", "checked")}
    if stale(f, now): o.update(low=None, high=None, opens=None, closes=None, gate=False, old=True)
    if f.get("group") == "rail": o["note"] = RAIL_NOTE
    return o

def nearest(db: Session, lat: float, lng: float) -> tuple[str, str] | None:
    """(state, district) of the nearest post office in the imported list."""
    dy, dx = GeoPin.lat - lat, (GeoPin.lng - lng) * math.cos(math.radians(lat))
    r = db.execute(select(GeoPin.state_code, GeoPin.district_id).where(GeoPin.lat.between(lat - 0.5, lat + 0.5), GeoPin.lng.between(lng - 0.5, lng + 0.5), GeoPin.demo.is_(False)).order_by(dy * dy + dx * dx).limit(1)).first()
    return (r[0], r[1] or "") if r else None

def facts(db: Session, state: str, district: str = "", group: str = "", month: int | None = None, rail: bool = False) -> list[dict]:
    """The lines people may see for a district and its state. Also what RAJI answers from, so it can say no more than this."""
    now = M.now_ms(); keys = [k for k in (district[:80], state.upper()) if k]; out = []
    for k in keys:
        for f in _rows(db, k):
            if f.get("live") and (rail or f["group"] != "rail") and (not group or f["group"] == group) and (not month or not f.get("months") or month in f["months"]): out.append({**shown(f, now), "wide": k == state.upper()})
    return out


@router.get("/travel/local")
def local(state: str = Query("", max_length=4), district: str = Query("", max_length=90), lat: float | None = Query(None, ge=6, le=38), lng: float | None = Query(None, ge=68, le=98), side: T.Side = "glow",
          u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """By state, by district, or by a point (the person's own place, only on their tap). With nothing given: the states and districts that have lines."""
    T._need(db, u, KEY, side)
    if lat is not None and lng is not None:
        got = nearest(db, lat, lng)
        if got is None: raise HTTPException(404, "We don't know this area yet. Choose your state.")
        state, district = got
    if not state and not district:
        have = {k: n for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS)).all() if (n := sum(1 for f in (v or {}).get("items") or [] if f.get("live")))}
        return {"states": [{"code": s.code, "name": s.name, "lines": sum(n for k, n in have.items() if k == s.code or k.startswith(s.code + ":"))} for s in db.scalars(select(GeoState).order_by(GeoState.name))]}
    key, name = _area(db, state, district); st = key.split(":")[0] if district else key; s = db.get(GeoState, st); items = facts(db, st, key if district else "", rail=T.may(db, u, RAIL, side))
    ds = db.execute(select(GeoDistrict.id, GeoDistrict.name).where(GeoDistrict.state_code == st, GeoDistrict.demo.is_(False)).order_by(GeoDistrict.name)).all()
    return {"state": {"code": st, "name": s.name if s else st}, "district": {"id": district, "name": name} if district else None, "districts": [{"id": i, "name": n} for i, n in ds],
            "groups": [{"key": k, "name": n} for k, n in GROUPS.items() if any(f["group"] == k for f in items)], "items": items, "freshDays": FRESH}


# ---------- staff ----------
def _view(db: Session, key: str, name: str) -> dict:
    now = M.now_ms(); return {"key": key, "name": name, "items": [{**f, "old": stale(f, now)} for f in _rows(db, key)]}

@router.get("/admin/travel/local")
def overview(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    now = M.now_ms(); names = {s.code: s.name for s in db.scalars(select(GeoState))}; ds = {i[:80]: n for i, n in db.execute(select(GeoDistrict.id, GeoDistrict.name)).all()}; out = []
    for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS)).all():
        it = (v or {}).get("items") or []
        if it: out.append({"key": k, "state": k.split(":")[0], "district": k if ":" in k else "", "name": ds.get(k) or names.get(k, k), "live": sum(1 for f in it if f.get("live")), "drafts": sum(1 for f in it if not f.get("live")), "old": sum(1 for f in it if f.get("live") and stale(f, now))})
    return {"areas": sorted(out, key=lambda x: (-x["old"], -x["drafts"], x["name"])), "groups": GROUPS, "freshDays": FRESH, "states": [{"code": c, "name": n} for c, n in sorted(names.items(), key=lambda x: x[1])]}

@router.get("/admin/travel/local/area")
def one_area(state: str = Query("", max_length=4), district: str = Query("", max_length=90), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    key, name = _area(db, state, district); st = key.split(":")[0]
    return {**_view(db, key, name), "districts": [{"id": i, "name": n} for i, n in db.execute(select(GeoDistrict.id, GeoDistrict.name).where(GeoDistrict.state_code == st, GeoDistrict.demo.is_(False)).order_by(GeoDistrict.name)).all()]}

class SaveFact(BaseModel): state: str = Field("", max_length=4); district: str = Field("", max_length=90); id: str = Field("", max_length=40); live: bool = False; fact: FactIn

@router.put("/admin/travel/local")
def save(b: SaveFact, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A new line, or a changed one. Shown to people only with live on, which says: I opened the source today and it says this."""
    key, name = _area(db, b.state, b.district); row = kv_lock(db, NS, key, {"items": []}); items = list((row.value or {}).get("items") or []); now = M.now_ms()
    f = {**b.fact.model_dump(), "id": b.id or M.nid("tl"), "live": b.live, "checked": now if b.live else None, "by": a.handle if b.live else None}
    if b.id:
        n = next((i for i, x in enumerate(items) if x["id"] == b.id), None)
        if n is None: raise HTTPException(404, "Not found")
        items[n] = f
    else:
        if len(items) >= MOST: raise HTTPException(409, f"Up to {MOST} lines in one area. Remove some first.")
        items.insert(0, f)
    row.value = {"items": items}; audit(db, a.handle, "travel.local", f"{name}: {f['title']}{'' if b.live else ' (draft)'}"); db.commit(); return _view(db, key, name)

class OneFact(BaseModel): state: str = Field("", max_length=4); district: str = Field("", max_length=90); id: str = Field(min_length=2, max_length=40); do: Literal["checked", "hide", "remove"]

@router.post("/admin/travel/local/do")
def act(b: OneFact, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """checked: the source still says this, so today is its new day. hide: back to a draft. remove: gone."""
    key, name = _area(db, b.state, b.district); row = kv_lock(db, NS, key, {"items": []}); items = [dict(x) for x in (row.value or {}).get("items") or []]; f = next((x for x in items if x["id"] == b.id), None)
    if f is None: raise HTTPException(404, "Not found")
    if b.do == "remove": items.remove(f)
    elif b.do == "hide": f["live"] = False
    else: f.update(live=True, checked=M.now_ms(), by=a.handle)
    row.value = {"items": items}; audit(db, a.handle, f"travel.local.{b.do}", f"{name}: {f['title']}"); db.commit(); return _view(db, key, name)

@router.post("/admin/travel/local/starter")
def starter(a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """First lines for a few areas, all as drafts: staff open each source and press Checked before anybody sees one. A line that is already there is left alone."""
    n = 0
    for e in json.loads(STARTER.read_text()):
        d = db.scalar(select(GeoDistrict.id).where(GeoDistrict.state_code == e["state"], GeoDistrict.name.ilike(e["district"]), GeoDistrict.demo.is_(False)).limit(1)) if e.get("district") else None
        if db.get(GeoState, e["state"]) is None: continue
        row = kv_lock(db, NS, (d or e["state"])[:80], {"items": []}); items = list((row.value or {}).get("items") or []); have = {(x["title"], x.get("town", "")) for x in items}
        new = [{**FactIn(**{"town": e.get("town", ""), **f}).model_dump(), "id": M.nid("tl"), "live": False, "checked": None, "by": None} for f in e["facts"]]; new = [f for f in new if (f["title"], f["town"]) not in have][:max(0, MOST - len(items))]
        row.value = {"items": [*items, *new]}; n += len(new)
    audit(db, a.handle, "travel.local.starter", f"{n} drafts"); db.commit(); return {"added": n, **overview(a, db)}
