"""Ad platform fee places use geo's own ids (STATE:slug districts, 2-letter states, 6-digit PINs) and the same checks geo uses
for a home region: the state must exist, the district must exist under that state, and the PIN must exist. A name that is
not a geo id (Aurangabad, Bilaspur, ...) is refused, so the same name in two states can't mean the wrong one."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app import ad_pricing as AP
from app.geo_india import GeoDistrict, GeoPin, GeoState


class GeoDB:
    """The three geo tables, as get() sees them. Only what the test names exists."""
    def __init__(self, states=(), districts=(), pins=()):
        self.rows = {(GeoState, s): SimpleNamespace(code=s) for s in states}
        self.rows |= {(GeoDistrict, d): SimpleNamespace(id=d, state_code=d[:2]) for d in districts}
        self.rows |= {(GeoPin, p): SimpleNamespace(pin=p) for p in pins}

    def get(self, model, key):
        return self.rows.get((model, key))


@pytest.fixture(autouse=True)
def no_real_seed(monkeypatch):
    """The stub is not a database: the seed (tested on its own below) is a no-op here."""
    from app import geo_india
    monkeypatch.setattr(geo_india, "ensure_seed", lambda db: None)


GEO = GeoDB(states=["TN", "BR", "MH"], districts=["TN:coimbatore", "BR:aurangabad"], pins=["641001"])


def fee(places):
    return [{"id": "tn", "name": "Tamil Nadu", "bps": 500, "places": places}]


def test_known_geo_ids_are_kept():
    kept = AP.check("fees", fee({"states": ["TN"], "districts": ["TN:coimbatore"], "pins": ["641001"]}), GEO)
    assert kept[0]["places"] == {"states": ["TN"], "districts": ["TN:coimbatore"], "pins": ["641001"]}


def test_an_unknown_state_is_refused():
    with pytest.raises(HTTPException):
        AP.check("fees", fee({"states": ["KA"]}), GEO)


def test_an_unknown_district_is_refused():
    with pytest.raises(HTTPException):
        AP.check("fees", fee({"districts": ["TN:madurai"]}), GEO)


def test_a_name_that_is_in_two_states_is_only_the_geo_id():
    # Aurangabad is in Bihar and in Maharashtra; only the geo id picks one. MH:aurangabad is not in geo, so it is refused.
    kept = AP.check("fees", fee({"districts": ["BR:aurangabad"]}), GEO)
    assert kept[0]["places"]["districts"] == ["BR:aurangabad"]
    with pytest.raises(HTTPException):
        AP.check("fees", fee({"districts": ["MH:aurangabad"]}), GEO)


def test_an_unknown_pin_is_refused():
    with pytest.raises(HTTPException):
        AP.check("fees", fee({"pins": ["999999"]}), GEO)


def test_without_a_session_the_check_is_as_before():
    assert AP.check("fees", fee({"districts": ["TN:madurai"]}))[0]["places"]["districts"] == ["TN:madurai"]


def test_a_saved_fee_with_a_name_is_listed_as_needing_a_fix_and_good_ones_are_not():
    good = {"id": "tn", "name": "Tamil Nadu", "bps": 500, "places": {"states": ["TN"], "districts": ["TN:coimbatore"]}}
    old = {"id": "au", "name": "Aurangabad", "bps": 300, "places": {"districts": ["Aurangabad"]}}      # saved before geo ids
    rows = AP.unknown_places(GEO, [good, old, {"id": "all", "name": "All India", "bps": 100}])
    assert [r["id"] for r in rows] == ["au"] and rows[0]["why"]


def test_the_check_seeds_geo_as_set_region_does(monkeypatch):
    from app import geo_india
    seen = []
    monkeypatch.setattr(geo_india, "ensure_seed", lambda db: seen.append(db))      # overrides the autouse no-op
    AP.check("fees", fee({"states": ["TN"]}), GEO)
    assert seen == [GEO]
