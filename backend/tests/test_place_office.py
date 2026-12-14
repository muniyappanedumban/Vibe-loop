"""L665: without a maps key, /places/reverse names the nearest imported post office (a name, never numbers); a point outside India is dropped at import."""
import re
from app.db import SessionLocal
from tests.test_trust_safety import cfg
COORD = re.compile(r"\d+\.\d+")

def _import(client, admin, csv):
    r = client.post("/admin/geo/import", headers=admin, json={"kind": "pincodes", "csv": csv}); assert r.status_code == 200, r.text; return r.json()

def test_reverse_names_the_nearest_post_office_within_15_km(client, admin, riya):
    cfg(client, admin, {"features": {"places": True}})
    _import(client, admin, "560011,KA,Bengaluru Urban,Jayanagar S.O,12.9250,77.5938\n560001,KA,Bengaluru Urban,Bangalore G.P.O.,12.9784,77.5918\n635701,TN,Dharmapuri,Dharmapuri H.O,12.1277,78.1579\n")
    r = client.get("/places/reverse?lat=12.93&lng=77.59", headers=riya); assert r.status_code == 200, r.text
    d = r.json(); assert d["name"] == "Jayanagar, Bengaluru Urban" and d["source"] == "post_office" and not COORD.search(d["name"])
    far = client.get("/places/reverse?lat=13.40&lng=77.10", headers=riya).json()      # more than 15 km from every office
    assert far["name"] == "" and "source" not in far
    assert client.get("/admin/geo/summary", headers=admin).json()["totals"]["pincodesWithLocation"] >= 3

def test_import_keeps_the_pin_and_drops_a_point_outside_india(client, admin):
    _import(client, admin, "560099,KA,Bengaluru Urban,Somewhere,51.5,-0.12\n")
    with SessionLocal() as db:
        from app.geo_india import GeoPin
        p = db.get(GeoPin, "560099"); assert p and p.lat is None and p.lng is None

def test_a_bad_number_refuses_the_import(client, admin):
    r = client.post("/admin/geo/import", headers=admin, json={"kind": "pincodes", "csv": "560098,KA,Bengaluru Urban,X,north,east\n"})
    assert r.status_code == 400 or r.json().get("errors")
