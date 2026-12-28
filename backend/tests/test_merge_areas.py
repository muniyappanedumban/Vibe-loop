"""29 Dec: an old India load left "Bengaluru (2)" … as areas of their own; scripts/merge_area_chunks.py puts them back into one name and takes out doubled pins, dry run first."""
from app.db import SessionLocal
from app.travel import TravelPlace, areas
from scripts.merge_area_chunks import chunk_names, doubles, run
from tests.test_travel import on  # noqa: F401

P = lambda i, name, lat, area: {"id": i, "name": name, "kind": "cafe", "lat": lat, "lng": 78.0421, "area": area}      # noqa: E731


def test_chunk_names_and_doubles_are_found_only_where_they_are():
    assert chunk_names(["Agra", "Bengaluru", "Bengaluru (2)", "Bengaluru (3)", "Mumbai (2)", "Ooty (11.41, 76.69)", "Cafe (2) Lane"]) == {"Bengaluru (2)": "Bengaluru", "Bengaluru (3)": "Bengaluru", "Mumbai (2)": "Mumbai"}
    rows = [("a", "Taj Cafe", "cafe", 27.17510, 78.04210), ("b", " taj cafe ", "cafe", 27.17512, 78.04212), ("c", "Taj Cafe", "restaurant", 27.1751, 78.0421), ("d", "Taj Cafe", "cafe", 27.1761, 78.0421)]
    assert doubles(rows) == ["b"]


def test_dry_run_changes_nothing_and_apply_merges(client, admin, on):
    for a, ps in (("Chunktown", [P("c1", "Taj Cafe", 27.1751, "Chunktown"), P("c2", "Blue Cafe", 27.1761, "Chunktown")]), ("Chunktown (2)", [P("c3", "Taj Cafe", 27.17512, "Chunktown (2)"), P("c4", "Red Cafe", 27.1771, "Chunktown (2)")])):
        assert client.post("/admin/travel/places", headers=admin, json={"area": a, "places": [{k: v for k, v in p.items() if k != "area"} for p in ps]}).status_code == 200
    with SessionLocal() as db:
        names, gone = run(db, apply=False)
        assert names == {"Chunktown (2)": "Chunktown"} and gone == {"Chunktown": ["c3"]}
        assert {a for a in db.scalars(TravelPlace.__table__.select().with_only_columns(TravelPlace.area).distinct())} >= {"Chunktown", "Chunktown (2)"} and db.get(TravelPlace, "c3") is not None
        run(db, apply=True)
        assert db.scalar(TravelPlace.__table__.select().with_only_columns(TravelPlace.area).where(TravelPlace.area == "Chunktown (2)").limit(1)) is None
        assert db.get(TravelPlace, "c3") is None and {db.get(TravelPlace, i).area for i in ("c1", "c2", "c4")} == {"Chunktown"}
        assert next(r for r in areas(db) if r["area"] == "Chunktown")["places"] == 3 and not any(r["area"] == "Chunktown (2)" for r in areas(db))
        db.execute(TravelPlace.__table__.delete().where(TravelPlace.area == "Chunktown")); db.commit()
