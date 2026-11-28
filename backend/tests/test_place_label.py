"""Owner 29 Nov: a place label never shows coordinates (stored, returned or reverse-geocoded)."""
import re
from app.db import SessionLocal
from app import models as M
from app.place_label import safe, shown, is_coord

COORD = re.compile(r"\d+\.\d+,\s*\d+\.\d+")


def test_helpers():
    assert is_coord("Near 12.91, 77.56") and not is_coord("Jayanagar, Bengaluru")
    assert safe("Near 12.91, 77.56") == "Nearby" and safe("Koramangala") == "Koramangala"
    class U: city = "Dharmapuri"
    assert safe("12.9,77.5", U()) == "Dharmapuri" and shown("Near 1.23, 4.56") is None


def test_post_never_stores_or_shows_coordinates(client, riya):
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "hello", "place": "Near 12.91, 77.56"}).json()
    assert not COORD.search(p.get("place") or "")
    with SessionLocal() as db: assert not COORD.search(db.get(M.Post, p["id"]).place or "")
    # an old post stored before the fix: hidden at render
    with SessionLocal() as db: db.get(M.Post, p["id"]).place = "Near 12.91, 77.56"; db.commit()
    got = client.get(f"/posts/{p['id']}", headers=riya).json()
    assert not COORD.search((got.get("post") or got).get("place") or "")


def test_reverse_geocode_without_provider_never_returns_coordinates(client, riya):
    r = client.get("/places/reverse?lat=12.913&lng=77.561", headers=riya)
    if r.status_code == 200: assert not COORD.search(r.json()["name"])


def _admin_import(client, admin, csv):
    r = client.post("/admin/geo/import", headers=admin, json={"kind": "pincodes", "csv": csv}); assert r.status_code == 200, r.text; return r.json()


def test_reverse_uses_nearest_post_office_within_15km(client, admin, riya):
    _admin_import(client, admin, "pin,state_code,district,office,latitude,longitude\n"
                  "560011,KA,Bengaluru Urban,Jayanagar S.O,12.9250,77.5938\n"
                  "560001,KA,Bengaluru Urban,Bangalore G.P.O.,12.9784,77.5918\n"
                  "635701,TN,Dharmapuri,Dharmapuri H.O,12.1277,78.1579\n")
    r = client.get("/places/reverse?lat=12.93&lng=77.59", headers=riya)
    if r.status_code == 403: return   # places switched off in this config
    d = r.json(); assert d["name"] == "Jayanagar, Bengaluru Urban" and d["source"] == "post_office" and not COORD.search(d["name"])
    far = client.get("/places/reverse?lat=13.40&lng=77.10", headers=riya).json()   # > 15 km from every office
    assert far["source"] == "profile" and not COORD.search(far["name"])
    s = client.get("/admin/geo/summary", headers=admin).json(); assert s["totals"]["pincodesWithLocation"] >= 3


def test_import_drops_points_outside_india(client, admin):
    _admin_import(client, admin, "560099,KA,Bengaluru Urban,Somewhere,51.5,-0.12\n")
    with SessionLocal() as db:
        from app.geo_india import GeoPin
        p = db.get(GeoPin, "560099"); assert p and p.lat is None
