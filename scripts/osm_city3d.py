#!/usr/bin/env python3
"""OpenStreetMap extract -> the small files the 3D city on VibeMap is drawn from (backend/app/city3d.py).

Owner yes 16 Dec 2026. Free open data only, read on this machine. One gzip file for each square of 1/100 degree, and index.json with the
cities. Only outlines, roads, rails, water and green are kept: no people, no shops, no addresses.

    python3 scripts/osm_city3d.py <extract.osm.pbf | .osm> <out-folder> --area "Chennai=12.90,80.12,13.20,80.33" [--area ...] [--date 2026-12-14]

Needs the pyosmium package (map-data/osm-venv on the owner's Mac). Points are kept in a file beside the output while it runs (several GB for all of
India) and removed afterwards. The out-folder is data: keep it out of git. On the server: CITY3D_DIR. Credit: (c) OpenStreetMap contributors, ODbL 1.0."""
from __future__ import annotations
import argparse, gzip, json, math, os, re
from collections import defaultdict

CELL = 100
ROADS = ["motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link", "residential", "unclassified", "service", "living_street"]
GREEN = {("leisure", "park"), ("leisure", "garden"), ("leisure", "pitch"), ("leisure", "golf_course"), ("landuse", "grass"), ("landuse", "forest"), ("landuse", "meadow"), ("landuse", "recreation_ground"), ("natural", "wood")}
PLAIN = {("landuse", x) for x in ("industrial", "commercial", "retail", "railway")}
KEYS = ("building", "highway", "railway", "natural", "landuse", "leisure", "waterway")

def number(v: str | None) -> float:
    m = re.match(r"\s*(\d+(?:\.\d+)?)", v or ""); return float(m.group(1)) if m else 0.0
def whole(v: str | None) -> int:
    m = re.match(r"\s*(-?\d+)", v or ""); return max(-5, min(5, int(m.group(1)))) if m else 0

def shape(t: dict, closed: bool) -> tuple[str, list] | None:
    """(group, what is kept of it) or None when the 3D city has no use for it. Heights in tenths of a metre; 0 = the map doesn't say."""
    if t.get("building") and t["building"] != "no": return ("b", [round(min(400.0, number(t.get("height")) or number(t.get("building:levels")) * 3.2) * 10)]) if closed else None
    up = whole(t.get("layer")) or (1 if t.get("bridge", "no") != "no" else 0)
    if t.get("tunnel", "no") != "no": return None
    if t.get("highway") in ROADS: return "r", [ROADS.index(t["highway"]), up, int(number(t.get("lanes"))), int(t.get("oneway") == "yes"), (t.get("name") or "")[:60]]
    if t.get("railway") in ("subway", "light_rail", "monorail", "rail"):
        metro = t["railway"] != "rail"
        return None if metro and re.search("under", t.get("name") or "", re.I) else ("m", [1 if metro else 2, up, (t.get("name") or "")[:60]])
    if not closed: return None
    pairs = set(t.items())
    if t.get("natural") == "water" or t.get("waterway") == "riverbank": return "g", [2]
    return ("g", [1]) if pairs & GREEN else ("g", [3]) if pairs & PLAIN else None

def packed(p: list[tuple[float, float]]) -> list[int]:
    """lng, lat in millionths of a degree: the first point, then steps."""
    out: list[int] = []; a = b = 0
    for x, y in p: i, j = round(x * 1e6), round(y * 1e6); out += [i - a, j - b]; a, b = i, j
    return out

def cells(group: str, p: list[tuple[float, float]]) -> set[tuple[int, int]]:
    if group == "b": return {(math.floor(p[0][1] * CELL), math.floor(p[0][0] * CELL))}
    return {(math.floor(y * CELL), math.floor(x * CELL)) for x, y in p}

def inside(box: list[float], p: list[tuple[float, float]]) -> bool:
    s, w, n, e = box; return any(s <= y <= n and w <= x <= e for x, y in p)

def write(ways, areas: dict[str, list[float]], out: str, date: str) -> dict:
    """ways: (id, tags, [(lng, lat)]). Returns how many of each group were kept."""
    got: dict = defaultdict(lambda: {"b": [], "r": [], "m": [], "g": []}); n = defaultdict(int)
    for wid, t, p in ways:
        if len(p) < 2 or not any(inside(b, p) for b in areas.values()): continue
        k = shape(t, len(p) > 3 and p[0] == p[-1])
        if not k or len(p) > 2000: continue
        n[k[0]] += 1
        for c in cells(k[0], p): got[c][k[0]].append([wid, *k[1], packed(p)])
    os.makedirs(out, exist_ok=True)
    for (la, lo), v in got.items():
        with gzip.open(os.path.join(out, f"{la}_{lo}.json.gz"), "wt", encoding="utf-8", compresslevel=9) as f: json.dump(v, f, separators=(",", ":"), ensure_ascii=False)
    idx = os.path.join(out, "index.json"); old = {}
    if os.path.exists(idx):
        with open(idx, encoding="utf-8") as f: old = json.load(f).get("areas", {})
    with open(idx, "w", encoding="utf-8") as f: json.dump({"date": date, "areas": {**old, **areas}}, f, ensure_ascii=False, indent=1)
    return {**n, "squares": len(got)}

def read(path: str, store: str):
    import osmium
    fp = osmium.FileProcessor(path).with_locations("flex_mem" if not path.endswith(".pbf") else f"sparse_file_array,{store}").with_filter(osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.KeyFilter(*KEYS))
    for w in fp: yield w.id, {x.k: x.v for x in w.tags}, [(q.lon, q.lat) for q in w.nodes if q.location.valid()]

def main() -> None:
    a = argparse.ArgumentParser(); a.add_argument("extract"); a.add_argument("out"); a.add_argument("--area", action="append", required=True); a.add_argument("--date", default="")
    o = a.parse_args(); areas = {}
    for x in o.area:
        name, _, box = x.partition("="); v = [float(i) for i in box.split(",")]
        if len(v) != 4 or not (v[0] < v[2] and v[1] < v[3]): a.error(f"{x}: give south,west,north,east")
        areas[name.strip()] = v
    os.makedirs(o.out, exist_ok=True); store = os.path.join(o.out, ".points")
    try: print(write(read(o.extract, store), areas, o.out, o.date))
    finally:
        if os.path.exists(store): os.remove(store)

if __name__ == "__main__": main()
