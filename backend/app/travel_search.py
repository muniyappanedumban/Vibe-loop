"""VibeMap: places by name (owner 15 Dec 2026, LoopVib-places-ads-preview). Three parts, all OFF, all inside Places and travel:
travelStreets  streets, shops, areas and villages while typing, each with its area and town in words
travelForYou   places picked for one person, each with its reason; asked once, adults only, off and cleared by the person
travelAsk      a place asked in plain words (RAJI calls find_places)
Only the imported open map data is read: no outside service. A detail the data doesn't carry is said to be not known. A point sent here is used for that answer only."""
import math, re, time
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M
from . import travel as T
from .db import get_db
from .security import current_user
from .travel import Side, TravelPlace

router = APIRouter(tags=["travel"])
from .map_shapes import CREDIT      # noqa: E402  the makers are named on our licence page
WORDS = {"street": "Street", "area": "Area", "restaurant": "Food", "cafe": "Tea and coffee", "fast_food": "Quick food", "hotel": "Hotel", "guest_house": "Guest house", "hostel": "Hostel", "attraction": "Sight", "museum": "Museum", "gallery": "Gallery",
         "viewpoint": "Viewpoint", "peak": "Hill", "hospital": "Hospital", "clinic": "Clinic", "pharmacy": "Medical shop", "police": "Police", "fuel": "Fuel", "charging_station": "EV charging", "atm": "ATM", "bank": "Bank", "toilets": "Toilet",
         "drinking_water": "Drinking water", "library": "Library", "community_centre": "Community hall", "bus_station": "Bus stand", "station": "Railway station", "metro": "Metro station", "ferry_terminal": "Boat jetty", "aerodrome": "Airport",
         "marketplace": "Market", "supermarket": "Supermarket", "convenience": "Small shop", "mall": "Mall", "shop": "Shop", "tea_stall": "Tea stall", "park": "Park", "garden": "Garden", "beach": "Beach", "fitness_centre": "Gym",
         "sports_centre": "Sports centre", "swimming_pool": "Swimming pool", "playground": "Play area", "bar": "Bar", "pub": "Pub", "nightclub": "Club", "car_rental": "Car rental", "motorcycle_rental": "Bike rental", "scooter_rental": "Scooter rental",
         "bicycle_rental": "Cycle rental", "auto_rental": "Auto rental", "veterinary": "Animal doctor", "pet": "Pet shop", "pet_grooming": "Pet grooming", "dog_park": "Dog park", "parking": "Parking",
         "school": "School", "college": "College", "classes": "Classes", "repair": "Repairs", "vehicle_shop": "Vehicle shop", "home_shop": "Home and building", "home_work": "Electrician, plumber, carpenter", "electronics": "Phones and electronics", "clothes": "Clothes", "tailor": "Tailor",
         "jewellery": "Jewellery", "salon": "Salon", "laundry": "Laundry", "office": "Office", "it_office": "IT company", "travel_office": "Travel office", "books": "Books and printing", "bakery": "Bakery and sweets"}
_tidy = lambda q: " ".join(q.replace(",", " ").split())
def _town(area: str) -> str:
    while area.endswith(")") and (i := area.rfind(" (")) >= 0 and re.fullmatch(r"[\d., -]+", area[i + 2:-1]): area = area[:i]
    return area      # "Bengaluru (2)", "Rampur (28.81, 79.03)": how a file is told apart, never shown

def where(p: TravelPlace) -> str:
    """Area and town in words. Nothing is added that the data doesn't say."""
    town = "" if p.area == T.PEOPLE_AREA else _town(p.area); part = str((p.more or {}).get("part") or "")
    return ", ".join(x for x in (part, town) if x and x.lower() != p.name.lower())

def item(p: TravelPlace, at: tuple[float, float] | None = None) -> dict:
    d = T.km(*at, p.lat, p.lng) if at else None
    return {"id": p.id, "name": p.name, "kind": p.kind, "what": WORDS.get(p.kind, "Place"), "where": where(p), "lat": p.lat, "lng": p.lng, "hours": p.hours, "open": T.open_now(p.hours), **({} if d is None else {"km": round(d, 1)})}

def _shut(db: Session, u: M.User, side: str) -> set:
    return {*T.ROAD, "area", *T.hidden_kinds(db, u, (side,)), *(() if T.may(db, u, "travelStreets", side) else ("street",))}

def _rows(db: Session, q: str, not_: set, at, n: int, tail: str = "", only: set | None = None) -> list[TravelPlace]:
    s = select(TravelPlace).where(func.lower(TravelPlace.name).startswith(q, autoescape=True), TravelPlace.kind.not_in(not_))
    if only: s = s.where(TravelPlace.kind.in_(only))
    if tail: s = s.where(or_(func.lower(TravelPlace.area).startswith(tail, autoescape=True), func.lower(TravelPlace.more["part"].as_string()).startswith(tail, autoescape=True)))
    if at:
        dy, dx = TravelPlace.lat - at[0], (TravelPlace.lng - at[1]) * math.cos(math.radians(at[0])); s = s.order_by(dy * dy + dx * dx)
    else: s = s.order_by(func.length(TravelPlace.name), TravelPlace.name, TravelPlace.id)
    return list(db.scalars(s.limit(n)))

def lookup(db: Session, u: M.User, q: str, at: tuple[float, float] | None, side: str, n: int = 12, only: set | None = None) -> list[dict]:
    """By the start of the name; "cross cut road coimbatore" is also read as a name and its town or area. The same street twice in one area shows once."""
    q = _tidy(q).lower(); not_ = _shut(db, u, side); out: list[dict] = []; seen: set = set()
    if len(q) < 2: return []
    words = q.split(); tries = [(q, "")] + [(" ".join(words[:k]), " ".join(words[k:])) for k in range(len(words) - 1, 0, -1) if len(" ".join(words[:k])) >= 2][:4]
    for head, tail in tries:
        for p in _rows(db, head, not_, at, n * 2, tail, only):
            k = (p.name.lower(), p.kind, where(p).lower())
            if k in seen: continue
            seen.add(k); out.append(item(p, at))
            if len(out) >= n: return out
        if out and not tail: break
    return out

def villages(db: Session, u: M.User, q: str, at, side: str, n: int = 4) -> list[dict]:
    if not T.may(db, u, "travelVillages", side): return []
    return [{"id": f"pin:{v['pin']}", "name": v["name"], "kind": "area", "what": "Area", "where": ", ".join(x for x in (v["district"], v["state"]) if x), "pin": v["pin"], "lat": v["lat"], "lng": v["lng"], "hours": "", "open": None,
             **({} if not at else {"km": round(T.km(*at, v["lat"], v["lng"]), 1)})} for v in T.map_find(q[:60], side, u, db)["found"][:n]]

def _at(lat: float | None, lng: float | None): return (lat, lng) if lat is not None and lng is not None else None

@router.get("/travel/search")
def search(q: str = Query(min_length=2, max_length=60), lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), side: Side = "glow",
           u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelMap", side); T._need(db, u, "travelStreets", side)
    t0 = time.perf_counter(); at = _at(lat, lng); rows = lookup(db, u, q, at, side); rows += [v for v in villages(db, u, q, at, side) if not any(r["name"].lower() == v["name"].lower() and r["kind"] == "area" for r in rows)]
    from .vibemap import counted
    counted("search", True, (time.perf_counter() - t0) * 1000); return {"found": rows, "source": CREDIT}


LANDMARKS = ("station", "metro", "bus_station", "hospital", "mall", "attraction", "marketplace", "cinema", "park", "library", "bank")
def in_words(db: Session, p: TravelPlace, not_: set) -> dict:
    """The place as people here say it: floor, road, area, town, and a known place close by. Each part only when the data has it; never a position as numbers."""
    more = p.more or {}; f = str(more.get("floor") or "").strip(); road = str(more.get("road") or "").strip(); near = None
    floor = "" if not f else "Ground floor" if f == "0" else f"Floor {f}" if f.isdigit() else ""
    if not road and p.kind != "street" and "street" not in not_:
        s = T.near(db, p.lat, p.lng, ("street",), 0.15, n=1); near = f"Close to {s[0]['name']}" if s else None      # a street close by is said as close by, not as the address
    mark = next((x for x in T.near(db, p.lat, p.lng, tuple(k for k in LANDMARKS if k not in not_ and k in T.ALL_KINDS), 0.4, skip=p.id, n=3) if x["name"].lower() != p.name.lower()), None)
    return {"id": p.id, "line": ", ".join(x for x in (floor, road, where(p)) if x), "close": [x for x in (near, f"Near {mark['name']}" if mark else None) if x]}

@router.get("/travel/words")
def words_of(id: str = Query(min_length=2, max_length=24), side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelMap", side); T._need(db, u, "travelStreets", side); p = T._place(db, id); not_ = _shut(db, u, side)
    if p.kind in not_: raise HTTPException(404, "Place not found")
    return in_words(db, p, not_)

HOUSE = re.compile(r"^(?:no\.?|door|shop|flat|plot|#)? ?[-#:]? ?\d[\w/-]* ", re.I)      # on text with single spaces only, so it never runs slow
NEAR = r"(?:near|close to|around|in|at) "
def of_text(db: Session, u: M.User, text: str, side: str) -> tuple[dict | None, bool]:
    """A place as somebody wrote it ("12 Cross Cut Road, Gandhipuram, Coimbatore"): the one public place it names, or only its area (second answer True).
    A name that is in more than one town, with no town written, is nobody's guess: the area or nothing."""
    parts = [HOUSE.sub("", " ".join(_tidy(x).split())).strip().lower() for x in re.split(r"[,\n;]", text)]; parts = [x for x in parts if len(x) >= 3 and not x.isdigit()][:6]; not_ = _shut(db, u, side)
    for i, x in enumerate(parts):
        rest = [y for j, y in enumerate(parts) if j != i]; hits = [item(p, None) for p in _rows(db, x, not_, None, 40)]
        if rest: hits = [h for h in hits if any(y in h["where"].lower() for y in rest)]
        same = [h for h in hits if h["name"].lower() == x]
        if same and (rest or len({h["where"] for h in same}) == 1): return same[0], False
    for x in (*parts[1:], *parts[:1]):      # only the area is known
        a = [p for p in _rows(db, x, set(), None, 5, only={"area"}) if p.name.lower() == x]
        if a: return item(a[0], None), True
        v = [v for v in villages(db, u, x, None, side) if v["name"].lower() == x]
        if len(v) == 1: return v[0], True
    return None, False

@router.get("/travel/written")
def written(text: str = Query(min_length=3, max_length=300), side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelMap", side); T._need(db, u, "travelStreets", side); T._need(db, u, "travelEverywhere", side)
    p, near = of_text(db, u, text, side); return {"place": p, "areaOnly": near}

@router.get("/travel/at")
def at_point(lat: float = Query(ge=6, le=38), lng: float = Query(ge=68, le=98), side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The name of a point the person chose on a map (an ad's centre): the nearest street or known place within 500 m, else the PIN area. "" = not known; never numbers."""
    T._need(db, u, "travelStreets", side); not_ = _shut(db, u, side)
    r = T.near(db, lat, lng, ("street", *(k for k in LANDMARKS if k not in not_ and k in T.ALL_KINDS)), 0.5, n=1)
    if r: p = db.get(TravelPlace, r[0]["id"]); return {"name": ", ".join(x for x in (p.name, where(p)) if x)}
    from .geo_india import nearest_office
    n = nearest_office(db, lat, lng) or ""; return {"name": f"PIN {n}" if n.isdigit() else n}


# ---------- places for one person ----------
LIKES = {"food": ("restaurant", "cafe"), "travel": ("attraction", "viewpoint", "museum"), "art": ("gallery", "museum"), "sports": ("sports_centre", "playground"), "fitness": ("fitness_centre", "park"), "fashion": ("mall",),
         "books": ("library",), "education": ("library",), "nature": ("park", "garden", "beach", "viewpoint"), "movies": ("mall",)}
MOST, DAYS, REACH = 8, 90, 10.0

def _you(u: M.User) -> dict:
    v = (u.settings or {}).get("placesForYou"); return v if isinstance(v, dict) else {}

def _keep(db: Session, u: M.User, **new):
    from .private_account import fresh_settings
    fresh_settings(db, u); u.settings = {**(u.settings or {}), "placesForYou": {**_you(u), **new}}; db.commit()

def reasons(db: Session, u: M.User) -> list[tuple[str, str]]:
    """(subject, why), strongest first. Only what the person did in Glow: subjects chosen, posts liked and saved, people followed. Hush is never read.
    What was done before "Clear" doesn't count, and with personal suggestions from activity switched off only the chosen subjects do."""
    since = max(M.now_ms() - DAYS * 86_400_000, int(_you(u).get("clearedAt") or 0)); score: dict = {}
    from .ranking import personalization
    if personalization(u)["activity"]:
        def count(sql, weight, why):
            for s, n in db.execute(sql.group_by(M.Post.interest)).all():
                k = str(s or "").lower()
                if k in LIKES and (k not in score or n * weight > score[k][0]): score[k] = (n * weight, why(s, n))
        count(select(M.Post.interest, func.count()).join(M.PostReaction, M.PostReaction.post_id == M.Post.id).where(M.PostReaction.user_id == u.id, M.PostReaction.at >= since, M.Post.hidden.is_(False)), 2, lambda s, n: f"Because you liked {n} posts about {s}" if n > 1 else f"Because you liked a post about {s}")
        count(select(M.Post.interest, func.count()).join(M.Edge, M.Edge.target == M.Post.id).where(M.Edge.user_id == u.id, M.Edge.kind == "save", M.Edge.at >= since, M.Post.hidden.is_(False)), 3, lambda s, n: f"Because you saved {n} posts about {s}" if n > 1 else f"Because you saved a post about {s}")
        count(select(M.Post.interest, func.count()).join(M.Edge, M.Edge.target == M.Post.author_id).where(M.Edge.user_id == u.id, M.Edge.kind == "follow", M.Post.at >= since, M.Post.audience == "public", M.Post.hidden.is_(False)), 0.2, lambda s, n: f"Because people you follow post about {s}")
    if not _you(u).get("clearedAt"):
        for s in ((u.social or {}).get("interests") or []):
            if str(s).lower() in LIKES: score.setdefault(str(s).lower(), (1, f"Because you chose {s}"))
    return [(k, v[1]) for k, v in sorted(score.items(), key=lambda t: (-t[1][0], t[0]))]

def for_you(db: Session, u: M.User, at: tuple[float, float], side: str) -> list[dict]:
    not_ = _shut(db, u, side); out: list[dict] = []; seen: set = set()
    def add(kinds, why, n):
        kinds = tuple(k for k in kinds if k not in not_)
        for p in (T.near(db, *at, kinds, REACH, n=n + len(seen)) if kinds else []):
            if p["id"] in seen or n <= 0 or len(out) >= MOST: continue
            seen.add(p["id"]); n -= 1; out.append((p["id"], why))
    if _you(u).get("on") is True:
        for s, why in reasons(db, u)[:4]: add(LIKES[s], why, 2)
    add(("attraction", "park", "restaurant", "library", "viewpoint"), "Near this area", 3)      # plain places near the middle of the map: the same for everybody
    rows = {p.id: p for p in db.scalars(select(TravelPlace).where(TravelPlace.id.in_([i for i, _ in out])))} if out else {}
    return [{**item(rows[i], at), "why": why} for i, why in out if i in rows]

def _state(u: M.User) -> dict: v = _you(u); return {"ask": "on" not in v, "on": v.get("on") is True, "recent": v.get("recent") or [] if v.get("on") is True else []}

@router.get("/travel/foryou")
def foryou(lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The point is the middle of the area the person chose on the map. ask = never answered yet: the app asks once, and until a yes nothing of theirs is used."""
    T._need(db, u, "travelMap", side); T._need(db, u, "travelForYou", side); at = _at(lat, lng)
    return {**_state(u), "places": for_you(db, u, at, side) if at else [], "source": CREDIT}

class ForYouIn(BaseModel): on: bool
@router.put("/travel/foryou")
def foryou_set(b: ForYouIn, side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelForYou", side); _keep(db, u, on=b.on, **({} if b.on else {"recent": []})); return _state(u)

@router.delete("/travel/foryou")
def foryou_clear(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always open, also while the part is switched off: a person can always clear it."""
    _keep(db, u, clearedAt=M.now_ms(), recent=[]); return _state(u)

class LookedIn(BaseModel): id: str = Field(min_length=2, max_length=24)
@router.post("/travel/foryou/looked")
def foryou_looked(b: LookedIn, side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A found place the person opened: the last five, kept only after their yes."""
    T._need(db, u, "travelForYou", side)
    if _you(u).get("on") is not True: return _state(u)
    p = T._place(db, b.id)
    if p.kind in _shut(db, u, side): raise HTTPException(404, "Place not found")
    i = item(p); i = {k: i[k] for k in ("id", "name", "what", "where", "lat", "lng")}
    _keep(db, u, recent=[i, *[x for x in _you(u).get("recent") or [] if x.get("id") != p.id]][:5]); return _state(u)


# ---------- a place in plain words (RAJI) ----------
ASK = (("study read reading library books", ("library",)), ("tea coffee cafe chai", ("cafe", "tea_stall")), ("dosa idli biryani eat food restaurant lunch dinner breakfast meals hungry", ("restaurant", "cafe", "fast_food")),
       ("vet vets veterinary pet pets grooming", ("veterinary", "pet", "pet_grooming", "dog_park")), ("medicine medicines pharmacy tablet tablets chemist", ("pharmacy",)), ("hospital doctor clinic", ("hospital", "clinic")), ("petrol diesel fuel bunk", ("fuel",)), ("charger charging ev", ("charging_station",)), ("atm cash", ("atm",)), ("bank", ("bank",)),
       ("stay hotel room lodge hostel", ("hotel", "guest_house", "hostel")), ("walk park garden jog", ("park", "garden")), ("beach", ("beach",)), ("gym workout fitness", ("fitness_centre",)), ("swim swimming pool", ("swimming_pool",)), ("play kids children", ("playground", "park")),
       ("toilet toilets washroom", ("toilets",)), ("police", ("police",)), ("mall shopping", ("mall",)), ("grocery groceries vegetables supermarket shop", ("supermarket", "convenience", "marketplace", "shop")), ("bus", ("bus_station",)), ("train railway", ("station",)), ("metro", ("metro",)),
       ("parking park car bike vehicle", ("parking",)), ("sightseeing visit tourist museum sights", ("attraction", "museum", "viewpoint")))
UNKNOWN = ("quiet", "clean", "safe", "cheap", "free", "best", "good", "crowded", "peaceful", "calm", "famous")

def find_places(db: Session, u: M.User, q: str, lat: float | None = None, lng: float | None = None, side: str = "glow") -> dict | None:
    """None = not a question about places, or not open for this person. Never guesses: no area known = it asks; what the map can't know is said."""
    if not (T.may(db, u, "travelMap", side) and T.may(db, u, "travelAsk", side)): return None
    text = re.sub(r"[?!.]", " ", q.lower()); text = " ".join(text.split())[:200]
    now = bool(re.search(r"\bopen(?: right)? now\b", text)); text = " ".join(re.sub(r"(?:, ?| )?\b(?:which is |that is |and )?open(?: right)? now\b", "", text).strip(" ,").split())
    m = re.search(" " + NEAR, text) or re.match(NEAR, text); said, spot = (text[:m.start()], text[m.end():]) if m else (text, "")
    words = set(re.findall(r"[a-z]+", said)); kinds = next((k for w, k in ASK if words & set(w.split())), None)
    if kinds is None: return None
    not_ = _shut(db, u, side); kinds = tuple(k for k in kinds if k not in not_)
    if not kinds: return None
    at, name = _at(lat, lng), "you"
    if spot and spot not in ("me", "here", "my place", "nearby"):
        hit = (lookup(db, u, spot, at, side, 1, {"street"}) or villages(db, u, spot, at, side, 1) or lookup(db, u, spot, at, side, 1)) if len(spot) >= 2 else []
        if not hit: return {"say": f"I could not find “{spot}” on VibeMap. Try a street, an area or a PIN code.", "places": [], "source": CREDIT}
        at, name = (hit[0]["lat"], hit[0]["lng"]), hit[0]["name"] + (f", {hit[0]['where']}" if hit[0]["where"] else "")
    if at is None: return {"say": "Near which street or area?", "places": [], "source": CREDIT}
    rows = T.near(db, *at, kinds, REACH, n=20); got = {p.id: p for p in db.scalars(select(TravelPlace).where(TravelPlace.id.in_([r["id"] for r in rows])))} if rows else {}
    items = [item(got[r["id"]], at) for r in rows if r["id"] in got]; dark = 0
    if now: dark = sum(1 for i in items if i["open"] is None); items = [i for i in items if i["open"]]
    items = items[:3]; n = len(items)
    say = (f"{'One place is' if n == 1 else f'{n} places are'} {'open now ' if now else ''}near {name}." + (" The first is the nearest." if n > 1 else "")) if n else f"I found none {'open now ' if now else ''}near {name}."
    if dark: say += f" For {dark} more, the opening hours are not known."
    if w := [x for x in UNKNOWN if x in words]: say += f" The map does not say if a place is {' or '.join(w)}."
    return {"say": say, "places": items, "at": {"lat": at[0], "lng": at[1]}, "source": CREDIT}

@router.get("/travel/ask")
def ask(q: str = Query(min_length=3, max_length=200), lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    T._need(db, u, "travelMap", side); T._need(db, u, "travelAsk", side)
    return find_places(db, u, q, lat, lng, side) or {"say": "Ask for a kind of place and an area, like “medical shop near Cross Cut Road”.", "places": [], "source": CREDIT}
