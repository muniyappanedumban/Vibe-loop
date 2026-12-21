"""Places group (places_next.py): OFF hides; on, owners only write, people tap, ask and tip; town page counts."""
from app.db import SessionLocal
from app.travel import TravelPlace
from app.places_next import KEYS
from tests.test_trust_safety import cfg


def test_places_next(client, admin, riya):
    with SessionLocal() as db:
        if not db.get(TravelPlace, "pn_1"): db.add(TravelPlace(id="pn_1", area="Chennai", name="Tea shop", kind="food", cell="1:1", lat=13.0, lng=80.2)); db.commit()
    assert client.get("/places/pn_1/questions", headers=riya).status_code == 404
    cfg(client, admin, {"features": {k: True for k in KEYS}})
    assert client.put("/places/pn_1/menu", headers=riya, json={"items": []}).status_code == 403          # not claimed by riya
    assert client.post("/places/pn_1/here", headers=riya).json()["counted"] is True
    assert client.post("/places/pn_1/here", headers=riya).json()["counted"] is False
    assert client.get("/places/pn_1/busy", headers=riya).json()["now"] in ("unknown", "busy", "usual", "quiet")
    q = client.post("/places/pn_1/questions", headers=riya, json={"text": "Is it open on Sunday?"}).json()["id"]
    assert client.post(f"/places/pn_1/questions/{q}/answer", headers=riya, json={"text": "Yes"}).status_code in (403, 422)
    assert client.get("/places/pn_1/questions", headers=riya).json()["items"][0]["a"] is None
    assert client.post("/places/pn_1/tips", headers=riya, json={"text": "Try the ginger tea"}).status_code == 200
    assert len(client.get("/places/pn_1/tips", headers=riya).json()["items"]) == 1
    assert client.get("/places/pn_1/badges", headers=riya).json()["missing"] == ["claimed", "gst", "visited"]
    assert client.post("/admin/places/pn_1/visited", headers=admin).json()["visited"] is True
    t = client.get("/town-pages/Chennai", headers=riya).json(); assert t["places"] >= 1 and t["byKind"]["food"] >= 1
    assert client.get("/places/offers?district=Chennai", headers=riya).json()["items"] == []
