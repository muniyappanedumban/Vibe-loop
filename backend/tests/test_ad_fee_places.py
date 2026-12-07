"""R94 C41: an ad platform fee can name places. A fee with no places is as before (all India); a fee with places is charged only on
campaigns aimed at one of them. A change to the platform fees waits for a second person (the money approval)."""
from app import ad_pricing as AP
from app.db import SessionLocal
import pytest


def test_a_fee_with_places_is_checked_and_an_empty_one_is_all_india():
    assert AP.check("fees", [{"id": "all", "name": "Gateway", "bps": 100}])[0].get("places") is None
    kept = AP.check("fees", [{"id": "tn", "name": "Tamil Nadu", "bps": 500, "places": {"states": ["TN"], "districts": ["TN:coimbatore"]}}])
    assert kept[0]["places"]["states"] == ["TN"]
    with pytest.raises(Exception):      # never silently all India: an explicit places box with nothing in it is refused (vibeloop8)
        AP.check("fees", [{"id": "none", "name": "Nothing", "bps": 100, "places": {"states": []}}])
    with pytest.raises(Exception):
        AP.check("fees", [{"id": "bad", "name": "Bad", "bps": 100, "places": {"states": ["Tamil Nadu"]}}])      # a state is two letters


POL = {"cpmRate": 10000, "fees": [{"id": "all", "name": "Gateway", "bps": 100},
                                   {"id": "tn", "name": "Tamil Nadu", "bps": 500, "places": {"states": ["TN"]}}]}


def test_a_place_fee_is_charged_only_where_the_campaign_is():
    ids = lambda t: [f["id"] for f in AP.price(POL, t)["fees"]]      # noqa: E731
    assert ids(None) == ["all"]                                                       # all India: the place fee is not charged
    assert ids({"zone": {"states": ["KA"]}}) == ["all"]                               # another state
    assert ids({"zone": {"states": ["TN"]}}) == ["all", "tn"]                        # in Tamil Nadu: both
    assert ids({"zone": {"districts": ["TN:coimbatore"]}}) == ["all", "tn"]          # a district inside the state counts


def test_a_change_to_the_fees_waits_for_a_second_person(client, admin):
    from tests.test_makerchecker import finance_staff
    r = client.put("/admin/ads/policy", headers=admin, json={"fees": [{"id": "all", "name": "Gateway", "bps": 100}]})
    assert r.status_code == 202 and r.json()["approvalRequired"], r.text
    rid = r.json()["request"]["id"]
    assert client.get("/admin/ads/policy", headers=admin).json().get("fees") in (None, [])      # nothing changed yet
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=finance_staff(client), json={"note": "checked"}).status_code == 200
    assert [f["id"] for f in client.get("/admin/ads/policy", headers=admin).json()["fees"]] == ["all"]


def test_a_lowercase_district_is_accepted_and_normalised():      # vibeloop8: case is normalised, not refused
    kept = AP.check("fees", [{"id": "cbe", "name": "Coimbatore", "bps": 200, "places": {"districts": ["tn:coimbatore"], "states": ["tn"]}}])
    assert kept[0]["places"] == {"states": ["TN"], "districts": ["TN:coimbatore"]} or kept[0]["places"]["districts"] == ["TN:coimbatore"]


def test_a_place_that_is_not_understood_is_refused_not_saved_as_all_india():
    with pytest.raises(Exception):
        AP.check("fees", [{"id": "mum", "name": "Mumbai", "bps": 100, "places": {"districts": ["Mumbai"]}}])
