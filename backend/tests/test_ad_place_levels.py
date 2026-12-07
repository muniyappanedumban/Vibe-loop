"""Ad prices by state, district and PIN: the most exact rate of each place counts, and the campaign pays the highest of its places."""
from app.ad_pricing import check, price
from app.db import SessionLocal
from app.geo_india import GeoPin
import pytest
from fastapi import HTTPException

pytestmark = pytest.mark.usefixtures("dated")

R = lambda i, cpm, **k: {"id": i, "name": i, "states": [], "cpmRate": cpm, **k}
POL = {"cpmRate": 100, "placeRates": [R("state", 300, states=["TN"]), R("district", 200, districts=["TN:coimbatore"]), R("pin", 500, pins=["641001"])]}
at = lambda db=None, **z: price(POL, {"zone": z}, db)["base"]


def test_levels(client):
    check("placeRates", POL["placeRates"])
    assert at(states=["TN"]) == 300 and at(districts=["TN:coimbatore"]) == 200 and at(pins=["641001"]) == 500 and at(states=["KA"]) == at() == 100
    assert at(districts=["TN:salem"]) == 300                                     # no rate of its own: its state's, never the all-India one
    assert at(districts=["TN:coimbatore", "TN:salem"]) == 300 and at(states=["TN"], pins=["641001"]) == 500
    with SessionLocal() as db:
        db.merge(GeoPin(pin="641002", state_code="TN", district_id="TN:coimbatore")); db.merge(GeoPin(pin="636001", state_code="TN", district_id="TN:salem")); db.commit()
        assert at(db, pins=["641002"]) == 200 and at(db, pins=["636001"]) == 300 and at(db, pins=["999999"]) == 100
    for bad in (R("xx", 100), R("xx", 100, pins=["12"]), R("xx", 100, districts=["Coimbatore"])):
        with pytest.raises(HTTPException): check("placeRates", [bad])


def test_the_estimate_checks_the_places(client, admin, riya):
    from tests.test_ad_creatives import setup
    setup(client, admin, riya); ask = lambda z: client.post("/business/campaigns/quote", headers=riya, json={"pricing": "cpm", "budget": 100_000, "startAt": 0, "endAt": 86_400_000, "targeting": {"zone": z}}).status_code  # "/business/" turns the Ads Manager on here
    assert ask({"pins": ["600001"]}) == 200 and ask("x") == ask({"pins": ["600001"] * 2001}) == ask({"pins": [{}]}) == 400
