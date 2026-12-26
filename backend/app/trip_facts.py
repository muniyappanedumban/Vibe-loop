"""Trip story cards that need data we do not have from a free source (owner 21 Dec "all ok, 0 missing"; vl3's 12 rows, built by vibeloop8).
Staff type the data into tables on the admin page; while a table is empty the card says "not available yet". Nothing is fetched from
outside and nothing is live: weather is a typical month, tides are typed times with "check locally". Switch tripFacts (OFF, admin + per person);
each card can also be taken out by the admin list defaults.travel.routeCards like the other cards.
Cards: summit, tolls, tunnels, weather, abroad, tides, states, checkpost (tables); steps (the person's own phone count, sent only when they add it);
bends (sharp turns of the line where the app slows the moving map); clips (the person's own videos at their stops); stopBell (the phone rings near
a chosen stop while the screen is open; nothing sent)."""
import math
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["travel"])
NS = "tripfacts"
FACT_CARDS = ["summit", "tolls", "tunnels", "weather", "abroad", "tides", "states", "checkpost", "steps", "bends", "clips", "stopBell"]
NEAR_KM = 15


class Summit(BaseModel): place: str = Field(min_length=2, max_length=80); lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180); height_m: int = Field(ge=-500, le=9000)
class Road(BaseModel):
    road: str = Field(min_length=2, max_length=80); frm: str = Field(min_length=2, max_length=60); to: str = Field(min_length=2, max_length=60)
    toll: bool; fee_paise: dict[Literal["bike", "car", "bus", "truck"], int] = Field(default_factory=dict)
class Tunnel(BaseModel): name: str = Field(min_length=2, max_length=80); kind: Literal["tunnel", "bridge"]; lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180); length_m: int = Field(ge=1, le=100000)
class Weather(BaseModel): city: str = Field(min_length=2, max_length=60); month: int = Field(ge=1, le=12); temp_c: int = Field(ge=-40, le=55); rain_mm: int = Field(ge=0, le=5000)
class Zone(BaseModel): country: str = Field(min_length=2, max_length=60); utc_offset_min: int = Field(ge=-720, le=840)
class Tide(BaseModel): place: str = Field(min_length=2, max_length=80); lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180); date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$"); high: list[str] = Field(default_factory=list, max_length=4); low: list[str] = Field(default_factory=list, max_length=4)
class StateBox(BaseModel): state: str = Field(min_length=2, max_length=60); south: float = Field(ge=-90, le=90); north: float = Field(ge=-90, le=90); west: float = Field(ge=-180, le=180); east: float = Field(ge=-180, le=180)
class Checkpost(BaseModel): place: str = Field(min_length=2, max_length=80); lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180); papers: str = Field(min_length=2, max_length=300)

TABLES: dict[str, type[BaseModel]] = {"summits": Summit, "roads": Road, "tunnels": Tunnel, "weather": Weather, "zones": Zone, "tides": Tide, "states": StateBox, "checkposts": Checkpost}
MAX_ROWS = 2000


def rows(db: Session, table: str) -> list[dict]:
    r = db.get(M.KV, (NS, table)); return list((r.value or {}).get("rows", [])) if r else []


@router.get("/admin/trip-facts")
def tables(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    return {"tables": [{"key": k, "fields": list(m.model_fields), "count": len(rows(db, k))} for k, m in TABLES.items()]}


@router.get("/admin/trip-facts/{table}")
def table_get(table: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if table not in TABLES: raise HTTPException(404, "Unknown table")
    return {"key": table, "rows": rows(db, table)}


class RowsIn(BaseModel): rows: list[dict] = Field(max_length=MAX_ROWS)


@router.put("/admin/trip-facts/{table}")
def table_put(table: str, b: RowsIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if table not in TABLES: raise HTTPException(404, "Unknown table")
    try: good = [TABLES[table].model_validate(r).model_dump() for r in b.rows]
    except Exception as e: raise HTTPException(422, f"A row is not right: {str(e)[:200]}")
    if table == "states" and any(r["south"] >= r["north"] or r["west"] >= r["east"] for r in good): raise HTTPException(422, "South must be below north and west left of east")
    db.merge(M.KV(ns=NS, key=table, value={"rows": good, "by": a.id, "at": M.now_ms()})); audit(db, a.handle, "trip_facts.put", f"{table}: {len(good)}"); db.commit()
    return {"key": table, "count": len(good)}


def _km(a1, o1, a2, o2):
    p = math.pi / 180; h = math.sin((a2 - a1) * p / 2) ** 2 + math.cos(a1 * p) * math.cos(a2 * p) * math.sin((o2 - o1) * p / 2) ** 2
    return 12742 * math.asin(min(1.0, math.sqrt(h)))


def _near(db, table, stops, key="place"):
    out = []
    for r in rows(db, table):
        if any(_km(r["lat"], r["lng"], s["lat"], s["lng"]) <= NEAR_KM for s in stops) and r not in out: out.append(r)
    return out


def _named(place: str | None, name: str) -> bool: return bool(place) and name.lower() in place.lower()


def facts(db: Session, stops: list[dict], cards: list[str], steps: int | None, videos: dict[str, str]) -> dict:
    """One entry per asked card: {"rows": [...]} or {"empty": True} when staff have not typed that table yet."""
    import datetime as dt
    out: dict = {}
    def put(card, table, found):
        out[card] = {"rows": found} if rows(db, table) else {"empty": True}
    if "summit" in cards: put("summit", "summits", sorted(_near(db, "summits", stops), key=lambda r: -r["height_m"])[:3])
    if "tunnels" in cards: put("tunnels", "tunnels", _near(db, "tunnels", stops)[:10])
    if "tides" in cards:
        days = {dt.datetime.fromtimestamp(s["at"] / 1000, dt.timezone(dt.timedelta(minutes=330))).date().isoformat() for s in stops}
        put("tides", "tides", [r for r in _near(db, "tides", stops) if r["date"] in days][:6])
        if "rows" in out["tides"]: out["tides"]["note"] = "Typed by our team. Check locally before going near the water."
    if "checkpost" in cards: put("checkpost", "checkposts", _near(db, "checkposts", stops)[:6])
    if "tolls" in cards:
        places = [s.get("place") or "" for s in stops]
        put("tolls", "roads", [r for r in rows(db, "roads") if any(_named(p, r["frm"]) for p in places) and any(_named(p, r["to"]) for p in places)][:6])
    if "weather" in cards:
        found = []; table = rows(db, "weather")
        for s in stops:
            m = dt.datetime.fromtimestamp(s["at"] / 1000, dt.timezone.utc).month
            found += [r for r in table if r["month"] == m and _named(s.get("place"), r["city"]) and r not in found]
        put("weather", "weather", found[:6])
    if "abroad" in cards:
        put("abroad", "zones", [r for r in rows(db, "zones") if any(_named(s.get("place"), r["country"]) for s in stops)][:4])
    if "states" in cards:
        seen = []; table = rows(db, "states")
        for s in stops:
            for r in table:
                if r["south"] <= s["lat"] <= r["north"] and r["west"] <= s["lng"] <= r["east"] and r["state"] not in seen: seen.append(r["state"]); break
        out["states"] = {"rows": [{"state": x} for x in seen], "count": len(seen)} if table else {"empty": True}
    if "steps" in cards: out["steps"] = {"count": steps} if steps else {"empty": True}
    if "bends" in cards:
        bends = []
        for i in range(1, len(stops) - 1):
            a, b, c = stops[i - 1], stops[i], stops[i + 1]
            h1 = math.atan2(b["lat"] - a["lat"], b["lng"] - a["lng"]); h2 = math.atan2(c["lat"] - b["lat"], c["lng"] - b["lng"])
            if abs((h2 - h1 + math.pi) % (2 * math.pi) - math.pi) > math.radians(60): bends.append(i)
        out["bends"] = {"at": bends}
    if "clips" in cards: out["clips"] = {"rows": [{"stop": s["id"], "url": videos[s["id"]], "at": s["at"]} for s in stops if s["id"] in videos]}
    if "stopBell" in cards: out["stopBell"] = {"phone": True}
    return out


from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("tripFacts", False); _META["tripFacts"] = ("glow", "vibeloop8", "privacy", ["routeStory"])
