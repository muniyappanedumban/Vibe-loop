"""vibeloop4/vibeloop3 #64: a place is a name. Coordinates written as a place are refused on write and never sent out on read
(older rows stored "Near 12.97, 77.59")."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.serial import safe_place


@pytest.mark.parametrize("v,out", [("Near 12.97, 77.59", None), ("12.9716,77.5946", None), ("-33.86 , 151.20", None), ("Koramangala, Bengaluru", "Koramangala, Bengaluru"),
                                   ("Sector 12, Noida", "Sector 12, Noida"), ("", None), (None, None)])
def test_rule(v, out): assert safe_place(v) == out


def test_write_refuses_and_read_hides(client, riya):
    assert client.post("/posts", headers=riya, json={"kind": "thought", "text": "x", "place": "Near 12.97, 77.59"}).status_code == 400
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "y", "place": "Chennai"}).json(); assert p["place"] == "Chennai"
    assert client.patch(f"/posts/{p['id']}", headers=riya, json={"place": "13.08, 80.27"}).status_code == 400
    with SessionLocal() as db: db.get(M.Post, p["id"]).place = "Near 13.08, 80.27"; db.commit()          # an older row
    assert client.get(f"/posts/{p['id']}", headers=riya).json()["place"] is None


def test_a_position_without_a_name_is_posted_without_a_place_line(client, riya):
    """The released app sends back the name /places/reverse gave it, also when that is empty."""
    r = client.post("/posts", headers=riya, json={"kind": "thought", "text": "z", "place": "", "lat": 12.97, "lng": 77.59})
    assert r.status_code == 200 and client.get(f"/posts/{r.json()['id']}", headers=riya).json()["place"] is None
