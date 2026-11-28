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
