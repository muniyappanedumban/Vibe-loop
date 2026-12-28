"""Mends an old India load (29 Dec): the cutter had named a big city's extra files "Bengaluru (2)", "(3)" …, so one city stood as four areas
on the map, and the same place could be in two of them. Runs inside the api container, no admin token; a dry run first, always.
  python -m scripts.merge_area_chunks            # dry run: what would change, nothing written
  python -m scripts.merge_area_chunks --apply    # rename the chunk areas to the one name and take out the doubled pins
"""
import re, sys
from collections import defaultdict
from sqlalchemy import delete, select, update

from app.db import SessionLocal
from app.security import audit
from app.travel import TravelPlace, _AREAS

CHUNK = re.compile(r"^(.+) \((\d+)\)$")      # "Bengaluru (2)": the one name and the file number; "(27.18, 78.01)" labels have a comma and never match


def chunk_names(areas):
    """{"Bengaluru (2)": "Bengaluru", ...} for every area name that is a chunk name."""
    return {a: m.group(1) for a in areas if (m := CHUNK.match(a))}


def doubles(rows):
    """Of rows (id, name, kind, lat, lng) that are the same place (one name, one kind, one spot to 11 m), the ids that go: every one but the first by id."""
    by = defaultdict(list)
    for i, name, kind, lat, lng in rows: by[(name.strip().lower(), kind, round(lat, 4), round(lng, 4))].append(i)
    return sorted(i for ids in by.values() for i in sorted(ids)[1:])


def plan(db):
    names = chunk_names(db.scalars(select(TravelPlace.area).distinct()))
    gone = {}
    for base in sorted(set(names.values())):
        rows = db.execute(select(TravelPlace.id, TravelPlace.name, TravelPlace.kind, TravelPlace.lat, TravelPlace.lng).where(TravelPlace.area.in_([base, *[a for a, b in names.items() if b == base]]))).all()
        if d := doubles(rows): gone[base] = d
    return names, gone


def run(db, apply):
    names, gone = plan(db)
    for a, base in sorted(names.items()): print(f"{a!r} -> {base!r}")
    for base, ids in sorted(gone.items()): print(f"{base}: {len(ids)} doubled pins would go")
    print(f"{len(names)} chunk areas into {len(set(names.values()))} names; {sum(map(len, gone.values()))} doubled pins")
    if not apply: print("dry run; add --apply to write"); return names, gone
    for a, base in names.items(): db.execute(update(TravelPlace).where(TravelPlace.area == a).values(area=base))
    for ids in gone.values():
        for i in range(0, len(ids), 500): db.execute(delete(TravelPlace).where(TravelPlace.id.in_(ids[i:i + 500])))
    audit(db, "host-loader", "travel.places.merge", f"{len(names)} chunk areas merged, {sum(map(len, gone.values()))} doubled pins removed"); db.commit(); _AREAS["at"] = 0
    print("done")
    return names, gone


if __name__ == "__main__":
    with SessionLocal() as db: run(db, "--apply" in sys.argv[1:])
