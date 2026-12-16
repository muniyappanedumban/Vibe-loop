#!/usr/bin/env python3
"""Open data -> line files for Admin > Places and travel > "Metro and bus lines" (POST /admin/travel/lines). Nothing is downloaded and nothing is invented.

    python3 scripts/transit_lines.py osm  <extract.osm.pbf>  <out-folder>  --date 2026-12-14
    python3 scripts/transit_lines.py gtfs <feed.zip> <out-folder> --name "Kochi Metro" --credit "Contains data provided by ..." --date 2026-12-16

osm   metro, light rail, monorail and bus lines with their stops in order, one file for each city. Needs pyosmium (the venv of osm_places.py). Credit: (c) OpenStreetMap contributors, ODbL 1.0.
gtfs  a timetable file of a transport company, only when its terms allow use in an app like ours: read them first. Only lines and stops are kept, no times; the stops keep their numbers, so live times can find them.
The out-folder is data, not code: keep it out of git."""
from __future__ import annotations
import csv, io, json, math, os, re, sys, zipfile
from collections import defaultdict
ODBL = "© OpenStreetMap contributors (ODbL 1.0)"
MODES = {"subway": "metro", "light_rail": "metro", "monorail": "metro", "bus": "bus", "trolleybus": "bus"}
GTFS = {"0": "metro", "1": "metro", "12": "metro", "2": "rail", "3": "bus", "11": "bus"}
INDIA = (6.0, 38.0, 68.0, 98.0); CITY_KM = 60.0; STOPS, LINES = 200, 400
clean = lambda s, n: " ".join((s or "").split())[:n]  # noqa: E731
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "x"  # noqa: E731
km = lambda a, b, c, d: 6371.0 * math.hypot(math.radians(d - b) * math.cos(math.radians((a + c) / 2)), math.radians(c - a))  # noqa: E731
colour = lambda s: s.upper() if re.fullmatch(r"#[0-9a-fA-F]{6}", s or "") else ""  # noqa: E731
inside = lambda la, lo: INDIA[0] <= la <= INDIA[1] and INDIA[2] <= lo <= INDIA[3]  # noqa: E731

def tidy(stops: list[dict]) -> list[dict]:
    """The same stop twice in a row (its two sides) counts once; a ring line may come back to its first stop."""
    out: list[dict] = []
    for s in stops:
        if not out or out[-1]["name"].lower() != s["name"].lower(): out.append(s)
    return out[:STOPS]

def one_way(lines: list[dict]) -> list[dict]:
    """Both directions are in the data: the one with the most stops is kept. A branch with another end stays a line of its own."""
    best: dict = {}
    for x in lines:
        ends = tuple(sorted((x["stops"][0]["name"].lower(), x["stops"][-1]["name"].lower()))); k = (x["mode"], (x["ref"] or x["name"]).lower(), ends)
        if k not in best or len(x["stops"]) > len(best[k]["stops"]): best[k] = x
    return sorted(best.values(), key=lambda x: (x["mode"] != "metro", x["ref"], x["name"]))

def write(out: str, name: str, credit: str, date: str, lines: list[dict]) -> dict:
    os.makedirs(out, exist_ok=True); n = 0
    for part in range(0, len(lines), LINES):
        n += 1; title = name if part == 0 else f"{name} ({n})"; ls = [{**x, "id": f"{i + 1}"} for i, x in enumerate(lines[part:part + LINES])]
        with open(os.path.join(out, slug(title) + ".json"), "w", encoding="utf-8") as f: json.dump({"name": title, "credit": credit, "date": date, "lines": ls}, f, ensure_ascii=False, separators=(",", ":"))
    return {"name": name, "lines": len(lines), "stops": sum(len(x["stops"]) for x in lines), "files": n, **{m: sum(x["mode"] == m for x in lines) for m in ("metro", "bus", "rail")}}

def from_osm(src: str, out: str, date: str) -> list[dict]:
    import osmium
    rels = []; want: set = set()
    for o in osmium.FileProcessor(src, osmium.osm.RELATION).with_filter(osmium.filter.TagFilter(*[("route", k) for k in MODES])):
        t = {x.k: x.v for x in o.tags}
        if t.get("type") != "route" or t.get("state") in ("proposed", "construction") or t.get("access") == "private": continue
        ms = [(m.ref, m.role) for m in o.members if m.type == "n"]; st = [r for r, role in ms if role.startswith("stop")] or [r for r, role in ms if role.startswith("platform")]
        if len(st) >= 2: rels.append((t, st)); want.update(st)
    at: dict = {}; cities = []
    for o in osmium.FileProcessor(src, osmium.osm.NODE).with_filter(osmium.filter.EmptyTagFilter()):
        hit = o.id in want; place = o.tags.get("place") == "city"
        if hit or place:
            name = clean(o.tags.get("name:en") or o.tags.get("name"), 80)
            if hit and name: at[o.id] = {"name": name, "lat": round(o.lat, 5), "lng": round(o.lon, 5)}
            if place and name: cities.append((name, o.lat, o.lon))
    groups: dict = defaultdict(list); left = 0
    for t, st in rels:
        s = tidy([at[i] for i in st if i in at and inside(at[i]["lat"], at[i]["lng"])])
        if len(s) < 2: left += 1; continue
        mid = s[len(s) // 2]; near = min(cities, key=lambda c: km(mid["lat"], mid["lng"], c[1], c[2]), default=None)
        if not near or km(mid["lat"], mid["lng"], near[1], near[2]) > CITY_KM: left += 1; continue
        ref = clean(t.get("ref"), 20); name = clean(t.get("name:en") or t.get("name"), 100) or f"{s[0]['name']} to {s[-1]['name']}"[:100]
        groups[near[0]].append({"mode": MODES[t["route"]], "ref": ref, "name": name, "company": clean(t.get("operator") or t.get("network"), 80), "colour": colour(t.get("colour", "")), "stops": s})
    print("lines without enough named stops, or far from a city:", left)
    return [write(out, city, ODBL, date, one_way(ls)) for city, ls in sorted(groups.items())]

def from_gtfs(src: str, out: str, name: str, credit: str, date: str) -> list[dict]:
    z = zipfile.ZipFile(src); names = {os.path.basename(n): n for n in z.namelist()}
    def rows(f: str):
        with z.open(names[f]) as h: yield from csv.DictReader(io.TextIOWrapper(h, encoding="utf-8-sig"))
    stops = {r["stop_id"]: {"name": clean(r["stop_name"], 80), "lat": round(float(r["stop_lat"]), 5), "lng": round(float(r["stop_lon"]), 5), "gid": r["stop_id"][:60]} for r in rows("stops.txt") if r.get("stop_lat") and r.get("stop_lon") and clean(r.get("stop_name"), 80) and len(r["stop_id"]) <= 60}
    trips = {r["trip_id"]: r["route_id"] for r in rows("trips.txt")}; seq: dict = defaultdict(list)
    for r in rows("stop_times.txt"):
        if r["trip_id"] in trips and r["stop_id"] in stops: seq[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"]))
    long: dict = {}
    for tid, s in seq.items():
        rid = trips[tid]
        if rid not in long or len(s) > len(long[rid]): long[rid] = s
    lines = []
    for r in rows("routes.txt"):
        s = tidy([stops[i] for _, i in sorted(long.get(r["route_id"], [])) if inside(stops[i]["lat"], stops[i]["lng"])]); m = GTFS.get(r.get("route_type", ""))
        if m and len(s) >= 2: lines.append({"mode": m, "ref": clean(r.get("route_short_name"), 20), "name": clean(r.get("route_long_name"), 100) or f"{s[0]['name']} to {s[-1]['name']}"[:100], "company": name[:80], "colour": colour("#" + (r.get("route_color") or "")), "gid": r["route_id"][:60], "stops": s})
    return [write(out, name, credit, date, sorted(lines, key=lambda x: x["ref"]))]

if __name__ == "__main__":
    a = sys.argv[1:]; opt = lambda k: a[a.index(k) + 1] if k in a else ""  # noqa: E731
    if len(a) >= 3 and a[0] == "osm": got = from_osm(a[1], a[2], opt("--date"))
    elif len(a) >= 3 and a[0] == "gtfs" and opt("--name") and len(opt("--credit")) >= 5: got = from_gtfs(a[1], a[2], opt("--name"), opt("--credit"), opt("--date"))
    else: sys.exit(__doc__)
    for g in got: print(json.dumps(g, ensure_ascii=False))
