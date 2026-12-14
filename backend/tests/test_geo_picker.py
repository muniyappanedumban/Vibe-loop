"""R185 §3 picker, server side: search a state's districts, page through a district's PIN codes, and a saved place must fit its parent."""
import pytest

from app import geo_india as G
from app.db import SessionLocal

DID = "KA:pickertest"


@pytest.fixture
def district():
    with SessionLocal() as db:
        G.ensure_seed(db)
        if not db.get(G.GeoDistrict, DID): db.add(G.GeoDistrict(id=DID, state_code="KA", name="Pickertest Rural", demo=True)); db.flush()
        for n in range(7):
            pin = f"59990{n}"
            if not db.get(G.GeoPin, pin): db.add(G.GeoPin(pin=pin, state_code="KA", district_id=DID, office=f"Office {n}" if n != 3 else "Hundred_Per%cent", demo=True))
        db.commit()
    yield DID
    with SessionLocal() as db:
        db.query(G.GeoPin).filter(G.GeoPin.district_id == DID).delete(); db.query(G.GeoDistrict).filter(G.GeoDistrict.id == DID).delete(); db.commit()


def test_districts_are_searched_by_name(client, district):
    allx = client.get("/geo/states/KA/districts").json()
    found = client.get("/geo/states/KA/districts?q=pickertest").json()
    assert [d["id"] for d in found] == [DID] and len(allx) > len(found)
    assert client.get("/geo/states/KA/districts?q=nothing-like-this").json() == []
    assert client.get("/geo/states/ZZ/districts?q=x").status_code == 404


def test_a_districts_pins_come_a_page_at_a_time(client, district):
    first = client.get(f"/geo/districts/{DID}/pins?limit=3").json()
    assert [p["pin"] for p in first["pins"]] == ["599900", "599901", "599902"] and first["next"] == "599902"
    second = client.get(f"/geo/districts/{DID}/pins?limit=3&after={first['next']}").json()
    assert [p["pin"] for p in second["pins"]] == ["599903", "599904", "599905"]
    last = client.get(f"/geo/districts/{DID}/pins?limit=3&after={second['next']}").json()
    assert [p["pin"] for p in last["pins"]] == ["599906"] and last["next"] is None


def test_pins_are_searched_by_start_or_office(client, district):
    assert [p["pin"] for p in client.get(f"/geo/districts/{DID}/pins?q=599904").json()["pins"]] == ["599904"]
    assert [p["pin"] for p in client.get(f"/geo/districts/{DID}/pins?q=office 5").json()["pins"]] == ["599905"]
    assert [p["pin"] for p in client.get(f"/geo/districts/{DID}/pins?q=%25").json()["pins"]] == ["599903"]      # % is the letter, not a wildcard
    assert client.get(f"/geo/districts/{DID}/pins?after=abc").status_code == 400
    assert client.get("/geo/districts/KA:nowhere/pins").status_code == 404


def test_a_saved_pin_must_be_in_the_chosen_district(client, riya, district):
    assert client.put("/me/region", headers=riya, json={"state": "KA", "district": DID, "pin": "599904"}).status_code == 200
    assert client.put("/me/region", headers=riya, json={"state": "KA", "district": DID, "pin": "560001"}).status_code == 400   # Bengaluru's PIN
    assert client.put("/me/region", headers=riya, json={"state": "TN", "district": DID}).status_code == 400                   # a KA district under TN
