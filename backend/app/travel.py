"""Places and travel, step 1 (R154, owner 3 Dec 2026). Everything OFF. Who decides, in this order: the admin's switches (the config layers: India, state, city, plan, language, one account;
feature_registry: roll-out, hold; one more per section, "glow.travelStays"), a known adult,  then the person's own switch. All asked by may().

Places are public places from a file the staff import (OpenStreetMap, ODbL): nothing here calls an outside service, and nothing is made up. What the file doesn't
say (a price, a free room, a rating) isn't shown. A position is only ever of a PLACE: a post's is its area (serial.area), never the phone's, and none is stored."""
import json, math, pathlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import JSON, BigInteger, Boolean, Float, ForeignKey, Index, Integer, String, delete, func, select, text
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .config_resolver import BASE
from .db import Base, get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["travel"])
READ = perm("config")
WRITE = perm("config")
for _k in ("travel", "travelAbout", "travelSights", "travelStays", "travelFood", "travelWays", "travelHelp", "travelList", "travelTrips", "travelGuide", "travelAlerts", "travelPlan", "travelStreet", "view360",
           "travelMap", "travelMetro", "travelBus", "travelFlights", "travelSendPlace", "travelGoogleLink", "travelOfflineMap", "travelNearMe", "travelReviews", "travelRoadAlerts", "travelDriveAlerts", "travelVillages", "travelSuggest", "travelHistory", "travelPicks",
           "travelEmergency", "travelRental", "travelChargers", "travelNight", "travelPublic", "travelFit", "travelPets", "travelParking", "travelFilter", "travelHome", "travelMap3d", "travelRoute", "travelCost", "travelLocal", "travelRoadNotes", "travelRetiring", "travelSheet", "travelTickets", "travelPnr", "travelBooking", "travelStreets", "travelForYou", "travelAsk", "travelEverywhere", "travelGo"): BASE["features"].setdefault(_k, False)   # maps (owner 13 Dec 2026): all OFF
PARTS = {"travelAbout": "About the place", "travelSights": "Sights", "travelStays": "Hotels and stays", "travelFood": "Food", "travelWays": "Getting there",
         "travelHelp": "Hospital, fuel and more", "travelList": "Travel list", "travelTrips": "Trips", "travelGuide": "Area guide", "travelAlerts": "Travel alerts", "travelPlan": "Day plans", "travelStreet": "Street view", "view360": "360° photos and videos",
         "travelMap": "VibeMap (map)", "travelMetro": "Metro and rail on the map", "travelBus": "Buses on the map", "travelFlights": "Airports on the map",
         "travelSendPlace": "Send a place in a chat", "travelGoogleLink": "Open in another map (link)",
         "travelNearMe": "Near me: food, shops, fuel, cash, health and views around the person or the middle of the map (owner 13 Dec; open map data only)",
         "travelReviews": "Stars and a short review on a place, by LoopVib customers only (owner 13 Dec; none are copied from anywhere, so every place starts empty)",
         "travelRoadAlerts": "Road alerts on the map: speed cameras, speed breakers, toll gates, check posts and animal crossings from open map data (owner 13 Dec; only where the data has them, no live traffic)",
         "travelDriveAlerts": "Drive alerts: while the person keeps the Drive alerts page open, the phone says when a marked camera, breaker, toll or crossing is ahead and when they pass the speed they chose (owner 13 Dec; nothing is saved, no live traffic)",
         "travelVillages": "Find a town or village on the map by name or PIN code, from India Post's open list of post offices the admin imported (owner 13 Dec; only places in that list, small hamlets may be missing)",
         "travelSuggest": "People add a missing shop or place, or report a mistake on one. Nothing shows until staff check it in Admin > Places and travel (owner 13 Dec)",
         "travelHistory": "Places looked at before: a short list of the public places a person opened on the map, kept on their phone only and cleared by them. The server never gets it (owner 13 Dec)",
         "travelPicks": "Picked by our team: places your staff pin, shown as a card when the map is near them. Not advertisements: nobody pays to be here (owner 13 Dec)",
         "travelEmergency": "Emergency page: 112, ambulance, fire, women, highway, tourist and child helplines kept on the phone, your own numbers per state, and the nearest hospital and police from open map data (owner 14 Dec; for every age, no bed or doctor timings)",
         "travelRental": "Vehicle rental places on the map: two, three and four wheelers, petrol, diesel or electric, from open map data. Rent shows only when the shop gave it; people pay at the shop, no booking money (owner 14 Dec)",
         "travelChargers": "EV charging places on the map, with vehicle and plug type where the data has them, else 'not known'. Never says a charger is free right now (owner 14 Dec)",
         "travelNight": "Night places on the map: bars, pubs and clubs from open map data. Adults only (owner 14 Dec)",
         "travelMap3d": "3D look of the map: a button that tilts the map, so near places are big and far ones small. The same map pictures, no new data (owner 14 Dec)",
         "travelFit": "Gyms, pools and play areas on the map, from open map data (My Day, owner 14 Dec)",
         "travelPets": "Animal doctors, pet shops, grooming and dog parks on the map, from open map data (RAJI pets)",
         "travelParking": "Parking places on the map, from open map data. It never says that a place is free right now (owner 17 Dec, module 41)",
         "travelPublic": "Public spots on the map: parks, gardens, beaches, toilets, drinking water and libraries from open map data (owner 14 Dec)",
         "travelFilter": "One filter on the map: distance, open now (only where hours are known), 24 hours, vehicle, fuel, plug and rent given (owner 14 Dec)",
         "travelHome": "Travel home: big buttons and All India > state > district > town, without asking for the person's location (owner 14 Dec)",
         "travelRoute": "Directions inside the map: the way, distance, time and turns for a walk, two-wheeler, auto, car or bus, from our own road server on open map data. No traffic. Needs the road server; without it the phone's map app opens (owner 14 Dec)",
         "travelCost": "Trip cost: fuel or charge, toll and cost per person by vehicle, with the prices your staff typed for each state (owner 14 Dec)",
         "travelRetiring": "Railway retiring rooms in the Local guide: where they are, as your staff wrote it with its source and the day they checked it. No booking, no prices, no free rooms (owner 16 Dec)",
         "travelLocal": "Local guide: food to try, tickets, timings, gate hours, permits, safety and where to book, by state and district, only as your staff wrote it with its source and the day they checked it (owner 14 Dec)",
         "travelRoadNotes": "Road reports: people say a road is closed, flooded or jammed. Shown only when a second person says the same or your staff confirm it, and gone by itself after some hours (owner 14 Dec)",
         "travelPnr": "Live train status (PNR) and fares, from the provider whose key the owner adds in Plugs. No key: info pages and \"Live status is not connected yet\" (owner 20 Dec)",
         "travelBooking": "Booking inside LoopVib, from the booking provider in Plugs. Opens only after the key is added and the owner switches it on (owner 20 Dec)",
         "travelTickets": "My tickets: every ticket and stay a person booked anywhere in one list, the next journey first, with a refund tracker. Nothing is booked here (owner 19 Dec)",
         "travelSheet": "Trip sheet: a trip as a PDF to keep without internet, with its stops, costs, local rules and emergency numbers (owner 14 Dec)",
         "travelStreets": "Search streets, shops and areas by name while typing, each with its area and town in words (owner 15 Dec; from the imported open map data, small lanes may be missing)",
         "travelForYou": "Places for you: places picked from the subjects a person chose, liked, saved and follows in Glow, each with its reason. Each person is asked once, can turn it off and clear it; adults only; Hush is never read (owner 15 Dec)",
         "travelAsk": "Ask for a place in plain words, also through RAJI: a kind of place near a street or area. What the map can't know (quiet, cheap) is said, never guessed (owner 15 Dec)",
         "travelEverywhere": "VibeMap where a place is written: posts, shops, events, plans, jobs, meetings, Learn Route (owner 15 Dec)",
         "travelOfflineMap": "Save a city map on the phone (offline; only with a map background whose terms allow saving)"}
MAP_KEYS = ("travelMap", "travelMetro", "travelBus", "travelFlights", "travelSendPlace", "travelGoogleLink", "travelOfflineMap", "travelNearMe", "travelReviews", "travelRoadAlerts", "travelDriveAlerts", "travelVillages", "travelSuggest", "travelHistory", "travelPicks", "travelEmergency", "travelRental", "travelChargers", "travelNight", "travelPublic", "travelFit", "travelMap3d", "travelFilter", "travelHome", "travelRoute", "travelCost", "travelLocal", "travelRoadNotes", "travelStreets", "travelForYou", "travelAsk", "travelEverywhere")
# 16 Dec 2026 (city3d.py): the 3D city and the map video maker. On their own lines so they travel with the other map switches.
PARTS |= {"travelCity3d": "Cities in 3D on the map (owner 16 Dec; old phones keep the flat map)", "travelMapVideo": "Map videos in Story maker: a short flight over a 3D place with your own words (owner 16 Dec)"}
for _k in ("travelCity3d", "travelMapVideo"): BASE["features"].setdefault(_k, False)
# 27 Dec 2026 (owner, via vibeloop1): with no map background set, the phone draws its own ground instead of an empty box. OFF; per person through the switch.
BASE["features"].setdefault("mapClusters", False); PARTS["mapClusters"] = "VibeMap pins in groups: with many pins close together the phone shows one round pin with the count; a tap looks closer"
BASE["features"].setdefault("mapSavedFilters", False); PARTS["mapSavedFilters"] = "VibeMap saved filters: a filter choice kept on the phone under its own words, per group of places; nothing is sent"
BASE["features"].setdefault("mapGround", False); PARTS["mapGround"] = "VibeMap ground in the app: when no map background is set, the phone draws its own ground (land, a grid that follows the zoom) under the places instead of an empty box"
PARTS["travelGo"] = "Ways to go: car, bus, train or flight between two places, with the nearest station and the official site (owner 16 Dec; no key, nothing live)"
MAP_KEYS = (*MAP_KEYS, "travelCity3d", "travelMapVideo", "travelParking")
# 16 Dec 2026 evening (travel_lines.py): metro, bus and flight are for looking only.
PARTS |= {"travelLines": "Metro and bus lines on the map, with their stops in order, from open data you load (owner 16 Dec; show only, no booking)", "travelLive": "Live times at a stop: only where you typed a city's live feed; everywhere else people read 'no live times' (owner 16 Dec; the key is optional)",
          "travelBookLinks": "Official booking sites for trains, buses and flights, as buttons and links. Keep it off: the owner wants these three for looking only (16 Dec)"}
for _k in ("travelLines", "travelLive", "travelBookLinks"): BASE["features"].setdefault(_k, False)
MAP_KEYS = (*MAP_KEYS, "travelLines", "travelLive")
TRANSIT = ("station", "metro", "bus_station", "aerodrome")
NOT_BUILT: set[str] = set()   # parts the server answers for while no screen uses them: the admin sees that, people are not shown them. None now: Google's own map inside the app was taken out on 26 Dec (owner 13 Dec: the open map only, no Google key).
LAYERS = {"travelMetro": ("metro", "station"), "travelBus": ("bus_station",), "travelFlights": ("aerodrome",)}   # only what the imported file holds: no outside feed, no live times
KEYS = ("travel", *PARTS)
ALONE = {"view360", "travelEmergency"}   # works without Places and travel, and for every age: one only turns a picture, the other is help numbers
KINDS = {"travelSights": ("attraction", "museum", "gallery", "viewpoint"), "travelStays": ("hotel", "guest_house", "hostel"), "travelFood": ("restaurant", "cafe"),
         "travelWays": ("ferry_terminal", "bus_station", "station", "metro"), "travelHelp": ("hospital", "pharmacy", "police", "fuel", "charging_station", "atm", "toilets")}
# Near me (owner 13 Dec 2026, RAJI + VibeMap preview): groups of public places from the imported open-data files. No Google, no live feed.
NEAR = {"food": ("restaurant", "cafe", "fast_food", "tea_stall"), "shops": ("supermarket", "convenience", "shop", "mall", "marketplace"), "fuel": ("fuel",),
        "money": ("atm", "bank"), "health": ("hospital", "clinic", "pharmacy"), "views": ("viewpoint", "peak", "attraction")}
NEAR_NAMES = {"food": "Food", "shops": "Shops", "fuel": "Fuel", "money": "ATM and bank", "health": "Hospital and pharmacy", "views": "Hills and views"}
NEAR_KM = 5.0
# Owner 14 Dec 2026 (TRAVEL_14DEC 2-4): more groups, each with its own switch. Open map data only; what the file doesn't say is "not known".
MORE = {"rental": ("travelRental", "Vehicle rental", ("car_rental", "motorcycle_rental", "scooter_rental", "bicycle_rental", "auto_rental")), "charge": ("travelChargers", "EV charging", ("charging_station",)),
        "night": ("travelNight", "Night places", ("bar", "pub", "nightclub")), "public": ("travelPublic", "Public spots", ("park", "garden", "beach", "toilets", "drinking_water", "library", "community_centre")),
        "fit": ("travelFit", "Gyms, pools and play areas", ("fitness_centre", "sports_centre", "swimming_pool", "playground")),
        "pets": ("travelPets", "Pets", ("veterinary", "pet", "pet_grooming", "dog_park")),
        "parking": ("travelParking", "Parking", ("parking",))}   # bus and train: the layers above
# The business list only (all_business, Growth 05): not a layer of the map. Made by scripts/osm_places.py from the same open file
BUSINESS = {"learn": ("Schools and classes", ("school", "college", "classes")), "repair": ("Repairs and vehicles", ("repair", "vehicle_shop")), "home": ("Home and building", ("home_shop", "home_work", "electronics")), "wear": ("Clothes and jewellery", ("clothes", "tailor", "jewellery")),
            "care": ("Salons and laundry", ("salon", "laundry")), "office": ("Offices and services", ("office", "it_office", "travel_office")), "more": ("Books, sweets and more", ("books", "bakery"))}
WHEELS, FUELS, PLUGS = (2, 3, 4), ("petrol", "diesel", "electric", "cng"), ("ccs2", "type2", "socket", "swap", "chademo")
EMERGENCY = [{"n": "112", "name": "All emergencies"}, {"n": "108", "name": "Ambulance (most states)"}, {"n": "101", "name": "Fire"}, {"n": "181", "name": "Women helpline"},
             {"n": "1033", "name": "Highway help"}, {"n": "1363", "name": "Tourist helpline"}, {"n": "1098", "name": "Child helpline"}]
HELP_KM = 25.0
# Road alerts (owner 13 Dec 2026): points only, from the same imported open-data files. A speed limit or a one-way belongs to a stretch of road, not a point, so neither is here.
ROAD = ("speed_camera", "speed_breaker", "toll", "check_post", "animal_crossing")
ALL_KINDS = {k for v in KINDS.values() for k in v} | {"aerodrome"} | {k for v in NEAR.values() for k in v} | set(ROAD) | {k for v in MORE.values() for k in v[2]} | {k for v in BUSINESS.values() for k in v[1]} | {"clinic", "police", "street"}
Side = Literal["glow", "hush"]
REACH = {"travelWays": 5.0, "travelHelp": 5.0}   # km; the others 2
SHOWN, SAVES = 10, 300
STARTER = pathlib.Path(__file__).parent / "data" / "travel_fort_kochi.json"


class TravelPlace(Base):
    """A public place from an imported file. cell: the square of 0.02 degrees (about 2 km) it lies in."""
    __tablename__ = "travel_places"
    id: Mapped[str] = mapped_column(String(24), primary_key=True); area: Mapped[str] = mapped_column(String(60), index=True)
    name: Mapped[str] = mapped_column(String(120), index=True); kind: Mapped[str] = mapped_column(String(20)); cell: Mapped[str] = mapped_column(String(16))
    lat: Mapped[float] = mapped_column(Float); lng: Mapped[float] = mapped_column(Float)
    hours: Mapped[str] = mapped_column(String(120), default=""); phone: Mapped[str] = mapped_column(String(40), default=""); site: Mapped[str] = mapped_column(String(200), default="")
    about: Mapped[str] = mapped_column(String(500), default=""); about_url: Mapped[str] = mapped_column(String(200), default=""); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    more: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")   # wheels, fuel, plugs, rent: only what the file gave (migration c2e4a6b8d0f1)
    __table_args__ = (Index("ix_travel_places_cell_kind", "cell", "kind"), Index("ix_travel_places_begin", text("lower(name) text_pattern_ops")))

class TravelSave(Base):
    """One place on a person's own travel list. Only they see it. The name is kept: the place may leave the next file."""
    __tablename__ = "travel_saves"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("ts"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE")); place: Mapped[str] = mapped_column(String(120)); area: Mapped[str] = mapped_column(String(60), default="")
    note: Mapped[str] = mapped_column(String(300), default=""); budget: Mapped[int | None] = mapped_column(Integer, nullable=True); month: Mapped[str | None] = mapped_column(String(7), nullable=True)
    visited: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false"); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (Index("uq_travel_saves_user_place", "user_id", "place", "area", unique=True),)


# ---------- who may ----------
def _off(u: M.User) -> set:
    v = ((u.settings or {}).get("travel") or {}).get("off"); return {x for x in v if isinstance(x, str)} if isinstance(v, list) else set()

AUDIENCES = ("everyone", "paid")
def audience(db: Session) -> dict:
    """Who may use each map part (Admin Panel, Places and travel: settings / travelMapAudience). "everyone" or "paid" (an active plan).
    One plan, state or city only: the config layers, as for every switch."""
    r = db.get(M.KV, ("settings", "travelMapAudience")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    return {k: v.get(k) if v.get(k) in AUDIENCES else "everyone" for k in MAP_KEYS}

def _in_audience(db: Session, u: M.User, key: str) -> bool:
    if audience(db)[key] == "everyone": return True
    from .config_resolver import plan_of
    return bool(plan_of(db, u))

def closed_by(db: Session, u: M.User, key: str, side: str) -> str | None:
    """None = open. "admin" | "age" | "plan" | "you"."""
    from .adult import is_known_adult
    from .realtime import feature
    free = key in ALONE
    if not (free or feature(db, u, "travel", side)) or not feature(db, u, key, side): return "admin"
    if not free and not is_known_adult(u): return "age"
    if key in MAP_KEYS and not _in_audience(db, u, key): return "plan"
    if key in LAYERS and closed_by(db, u, "travelMap", side): return "admin"
    off = _off(u); return "you" if f"{side}.{key}" in off or (not free and f"{side}.travel" in off) else None

def may(db: Session, u: M.User, key: str, side: str) -> bool: return closed_by(db, u, key, side) is None

def _need(db: Session, u: M.User, key: str, side: str):
    if w := closed_by(db, u, key, side):
        if w == "age":
            from .adult import need_adult
            need_adult(u, "This is for people over 18")
        raise HTTPException(403, {"admin": "This isn't available right now", "age": "This is for people over 18", "plan": "This comes with a paid plan", "you": "You turned this off in Places and travel"}[w])


# ---------- places ----------
def _cell(lat: float, lng: float) -> tuple[int, int]: return math.floor(lat * 50), math.floor(lng * 50)

def km(a: float, b: float, c: float, d: float) -> float:
    from .routes_places import _km
    return _km(a, b, c, d)

def _site(p: TravelPlace) -> str:
    """A station's, bus stand's or airport's own site may lead to tickets: shown only with the booking links switch."""
    if p.site and p.kind in TRANSIT:
        from sqlalchemy.orm import object_session
        from .realtime import feature
        db = object_session(p); return p.site if db is not None and feature(db, None, "travelBookLinks") else ""
    return p.site

def _json(p: TravelPlace, d: float | None = None) -> dict:
    return {"id": p.id, "name": p.name, "kind": p.kind, "hours": p.hours, "phone": p.phone, "site": _site(p), "lat": p.lat, "lng": p.lng, **({} if d is None else {"km": round(d, 2)}), **({"more": p.more} if p.more else {})}

_DAYS = ("mo", "tu", "we", "th", "fr", "sa", "su")
def open_now(hours: str, now: tuple[int, int] | None = None) -> bool | None:
    """True / False only for hours written plainly ("24/7", "09:00-21:00", "Mo-Sa 09:00-21:00; Su off"). Anything else: None = not known. India time."""
    import datetime, re
    h = (hours or "").strip().lower()
    if not h: return None
    if h == "24/7": return True
    if now is None: t = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))); now = (t.weekday(), t.hour * 60 + t.minute)
    day, mins = now; prev = (day - 1) % 7; today: bool | None = None; spill = False      # spill: last night's hours that run past midnight
    for rule in (r.strip() for r in h.split(";") if r.strip()):
        m = re.fullmatch(r"(?:([a-z]{2}(?:\s*[-,]\s*[a-z]{2})*)\s+)?(off|closed|\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}(?:\s*,\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2})*)", rule)
        if not m: return None
        days = set(range(7))
        if m.group(1):
            days = set()
            for part in re.split(r"\s*,\s*", m.group(1)):
                ab = re.split(r"\s*-\s*", part)
                if any(x not in _DAYS for x in ab): return None
                a, b = _DAYS.index(ab[0]), _DAYS.index(ab[-1]); days |= {(a + i) % 7 for i in range((b - a) % 7 + 1)}
        shut = m.group(2) in ("off", "closed"); spans = []
        if not shut:
            for rng in m.group(2).split(","):
                (a1, a2), (b1, b2) = (x.strip().split(":") for x in rng.split("-")); spans.append((int(a1) * 60 + int(a2), int(b1) * 60 + int(b2)))
        if day in days: today = any((a <= mins < b) if a < b else mins >= a for a, b in spans)      # a later rule for the same day wins, as in the data's own rules
        if prev in days: spill = any(a > b and mins < b for a, b in spans)
    return True if spill else today

class Filter(BaseModel):
    km: float | None = None; open: bool = False; h24: bool = False; wheels: int | None = None; fuel: str | None = None; plug: str | None = None; rent: bool = False
    def any(self) -> bool: return bool(self.km or self.open or self.h24 or self.wheels or self.fuel or self.plug or self.rent)
    def fits(self, p: "TravelPlace") -> bool | None:
        """True = fits, False = doesn't, None = the file doesn't say (left out, and counted as "not known")."""
        m = p.more or {}; unknown = False
        if self.h24 and (p.hours or "").strip() != "24/7":
            if not p.hours: unknown = True
            else: return False
        if self.open:
            o = open_now(p.hours)
            if o is False: return False
            if o is None: unknown = True
        for want, got in ((self.wheels, m.get("wheels")), (self.fuel, m.get("fuel")), (self.plug, m.get("plugs"))):
            if want is None: continue
            if not got: unknown = True
            elif want not in got: return False
        if self.rent and not m.get("rent"): unknown = True
        return None if unknown else True

def near_filtered(db: Session, lat: float, lng: float, kinds: tuple, reach: float, f: Filter, n: int = 30) -> dict:
    """As near(), then the filter. Places the file says nothing about are not guessed: they are left out and counted."""
    reach = min(reach, f.km) if f.km else reach
    y, x = _cell(lat, lng); r = math.ceil(reach / 2)
    cells = [f"{a}:{b}" for a in range(y - r, y + r + 1) for b in range(x - r, x + r + 1)]
    dy, dx = TravelPlace.lat - lat, (TravelPlace.lng - lng) * math.cos(math.radians(lat))
    rows = [(km(lat, lng, p.lat, p.lng), p) for p in db.scalars(select(TravelPlace).where(TravelPlace.cell.in_(cells), TravelPlace.kind.in_(kinds)).order_by(dy * dy + dx * dx).limit(400))]
    rows = sorted(((d, p) for d, p in rows if d <= reach), key=lambda t: (t[0], t[1].name)); fit = [(d, p, f.fits(p)) for d, p in rows]
    return {"places": [_json(p, d) for d, p, ok in fit if ok][:n], "notKnown": sum(1 for *_, ok in fit if ok is None)}

def near(db: Session, lat: float, lng: float, kinds: tuple, reach: float, skip: str | None = None, n: int = SHOWN) -> list[dict]:
    """The nearest ones. Looks only in the squares around the place."""
    y, x = _cell(lat, lng); r = math.ceil(reach / 2)
    cells = [f"{a}:{b}" for a in range(y - r, y + r + 1) for b in range(x - r, x + r + 1)]
    dy, dx = TravelPlace.lat - lat, (TravelPlace.lng - lng) * math.cos(math.radians(lat))
    rows = db.scalars(select(TravelPlace).where(TravelPlace.cell.in_(cells), TravelPlace.kind.in_(kinds)).order_by(dy * dy + dx * dx).limit(n + 5))
    out = sorted(((km(lat, lng, p.lat, p.lng), p.name, p) for p in rows if p.id != skip), key=lambda t: t[:2])
    return [_json(p, d) for d, _, p in out if d <= reach][:n]

def find(db: Session, label: str, at: tuple[float, float] | None) -> TravelPlace | None:
    """The place a label names: the nearest of that name within 3 km; without a position only a name that exists once."""
    name = label.split(",")[0].strip()
    rows = list(db.scalars(select(TravelPlace).where(TravelPlace.name.in_({name, label.strip()})).limit(50))) if name else []
    if at is None: return rows[0] if len(rows) == 1 else None
    best = min(rows, key=lambda p: km(*at, p.lat, p.lng), default=None)
    return best if best and km(*at, best.lat, best.lng) <= 3 else None

def hidden_kinds(db: Session, u: M.User, sides: tuple = ("glow",)) -> set:
    """Kinds this person must not be given anywhere (search, saved city, trip stops): those of a group with its own switch (rental, chargers,
    night, public) that is closed for them on every side asked, unless another open part shows the same kind (vibeloop6, 14 Dec)."""
    open_for = lambda sw: any(may(db, u, sw, s) for s in sides)
    shown = {k for sw, ks in KINDS.items() if open_for(sw) for k in ks} | ({k for ks in NEAR.values() for k in ks} if open_for("travelNearMe") else set()) | {k for sw, _, ks in MORE.values() if open_for(sw) for k in ks}
    return {k for _, _, ks in MORE.values() for k in ks} - shown

def search(db: Session, u: M.User, q: str, n: int = 6) -> list[dict]:
    """For the place picker: imported places whose name begins like this."""
    q = " ".join(q.lower().split())
    if len(q) < 2 or not may(db, u, "travel", "glow"): return []
    if may(db, u, "travelStreets", "glow"):      # streets and areas by name, said in words: every place picker of the app and the Ads website asks here
        from .travel_search import lookup
        return [{"name": x["name"], "address": ", ".join(v for v in (x["what"], x["where"]) if v), "lat": x["lat"], "lng": x["lng"], "placeId": None, "source": "vibeloop"} for x in lookup(db, u, q, None, "glow", n)]
    rows = db.scalars(select(TravelPlace).where(func.lower(TravelPlace.name).startswith(q, autoescape=True), TravelPlace.kind.not_in({"area", *hidden_kinds(db, u), *(() if may(db, u, "travelStreets", "glow") else ("street",))})).order_by(TravelPlace.name).limit(n))
    return [{"name": p.name, "address": p.area, "lat": p.lat, "lng": p.lng, "placeId": None, "source": "vibeloop"} for p in rows]

def details(db: Session, u: M.User, label: str, at: tuple[float, float] | None, side: str) -> dict:
    """Everything this person may see about a place. exact = it is in the list; otherwise distances are from its area (about 1 km)."""
    p = find(db, label, at); spot = (p.lat, p.lng) if p else at; parts = []
    for k, kinds in KINDS.items():
        if spot and may(db, u, k, side) and (items := near(db, *spot, kinds, REACH.get(k, 2.0), p.id if p else None)): parts.append({"key": k, "title": PARTS[k], "items": items})
    about = None
    if p and p.about and may(db, u, "travelAbout", side): about = {"text": p.about, "url": p.about_url}
    elif p and may(db, u, "travelAbout", side) and (a := db.scalar(select(TravelPlace).where(TravelPlace.area == p.area, TravelPlace.kind == "area").limit(1))) and a.about: about = {"text": a.about, "url": a.about_url, "of": a.name}
    return {"place": {**_json(p), "area": p.area} if p else {"name": label, "area": ""}, "exact": bool(p), "about": about, "parts": parts, "canSave": may(db, u, "travelList", side), "street": bool(p) and may(db, u, "travelStreet", side),
            "source": __import__("app.map_shapes", fromlist=["x"]).CREDIT}


@router.get("/travel/post/{pid}")
def of_post(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The place of a Drop this person may see. 404 says nothing about why."""
    from .routes_feed import can_see
    from .routes_v6 import hidden_private
    from .serial import area, safe_place
    from .leaving import Blocked
    _need(db, u, "travel", "glow"); p = db.get(M.Post, pid)
    if not p or p.hidden or p.publish_at or not (label := safe_place(p.place)) or (p.author_id != u.id and Blocked(db, u.id).among({p.author_id})) or not can_see(db, p, u, None, hidden_private(db, u).load([p.author_id])):
        raise HTTPException(404, "No place")
    return details(db, u, label, area(p), "glow")

class SpotIn(BaseModel):
    name: str = Field(max_length=120); lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180)

@router.post("/travel/spot")
def of_spot(b: SpotIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A place someone sent in Hush, asked only when the person taps it. In the body, so no log holds it; rounded to its area here too; nothing is kept."""
    _need(db, u, "travel", "hush")
    return details(db, u, b.name, (round(b.lat, 2), round(b.lng, 2)), "hush")


# ---------- the person's own switches ----------
def _mine(db: Session, u: M.User) -> dict:
    off = _off(u); why = {s: {k: closed_by(db, u, k, s) for k in KEYS} for s in ("glow", "hush")}
    return {s: [{"key": k, "title": "Places and travel" if k == "travel" else PARTS[k], "on": f"{s}.{k}" not in off} for k in KEYS if k not in NOT_BUILT and why[s][k] in (None, "you")] for s in why}

@router.get("/travel/me")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _mine(db, u)   # a switch the admin closed isn't listed at all

class MineIn(BaseModel): side: Side; key: str; on: bool

@router.put("/travel/me")
def set_mine(b: MineIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.key not in KEYS: raise HTTPException(422, "Unknown switch")
    from .private_account import fresh_settings
    if b.on and closed_by(db, u, b.key, b.side) in ("admin", "age", "plan"): raise HTTPException(403, "This isn't available right now")
    fresh_settings(db, u); off = _off(u)   # the settings are read anew under the row lock: a change made meanwhile is kept
    name = f"{b.side}.{b.key}"
    off = off - {name} if b.on else off | {name}
    u.settings = {**(u.settings or {}), "travel": {"off": sorted(off)}}; db.commit()
    return _mine(db, u)


# ---------- travel list ----------
MAP_CITIES = 60
@router.get("/travel/map")
def the_map(side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What this person's map may show. The background is the one the admin chose for every map (settings / mapTiles); none chosen = no map."""
    _need(db, u, "travelMap", side)
    from .map_shapes import map_name, map_tiles
    from .realtime import feature
    # deep test 20 Dec: the middles come from the cached area list (no whole-table scan per open), and only the biggest MAP_CITIES areas are sent
    return {"tiles": map_tiles(db), "ground": "tiles" if map_tiles(db) is not None else ("drawn" if feature(db, u, "mapGround") is True else None), "mapName": map_name(db), "cities": [{**c, "lat": m[0], "lng": m[1]} for c in sorted(sorted(areas(db), key=lambda c: -c["places"])[:MAP_CITIES], key=lambda c: c["area"]) if (m := _AREAS.get("mid", {}).get(c["area"]))], "layers": [k for k in LAYERS if may(db, u, k, side)], "sendPlace": may(db, u, "travelSendPlace", "hush"),
            "googleLink": may(db, u, "travelGoogleLink", side),
            "offline": map_tiles(db) is not None and may(db, u, "travelOfflineMap", side),
            "near": ([{"key": k, "name": NEAR_NAMES[k]} for k in NEAR] if may(db, u, "travelNearMe", side) else []) + ([{"key": "road", "name": "Road alerts"}] if may(db, u, "travelRoadAlerts", side) else []),
            "more": [{"key": k, "name": name} for k, (sw, name, _) in MORE.items() if may(db, u, sw, side)],
            "filter": ({"wheels": list(WHEELS), "fuel": list(FUELS), "plugs": list(PLUGS)} if may(db, u, "travelFilter", side) else None), "emergency": may(db, u, "travelEmergency", side), "home": may(db, u, "travelHome", side), "tilt": may(db, u, "travelMap3d", side), **__import__("app.city3d", fromlist=["map_part"]).map_part(db, u, side), "reviews": may(db, u, "travelReviews", side),
            "drive": may(db, u, "travelRoadAlerts", side) and may(db, u, "travelDriveAlerts", side), "villages": may(db, u, "travelVillages", side), "streets": may(db, u, "travelStreets", side), "forYou": may(db, u, "travelForYou", side), "ask": may(db, u, "travelAsk", side), "history": may(db, u, "travelHistory", side), "picks": may(db, u, "travelPicks", side),
            "route": may(db, u, "travelRoute", side) and bool(__import__("app.trip_route", fromlist=["router_url"]).router_url(db)), "lines": may(db, u, "travelLines", side), "cost": may(db, u, "travelCost", side), "stops": __import__("app.realtime", fromlist=["feature"]).feature(db, u, "routeStops") is True, "go": may(db, u, "travelGo", side), "roadNotes": may(db, u, "travelRoadNotes", side), "local": may(db, u, "travelLocal", side),
            "suggest": [{"kind": k, "name": SUGGEST_KINDS[k]} for k in SUGGEST_KINDS] if may(db, u, "travelSuggest", side) else []}

# ---------- customer reviews of a place (owner 13 Dec 2026): the reviews table, type "place". One per person per place; staff hide them in Admin > Reviews. ----------
class PlaceReviewIn(BaseModel): rating: int = Field(ge=1, le=5); text: str = Field(default="", max_length=500); side: Side = "glow"
def _place(db: Session, pid: str) -> TravelPlace:
    p = db.get(TravelPlace, pid)
    if p is None: raise HTTPException(404, "Place not found")
    return p

@router.get("/travel/places/{pid}/reviews")
def place_reviews(pid: str, side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "travelMap", side); _need(db, u, "travelReviews", side); _place(db, pid)
    from . import routes_reviews as RV
    d = RV.summary(db, u, "place", pid); d["mine"] = next((i for i in d["items"] if i["author"] and i["author"]["id"] == u.id), None)
    return d

@router.post("/travel/places/{pid}/reviews")
def place_review(pid: str, b: PlaceReviewIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "travelMap", b.side); _need(db, u, "travelReviews", b.side); _place(db, pid)
    from . import routes_reviews as RV
    RV.may_write(db, u); r, new = RV.upsert(db, u, "place", pid, b.rating, b.text)
    audit(db, u.handle, "place.review" if new else "place.review.update", f"{r.id} {pid} {b.rating}"); db.commit()
    return RV.review_json(db, r)

OFFLINE = {"radiusKm": (8, 1, 25), "maxZoom": (14, 11, 16), "maxTiles": (800, 50, 3000)}   # default, least, most
OFFLINE_FROM = 10      # the widest level kept: the whole city on one screen

def offline_rules(db: Session) -> dict:
    """How much of a city one phone may keep (Admin Panel, Places and travel: settings / travelMapOffline). Out-of-range values fall back."""
    r = db.get(M.KV, ("settings", "travelMapOffline")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    return {k: v[k] if isinstance(v.get(k), int) and not isinstance(v.get(k), bool) and lo <= v[k] <= hi else d for k, (d, lo, hi) in OFFLINE.items()}

def _tile(lat: float, lng: float, z: int) -> tuple[int, int]:
    import math
    n = 2 ** z; la = math.radians(max(-85.0, min(85.0, lat)))
    return min(n - 1, max(0, int((lng + 180) / 360 * n))), min(n - 1, max(0, int((1 - math.asinh(math.tan(la)) / math.pi) / 2 * n)))

def offline_pack(lat: float, lng: float, rules: dict) -> dict:
    """The background pictures around a city centre: every level from the whole city down to street level, deepest levels dropped
    until the count fits the admin's limit. Never more than the limit, so one phone cannot flood the map provider."""
    import math
    dlat = rules["radiusKm"] / 111.0; dlng = rules["radiusKm"] / (111.0 * max(0.2, math.cos(math.radians(lat))))
    zooms = []
    for z in range(OFFLINE_FROM, rules["maxZoom"] + 1):
        x0, y0 = _tile(lat + dlat, lng - dlng, z); x1, y1 = _tile(lat - dlat, lng + dlng, z)
        zooms.append({"z": z, "x0": x0, "x1": x1, "y0": y0, "y1": y1, "n": (x1 - x0 + 1) * (y1 - y0 + 1)})
    while len(zooms) > 1 and sum(q["n"] for q in zooms) > rules["maxTiles"]: zooms.pop()
    if sum(q["n"] for q in zooms) > rules["maxTiles"]: zooms = []
    return {"zooms": zooms, "count": sum(q["n"] for q in zooms)}

@router.get("/travel/map/offline")
def map_offline(area: str = Query(min_length=1, max_length=80), side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What a phone may keep for one city: the picture list (as ranges) and the city's public places. Needs the map, the offline switch,
    and a map background chosen by the admin. Nothing about the person is stored: the server keeps no record of who saved what."""
    _need(db, u, "travelMap", side); _need(db, u, "travelOfflineMap", side)
    from .map_shapes import map_tiles
    tiles = map_tiles(db)
    if tiles is None: raise HTTPException(404, "The map background isn't set yet")
    mid = db.execute(select(func.avg(TravelPlace.lat), func.avg(TravelPlace.lng), func.count()).where(TravelPlace.area == area, TravelPlace.kind != "area")).one()
    if not mid[2]: raise HTTPException(404, "No such city")
    rules = offline_rules(db); pack = offline_pack(float(mid[0]), float(mid[1]), rules)
    if not pack["count"]: raise HTTPException(409, "This city is too large to save with the present limit")
    rows = db.execute(select(TravelPlace).where(TravelPlace.area == area, TravelPlace.kind.not_in({"area", *hidden_kinds(db, u, (side,))})).order_by(TravelPlace.name).limit(500)).scalars().all()
    return {"area": area, "tiles": tiles, "mid": {"lat": round(float(mid[0]), 4), "lng": round(float(mid[1]), 4)}, "radiusKm": rules["radiusKm"], **pack,
            "places": [{"id": p.id, "name": p.name, "kind": p.kind, "lat": p.lat, "lng": p.lng} for p in rows]}

PICKS_MAX = 30

def picks(db: Session) -> list[dict]:
    """The places staff pinned (settings / travelPicks): [{id, line}]. Anything that is not that shape is left out."""
    r = db.get(M.KV, ("settings", "travelPicks")); v = r.value if r is not None and isinstance(r.value, list) else []
    return [{"id": x["id"], "line": str(x.get("line") or "")[:120]} for x in v if isinstance(x, dict) and isinstance(x.get("id"), str)][:PICKS_MAX]

@router.get("/travel/map/picks")
def map_picks(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Staff picks near the middle of the map, nearest first. The point is used for this answer only. These are not advertisements."""
    _need(db, u, "travelMap", side); _need(db, u, "travelPicks", side)
    lines = {x["id"]: x["line"] for x in picks(db)}
    rows = db.scalars(select(TravelPlace).where(TravelPlace.id.in_(list(lines)))).all() if lines else []
    near_ = sorted(((km(lat, lng, p.lat, p.lng), p) for p in rows), key=lambda t: t[0])
    return {"label": "Picked by our team", "picks": [{**_json(p, d), "line": lines[p.id]} for d, p in near_ if d <= NEAR_KM][:5]}

@router.get("/travel/map/find")
def map_find(q: str = Query(min_length=2, max_length=60), side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A town or village by the start of its name, or by PIN code: India Post's open list (geo_india), only rows that have a point and are not demo rows.
    Nothing about the person is used or kept. The point only moves the map; the app never shows it as numbers."""
    _need(db, u, "travelMap", side); _need(db, u, "travelVillages", side)
    from .geo_india import GeoPin, GeoDistrict, GeoState, PIN
    q = " ".join(q.split()); base = select(GeoPin, GeoDistrict.name, GeoState.name).join(GeoDistrict, GeoDistrict.id == GeoPin.district_id, isouter=True).join(GeoState, GeoState.code == GeoPin.state_code, isouter=True).where(GeoPin.lat.is_not(None), GeoPin.demo.is_(False))
    rows = db.execute((base.where(GeoPin.pin == q) if PIN.match(q) else base.where(func.lower(GeoPin.office).startswith(q.lower(), autoescape=True)).order_by(GeoPin.office)).limit(12)).all()
    return {"found": [{"name": p.office, "district": d or "", "state": s or "", "pin": p.pin, "lat": p.lat, "lng": p.lng} for p, d, s in rows], "source": "India Post open data"}

@router.get("/travel/map/places")
def map_places(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), layer: str = Query("places", max_length=20), side: Side = "glow",
               km_: float | None = Query(None, alias="km", ge=0.5, le=25), open_: bool = Query(False, alias="open"), h24: bool = False, wheels: int | None = Query(None, ge=2, le=4),
               fuel: Literal["petrol", "diesel", "electric", "cng"] | None = None, plug: Literal["ccs2", "type2", "socket", "swap", "chademo"] | None = None, rent: bool = False,
               u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The places around the middle of the map, or one layer's stops. Only imported public places: never a person, never a live position."""
    _need(db, u, "travelMap", side)
    f = Filter(km=km_, open=open_, h24=h24, wheels=wheels, fuel=fuel, plug=plug, rent=rent)
    if f.any():
        _need(db, u, "travelFilter", side)
        if layer.startswith("near:") and layer[5:] in MORE: _need(db, u, MORE[layer[5:]][0], side); return near_filtered(db, lat, lng, MORE[layer[5:]][2], HELP_KM, f)
        if layer.startswith("near:") and layer[5:] in NEAR: _need(db, u, "travelNearMe", side); return near_filtered(db, lat, lng, NEAR[layer[5:]], HELP_KM, f)
        raise HTTPException(422, "The filter works on a Near me group")
    if layer.startswith("near:") and layer[5:] in MORE: _need(db, u, MORE[layer[5:]][0], side); return {"places": near(db, lat, lng, MORE[layer[5:]][2], HELP_KM if layer[5:] in ("rental", "charge") else NEAR_KM, n=30)}
    if layer == "places": kinds = tuple(k for key, ks in KINDS.items() if may(db, u, key, side) for k in ks)
    elif layer in LAYERS: _need(db, u, layer, side); kinds = LAYERS[layer]
    elif layer == "near:road": _need(db, u, "travelRoadAlerts", side); return {"places": near(db, lat, lng, ROAD, NEAR_KM, n=60)}
    elif layer.startswith("near:") and layer[5:] in NEAR:          # the point is used for this answer only: never saved, never shown to anyone
        _need(db, u, "travelNearMe", side); return {"places": near(db, lat, lng, NEAR[layer[5:]], NEAR_KM, n=30)}
    else: raise HTTPException(422, "Unknown layer")
    if layer == "places" and not kinds: return {"places": [], "noKinds": True}      # 29 Dec: every kind of place is off for this person; the app says that, not "no places here"
    return {"places": near(db, lat, lng, kinds, 10.0, n=60)}

def _save_json(s: TravelSave) -> dict: return {"id": s.id, "place": s.place, "area": s.area, "note": s.note, "budget": s.budget, "month": s.month, "visited": s.visited}

@router.get("/travel/list")
def saves(side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Who has something on the list can always see and remove it, also with the switch off."""
    items = [_save_json(s) for s in db.scalars(select(TravelSave).where(TravelSave.user_id == u.id).order_by(TravelSave.visited, TravelSave.at.desc()).limit(SAVES))]
    if not items: _need(db, u, "travelList", side)
    return {"items": items, "max": SAVES, "open": may(db, u, "travelList", side)}

class SaveIn(BaseModel):
    place: str = Field(min_length=2, max_length=120); area: str = Field("", max_length=60)

class EditIn(BaseModel):
    note: str | None = Field(None, max_length=300); budget: int | None = Field(None, ge=0, le=100_000_000)
    month: str | None = Field(None, pattern=r"^20\d\d-(0[1-9]|1[0-2])$"); visited: bool | None = None

@router.post("/travel/list")
def add_save(b: SaveIn, side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from sqlalchemy.exc import IntegrityError
    from .serial import no_coords
    _need(db, u, "travelList", side); name, area = no_coords(" ".join(b.place.split())), no_coords(" ".join(b.area.split()))
    if len(name) < 2: raise HTTPException(422, "Write a place")
    same = lambda: db.scalar(select(TravelSave).where(TravelSave.user_id == u.id, TravelSave.place == name, TravelSave.area == area))
    if s := same(): return _save_json(s)
    if (db.scalar(select(func.count()).select_from(TravelSave).where(TravelSave.user_id == u.id)) or 0) >= SAVES: raise HTTPException(409, f"Your list holds {SAVES} places. Remove one first.")
    s = TravelSave(user_id=u.id, place=name, area=area); db.add(s)
    try: db.commit()
    except IntegrityError: db.rollback(); s = same()   # two taps at once
    if not s: raise HTTPException(409, "Please try again")
    return _save_json(s)

def _own(db: Session, sid: str, u: M.User) -> TravelSave:
    s = db.get(TravelSave, sid)
    if not s or s.user_id != u.id: raise HTTPException(404, "Not found")
    return s

@router.patch("/travel/list/{sid}")
def edit_save(sid: str, b: EditIn, side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "travelList", side); s = _own(db, sid, u)
    for k, v in b.model_dump(exclude_unset=True).items():
        if v is None and k in ("note", "visited"): continue
        setattr(s, k, v)
    db.commit(); return _save_json(s)

@router.delete("/travel/list/{sid}")
def drop_save(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Taking something away works with every switch off."""
    db.delete(_own(db, sid, u)); db.commit(); return {"ok": True}


_AREAS: dict = {"at": 0, "rows": [], "mid": {}}
def areas(db: Session) -> list[dict]:
    """The areas and how many places each has. Only an import changes them: kept for a minute, and forgotten here at once after one."""
    if M.now_ms() - _AREAS["at"] > 60_000:
        rows = db.execute(select(TravelPlace.area, func.count(), func.avg(TravelPlace.lat), func.avg(TravelPlace.lng)).where(TravelPlace.kind.not_in(("area", "street")), TravelPlace.area != PEOPLE_AREA).group_by(TravelPlace.area).order_by(TravelPlace.area)).all()
        _AREAS.update(at=M.now_ms(), rows=[{"area": a, "places": n} for a, n, _la, _lo in rows], mid={a: (round(float(la or 0), 4), round(float(lo or 0), 4)) for a, _n, la, lo in rows})
    return _AREAS["rows"]

# ---------- staff ----------
class TravelSuggestion(Base):
    """A person's note to staff: a missing place (what=add) or a mistake on one (what=fix). Staff only read it; nothing shows on the map until a staff member says so."""
    __tablename__ = "travel_suggestions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("tsg"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE")); what: Mapped[str] = mapped_column(String(4)); place_id: Mapped[str] = mapped_column(String(24), default="")
    name: Mapped[str] = mapped_column(String(120), default=""); kind: Mapped[str] = mapped_column(String(20), default=""); lat: Mapped[float] = mapped_column(Float); lng: Mapped[float] = mapped_column(Float)
    note: Mapped[str] = mapped_column(String(300), default=""); state: Mapped[str] = mapped_column(String(8), default="new"); by: Mapped[str] = mapped_column(String(60), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (Index("ix_travel_suggestions_state_at", "state", "at"), Index("ix_travel_suggestions_user", "user_id", "state"))

SUGGEST_KINDS = {"shop": "Shop", "convenience": "Small shop", "tea_stall": "Tea stall", "restaurant": "Restaurant", "fuel": "Fuel", "atm": "ATM", "pharmacy": "Pharmacy", "hospital": "Hospital", "viewpoint": "Viewpoint"}
LIST_KINDS = {"repair": "Repairs", "tailor": "Tailor", "salon": "Salon", "laundry": "Laundry", "clothes": "Clothes", "home_shop": "Home and building", "classes": "Classes", "office": "Office"}      # offered only in the list of businesses, which shows them
PEOPLE_AREA = "Added by people"      # places staff accepted from people: kept apart, so a city's next file does not wipe them; never listed as a city
OPEN_MAX = 5                         # notes one person may have waiting

class SuggestIn(BaseModel):
    what: Literal["add", "fix"]; placeId: str = Field(default="", max_length=24); name: str = Field(default="", max_length=120); kind: str = Field(default="", max_length=20)
    lat: float = Field(ge=6, le=38); lng: float = Field(ge=68, le=98); note: str = Field(default="", max_length=300)

def _sg(s: TravelSuggestion) -> dict: return {"id": s.id, "what": s.what, "placeId": s.place_id, "name": s.name, "kind": s.kind, "note": s.note, "state": s.state, "at": s.at}

@router.post("/travel/map/suggest")
def suggest(b: SuggestIn, side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Add a missing place, or tell staff of a mistake. It goes to the staff desk only: no one else sees it, and the map changes only after a staff member accepts it."""
    _need(db, u, "travelMap", side); _need(db, u, "travelSuggest", side)
    name = " ".join(b.name.split()); note = " ".join(b.note.split())
    if b.what == "add":
        if len(name) < 2 or b.kind not in {**SUGGEST_KINDS, **LIST_KINDS}: raise HTTPException(422, "Give the place's name and what kind of place it is")
    else:
        p = _place(db, b.placeId); name = p.name
        if len(note) < 5: raise HTTPException(422, "Say what is wrong, in a few words")
    if db.scalar(select(func.count()).select_from(TravelSuggestion).where(TravelSuggestion.user_id == u.id, TravelSuggestion.state == "new")) >= OPEN_MAX:
        raise HTTPException(429, "Your earlier notes are still being checked. Please wait for those.")
    s = TravelSuggestion(user_id=u.id, what=b.what, place_id=b.placeId if b.what == "fix" else "", name=name, kind=b.kind if b.what == "add" else "", lat=round(b.lat, 5), lng=round(b.lng, 5), note=note)
    db.add(s); db.commit(); return _sg(s)

@router.get("/travel/map/suggest")
def my_suggestions(side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "travelMap", side); _need(db, u, "travelSuggest", side)
    return {"mine": [_sg(s) for s in db.scalars(select(TravelSuggestion).where(TravelSuggestion.user_id == u.id).order_by(TravelSuggestion.at.desc()).limit(20))]}

@router.get("/admin/travel/suggestions")
def desk(state: Literal["new", "shown", "refused"] = "new", a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """The staff desk. The sender is not named here: staff judge the place, not the person."""
    rows = list(db.scalars(select(TravelSuggestion).where(TravelSuggestion.state == state).order_by(TravelSuggestion.at).limit(100)))
    return {"items": [{**_sg(s), "lat": s.lat, "lng": s.lng, "by": s.by} for s in rows], "waiting": db.scalar(select(func.count()).select_from(TravelSuggestion).where(TravelSuggestion.state == "new"))}

class DecideIn(BaseModel): ok: bool

@router.put("/admin/travel/suggestions/{sid}")
def decide(sid: str, b: DecideIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Accept: a new place goes on the map (area "Added by people"); a mistake is marked as dealt with, and staff correct the place's file themselves. Refuse: nothing changes."""
    s = db.get(TravelSuggestion, sid)
    if not s or s.state != "new": raise HTTPException(404, "No such note waiting")
    if b.ok and s.what == "add":
        db.merge(TravelPlace(id=("p" + s.id.replace("_", ""))[-24:], area=PEOPLE_AREA, name=s.name, kind=s.kind, cell="{}:{}".format(*_cell(s.lat, s.lng)), lat=s.lat, lng=s.lng, at=M.now_ms()))
    s.state = "shown" if b.ok else "refused"; s.by = a.handle; s.decided_at = M.now_ms()
    audit(db, a.handle, "travel.suggestion", f"{s.what} {s.name[:60]}: {s.state}"); db.commit(); return {"ok": True, "state": s.state}

@router.get("/admin/travel")
def overview(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .config_resolver import resolve
    f = resolve(db, None)["features"]
    rows = db.execute(select(TravelPlace.area, func.count(), func.max(TravelPlace.at)).where(TravelPlace.kind != "area").group_by(TravelPlace.area).order_by(TravelPlace.area)).all()
    return {"switches": [{"key": k, "title": "Everything" if k == "travel" else PARTS[k], "on": f.get(k) is True, "glow": f.get(f"glow.{k}") is not False, "hush": f.get(f"hush.{k}") is not False, "built": k not in NOT_BUILT} for k in KEYS],
            "areas": [{"area": x, "places": n, "at": t} for x, n, t in rows], "starter": "Fort Kochi", "audience": audience(db), "audiences": list(AUDIENCES), "offline": offline_rules(db), "offlineLimits": {k: [lo, hi] for k, (_d, lo, hi) in OFFLINE.items()}}

class SwitchIn(BaseModel): key: str; side: Side | None = None; on: bool

def _set(db: Session, layer: str, name: str, on: bool | None, a: M.User):
    """Through the one place that saves settings: its lock, checks, history, undo and audit log. on None = take the switch out, so it is as for everybody."""
    from .config_resolver import USER_NS
    from .routes_config import save_layer
    from .settings_guard import hold_settings
    hold_settings(db); ns, key = (USER_NS, layer[5:]) if layer.startswith("user:") else ("config", layer)
    row = db.get(M.KV, (ns, key), populate_existing=True); v = dict(row.value) if row and isinstance(row.value, dict) else {}
    f = {k: x for k, x in (v.get("features") or {}).items() if k != name}
    if on is not None: f[name] = on
    save_layer(db, a, layer, {**v, "features": f})

@router.put("/admin/travel/switch")
def switch(b: SwitchIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """All of India. One state, city, plan or language: the config layers; a share of people, a hold or a timetable: the feature registry. Same switches, no second system."""
    if b.key not in KEYS: raise HTTPException(422, "Unknown switch")
    _set(db, "base", f"{b.side}.{b.key}" if b.side else b.key, b.on, a); return overview(a, db)

class AudienceIn(BaseModel): key: str; who: Literal["everyone", "paid"]

@router.put("/admin/travel/audience")
def set_audience(b: AudienceIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if b.key not in MAP_KEYS: raise HTTPException(422, "Unknown switch")
    v = {**audience(db), b.key: b.who}; db.merge(M.KV(ns="settings", key="travelMapAudience", value=v))
    audit(db, a.handle, "travel.audience", f"{b.key}: {b.who}"); db.commit(); return overview(a, db)

class OfflineIn(BaseModel): radiusKm: int = Field(ge=1, le=25); maxZoom: int = Field(ge=11, le=16); maxTiles: int = Field(ge=50, le=3000)

@router.put("/admin/travel/offline")
def set_offline(b: OfflineIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """How big a saved city map may be. The switch itself is travelOfflineMap, with the other map switches."""
    db.merge(M.KV(ns="settings", key="travelMapOffline", value=b.model_dump()))
    audit(db, a.handle, "travel.offline", f"{b.radiusKm} km, level {b.maxZoom}, {b.maxTiles} pictures"); db.commit(); return overview(a, db)

class PickIn(BaseModel): name: str = Field(min_length=2, max_length=120); area: str = Field(min_length=1, max_length=60); line: str = Field(default="", max_length=120)

def _picks_view(db: Session) -> dict:
    cur = picks(db); rows = {p.id: p for p in db.scalars(select(TravelPlace).where(TravelPlace.id.in_([x["id"] for x in cur])))} if cur else {}
    return {"picks": [{"id": x["id"], "line": x["line"], "name": rows[x["id"]].name if x["id"] in rows else "", "area": rows[x["id"]].area if x["id"] in rows else "", "gone": x["id"] not in rows} for x in cur], "max": PICKS_MAX}

@router.get("/admin/travel/picks")
def admin_picks(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _picks_view(db)

@router.post("/admin/travel/picks")
def add_pick(b: PickIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Pin one imported place by its exact name and city. A place that left the file shows as gone and is simply not shown to people."""
    rows = list(db.scalars(select(TravelPlace).where(TravelPlace.name == b.name.strip(), TravelPlace.area == b.area.strip(), TravelPlace.kind != "area").limit(2)))
    if len(rows) != 1: raise HTTPException(404 if not rows else 409, "No place of that name in that city" if not rows else "More than one place has that name in that city")
    cur = [x for x in picks(db) if x["id"] != rows[0].id]
    if len(cur) >= PICKS_MAX: raise HTTPException(409, f"{PICKS_MAX} picks at most. Remove one first.")
    db.merge(M.KV(ns="settings", key="travelPicks", value=[*cur, {"id": rows[0].id, "line": " ".join(b.line.split())}]))
    audit(db, a.handle, "travel.pick", f"{b.area}: {b.name[:60]}"); db.commit(); return _picks_view(db)

@router.delete("/admin/travel/picks")
def drop_pick(id: str = Query(min_length=1, max_length=24), a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    db.merge(M.KV(ns="settings", key="travelPicks", value=[x for x in picks(db) if x["id"] != id])); audit(db, a.handle, "travel.pick.remove", id); db.commit(); return _picks_view(db)

class CloseIn(BaseModel): userId: str = Field(min_length=2, max_length=40, pattern=r"^\w+$"); closed: bool

@router.put("/admin/travel/account")
def account(b: CloseIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """One account: closed, or as everybody else again. It can't open what is off for all."""
    _set(db, "user:" + b.userId, "travel", False if b.closed else None, a)
    return {"userId": b.userId, "closed": b.closed}

class MoreIn(BaseModel):
    """Only what the shop or the open data gave. Nothing here is ever filled in by us."""
    wheels: list[Literal[2, 3, 4]] = Field(default_factory=list, max_length=3); fuel: list[Literal["petrol", "diesel", "electric", "cng"]] = Field(default_factory=list, max_length=4)
    plugs: list[Literal["ccs2", "type2", "socket", "swap", "chademo"]] = Field(default_factory=list, max_length=5); rent: str = Field("", max_length=60)
    fee: Literal["", "yes", "no"] = ""; spaces: int = Field(0, ge=0, le=100_000)      # parking: only where the data says it
    part: str = Field("", max_length=60)      # the part of the town a street or place is in, only as the open data has it (15 Dec)
    road: str = Field("", max_length=80); floor: str = Field("", max_length=20)
class PlaceIn(BaseModel):
    more: MoreIn | None = None
    id: str = Field(min_length=2, max_length=24, pattern=r"^[\w:-]+$"); name: str = Field(min_length=1, max_length=120); kind: str
    lat: float = Field(ge=6, le=38); lng: float = Field(ge=68, le=98)   # India
    hours: str = Field("", max_length=120); phone: str = Field("", max_length=40); site: str = Field("", max_length=200, pattern=r"^(https?://.*)?$")
    about: str = Field("", max_length=500); about_url: str = Field("", max_length=200, pattern=r"^(https://.*)?$")

class FileIn(BaseModel): area: str = Field(min_length=2, max_length=60); places: list[PlaceIn] = Field(min_length=1, max_length=5_000)   # about what fits in one request (1 MB)

def _load(db: Session, f: FileIn, fresh: bool = True) -> int:   # fresh=False adds a second file of the same area (host loader)
    if bad := {p.kind for p in f.places} - ALL_KINDS - {"area"}: raise HTTPException(422, f"Unknown kind: {', '.join(sorted(bad))[:100]}")
    away = set(db.scalars(select(M.KV.key).where(M.KV.ns == "bizhidden")))      # all_business: staff took these out of the map for good
    rows = {p.id: p for p in f.places if p.id not in away}; now = M.now_ms()
    ids = list(rows)
    for i in range(0, len(ids), 500):   # an id that came with another area's file moves here
        db.execute(delete(TravelPlace).where(TravelPlace.id.in_(ids[i:i + 500])))
    if fresh: db.execute(delete(TravelPlace).where(TravelPlace.area == f.area))
    db.flush()
    db.add_all(TravelPlace(**p.model_dump(exclude={"more"}), more={k: v for k, v in (p.more.model_dump() if p.more else {}).items() if v}, area=f.area, cell="{}:{}".format(*_cell(p.lat, p.lng)), at=now) for p in rows.values())
    return len(rows)

@router.post("/admin/travel/places")
def load(b: FileIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A new file replaces the area's old one, whole."""
    n = _load(db, b); audit(db, a.handle, "travel.places", f"{b.area}: {n}"); db.commit(); _AREAS["at"] = 0; return overview(a, db)

@router.post("/admin/travel/starter")
def starter(a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    n = _load(db, FileIn(**json.loads(STARTER.read_text()))); audit(db, a.handle, "travel.places", f"Fort Kochi: {n}"); db.commit(); _AREAS["at"] = 0; return overview(a, db)

@router.delete("/admin/travel/places")
def unload(area: str = Query(min_length=2, max_length=60), a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    n = db.execute(delete(TravelPlace).where(TravelPlace.area == area)).rowcount
    audit(db, a.handle, "travel.places.remove", f"{area}: {n}"); db.commit(); _AREAS["at"] = 0; return overview(a, db)


# Emergency page (owner 14 Dec 2026, TRAVEL_14DEC 6). The seven numbers are also kept inside the app, so the page works with no network.
_NUM = __import__("re").compile(r"^\d{3,11}$")
def state_numbers(db: Session) -> dict:
    r = db.get(M.KV, ("settings", "travelEmergency")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    return {s: [x for x in rows if isinstance(x, dict) and _NUM.match(str(x.get("n", ""))) and x.get("name")][:12] for s, rows in v.items() if isinstance(rows, list)}

@router.get("/travel/emergency")
def emergency(lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), state: str = Query("", max_length=4), side: Side = "glow",
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The numbers, the state's own numbers, and the nearest hospital and police when the person gave a point. The point is used for this answer only: never saved."""
    _need(db, u, "travelEmergency", side)
    out = {"numbers": EMERGENCY, "state": state_numbers(db).get(state.upper(), []) if state else [], "hospitals": [], "police": [], "sendPlace": may(db, u, "travelSendPlace", "hush")}
    if lat is not None and lng is not None:
        if not state:      # the nearest post office in the imported list names the state; nothing is kept
            from .geo_india import GeoPin
            dy, dx = GeoPin.lat - lat, (GeoPin.lng - lng) * math.cos(math.radians(lat))
            st = db.scalar(select(GeoPin.state_code).where(GeoPin.lat.between(lat - 0.5, lat + 0.5), GeoPin.lng.between(lng - 0.5, lng + 0.5), GeoPin.demo.is_(False)).order_by(dy * dy + dx * dx).limit(1))
            out["state"] = state_numbers(db).get(st or "", [])
        out["hospitals"] = near(db, lat, lng, ("hospital",), HELP_KM, n=3); out["police"] = near(db, lat, lng, ("police",), HELP_KM, n=3)
    return out

class NumberIn(BaseModel): n: str = Field(pattern=r"^\d{3,11}$"); name: str = Field(min_length=2, max_length=40)
class StateNumbersIn(BaseModel): state: str = Field(pattern=r"^[A-Za-z]{2,4}$"); numbers: list[NumberIn] = Field(max_length=12)

@router.get("/admin/travel/emergency")
def admin_emergency(a: M.User = Depends(READ), db: Session = Depends(get_db)): return {"numbers": EMERGENCY, "states": state_numbers(db)}

@router.put("/admin/travel/emergency")
def set_emergency(b: StateNumbersIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A state's own numbers, shown under the seven national ones. An empty list removes the state's. The national seven are not edited here."""
    v = state_numbers(db); st = b.state.upper()
    if b.numbers: v[st] = [x.model_dump() for x in b.numbers]
    else: v.pop(st, None)
    db.merge(M.KV(ns="settings", key="travelEmergency", value=v)); audit(db, a.handle, "travel.emergency", f"{st}: {len(b.numbers)} numbers"); db.commit()
    return {"numbers": EMERGENCY, "states": v}


# Travel home (owner 14 Dec 2026, TRAVEL_14DEC 1): big buttons for what is open, and All India > state > district > town. Never asks for the person's place.
HOME = (("map", "travelMap", "Map"), ("fuel", "travelNearMe", "Petrol"), ("health", "travelNearMe", "Hospital and pharmacy"), ("food", "travelNearMe", "Food"), ("views", "travelNearMe", "Tourist spots"),
        ("rental", "travelRental", "Vehicle rental"), ("charge", "travelChargers", "EV charging"), ("public", "travelPublic", "Public spots"), ("fit", "travelFit", "Gyms, pools and play areas"), ("pets", "travelPets", "Pets"), ("parking", "travelParking", "Parking"), ("night", "travelNight", "Night places"),
        ("travelBus", "travelBus", "Buses"), ("travelMetro", "travelMetro", "Metro and rail"), ("emergency", "travelEmergency", "Emergency help"), ("local", "travelLocal", "Local guide"), ("cost", "travelCost", "Trip cost"), ("go", "travelGo", "Ways to go"), ("list", "travelList", "Travel list"), ("trips", "travelTrips", "Trips"), ("drive", "travelDriveAlerts", "Road and speed alerts"))

def _listed(db: Session, u: M.User) -> list[dict]:
    """Stays, tours and parking of businesses, and one's own requests (mobility.py; each its own switch, OFF)."""
    from .mobility import ASK, LIST, on
    return [{"key": k, "name": n} for k, sw, n in (("listings", LIST, "Stays, tours and parking"), ("requests", ASK, "My travel requests")) if on(db, u, sw)]

@router.get("/travel/home")
def home(side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "travelHome", side)
    from .map_shapes import map_name
    mapped = may(db, u, "travelMap", side)
    return {"mapName": map_name(db), "buttons": [{"key": k, "name": n} for k, sw, n in HOME if may(db, u, sw, side) and (mapped or k in ("emergency", "local", "cost", "list", "trips")) and (k != "drive" or may(db, u, "travelRoadAlerts", side))] + _listed(db, u),
            "search": mapped and may(db, u, "travelVillages", side), "streets": mapped and may(db, u, "travelStreets", side), "forYou": mapped and may(db, u, "travelForYou", side), "ask": mapped and may(db, u, "travelAsk", side), "cities": sorted(sorted(areas(db), key=lambda c: -c["places"])[:MAP_CITIES], key=lambda c: c["area"]) if mapped else []}

@router.get("/travel/browse")
def browse(state: str = Query("", max_length=4), district: str = Query("", max_length=90), side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """All India > state > district > town, from the lists the admin imported (geo_india). Demo rows are never listed. A town carries a point only to move the map."""
    _need(db, u, "travelHome", side); _need(db, u, "travelMap", side)
    from .geo_india import GeoDistrict, GeoPin, GeoState
    if district:
        d = db.get(GeoDistrict, district)
        if d is None or d.demo: raise HTTPException(404, "District not found")
        rows = db.scalars(select(GeoPin).where(GeoPin.district_id == district, GeoPin.lat.is_not(None), GeoPin.demo.is_(False)).order_by(GeoPin.office).limit(300)).all()
        return {"level": "towns", "district": d.name, "items": [{"name": p.office, "pin": p.pin, "lat": p.lat, "lng": p.lng} for p in rows], "source": "India Post open data"}
    if state:
        s = db.get(GeoState, state.upper())
        if s is None: raise HTTPException(404, "State not found")
        return {"level": "districts", "state": s.name, "items": [{"id": d.id, "name": d.name} for d in db.scalars(select(GeoDistrict).where(GeoDistrict.state_code == s.code, GeoDistrict.demo.is_(False)).order_by(GeoDistrict.name))]}
    return {"level": "states", "items": [{"code": s.code, "name": s.name} for s in db.scalars(select(GeoState).order_by(GeoState.name))]}
