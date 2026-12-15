"""Host loader for the India place files (owner OK 15 Dec). Runs inside the api container, no admin token.
  python -m scripts.load_places /data/places-streets            # dry run: counts only
  python -m scripts.load_places /data/places-streets --apply    # clear old set, then load
Clears the areas named in _old_areas.txt (the 14 Dec set), then loads area by area, one commit each (low memory).
Files that share one area name are loaded together, so the second never wipes the first."""
import collections, glob, json, os, sys, time
from sqlalchemy import delete, func, select
from app.db import SessionLocal
from app.security import audit
from app.travel import FileIn, TravelPlace, _load, _AREAS

def _read(f):
    with open(f) as h: return h.read()


def main(d, apply):
    by = collections.defaultdict(list)
    for f in sorted(glob.glob(os.path.join(d, "**/*.json"), recursive=True)):
        if os.path.basename(f) != "manifest.json": by[json.loads(_read(f))["area"]].append(f)
    old = [x for x in _read(os.path.join(d, "_old_areas.txt")).splitlines() if x.strip()]
    print("areas", len(by), "files", sum(map(len, by.values())), "old areas to clear", len(old))
    if not apply: print("dry run; add --apply to load"); return
    t = time.time(); db = SessionLocal(); gone = n = bad = 0
    try:
        print("rows before", db.scalar(select(func.count()).select_from(TravelPlace)))
        for i in range(0, len(old), 500):
            gone += db.execute(delete(TravelPlace).where(TravelPlace.area.in_(old[i:i + 500]))).rowcount; db.commit()
        audit(db, "host-loader", "travel.places.remove", f"old set: {gone}"); db.commit()
        for k, (area, fs) in enumerate(by.items()):
            try:
                for j, f in enumerate(fs): n += _load(db, FileIn(**json.loads(_read(f))), fresh=j == 0)
                db.commit()
            except Exception as e:
                db.rollback(); bad += 1; print("failed", area, str(e)[:120])
            if k % 2000 == 0: print(k, "areas", round(time.time() - t), "s", flush=True)
        audit(db, "host-loader", "travel.places", f"india: {n} places, {bad} areas failed"); db.commit(); _AREAS["at"] = 0
        print("cleared", gone, "loaded", n, "failed areas", bad, "rows now", db.scalar(select(func.count()).select_from(TravelPlace)),
              "streets", db.scalar(select(func.count()).select_from(TravelPlace).where(TravelPlace.kind == "street")), "seconds", round(time.time() - t))
    finally: db.close()

if __name__ == "__main__": main(sys.argv[1], "--apply" in sys.argv)
