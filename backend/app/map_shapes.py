"""Map areas for zones (owner, 13 Dec): an admin draws a circle (centre + km), a polygon or a hexagon on the map and it becomes
part of a zone, so everything a zone already carries (switches, limits, festivals, ads zones) applies inside the drawn area.
One engine: there is no second set of location switches. features.mapZones is OFF by default; while it is off a drawn area is kept
but changes nothing.

Who is inside: the PIN code a person saved on their profile, through that PIN's post-office location (geo_pincodes.lat/lng, India
Post's open directory). No live position and no ads-consent point is used for settings (purpose limitation, see ad_location.py)."""
import math
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("mapZones", False)
META["mapZones"] = ("core", "vibeloop5", "normal", [])

LAT = (6.0, 37.6); LNG = (68.0, 97.5)      # India's bounding box, islands included
MAX_KM = 500.0; MAX_POINTS = 60; MAX_SHAPES = 20
TYPES = ("circle", "hexagon", "polygon")


def _num(x) -> bool: return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
def in_india(lat, lng) -> bool: return _num(lat) and _num(lng) and LAT[0] <= lat <= LAT[1] and LNG[0] <= lng <= LNG[1]


def km_between(a_lat: float, a_lng: float, b_lat: float, b_lng: float) -> float:
    p, q = math.radians(a_lat), math.radians(b_lat); d = q - p; e = math.radians(b_lng - a_lng)
    h = math.sin(d / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(e / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(h)))


def hexagon_points(lat: float, lng: float, km: float) -> list[list[float]]:
    """The six corners of a regular hexagon whose corners are km from the centre (flat top)."""
    out = []
    for i in range(6):
        a = math.radians(60 * i)
        out.append([round(lat + (km * math.sin(a)) / 111.32, 6), round(lng + (km * math.cos(a)) / (111.32 * max(0.2, math.cos(math.radians(lat)))), 6)])
    return out


def points_of(s: dict) -> list[list[float]]: return hexagon_points(s["lat"], s["lng"], s["km"]) if s["type"] == "hexagon" else s["points"]


def validate(s) -> str | None:
    """None when the shape is good, else the words for the admin."""
    if not isinstance(s, dict) or s.get("type") not in TYPES: return "a shape is a circle, a hexagon or a polygon"
    if s["type"] in ("circle", "hexagon"):
        if not in_india(s.get("lat"), s.get("lng")): return "the centre must be inside India"
        if not _num(s.get("km")) or not 0.1 <= s["km"] <= MAX_KM: return f"the size is 0.1 to {int(MAX_KM)} km"
        return None
    pts = s.get("points")
    if not isinstance(pts, list) or not 3 <= len(pts) <= MAX_POINTS: return f"a polygon has 3 to {MAX_POINTS} corners"
    if any(not isinstance(p, (list, tuple)) or len(p) != 2 or not in_india(p[0], p[1]) for p in pts): return "every corner must be inside India"
    if area_km2(s) < 0.01: return "the polygon has no area"
    return None


def area_km2(s: dict) -> float:
    if s["type"] == "circle": return math.pi * s["km"] ** 2
    pts = points_of(s); lat0 = sum(p[0] for p in pts) / len(pts); kx = 111.32 * math.cos(math.radians(lat0))
    xy = [(p[1] * kx, p[0] * 111.32) for p in pts]
    return abs(sum(xy[i][0] * xy[(i + 1) % len(xy)][1] - xy[(i + 1) % len(xy)][0] * xy[i][1] for i in range(len(xy)))) / 2


def contains(s: dict, lat: float, lng: float) -> bool:
    if s["type"] == "circle": return km_between(s["lat"], s["lng"], lat, lng) <= s["km"]
    pts = points_of(s); inside = False; j = len(pts) - 1
    for i in range(len(pts)):       # ray casting; lat = y, lng = x
        yi, xi = pts[i]; yj, xj = pts[j]
        if (yi > lat) != (yj > lat) and lng < (xj - xi) * (lat - yi) / (yj - yi) + xi: inside = not inside
        j = i
    return inside


def pick(zs: dict, lat: float, lng: float) -> str | None:
    """The zone whose drawn area holds the point; the smallest area wins, so a sub-zone inside a bigger one is chosen."""
    best, size = None, None
    for k, z in zs.items():
        for s in (z.get("shapes") or []):
            if validate(s) is None and contains(s, lat, lng):
                a = area_km2(s)
                if size is None or a < size: best, size = k, a
    return best


def is_on(layers: dict) -> bool: return bool(((layers.get("base") or {}).get("features") or {}).get("mapZones"))
def any_shapes(zs: dict) -> bool: return any(z.get("shapes") for z in zs.values())


def pin_point(db: Session, pin: str) -> tuple[float, float] | None:
    """Where a PIN code's post office is, when the directory was imported with locations."""
    from .geo_india import GeoPin
    r = db.get(GeoPin, pin) if pin and len(pin) == 6 and pin.isdigit() else None
    return (r.lat, r.lng) if r is not None and r.lat is not None and r.lng is not None else None


_TILE = __import__("re").compile(r"^https://[^\s\"'<>]{4,280}$")
def map_tiles(db: Session) -> dict | None:
    """The map background the admin chose (Admin Panel, Map and location: settings / mapTiles), for the Ads website's area picker.
    Only while it is switched on and the address is https and names the tile; else None and the picker shows its plain grid."""
    r = db.get(__import__("app.models", fromlist=["KV"]).KV, ("settings", "mapTiles")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    url = str(v.get("url") or "").strip()
    if v.get("on") is not True or not _TILE.match(url) or any(t not in url for t in ("{z}", "{x}", "{y}")): return None
    return {"url": url, "credit": shown_credit(str(v.get("credit") or "")[:120]), "name": _name(v)}

MAP_NAME = "VibeMap"
CREDIT = "Map data credits: loopvib.com/licences"      # owner 27 Dec: no other map's name on our screens. The licence (ODbL) still wants the makers named: they are, on that page of ours, one tap away
def shown_credit(s: str) -> str:
    """A credit line as people see it: one that names the free map data points to our licence page instead. Any other provider's line stays as its terms ask."""
    return CREDIT if "openstreetmap" in s.lower() else s
def _name(v: dict) -> str: return " ".join(str(v.get("name") or "").split())[:24] or MAP_NAME
def map_name(db: Session) -> str:
    """The map's own name on every map in the app, the Admin Panel and the Ads website (owner 14 Dec 2026): settings / mapTiles / name, else VibeMap.
    The way to the map data's credit is a licence duty: it stays one tap away behind the small "i" and has no switch."""
    r = db.get(__import__("app.models", fromlist=["KV"]).KV, ("settings", "mapTiles")); return _name(r.value if r is not None and isinstance(r.value, dict) else {})
