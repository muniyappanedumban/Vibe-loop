#!/usr/bin/env python3
"""OpenStreetMap extract -> place files for Admin > Places and travel (POST /admin/travel/places).

Owner yes 14 Dec 2026 (TRAVEL_14DEC): free open data only. This reads an extract the operator downloaded, keeps only the kinds
the app shows, and writes one file per town (the loader replaces a town's places with its file, 5,000 at most).
Nothing is invented: a detail the data doesn't carry is left out, and the app then says "not known".

    python3 scripts/osm_places.py make  <extract.osm | .osm.bz2 | .osm.gz | .osm.pbf>  <out-folder>  [--date 2026-12-14]
    python3 scripts/osm_places.py load  <out-folder>  --api http://127.0.0.1:8787      (token: env TRAVEL_ADMIN_TOKEN; never a production address without the owner)

.pbf needs the pyosmium package (not installed by this script). The plain .osm reader keeps every point in memory: small extracts only.
The out-folder is data, not code: keep it out of git. Credit that must travel with the data: (c) OpenStreetMap contributors, ODbL 1.0.
"""
from __future__ import annotations
import bz2, gzip, json, math, os, re, sys
from collections import defaultdict

CREDIT = "© OpenStreetMap contributors (ODbL 1.0)"
PER_FILE = 5000


def one_of_each(ps):
    """The same place twice (a node and a way, or two extracts): one name, one kind, one spot to 11 m = one pin. The first stays."""
    seen: set = set(); out = []
    for p in ps:
        k = (p["name"].strip().lower(), p["kind"], round(p["lat"], 4), round(p["lng"], 4))
        if k not in seen: seen.add(k); out.append(p)
    return out
INDIA = (6.0, 38.0, 68.0, 98.0)
TOWN_KM = {"city": 30.0, "town": 15.0, "village": 6.0}      # how far a place may be from the town it is filed under

AMENITY = {"restaurant", "cafe", "fast_food", "hospital", "clinic", "pharmacy", "police", "fuel", "charging_station", "atm", "bank", "toilets", "drinking_water", "library",
           "community_centre", "car_rental", "motorcycle_rental", "bicycle_rental", "bar", "pub", "nightclub", "bus_station", "ferry_terminal", "marketplace", "veterinary", "parking"}
TOURISM = {"attraction", "museum", "gallery", "viewpoint", "hotel", "guest_house", "hostel"}
ROADS = {"trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "pedestrian", "service"}      # only ways with a name of their own
PARTS = {"suburb": 4.0, "neighbourhood": 1.5, "quarter": 2.0}      # km: how far a street may be from the middle of the part of town it is filed under
SAME_STREET_KM = 2.0
SHOP = {"supermarket", "convenience", "mall", "pet", "pet_grooming"}
# Business list (owner 16 Dec, Growth 05): every lawful kind. Several words of the map become one kind of the app. Not here, so never listed: alcohol, tobacco, weapons, betting, adult shops, offices of the state, parties and faiths
BUSINESS = {
    "amenity": {"school": "school", "kindergarten": "school", "college": "college", "university": "college", "language_school": "classes", "music_school": "classes", "driving_school": "classes", "training": "classes", "prep_school": "classes", "dentist": "clinic", "doctors": "clinic"},
    "shop": {"car_repair": "repair", "motorcycle_repair": "repair", "bicycle": "repair", "tyres": "repair", "car_parts": "repair", "motorcycle": "vehicle_shop", "car": "vehicle_shop", "hairdresser": "salon", "beauty": "salon", "cosmetics": "salon", "massage": "salon", "laundry": "laundry", "dry_cleaning": "laundry",
             "tailor": "tailor", "clothes": "clothes", "shoes": "clothes", "boutique": "clothes", "fashion": "clothes", "fabric": "clothes", "bag": "clothes", "jewelry": "jewellery", "electronics": "electronics", "mobile_phone": "electronics", "computer": "electronics", "appliance": "electronics",
             "hardware": "home_shop", "doityourself": "home_shop", "furniture": "home_shop", "paint": "home_shop", "houseware": "home_shop", "electrical": "home_shop", "tiles": "home_shop", "books": "books", "stationery": "books", "copyshop": "books",
             "bakery": "bakery", "confectionery": "bakery", "sweets": "bakery", "pastry": "bakery", "travel_agency": "travel_office", "chemist": "pharmacy", "medical_supply": "shop", "optician": "shop", "department_store": "shop", "general": "shop", "variety_store": "shop", "greengrocer": "shop", "butcher": "shop",
             "seafood": "shop", "dairy": "shop", "florist": "shop", "gift": "shop", "toys": "shop", "sports": "shop", "agrarian": "shop", "photo": "shop", "kiosk": "shop", "tea": "shop", "farm": "shop", "yes": "shop"},
    "craft": {"tailor": "tailor", "dressmaker": "tailor", "electronics_repair": "repair", "electrician": "home_work", "plumber": "home_work", "carpenter": "home_work", "painter": "home_work", "hvac": "home_work", "builder": "home_work", "photographer": "office", "printer": "books", "jeweller": "jewellery"},
    "office": {"it": "it_office", "software": "it_office", "lawyer": "office", "accountant": "office", "tax_advisor": "office", "architect": "office", "engineer": "office", "estate_agent": "office", "insurance": "office", "financial": "office", "employment_agency": "office", "consulting": "office", "company": "office",
               "coworking": "office", "advertising_agency": "office", "logistics": "office", "courier": "office", "notary": "office", "travel_agent": "travel_office"}}
NO_NAME = {"fuel": "Fuel station", "charging_station": "Charging station", "atm": "ATM", "toilets": "Public toilet", "drinking_water": "Drinking water", "speed_camera": "Speed camera",
           "speed_breaker": "Speed breaker", "toll": "Toll gate", "police": "Police", "parking": "Parking"}      # these are useful without a name; every other kind needs one
# what matters most stays when a town has more than one file can hold
RANK = ["hospital", "police", "fuel", "charging_station", "pharmacy", "clinic", "veterinary", "station", "metro", "bus_station", "aerodrome", "car_rental", "motorcycle_rental", "scooter_rental", "bicycle_rental",
        "attraction", "museum", "viewpoint", "hotel", "atm", "bank", "restaurant"]      # kinds not named here come after, streets last of all

def kind_of(t: dict) -> str | None:
    """The app's kind for one map object, or None when the app has no use for it."""
    a = t.get("amenity")
    if a == "motorcycle_rental" and "scooter" in (t.get("rental") or ""): return "scooter_rental"
    if a == "parking" and (t.get("access") in ("private", "no", "residents", "employees", "permit") or t.get("parking") == "street_side"): return None
    if a in AMENITY: return a
    if t.get("tourism") in TOURISM: return t["tourism"]
    if t.get("shop") in SHOP: return t["shop"]
    if t.get("access") not in ("private", "no") and (b := next((m[t[k]] for k, m in BUSINESS.items() if t.get(k) in m), None)): return b
    if t.get("leisure") in ("fitness_centre", "sports_centre", "swimming_pool", "playground") and t.get("access") in ("private", "no", "customers", "residents"): return None      # a pool at a house or hotel is not a place to send people
    if t.get("leisure") in ("park", "garden", "fitness_centre", "sports_centre", "swimming_pool", "playground", "dog_park"): return t["leisure"]
    if t.get("natural") in ("beach", "peak"): return t["natural"]
    if t.get("railway") in ("station", "halt"): return "metro" if t.get("station") == "subway" or t.get("subway") == "yes" else "station"      # a halt is a small station
    if t.get("aeroway") == "aerodrome": return "aerodrome"
    if t.get("highway") == "speed_camera": return "speed_camera"
    if t.get("highway") in ROADS and t.get("name"): return "street"
    if t.get("traffic_calming") in ("bump", "hump", "table"): return "speed_breaker"
    if t.get("barrier") == "toll_booth": return "toll"
    return None

_YES = lambda t, *keys: any(t.get(k) not in (None, "no", "0") for k in keys)
def more_of(kind: str, t: dict) -> dict:
    """Vehicles, fuel, plugs and rent, only where the data says so."""
    m: dict = {}
    if kind == "charging_station":
        w = [n for n, keys in ((2, ("motorcycle", "scooter", "moped")), (3, ("auto_rickshaw", "rickshaw")), (4, ("motorcar", "car"))) if _YES(t, *keys)]
        p = [n for n, pre in (("ccs2", ("socket:type2_combo",)), ("type2", ("socket:type2", "socket:type2_cable")), ("chademo", ("socket:chademo",)), ("socket", ("socket:schuko", "socket:typee", "socket:bs1363", "socket:iec_60309", "socket:type_d", "socket:type_m")))
             if _YES(t, *pre)]
        if t.get("battery_swap") == "yes" or "swap" in (t.get("description") or "").lower(): p.append("swap")
        if w: m["wheels"] = w
        if p: m["plugs"] = p
    elif kind == "parking":
        if t.get("fee") in ("yes", "no"): m["fee"] = t["fee"]
        if (t.get("capacity") or "").isdigit() and 0 < int(t["capacity"]) <= 100_000: m["spaces"] = int(t["capacity"])
    elif kind == "fuel":
        f = [n for n, ok in (("petrol", any(k.startswith("fuel:octane") or k in ("fuel:petrol", "fuel:gasoline") for k in t if t[k] == "yes")), ("diesel", t.get("fuel:diesel") == "yes"), ("cng", t.get("fuel:cng") == "yes"), ("electric", t.get("fuel:electricity") == "yes")) if ok]
        if f: m["fuel"] = f
    elif kind in ("car_rental", "motorcycle_rental", "scooter_rental"):
        m["wheels"] = [4] if kind == "car_rental" else [2]
        if (c := " ".join((t.get("charge") or "").split())) and len(c) <= 60: m["rent"] = c
    return m

def _clean(s: str | None, n: int) -> str: s = " ".join((s or "").split()); return s if len(s) <= n else ""
def place_of(oid: str, t: dict, lat: float, lng: float) -> dict | None:
    k = kind_of(t)
    if k is None or not (INDIA[0] <= lat <= INDIA[1] and INDIA[2] <= lng <= INDIA[3]): return None
    name = _clean(t.get("name:en") or t.get("name"), 120) or _clean(t.get("brand") or t.get("operator"), 120) or NO_NAME.get(k, "")
    if not name: return None
    site = _clean(t.get("website") or t.get("contact:website"), 200)
    p = {"id": oid, "name": name, "kind": k, "lat": round(lat, 6), "lng": round(lng, 6)}
    if h := _clean(t.get("opening_hours"), 120): p["hours"] = h
    if ph := _clean(t.get("phone") or t.get("contact:phone"), 40): p["phone"] = ph
    if re.match(r"^https?://", site): p["site"] = site
    m = more_of(k, t)
    if k != "street":      # the address words the map has: its road and floor
        if r := _clean(t.get("addr:street"), 80): m["road"] = r
        if (f := _clean(t.get("addr:floor"), 20)).isdigit(): m["floor"] = f
    if m: p["more"] = m
    return p

def _km(a: float, b: float, c: float, d: float) -> float:
    x = math.radians(d - b) * math.cos(math.radians((a + c) / 2)); y = math.radians(c - a); return 6371.0 * math.hypot(x, y)

class Towns:
    """Named cities, towns and villages from the same extract, on a grid, so each place is filed under the town it is nearest to."""
    def __init__(self): self.grid: dict = defaultdict(list); self.n = 0
    def add(self, t: dict, lat: float, lng: float):
        if t.get("place") in TOWN_KM and (name := _clean(t.get("name:en") or t.get("name"), 60)) and len(name) >= 2:
            self.grid[(math.floor(lat * 2), math.floor(lng * 2))].append((name, t["place"], lat, lng, _clean(t.get("is_in:state") or t.get("addr:state") or t.get("is_in:state_code"), 40))); self.n += 1
    def nearest(self, lat: float, lng: float):
        y, x = math.floor(lat * 2), math.floor(lng * 2); best = None
        for a in range(y - 1, y + 2):
            for b in range(x - 1, x + 2):
                for name, kind, la, lo, st in self.grid.get((a, b), ()):
                    d = _km(lat, lng, la, lo)
                    if d <= TOWN_KM[kind] and (best is None or d / TOWN_KM[kind] < best[0]): best = (d / TOWN_KM[kind], name, st, la, lo)
        return best and ((best[1], best[3], best[4]), best[2])

class Parts(Towns):
    """Suburbs and neighbourhoods of the same extract: which part of town a street or place is in. Nothing near enough = it stays empty."""
    def add(self, t: dict, lat: float, lng: float):
        if t.get("place") in PARTS and (name := _clean(t.get("name:en") or t.get("name"), 60)) and len(name) >= 2:
            self.grid[(math.floor(lat * 20), math.floor(lng * 20))].append((name, t["place"], lat, lng)); self.n += 1
    def nearest(self, lat: float, lng: float):
        y, x = math.floor(lat * 20), math.floor(lng * 20); best = None
        for a in range(y - 1, y + 2):
            for b in range(x - 1, x + 2):
                for name, kind, la, lo in self.grid.get((a, b), ()):
                    d = _km(lat, lng, la, lo)
                    if d <= PARTS[kind] and (best is None or d < best[0]): best = (d, name)
        return best[1] if best else ""

def one_street(ps: list) -> list:
    """The map data cuts a street into many pieces. Pieces of one name within 2 km of each other become one street, at the piece nearest their middle."""
    by: dict = defaultdict(list); out = []
    for p in ps: by[p["name"].lower()].append(p)
    for group in by.values():
        while group:
            first = min(group, key=lambda p: p["id"]); near = [p for p in group if _km(first["lat"], first["lng"], p["lat"], p["lng"]) <= SAME_STREET_KM]; ids = {p["id"] for p in near}
            la, lo = sum(p["lat"] for p in near) / len(near), sum(p["lng"] for p in near) / len(near)
            out.append(min(near, key=lambda p: (_km(la, lo, p["lat"], p["lng"]), p["id"]))); group = [p for p in group if p["id"] not in ids]
    return out

def read_xml(path: str):
    """Yields (id, tags, lat, lng) for tagged nodes and for ways (at the middle of their corners). Keeps every node's point: small extracts only."""
    import xml.etree.ElementTree as ET
    opener = bz2.open if path.endswith(".bz2") else gzip.open if path.endswith(".gz") else open
    pts: dict = {}
    with opener(path, "rb") as f:
        for _, e in ET.iterparse(f, events=("end",)):
            if e.tag == "node":
                la, lo = float(e.get("lat")), float(e.get("lon")); pts[e.get("id")] = (la, lo)
                if len(e): yield "n" + e.get("id"), {x.get("k"): x.get("v") for x in e.iter("tag")}, la, lo
                e.clear()
            elif e.tag == "way":
                t = {x.get("k"): x.get("v") for x in e.iter("tag")}
                c = [pts[r.get("ref")] for r in e.iter("nd") if r.get("ref") in pts]
                if t and c: yield "w" + e.get("id"), t, sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c)
                e.clear()

class Bounds:
    """State (admin_level 4) and district (5) outlines from the same extract. A point belongs to the smallest outline of each level that holds it."""
    MAX = 1500      # corners kept per ring: enough for filing a town, small enough to be quick
    def __init__(self): self.rows: dict = {4: [], 5: []}
    def add(self, level: int, name: str, rings: list):
        for r in rings:
            if len(r) < 4: continue
            step = max(1, len(r) // self.MAX); r = r[::step]
            la = [q[0] for q in r]; lo = [q[1] for q in r]
            self.rows[level].append(((max(la) - min(la)) * (max(lo) - min(lo)), min(la), max(la), min(lo), max(lo), name, r))
    def done(self):
        for v in self.rows.values(): v.sort(key=lambda x: x[0])
    @staticmethod
    def _in(lat: float, lng: float, r: list) -> bool:
        hit = False; b = r[-1]
        for a in r:
            if (a[0] > lat) != (b[0] > lat) and lng < (b[1] - a[1]) * (lat - a[0]) / (b[0] - a[0]) + a[1]: hit = not hit
            b = a
        return hit
    def find(self, lat: float, lng: float, level: int) -> str:
        for _, a, b, c, d, name, r in self.rows[level]:
            if a <= lat <= b and c <= lng <= d and self._in(lat, lng, r): return name
        return ""
    def near(self, lat: float, lng: float, level: int) -> str:
        """A town on the coast or an island can fall just outside the thinned outline: look about 5 km around before giving up."""
        if hit := self.find(lat, lng, level): return hit
        for dy, dx in ((0.05, 0), (-0.05, 0), (0, 0.05), (0, -0.05), (0.05, 0.05), (-0.05, -0.05), (0.05, -0.05), (-0.05, 0.05)):
            if hit := self.find(lat + dy, lng + dx, level): return hit
        return ""

KEYS = ("place", "amenity", "tourism", "shop", "leisure", "natural", "railway", "aeroway", "highway", "traffic_calming", "barrier")
def read_pbf(path: str, bounds: Bounds | None = None):
    """Only towns and the kinds the app shows are kept, so the whole of India fits in memory. Node points go to a file beside the extract, not to memory."""
    try: import osmium
    except ImportError: raise SystemExit("Reading .pbf needs the pyosmium package. It is not installed; ask before installing it.")
    idx = path + ".nodes.idx"
    if os.path.exists(idx): os.remove(idx)
    fp = osmium.FileProcessor(path).with_locations("sparse_file_array," + idx).with_areas(osmium.filter.TagFilter(("boundary", "administrative"))).with_filter(osmium.filter.KeyFilter(*KEYS, "admin_level"))
    try:
        for o in fp:
            if o.is_node():
                t = {x.k: x.v for x in o.tags}
                if t.get("place") in TOWN_KM or t.get("place") in PARTS or kind_of(t): yield "n%d" % o.id, t, o.lat, o.lon
            elif o.is_way():
                t = {x.k: x.v for x in o.tags}
                if not kind_of(t): continue
                c = [(x.lat, x.lon) for x in o.nodes if x.location.valid()]
                if c: yield "w%d" % o.id, t, sum(q[0] for q in c) / len(c), sum(q[1] for q in c) / len(c)
            elif o.is_area() and bounds is not None and o.tags.get("boundary") == "administrative" and o.tags.get("admin_level") in ("4", "5"):
                name = _clean(o.tags.get("name:en") or o.tags.get("name"), 60)
                if name: bounds.add(int(o.tags["admin_level"]), name, [[(x.lat, x.lon) for x in ring if x.location.valid()] for ring in o.outer_rings()])
    finally:
        if os.path.exists(idx): os.remove(idx)

def slug(s: str) -> str: return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "x"

def make(src: str, out: str, date: str) -> dict:
    """Two passes over what the reader gives: towns first, then every place under its nearest town."""
    bounds = Bounds()
    towns = Towns(); parts = Parts(); found: list = []      # only what is kept stays in memory: a town's name and point, and the small record of each place
    for oid, t, la, lo in (read_pbf(src, bounds) if src.endswith(".pbf") else read_xml(src)):
        towns.add(t, la, lo); parts.add(t, la, lo)
        if (p := place_of(oid, t, la, lo)) is not None: found.append(p)
    bounds.done()
    areas: dict = defaultdict(dict); state_of: dict = {}; dist_of: dict = {}; far = 0
    for p in found:
        la, lo = p["lat"], p["lng"]
        at = towns.nearest(la, lo)
        if at is None: far += 1; continue
        if part := parts.nearest(la, lo): p.setdefault("more", {})["part"] = part
        areas[at[0]][p["id"]] = p
        if at[0] not in state_of:
            # the outline the town's own point is in; the town's tag only when the extract has no outline for it
            state_of[at[0]] = bounds.near(at[0][1], at[0][2], 4) or at[1]; dist_of[at[0]] = bounds.near(at[0][1], at[0][2], 5)
    # Two towns can share a name (Aurangabad, Bilaspur). Each keeps its own file: the state is added to the name, and the town's place too if that is still not enough.
    seen: dict = defaultdict(list)
    for key in sorted(areas): seen[key[0].lower()].append(key)
    label: dict = {}
    for keys in seen.values():
        for key in keys:
            st = state_of.get(key); name = key[0] if len(keys) == 1 else (key[0][:36] + ", " + st[:20] if st else key[0][:42])
            if sum(1 for k in keys if (state_of.get(k) or "") == (st or "")) > 1 and len(keys) > 1:      # its district in words; the point only where even that is the same, and the app never shows it
                dn = dist_of.get(key) or ""; name = key[0][:30] + ", " + dn[:28] if dn and sum(1 for k in keys if dist_of.get(k) == dn) == 1 else "%s (%.2f, %.2f)" % (name[:42], key[1], key[2])
            label[key] = name
    os.makedirs(out, exist_ok=True); report: dict = defaultdict(lambda: {"districts": set(), "towns": 0, "places": 0, "bytes": 0, "kinds": defaultdict(int)}); split = 0
    rank = {k: i for i, k in enumerate(RANK)}; used: set = set()
    for key, ps in sorted(areas.items()):
        area = label[key]
        ps = {p["id"]: p for p in [x for x in ps.values() if x["kind"] != "street"] + one_street([x for x in ps.values() if x["kind"] == "street"])}
        every = sorted(one_of_each(ps.values()), key=lambda p: (p["kind"] == "street", rank.get(p["kind"], len(RANK)), p["name"]))
        st = state_of.get(key) or "State not in the data"; dn = dist_of.get(key) or "District not in the data"; d = os.path.join(out, slug(st), slug(dn)); os.makedirs(d, exist_ok=True)
        if key in dist_of and dist_of[key]: report[st]["districts"].add(dn)
        report[st]["towns"] += 1
        # A big city has more places than one file may hold: it goes into several files of the SAME area, which the host loader loads together, so nothing is cut
        # (29 Dec: files named "Bengaluru (2)" had made four cities of one on the map; scripts/merge_area_chunks.py mends an old load).
        for part in range(0, len(every), PER_FILE):
            items = every[part:part + PER_FILE]; name = area[:60]; split += part > 0
            body = json.dumps({"area": name, "places": items}, ensure_ascii=False, separators=(",", ":"))
            fn = slug(name); n = 1
            while (d, fn) in used: n += 1; fn = "%s-%d" % (slug(name), n)      # two names can shorten to the same file name: neither is written over
            used.add((d, fn))
            with open(os.path.join(d, fn + ".json"), "w", encoding="utf-8") as f: f.write(body)
            r = report[st]; r["places"] += len(items); r["bytes"] += len(body.encode())
            for p in items: r["kinds"][p["kind"]] += 1
    man = {"credit": CREDIT, "dataDate": date, "source": os.path.basename(src), "towns": towns.n, "noTownNear": far, "extraFiles": split,
           "states": {s: {**r, "districts": len(r["districts"]), "kinds": dict(sorted(r["kinds"].items()))} for s, r in sorted(report.items())}}
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f: json.dump(man, f, ensure_ascii=False, indent=1)
    return man

def load(folder: str, api: str) -> int:
    import urllib.request
    tok = os.environ.get("TRAVEL_ADMIN_TOKEN") or sys.exit("Set TRAVEL_ADMIN_TOKEN (an admin sign-in token). It is not kept anywhere.")
    n = 0
    for root, _, files in sorted(os.walk(folder)):
        for name in sorted(files):
            if name == "manifest.json" or not name.endswith(".json"): continue
            with open(os.path.join(root, name), "rb") as f: body = f.read()
            if len(body) > 1_000_000: print("skipped (over 1 MB):", name); continue
            req = urllib.request.Request(api.rstrip("/") + "/admin/travel/places", data=body, method="POST", headers={"Content-Type": "application/json", "Authorization": "Bearer " + tok})
            try: urllib.request.urlopen(req).read(); n += 1
            except Exception as e: print("failed:", name, str(e)[:120])
    return n

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "make":
        date = a[a.index("--date") + 1] if "--date" in a else "not given"
        m = make(a[1], a[2], date); print(json.dumps({k: v for k, v in m.items() if k != "states"}, ensure_ascii=False)); [print(s, r["towns"], "towns", r["places"], "places", round(r["bytes"] / 1e6, 2), "MB") for s, r in m["states"].items()]
    elif len(a) >= 4 and a[0] == "load" and a[2] == "--api": print("files loaded:", load(a[1], a[3]))
    else: print(__doc__)
